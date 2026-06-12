# -*- coding: utf-8 -*-
"""Règle R6 — unités et valeurs dérivées (CLAUDE.md §5).

- TD : les **pieds sont la source de vérité**, les mètres sont recalculés
  (``ft × 0.3048``) ; les mètres du fichier divergents (26 cas réels, ex.
  SAPHIR-1XB : 15 354 m fichier vs 1 426 m calculés) sont signalés au
  rapport via :func:`ecart_td_m`, jamais conservés tels quels.
- Profondeur d'eau : unifiée en mètres ; la mention « Onshore » placée
  dans une colonne de profondeur (13 lignes Puits Chrono, 13 lignes 1956,
  13 lignes Puits par blocs) alimente ``environnement='ONSHORE'`` et la
  profondeur reste ``NULL`` (R10 : pas de 0 inventé).
- Formules Excel : déjà lues comme valeurs (``data_only=True`` en
  extraction) ; les erreurs résiduelles (``#VALUE!``) vont en quarantaine.
- Durée : recalculée à partir des dates lorsqu'elles sont présentes
  (la valeur du fichier est conservée dans ``valeur_source``).

Formes réelles tolérées par :func:`parser_nombre` (sondes 2.2.1.5) :
``10072'`` (pieds avec apostrophe), ``3 785`` / ``6 464`` (milliers à
espace, y compris insécable), ``3152,7`` (virgule décimale). Quarantaine
motivée : ``?``, ``#VALUE!``, ``11647 TVD`` (nature de profondeur à
arbitrer), doubles valeurs ``9518   9793`` / ``8400 / 11385`` /
``9683 (10275)``, textes (``35m3/j``).
"""

import re
from dataclasses import dataclass
from datetime import date

from etl.regles.communs import ValeurNormalisee

# Facteur de conversion exact pieds -> mètres (pied international).
PIEDS_EN_METRES = 0.3048

# Erreur de formule Excel restituée en texte (« #VALUE! », « #DIV/0! »…).
_MOTIF_ERREUR_EXCEL = re.compile(r"^#.+!$")
# Espace servant de séparateur de milliers : un chiffre, un espace, puis
# exactement 3 chiffres suivis d'un non-chiffre ou de la fin (« 3 785 »
# est recollé, « 9518 9793 » — deux valeurs — ne l'est pas).
_MOTIF_MILLIERS = re.compile(r"(?<=\d) (?=\d{3}(?:\D|$))")
_MOTIF_NOMBRE = re.compile(r"^[-+]?\d+(?:\.\d+)?$")
_MOTIF_DEUX_NOMBRES = re.compile(r"\d+(?:\.\d+)?")


@dataclass(frozen=True)
class ProfondeurEau:
    """Interprétation d'une cellule de profondeur d'eau (R6).

    - ``profondeur_m`` : profondeur unifiée en mètres (``None`` si vide,
      onshore ou quarantaine) ;
    - ``environnement`` : ``"ONSHORE"`` si la cellule porte la mention
      textuelle, ``None`` sinon (l'offshore n'est jamais déduit ici) ;
    - ``source`` : valeur brute conservée (traçabilité R10).
    """

    profondeur_m: float | None
    environnement: str | None
    source: object
    en_quarantaine: bool = False
    motif: str | None = None


def parser_nombre(brut, suffixes=()):
    """Parseur numérique tolérant (R6) : nombres natifs, milliers à
    espaces, virgule décimale, suffixe d'unité optionnel (``suffixes``,
    comparé sans casse, ex. ``("'", "FT")`` pour une colonne en pieds).

    Toute cellule ambiguë (plusieurs valeurs, parenthèses, texte, erreur
    de formule, mention TVD) part en quarantaine motivée — jamais de
    choix automatique entre deux valeurs concurrentes (R10).
    """
    if brut is None or isinstance(brut, bool):
        return ValeurNormalisee(valeur=None, source=brut)
    if isinstance(brut, (int, float)):
        return ValeurNormalisee(valeur=brut, source=brut)

    texte = " ".join(str(brut).split())
    if not texte:
        return ValeurNormalisee(valeur=None, source=brut)

    def _quarantaine(motif):
        return ValeurNormalisee(
            valeur=None, source=brut, en_quarantaine=True, motif=motif
        )

    if _MOTIF_ERREUR_EXCEL.match(texte):
        return _quarantaine(f"erreur de formule Excel : « {texte} »")
    if texte == "?":
        return _quarantaine("valeur inconnue « ? » dans le fichier source")

    # Suffixe d'unité attendu en fin de cellule (« 10072' », « 408 717m »).
    for suffixe in suffixes:
        if texte.upper().endswith(suffixe.upper()):
            texte = texte[: -len(suffixe)].rstrip()
            break

    if "TVD" in texte.upper():
        return _quarantaine(
            f"mention TVD (nature de la profondeur à arbitrer) : « {brut} »"
        )

    texte = _MOTIF_MILLIERS.sub("", texte).replace(",", ".")
    if _MOTIF_NOMBRE.match(texte):
        return ValeurNormalisee(valeur=float(texte), source=brut)

    # Diagnostic du motif de quarantaine, du plus précis au plus général.
    if "(" in texte:
        return _quarantaine(f"valeurs multiples entre parenthèses : « {brut} »")
    if re.search(r"[A-Za-z]", texte):
        return _quarantaine(f"format numérique non reconnu : « {brut} »")
    if "/" in texte or len(_MOTIF_DEUX_NOMBRES.findall(texte)) >= 2:
        return _quarantaine(f"plusieurs valeurs dans la cellule : « {brut} »")
    return _quarantaine(f"format numérique non reconnu : « {brut} »")


def convertir_ft_en_m(valeur_ft):
    """Conversion pieds -> mètres (R6 : les mètres sont toujours
    recalculés depuis les pieds, source de vérité)."""
    if valeur_ft is None:
        return None
    return valeur_ft * PIEDS_EN_METRES


def ecart_td_m(td_ft, td_m_fichier):
    """Écart absolu (m) entre le TD mètres recalculé depuis les pieds et
    le TD mètres du fichier — alimente le rapport de migration (R6 : les
    divergences sont signalées, le recalcul fait foi)."""
    if td_ft is None or td_m_fichier is None:
        return None
    return abs(convertir_ft_en_m(td_ft) - td_m_fichier)


def interpreter_profondeur_eau(brut, unite):
    """Interprète une cellule de profondeur d'eau (R6).

    - mention « Onshore » (toutes casses) -> ``environnement='ONSHORE'``,
      profondeur ``None`` ;
    - valeur numérique -> mètres (conversion ``× 0.3048`` si ``unite='ft'``) ;
    - valeur négative (cas réel : -1.838 m, Doc 2011) -> quarantaine ;
    - vide -> ``None`` sans quarantaine (R10).
    """
    if unite not in ("m", "ft"):
        raise ValueError(f"unité de profondeur d'eau inconnue : {unite!r}")
    if isinstance(brut, str) and brut.strip().upper() == "ONSHORE":
        return ProfondeurEau(profondeur_m=None, environnement="ONSHORE", source=brut)

    nombre = parser_nombre(brut, suffixes=("m", "ft", "'"))
    if nombre.en_quarantaine:
        return ProfondeurEau(
            profondeur_m=None,
            environnement=None,
            source=brut,
            en_quarantaine=True,
            motif=nombre.motif,
        )
    if nombre.valeur is None:
        return ProfondeurEau(profondeur_m=None, environnement=None, source=brut)

    valeur_m = (
        float(nombre.valeur) if unite == "m" else convertir_ft_en_m(nombre.valeur)
    )
    if valeur_m < 0:
        return ProfondeurEau(
            profondeur_m=None,
            environnement=None,
            source=brut,
            en_quarantaine=True,
            motif=f"profondeur d'eau négative : « {brut} »",
        )
    return ProfondeurEau(profondeur_m=valeur_m, environnement=None, source=brut)


def parser_duree_jours(brut):
    """Parse une durée du fichier en jours (R6) ; une durée négative
    (cas réel : -42039 pour Emerald, Doc 2011) part en quarantaine —
    elle n'est jamais chargée telle quelle."""
    nombre = parser_nombre(brut)
    if nombre.en_quarantaine or nombre.valeur is None:
        return nombre
    if nombre.valeur < 0:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"durée négative : « {brut} »",
        )
    return nombre


def calculer_duree_jours(date_debut, date_fin):
    """Durée recalculée en jours à partir des dates (R6) ; ``None`` si
    l'une des dates manque ou si la période est incohérente (déjà en
    quarantaine via R7)."""
    if not isinstance(date_debut, date) or not isinstance(date_fin, date):
        return None
    duree = (date_fin - date_debut).days
    return duree if duree >= 0 else None
