# -*- coding: utf-8 -*-
"""Chargement transactionnel de l'ETL (sous-tâche 2.3.1.1).

Charge le :class:`~etl.transformation.ResultatTransformation` dans
PostgreSQL **en transaction unique** : la moindre erreur annule tout
(rollback total — jamais de base à moitié migrée).

- référentiels : ``get_or_create`` (Bloc par ``code`` canonique R4,
  les autres par ``nom``) — création des manquants, jamais de doublon ;
- puits : **upsert par clé R1** (``cle_rapprochement`` du nom) — un
  puits existant est mis à jour champ par champ (compteurs créés /
  mis à jour / inchangés, base de la prévisualisation Phase 5) ;
- forages : pas de clé naturelle stable dans la source (un même puits
  peut être foré plusieurs fois la même année) -> stratégie de
  **remplacement** : les forages des puits du fichier sont supprimés
  puis recréés depuis la source (idempotent pour un même fichier) ;
- contraintes du modèle appliquées en amont : un TD nul ou négatif
  (cas réels « 0 » dans Puits Chrono) violerait ``ck_*_td_ft_positif``
  -> quarantaine (règle « CHARGEMENT ») et NULL chargé, jamais d'échec
  silencieux ni de valeur inventée ;
- ce que le modèle ne porte pas (X/Y métriques, date de début du
  puits, coût historique chrono…) reste conservé dans ``valeur_source``
  (R10 : aucune perte).
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.puits.models import Forage, ForageHorizon, Puits
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig
from etl.regles.r1_noms import cle_rapprochement

# Champs du modèle Puits alimentés par l'upsert (ordre stable).
CHAMPS_UPSERT_PUITS = (
    "nom",
    "bloc",
    "operateur",
    "statut",
    "type_puits",
    "environnement",
    "latitude_dd",
    "longitude_dd",
    "latitude_fond_dd",
    "longitude_fond_dd",
    "kb_rt_ft",
    "profondeur_eau_m",
    "td_ft",
    "td_m",
    "formation_td",
    "date_fin_forage",
    "valeur_source",
)


@dataclass
class ResultatChargement:
    """Compteurs d'une exécution de chargement (rapport de migration)."""

    referentiels: dict = field(default_factory=dict)
    puits_crees: int = 0
    puits_mis_a_jour: int = 0
    puits_inchanges: int = 0
    forages_supprimes: int = 0
    forages_crees: int = 0
    horizons_crees: int = 0
    quarantaine_chargement: int = 0


def _decimal(valeur, decimales):
    """Conversion sûre vers ``Decimal`` quantifié (``None`` conservé)."""
    if valeur is None:
        return None
    gabarit = Decimal(1).scaleb(-decimales)
    return Decimal(str(valeur)).quantize(gabarit, rounding=ROUND_HALF_UP)


def _decimal_contraint(
    valeur, decimales, *, strictement_positif, quarantaine, feuille, ligne_excel, champ
):
    """Conversion + garde des contraintes CHECK du modèle : une valeur
    qui les violerait part en quarantaine (règle « CHARGEMENT ») et le
    champ reste NULL — jamais d'invention, jamais d'échec de transaction
    pour une donnée source connue comme invalide."""
    if valeur is None:
        return None
    seuil_viole = valeur <= 0 if strictement_positif else valeur < 0
    if seuil_viole:
        comparaison = "nulle ou négative" if strictement_positif else "négative"
        quarantaine.ajouter(
            feuille=feuille,
            ligne_excel=ligne_excel,
            colonne=champ,
            regle="CHARGEMENT",
            motif=f"valeur {comparaison} ({valeur!r}) : contrainte du modèle "
            f"« {champ} » — NULL chargé",
            valeur_brute=valeur,
        )
        return None
    return _decimal(valeur, decimales)


def _charger_referentiels(transformation, compteurs):
    """``get_or_create`` de tous les référentiels collectés par le
    pipeline ; retourne les correspondances {libellé: instance}."""
    plans = (
        ("blocs", Bloc, "code"),
        ("operateurs", Operateur, "nom"),
        ("contracteurs", Contracteur, "nom"),
        ("rigs", Rig, "nom"),
        ("formations", Formation, "nom"),
    )
    correspondances = {}
    for cle_referentiel, modele, champ in plans:
        instances = {}
        crees = 0
        for libelle in transformation.referentiels[cle_referentiel]:
            instance, cree = modele.objects.get_or_create(**{champ: libelle})
            instances[libelle] = instance
            crees += int(cree)
        correspondances[cle_referentiel] = instances
        compteurs[cle_referentiel] = {
            "charges": len(instances),
            "crees": crees,
            "existants": len(instances) - crees,
        }
    return correspondances


def _champs_puits(entite, referentiels, quarantaine):
    """Valeurs des champs du modèle Puits depuis l'entité du pipeline."""
    feuille = next(iter(entite["lignes_excel"]))
    ligne_excel = entite["lignes_excel"][feuille]

    def contraint(valeur, decimales, champ, strictement_positif):
        return _decimal_contraint(
            valeur,
            decimales,
            strictement_positif=strictement_positif,
            quarantaine=quarantaine,
            feuille=feuille,
            ligne_excel=ligne_excel,
            champ=champ,
        )

    td_ft = contraint(entite["td_ft"], 2, "td_ft", True)
    # R6 : si le TD pieds était présent en source mais rejeté (<=0), le
    # mètre dérivé de cette même valeur invalide l'est aussi — jamais de
    # couple incohérent. Mais quand le TD pieds est simplement absent de
    # la source (puits renseigné en mètres uniquement, cas réel des
    # feuilles « 1956 »/« Par blocs »), le mètre est une valeur
    # indépendante et doit être conservé, pas annulé.
    if entite["td_ft"] is not None and td_ft is None:
        td_m = None
    else:
        td_m = contraint(entite["td_m"], 2, "td_m", True)
    return {
        "nom": entite["nom"],
        "bloc": referentiels["blocs"].get(entite["bloc"]),
        "operateur": referentiels["operateurs"].get(entite["operateur"]),
        "statut": entite["statut"],
        "type_puits": entite["type"],
        "environnement": entite["environnement"],
        "latitude_dd": _decimal(entite["tete"]["latitude_dd"], 6),
        "longitude_dd": _decimal(entite["tete"]["longitude_dd"], 6),
        "latitude_fond_dd": _decimal(entite["fond"]["latitude_dd"], 6),
        "longitude_fond_dd": _decimal(entite["fond"]["longitude_dd"], 6),
        "kb_rt_ft": _decimal(entite["kb_ft"], 2),
        "profondeur_eau_m": contraint(
            entite["profondeur_eau_m"], 2, "profondeur_eau_m", False
        ),
        "td_ft": td_ft,
        "td_m": td_m,
        "formation_td": referentiels["formations"].get(entite["formation_td"]),
        "date_fin_forage": entite["date_fin"],
        # R10 : tout ce que le modèle ne porte pas (X/Y métriques, date
        # de début, coût chrono, graphies…) reste dans valeur_source.
        "valeur_source": {
            "cle_r1": entite["cle"],
            "dans_pivot": entite["dans_pivot"],
            "graphies_par_feuille": entite["graphies_par_feuille"],
            "lignes_excel": entite["lignes_excel"],
            "feuilles": entite["valeur_source"],
        },
    }


def _upsert_puits(transformation, referentiels, resultat, change_reason=None):
    """Upsert des puits par clé R1 ; retourne {cle_r1: instance}."""
    existants = {}
    for instance in Puits.objects.select_related("bloc", "operateur", "formation_td"):
        cle = cle_rapprochement(instance.nom)
        if cle is not None:
            existants[cle] = instance
    instances = {}
    for entite in transformation.puits:
        champs = _champs_puits(entite, referentiels, transformation.quarantaine)
        instance = existants.get(entite["cle"])
        if instance is None:
            instance = Puits(**champs)
            if change_reason:
                instance._change_reason = change_reason
            instance.save()
            resultat.puits_crees += 1
        else:
            modifies = [
                champ
                for champ in CHAMPS_UPSERT_PUITS
                if getattr(instance, champ) != champs[champ]
            ]
            if modifies:
                for champ in modifies:
                    setattr(instance, champ, champs[champ])
                if change_reason:
                    instance._change_reason = change_reason
                instance.save(update_fields=modifies + ["modifie_le"])
                resultat.puits_mis_a_jour += 1
            else:
                resultat.puits_inchanges += 1
        instances[entite["cle"]] = instance
    return instances


def _charger_forages(transformation, referentiels, puits_par_cle, resultat, change_reason=None):
    """Remplacement des forages des puits du fichier, puis création des
    forages et horizons depuis la source (idempotent pour un même
    fichier — pas de clé naturelle stable dans « Doc forage »).

    ``change_reason`` est propagé aux enregistrements d'historique de chaque
    forage supprimé et créé, ce qui permet le rollback (#23).
    """
    cles_concernees = {f["cle_puits"] for f in transformation.forages}
    puits_concernes = [
        puits_par_cle[cle] for cle in cles_concernees if cle in puits_par_cle
    ]
    # Suppression individuelle (et non en masse) pour que simple_history
    # enregistre chaque suppression avec le change_reason → rollback #23.
    for forage in Forage.objects.filter(puits__in=puits_concernes):
        if change_reason:
            forage._change_reason = change_reason
        forage.delete()
        resultat.forages_supprimes += 1

    for entite in transformation.forages:
        observations = entite["observations"] or ""
        if entite["horizons_en_clair"]:
            segments = " ; ".join(entite["horizons_en_clair"])
            prefixe = f"{observations}\n" if observations else ""
            observations = f"{prefixe}Horizons non parsés (R8) : {segments}"
        feuille = entite.get("source", "Doc forage depuis 2011")

        def contraint(valeur, decimales, champ, strictement_positif):
            return _decimal_contraint(
                valeur,
                decimales,
                strictement_positif=strictement_positif,
                quarantaine=transformation.quarantaine,
                feuille=feuille,
                ligne_excel=entite["ligne_excel"],
                champ=champ,
            )

        # td_ft : disponible pour les forages 1956 (pieds = source de vérité R6).
        # Pour les forages Doc 2011 (pas de colonne pieds), td_ft reste NULL.
        td_ft = contraint(entite.get("td_ft"), 2, "td_ft", True)
        # td_m : calculé depuis td_ft si présent (forages 1956), sinon prof_m
        # (forages Doc 2011). Si td_ft est rejeté, td_m est aussi rejeté (R6).
        if td_ft is not None:
            td_m = contraint(entite.get("td_m"), 2, "td_m", True)
        elif entite.get("td_ft") is not None:
            td_m = None  # td_ft existait mais rejeté : td_m dérivé rejeté aussi
        else:
            td_m = contraint(entite.get("prof_m"), 2, "td_m", True)

        forage = Forage(
            puits=puits_par_cle[entite["cle_puits"]],
            operateur=referentiels["operateurs"].get(entite["operateur"]),
            rig=referentiels["rigs"].get(entite.get("rig")),
            contracteur=referentiels["contracteurs"].get(entite.get("contracteur")),
            annee=entite["annee"],
            date_debut=entite["date_debut"],
            date_fin=entite["date_fin"],
            duree_jours=contraint(entite["duree_jours"], 1, "duree_jours", False),
            td_ft=td_ft,
            td_m=td_m,
            budget_afe_usd=contraint(
                entite["budget_afe_usd"], 2, "budget_afe_usd", False
            ),
            cout_reel_usd=contraint(entite["cout_reel_usd"], 2, "cout_reel_usd", False),
            fuel_conso_t=contraint(entite["fuel_conso"], 2, "fuel_conso_t", False),
            objectif=entite["objectif"] or "",
            observations=observations,
            valeur_source={
                "cle_r1": entite["cle_puits"],
                "ligne_excel": entite["ligne_excel"],
                "feuille": feuille,
                "colonnes": entite["valeur_source"],
            },
        )
        if change_reason:
            forage._change_reason = change_reason
        forage.save()
        resultat.forages_crees += 1
        horizons = [
            ForageHorizon(
                forage=forage,
                formation=referentiels["formations"][horizon.formation],
                prof_sommet_m=_decimal(horizon.sommet_m, 2),
                prof_base_m=_decimal(horizon.base_m, 2),
                rang=horizon.rang,
            )
            for horizon in entite["horizons"]
        ]
        ForageHorizon.objects.bulk_create(horizons)
        resultat.horizons_crees += len(horizons)


def charger(transformation, change_reason=None):
    """Charge un :class:`~etl.transformation.ResultatTransformation`
    dans la base, en **transaction unique** (rollback total en cas
    d'erreur). Retourne les compteurs du rapport de migration.

    ``change_reason`` (≤ 100 car.) est enregistré dans le journal d'audit
    (history_change_reason) de chaque puits créé ou mis à jour — permet
    de retrouver l'import à l'origine de chaque modification.
    """
    resultat = ResultatChargement()
    nb_quarantaine_avant = len(transformation.quarantaine)
    with transaction.atomic():
        referentiels = _charger_referentiels(transformation, resultat.referentiels)
        puits_par_cle = _upsert_puits(
            transformation, referentiels, resultat, change_reason=change_reason
        )
        _charger_forages(transformation, referentiels, puits_par_cle, resultat, change_reason=change_reason)
    resultat.quarantaine_chargement = (
        len(transformation.quarantaine) - nb_quarantaine_avant
    )
    return resultat
