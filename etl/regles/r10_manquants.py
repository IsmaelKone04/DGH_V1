# -*- coding: utf-8 -*-
"""Règle R10 — données manquantes (CLAUDE.md §5).

- ``NULL`` conservé : une cellule vide reste ``None``, jamais 0 ni
  valeur métier par défaut ;
- distinction stricte ``NULL`` (inconnu) vs ``0`` (zéro réel) : ``0``,
  ``0.0`` et ``"0"`` sont des valeurs réelles, jamais assimilées à un
  vide (la feuille Puits Chrono contient des TD ft à 0 réels) ;
- toute valeur source est conservée en clair : ce module fournit la
  sérialisation JSON du champ ``valeur_source`` (ligne brute complète),
  y compris pour les types non natifs (dates Excel, scalaires numpy
  issus des colonnes typées des DataFrames d'extraction, ``NaN``).
"""

import math
from datetime import date, datetime


def est_vide(brut):
    """``True`` si la cellule est un vide au sens R10 : ``None``, chaîne
    blanche, ou ``NaN`` (représentation pandas d'une cellule vide).
    ``0`` est un zéro réel, jamais un vide."""
    if brut is None:
        return True
    if isinstance(brut, str):
        return not brut.strip()
    if isinstance(brut, float) and math.isnan(brut):
        return True
    return False


def normaliser_vide(brut):
    """``None`` si la cellule est vide (R10 : l'inconnu reste NULL),
    sinon la valeur brute inchangée."""
    return None if est_vide(brut) else brut


def serialiser_pour_json(valeur):
    """Rend une valeur de cellule sérialisable en JSON sans perte
    d'information :

    - vide (``None``, ``NaN``) -> ``None`` ;
    - ``datetime``/``date`` -> ISO 8601 ;
    - scalaires numpy (colonnes typées des DataFrames) -> natifs Python ;
    - natifs JSON (str, int, float, bool) -> inchangés ;
    - tout autre type -> représentation texte (jamais d'exception).
    """
    if est_vide(valeur):
        return None
    if isinstance(valeur, bool):
        return valeur
    if isinstance(valeur, datetime):
        return valeur.isoformat()
    if isinstance(valeur, date):
        return valeur.isoformat()
    if isinstance(valeur, str):
        return valeur
    # Scalaires numpy : np.int64/np.float64 exposent item() -> natif.
    if hasattr(valeur, "item") and not isinstance(valeur, (int, float)):
        return serialiser_pour_json(valeur.item())
    if isinstance(valeur, (int, float)):
        return valeur
    return str(valeur)


def construire_valeur_source(ligne, colonnes=None):
    """Construit le dictionnaire ``valeur_source`` d'une ligne brute
    (R10 : conservation intégrale en clair, destination JSONField).

    ``ligne`` : ``pandas.Series`` ou dict {colonne: valeur brute} ;
    ``colonnes`` : sous-ensemble à conserver (défaut : toutes).
    """
    if colonnes is None:
        colonnes = list(ligne.keys()) if isinstance(ligne, dict) else list(ligne.index)
    return {colonne: serialiser_pour_json(ligne[colonne]) for colonne in colonnes}
