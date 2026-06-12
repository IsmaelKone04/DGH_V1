# -*- coding: utf-8 -*-
"""Règle R7 — dates (CLAUDE.md §5) : type DATE, ``date_fin ≥ date_debut``,
bornes [1956-01-01, aujourd'hui] ; sinon quarantaine.

Formes réelles relevées dans le fichier (sondes 2.2.1.5) :

- ``datetime`` natifs (majorité) — borne haute violée 1 fois (B1-7X,
  fin « 2083-02-27 ») ;
- texte ``jj/mm/aa`` et ``jj/mm/aaaa`` (« 29/11/76 », « 13/02/2004ʼ ») —
  année sur 2 chiffres résolue par pivot : ≤ année courante -> 20xx,
  sinon 19xx ;
- texte à mois français (« 5 nov. 2014 », « 18 nov.2011 », « 14 juil.12 »,
  « 1er mars 2014 », « 04 déc. 2014 », « 23 dec 2013 ») ;
- entier « année seule » (2006…2010, puits WP-x de la feuille 1956) ->
  quarantaine : aucun jour/mois inventé (R10) ;
- entier « numéro de série Excel » (41676 -> 2014-02-06) : converti, car
  la conversion est déterministe et le résultat doit rester dans les
  bornes — les plages [1900, 2100] (années) et [20455, ~46000] (séries
  valides) ne se recouvrent pas ;
- cellules à PLUSIEURS dates (« 23/02/84   02/04/84 »,
  « 11/06/2001 (18/02/2002) », « 13 fév. 2011\\n25 mars 2011 »,
  « 20 aout 2016 au 25 septembre 2016 ») -> quarantaine, aucune décision
  automatique entre valeurs concurrentes ;
- formes corrompues (« 0/09/84 », « 270/3/1979 », « 0610/1993 »,
  « 27 septembre au », « 29 Fev. » sans année) -> quarantaine.

:func:`controler_periode` détecte les inversions réelles (4 cas dans la
feuille 1956 : A-12, FOXTROT-2A, Albacore 1-x, MURENE-1X).
"""

import re
import unicodedata
from datetime import date, datetime, timedelta

from etl.regles.communs import ValeurNormalisee

# Bornes du domaine (CLAUDE.md R7) : premier puits 1957, marge à 1956.
DATE_MIN = date(1956, 1, 1)

# Époque des numéros de série Excel (système 1900, bogue de l'an 1900
# inclus : le 30/12/1899 + n jours donne la date affichée par Excel).
_EPOQUE_EXCEL = datetime(1899, 12, 30)

# Mois français (accents retirés, abréviations réelles du fichier) et
# anglais (2 cellules réelles : « 20 July 2012 », « 25 July 2012 »).
_MOIS = {
    "janvier": 1,
    "janv": 1,
    "jan": 1,
    "january": 1,
    "fevrier": 2,
    "fevr": 2,
    "fev": 2,
    "february": 2,
    "mars": 3,
    "march": 3,
    "avril": 4,
    "avr": 4,
    "april": 4,
    "mai": 5,
    "may": 5,
    "juin": 6,
    "june": 6,
    "juillet": 7,
    "juil": 7,
    "july": 7,
    "aout": 8,
    "aou": 8,
    "august": 8,
    "septembre": 9,
    "sept": 9,
    "sep": 9,
    "september": 9,
    "octobre": 10,
    "oct": 10,
    "october": 10,
    "novembre": 11,
    "nov": 11,
    "november": 11,
    "decembre": 12,
    "dec": 12,
    "december": 12,
}
_NOMS_MOIS = "|".join(sorted(_MOIS, key=len, reverse=True))

_MOTIF_DATE_NUMERIQUE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$")
_MOTIF_DATE_FRANCAISE = re.compile(r"^(\d{1,2}|1er)\s*([a-z]+)\s*\.?\s*(\d{2,4})$")
# Motifs de COMPTAGE des dates présentes dans une cellule (année
# facultative pour la forme française : « 29 fev. 9 juil. 2 dec. »).
_MOTIF_COMPTE_NUMERIQUE = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}")
_MOTIF_COMPTE_FRANCAIS = re.compile(rf"\b(?:\d{{1,2}}|1er)\s*(?:{_NOMS_MOIS})\b")


def _sans_accents(texte):
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def _annee_depuis_pivot(texte_annee, aujourd_hui):
    """Année sur 2 chiffres -> pivot : ≤ année courante % 100 -> 20xx,
    sinon 19xx (« 76 » -> 1976, « 00 » -> 2000, « 12 » -> 2012)."""
    annee = int(texte_annee)
    if len(texte_annee) != 2:
        return annee
    return 2000 + annee if annee <= aujourd_hui.year % 100 else 1900 + annee


def parser_date(brut, aujourd_hui=None):
    """Normalise une cellule de date vers ``datetime.date`` (R7).

    Source vide -> ``None`` sans quarantaine (R10) ; toute forme ambiguë
    ou hors bornes -> quarantaine motivée. ``aujourd_hui`` est
    paramétrable pour la stabilité des tests.
    """
    if aujourd_hui is None:
        aujourd_hui = date.today()

    def _quarantaine(motif):
        return ValeurNormalisee(
            valeur=None, source=brut, en_quarantaine=True, motif=motif
        )

    def _borner(valeur):
        if valeur < DATE_MIN or valeur > aujourd_hui:
            return _quarantaine(
                f"date hors bornes [1956-01-01, {aujourd_hui}] : {valeur}"
            )
        return ValeurNormalisee(valeur=valeur, source=brut)

    if brut is None:
        return ValeurNormalisee(valeur=None, source=brut)

    if isinstance(brut, datetime):
        return _borner(brut.date())
    if isinstance(brut, date):
        return _borner(brut)

    if isinstance(brut, bool):
        return _quarantaine(f"valeur non interprétable comme date : {brut!r}")
    if isinstance(brut, (int, float)):
        if isinstance(brut, float) and not brut.is_integer():
            return _quarantaine(f"nombre non interprétable comme date : {brut!r}")
        nombre = int(brut)
        if 1900 <= nombre <= 2100:
            return _quarantaine(
                f"année seule, jour et mois inconnus (aucune date inventée) : {nombre}"
            )
        serie = (_EPOQUE_EXCEL + timedelta(days=nombre)).date()
        if DATE_MIN <= serie <= aujourd_hui:
            return ValeurNormalisee(valeur=serie, source=brut)
        return _quarantaine(f"nombre non interprétable comme date : {brut!r}")

    texte = " ".join(str(brut).split())
    if not texte:
        return ValeurNormalisee(valeur=None, source=brut)
    texte_fr = _sans_accents(texte).lower()

    nb_dates = len(_MOTIF_COMPTE_NUMERIQUE.findall(texte)) + len(
        _MOTIF_COMPTE_FRANCAIS.findall(texte_fr)
    )
    if nb_dates >= 2:
        return _quarantaine(
            f"plusieurs dates dans la cellule (arbitrage requis) : « {brut} »"
        )

    correspondance = _MOTIF_DATE_NUMERIQUE.match(texte)
    if correspondance:
        jour, mois, texte_annee = correspondance.groups()
        try:
            valeur = date(
                _annee_depuis_pivot(texte_annee, aujourd_hui), int(mois), int(jour)
            )
        except ValueError:
            return _quarantaine(f"date invalide (jour ou mois impossible) : « {brut} »")
        return _borner(valeur)

    correspondance = _MOTIF_DATE_FRANCAISE.match(texte_fr)
    if correspondance:
        jour, nom_mois, texte_annee = correspondance.groups()
        mois = _MOIS.get(nom_mois)
        if mois is None:
            return _quarantaine(f"mois inconnu : « {brut} »")
        try:
            valeur = date(
                _annee_depuis_pivot(texte_annee, aujourd_hui),
                mois,
                1 if jour == "1er" else int(jour),
            )
        except ValueError:
            return _quarantaine(f"date invalide (jour ou mois impossible) : « {brut} »")
        return _borner(valeur)

    return _quarantaine(f"format de date non reconnu : « {brut} »")


def controler_periode(date_debut, date_fin):
    """Contrôle ``date_fin ≥ date_debut`` (R7). Retourne le motif de
    quarantaine si la période est incohérente, ``None`` sinon (y compris
    quand l'une des dates manque : l'inconnu n'est pas une erreur, R10)."""
    if not isinstance(date_debut, date) or not isinstance(date_fin, date):
        return None
    if date_fin < date_debut:
        return (
            f"période incohérente : fin ({date_fin}) antérieure au début ({date_debut})"
        )
    return None
