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


def executer_dry_run(chemin_xlsx):
    """Exécute le pipeline ETL en simulation (sans écriture en base).

    Retourne un dictionnaire de compteurs et de diffs pour la prévisualisation.
    """
    # Phase de transformation (pas de side-effect DB)
    transformation = transformer(chemin_xlsx)

    # Simuler le chargement sans commit (savepoint annulé)
    from etl.chargement import ResultatChargement, _charger_referentiels, _upsert_puits, _charger_forages
    resultat = ResultatChargement()
    nb_quarantaine_avant = len(transformation.quarantaine)
    try:
        with transaction.atomic():
            referentiels = _charger_referentiels(transformation, resultat.referentiels)
            puits_par_cle = _upsert_puits(transformation, referentiels, resultat)
            _charger_forages(transformation, referentiels, puits_par_cle, resultat)
            # Rollback : on veut les compteurs sans persister
            raise _DryRunInterrupt()
    except _DryRunInterrupt:
        pass
    resultat.quarantaine_chargement = len(transformation.quarantaine) - nb_quarantaine_avant

    return _rapport_depuis_resultat(resultat, transformation)


def executer_import_confirme(chemin_xlsx, utilisateur=None, historique_id=None):
    """Exécute le pipeline ETL en mode réel (écriture transactionnelle).

    Retourne un dictionnaire de compteurs.
    """
    transformation = transformer(chemin_xlsx)
    resultat = charger(transformation)
    return _rapport_depuis_resultat(resultat, transformation)


class _DryRunInterrupt(Exception):
    """Exception interne pour annuler la transaction du dry-run."""
