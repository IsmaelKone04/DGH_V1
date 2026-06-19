# -*- coding: utf-8 -*-
"""Services d'import : dry-run et import confirmé (5.1.1.2 / 5.1.2.1).

Réutilise STRICTEMENT le pipeline ETL Phase 2 (transformation + chargement).
Aucune logique de migration dupliquée ici — uniquement l'orchestration.
"""

import os

from django.db import transaction

from etl.chargement import charger
from etl.transformation import transformer


def _rapport_depuis_resultat(resultat, transformation):
    """Construit le dictionnaire de rapport standard depuis les compteurs ETL."""
    nb_lus = len(transformation.puits) + len(transformation.quarantaine)
    return {
        "nb_lus": nb_lus,
        "nb_nouveaux": resultat.puits_crees,
        "nb_mis_a_jour": resultat.puits_mis_a_jour,
        "nb_inchanges": resultat.puits_inchanges,
        "nb_quarantaine": len(transformation.quarantaine) + resultat.quarantaine_chargement,
        "forages_crees": resultat.forages_crees,
        "forages_supprimes": resultat.forages_supprimes,
        "horizons_crees": resultat.horizons_crees,
        "referentiels": resultat.referentiels,
        "quarantaine_details": [
            {
                "feuille": e.feuille,
                "ligne": e.ligne_excel,
                "regle": e.regle,
                "motif": e.motif,
                "valeur": str(e.valeur_brute) if e.valeur_brute is not None else "",
            }
            for e in transformation.quarantaine.entrees[:200]
        ],
    }


def executer_dry_run(chemin_xlsx, feuilles=None):
    """Exécute le pipeline ETL en simulation (sans écriture en base).

    Retourne un dictionnaire de compteurs et de diffs pour la prévisualisation.
    Les diffs champ par champ sont calculés à l'intérieur de la transaction
    (FK résolues) puis la transaction est annulée — aucune donnée persistée.

    ``feuilles`` : liste de noms de feuilles à traiter (import partiel #21).
    ``None`` = toutes les feuilles.
    """
    from etl.chargement import (
        CHAMPS_UPSERT_PUITS,
        ResultatChargement,
        _charger_forages,
        _charger_referentiels,
        _champs_puits,
        _upsert_puits,
    )
    from etl.regles.r1_noms import cle_rapprochement
    from apps.puits.models import Puits

    transformation = transformer(chemin_xlsx, feuilles=feuilles)
    resultat = ResultatChargement()
    nb_quarantaine_avant = len(transformation.quarantaine)
    diffs_mises_a_jour = []
    nouveaux_puits_details = []

    try:
        with transaction.atomic():
            referentiels = _charger_referentiels(transformation, resultat.referentiels)

            # Capturer les diffs avant/après pour les puits existants
            # et la liste des nouveaux puits (#20)
            existants = {
                cle_rapprochement(p.nom): p
                for p in Puits.objects.select_related("bloc", "operateur", "formation_td")
                if cle_rapprochement(p.nom) is not None
            }
            for entite in transformation.puits:
                instance = existants.get(entite["cle"])
                if instance is None:
                    # Nouveau puits — capturer les informations pour la prévisualisation
                    nouveaux_puits_details.append({
                        "nom": entite["nom"],
                        "bloc": entite.get("bloc") or "",
                        "statut": entite.get("statut") or "",
                        "type": entite.get("type") or "",
                        "environnement": entite.get("environnement") or "",
                    })
                    continue
                champs = _champs_puits(entite, referentiels, transformation.quarantaine)
                modifies = []
                for champ in CHAMPS_UPSERT_PUITS:
                    if champ == "valeur_source":
                        continue  # trop verbeux pour l'affichage
                    avant = getattr(instance, champ)
                    apres = champs[champ]
                    if avant != apres:
                        modifies.append({
                            "champ": champ,
                            "avant": str(avant) if avant is not None else "",
                            "apres": str(apres) if apres is not None else "",
                        })
                if modifies:
                    diffs_mises_a_jour.append({
                        "nom": instance.nom,
                        "champs": modifies,
                    })

            puits_par_cle = _upsert_puits(transformation, referentiels, resultat)
            _charger_forages(transformation, referentiels, puits_par_cle, resultat)
            raise _DryRunInterrupt()
    except _DryRunInterrupt:
        pass

    resultat.quarantaine_chargement = len(transformation.quarantaine) - nb_quarantaine_avant
    rapport = _rapport_depuis_resultat(resultat, transformation)
    # Limiter à 100 puits pour l'affichage (les autres sont comptés)
    rapport["mises_a_jour_details"] = diffs_mises_a_jour[:100]
    rapport["nouveaux_puits_details"] = nouveaux_puits_details[:100]
    rapport["feuilles_importees"] = list(feuilles) if feuilles is not None else None
    return rapport


def executer_import_confirme(chemin_xlsx, utilisateur=None, historique_id=None, feuilles=None):
    """Exécute le pipeline ETL en mode réel (écriture transactionnelle).

    Retourne un dictionnaire de compteurs. Chaque puits créé ou mis à jour
    reçoit un ``history_change_reason`` pointant vers le fichier source et
    l'identifiant d'historique, pour une traçabilité complète dans l'audit.
    """
    import os
    nom = os.path.basename(chemin_xlsx)
    motif = f"Import: {nom}"
    if historique_id is not None:
        motif = f"{motif} (id={historique_id})"
    # Tronqué à 100 car. (limite du champ history_change_reason)
    motif = motif[:100]

    transformation = transformer(chemin_xlsx, feuilles=feuilles)
    resultat = charger(transformation, change_reason=motif)
    rapport = _rapport_depuis_resultat(resultat, transformation)
    rapport["feuilles_importees"] = list(feuilles) if feuilles is not None else None
    return rapport


class _DryRunInterrupt(Exception):
    """Exception interne pour annuler la transaction du dry-run."""
