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


def rollback_import(entree):
    """Annule un import confirmé en restaurant l'état pré-import des puits affectés.

    Stratégie (par type de changement tracé dans HistoricalPuits) :
    - history_type='+' (puits créé) : suppression du puits (forages cascade)
    - history_type='~' (puits mis à jour) : restauration à partir de l'enregistrement
      historique précédant l'import

    Les forages sont traités via leur historique (history_change_reason) si disponible
    (imports postérieurs au correctif #23) ; sinon les forages actuels des puits
    mis à jour sont supprimés (rollback partiel, impossibilité de restaurer les
    forages supprimés par la migration via bulk-delete sans traçabilité).

    Retourne un dictionnaire de compteurs.
    Toute erreur lève une exception et la transaction est annulée.
    """
    from apps.puits.models import Forage, Puits

    nom = entree.nom_fichier
    motif = f"Import: {nom} (id={entree.pk})"[:100]
    raison_rollback = f"Rollback import #{entree.pk}"[:100]

    # Enregistrements d'historique liés à cet import
    puits_histories = list(Puits.history.filter(history_change_reason=motif))

    nb_puits_supprimes = 0
    nb_puits_restaures = 0
    nb_forages = 0

    with transaction.atomic():
        for h in puits_histories:
            if h.history_type == "+":
                # Puits créé par cet import → suppression (forages et horizons cascadent)
                try:
                    puits_obj = Puits.objects.get(pk=h.id)
                    nb_forages += puits_obj.forages.count()
                    puits_obj._change_reason = raison_rollback
                    puits_obj.delete()
                    nb_puits_supprimes += 1
                except Puits.DoesNotExist:
                    pass  # déjà supprimé

            elif h.history_type == "~":
                # Puits mis à jour → restauration à l'état pré-import
                try:
                    puits_obj = Puits.objects.get(pk=h.id)
                except Puits.DoesNotExist:
                    continue

                prev = (
                    Puits.history.filter(
                        id=h.id,
                        history_date__lt=h.history_date,
                    )
                    .order_by("-history_date")
                    .first()
                )
                if prev:
                    restored = prev.instance
                    restored._change_reason = raison_rollback
                    restored.save()
                    nb_puits_restaures += 1

                # --- Forages ---
                # Cas 1 : forages créés par cet import sont identifiés dans l'historique
                forages_crees_ids = list(
                    Forage.history.filter(
                        history_change_reason=motif,
                        history_type="+",
                        puits_id=h.id,
                    ).values_list("id", flat=True)
                )
                if forages_crees_ids:
                    # Supprimer les forages de l'import
                    qs_suppr = Forage.objects.filter(pk__in=forages_crees_ids)
                    nb_forages += qs_suppr.count()
                    for f in qs_suppr:
                        f._change_reason = raison_rollback
                        f.delete()
                    # Restaurer les forages supprimés par l'import (cas des imports
                    # postérieurs au correctif #23 où le delete est individuel + tracé)
                    forages_supprimes_hist = Forage.history.filter(
                        history_change_reason=motif,
                        history_type="-",
                        puits_id=h.id,
                    )
                    for fh in forages_supprimes_hist:
                        forage_restaure = fh.instance
                        forage_restaure._change_reason = raison_rollback
                        forage_restaure.save()
                        nb_forages += 1
                else:
                    # Cas 2 (imports pré-correctif) : aucune trace dans l'historique
                    # → on supprime les forages actuels du puits (rollback partiel)
                    nb_f = puits_obj.forages.count()
                    for f in puits_obj.forages.all():
                        f._change_reason = raison_rollback
                        f.delete()
                    nb_forages += nb_f

    return {
        "nb_puits_supprimes": nb_puits_supprimes,
        "nb_puits_restaures": nb_puits_restaures,
        "nb_forages": nb_forages,
    }


class _DryRunInterrupt(Exception):
    """Exception interne pour annuler la transaction du dry-run."""
