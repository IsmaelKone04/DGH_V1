# -*- coding: utf-8 -*-
"""Règle R8 — horizons forés (CLAUDE.md §5).

Découpe les cellules « Horizons forés » en lignes FORAGE_HORIZON
(formation, sommet_m, base_m, rang) ; les libellés alimentent le
référentiel FORMATION ; **tout segment non parsable est conservé en
clair** (destination : ``observations``) — jamais de perte, jamais
d'invention (R10).

Source réelle : uniquement la feuille « Doc forage depuis 2011 »
(39 cellules non vides ; la colonne homonyme de la feuille 1956 est
vide). Formes réelles tolérées (sonde 2.2.1.6) :

- canonique « ``Paléoncène: 3750-4000; Maestrichtien: 4000-4500`` »
  (séparateurs ``;``, retours à la ligne, virgules hors parenthèses) ;
- ranges entre parenthèses « ``Cénomanian (7032-8220)`` »,
  « ``Santonien ( 2 493 m - 2 682m )`` » (unités « m », « m MD ») ;
- milliers anglo-saxons « ``Coniacian (4,643-4,926)`` » (virgule suivie
  d'exactement 3 chiffres) ET virgule décimale « ``4 419,7m`` »
  (1-2 chiffres) ; milliers à espaces par groupes de 3 ;
- tirets typographiques (« ``3 005 m – 3 066m`` ») ;
- puces « ``o Turonien : …`` », « ``*Turonien: …`` » ;
- formation sans profondeur (« ``Albien`` », « ``Turonian,Cénomanian`` »,
  « ``Maestrichtien:    -    `` ») -> horizon à profondeurs ``NULL``
  (la formation traversée est une information, l'inconnu reste NULL).

Conservés en clair (non parsables sans décision arbitraire) :
profondeur unique « ``Miocène: 1685`` » (sommet ou base ? ambigu — la
même graphie désigne un toit ligne 50 et une base ligne 13), range
inversé réel « ``Albien:3600-3550`` », nombres cassés « ``23 28m`` »,
texte narratif, libellés pollués par des parenthèses.
"""

import re
from dataclasses import dataclass, field

# Tirets typographiques -> tiret simple ; espaces insécables -> espace.
_TRADUCTION = str.maketrans({"–": "-", "—": "-", "−": "-", "\xa0": " ", " ": " "})

# Libellé de formation : lettres (accentuées), espaces, « / », « . »,
# tirets — jamais de chiffre ni de parenthèse (un libellé pollué par une
# parenthèse, ex. « Toit et mur des objectifs ( TVD/SS) o Turonien »,
# est conservé en clair plutôt que d'alimenter le référentiel).
_FORMATION = r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ\s/.\-]*?"
# Nombre brut (chiffres, espaces de milliers, virgules, points) —
# validé ensuite par :func:`_en_metres`.
_NOMBRE = r"\d[\d ,.]*"

_MOTIF_RANGE_COLON = re.compile(
    rf"^({_FORMATION})\s*:\s*({_NOMBRE}?)\s*m?\s*-\s*({_NOMBRE}?)\s*(?:m(?:\s*MD)?)?\s*$"
)
_MOTIF_RANGE_PARENTHESES = re.compile(
    rf"^({_FORMATION})\s*:?\s*\(\s*({_NOMBRE}?)\s*m?\s*-\s*({_NOMBRE}?)\s*m?\s*\)\s*$"
)
_MOTIF_FORMATION_SEULE = re.compile(rf"^({_FORMATION})\s*:?\s*-?\s*$")
_MOTIF_PUCE = re.compile(r"^(?:o\s+|\*\s*|-\s+)")

# Espaces de milliers valides : groupes d'exactement 3 chiffres.
_MOTIF_MILLIERS_ESPACES = re.compile(r"^\d{1,3}(?: \d{3})+(?:[.,]\d+)?$")
_MOTIF_MILLIERS_VIRGULES = re.compile(r"^\d{1,3}(?:,\d{3})+$")


@dataclass(frozen=True)
class HorizonFore:
    """Une ligne FORAGE_HORIZON extraite d'une cellule (R8)."""

    formation: str
    sommet_m: float | None
    base_m: float | None
    rang: int
    source: str  # segment brut d'origine (traçabilité R10)


@dataclass(frozen=True)
class ResultatHorizons:
    """Sortie du parseur R8 : horizons structurés + segments conservés
    en clair (destination ``observations``). Zéro perte : chaque segment
    non vide de la cellule est dans l'une des deux listes."""

    horizons: list = field(default_factory=list)
    segments_non_parsables: list = field(default_factory=list)
    source: object = None


def _en_metres(brut):
    """Nombre de profondeur -> mètres (``None`` si non interprétable).

    - espaces : séparateurs de milliers par groupes de 3 uniquement
      (« 3 975 » -> 3975 ; « 23 28 » -> None, nombre cassé) ;
    - virgule + exactement 3 chiffres -> milliers anglo-saxons
      (« 4,643 » -> 4643) ; virgule + 1-2 chiffres -> décimale
      (« 419,7 » -> 419.7) ; point -> décimale.
    """
    texte = brut.strip()
    if not texte:
        return None
    if " " in texte:
        if not _MOTIF_MILLIERS_ESPACES.match(texte):
            return None
        texte = texte.replace(" ", "")
    if "," in texte:
        if _MOTIF_MILLIERS_VIRGULES.match(texte):
            texte = texte.replace(",", "")
        else:
            texte = texte.replace(",", ".")
    try:
        return float(texte)
    except ValueError:
        return None


def _scinder_segments(texte):
    """Découpe une cellule en segments : ``;`` et retours à la ligne,
    puis virgules hors parenthèses et hors nombres (« Turonian,Cénomanian »
    est scindé, « 4,832m » ne l'est pas)."""
    segments = []
    for brut in re.split(r"[;\n]", texte):
        morceau = []
        profondeur_parentheses = 0
        for i, caractere in enumerate(brut):
            if caractere == "(":
                profondeur_parentheses += 1
            elif caractere == ")":
                profondeur_parentheses = max(0, profondeur_parentheses - 1)
            elif (
                caractere == ","
                and profondeur_parentheses == 0
                and not (
                    i > 0
                    and brut[i - 1].isdigit()
                    and i + 1 < len(brut)
                    and brut[i + 1].isdigit()
                )
            ):
                segments.append("".join(morceau))
                morceau = []
                continue
            morceau.append(caractere)
        segments.append("".join(morceau))
    return [s.strip() for s in segments if s.strip()]


def _parser_segment(segment):
    """Tente d'extraire (formation, sommet_m, base_m) d'un segment ;
    retourne ``None`` si le segment doit être conservé en clair."""
    texte = _MOTIF_PUCE.sub("", " ".join(segment.split()))

    for motif in (_MOTIF_RANGE_PARENTHESES, _MOTIF_RANGE_COLON):
        correspondance = motif.match(texte)
        if correspondance:
            formation, brut_sommet, brut_base = correspondance.groups()
            sommet = _en_metres(brut_sommet or "")
            base = _en_metres(brut_base or "")
            if sommet is None or base is None:
                return None  # range incomplet ou nombre cassé -> en clair
            if base <= sommet:
                return None  # range inversé réel (« Albien:3600-3550 »)
            return (formation.strip(), sommet, base)

    correspondance = _MOTIF_FORMATION_SEULE.match(texte)
    if correspondance:
        # Formation traversée sans profondeurs : information conservée,
        # profondeurs NULL (R10).
        return (correspondance.group(1).strip(), None, None)
    return None


def parser_horizons(brut):
    """Parse une cellule « Horizons forés » (R8).

    Chaque segment devient soit un :class:`HorizonFore` (rang séquentiel
    dans l'ordre de la cellule), soit un segment conservé en clair —
    aucune décision arbitraire (profondeur unique, range inversé,
    texte libre -> en clair).
    """
    if brut is None or not str(brut).strip():
        return ResultatHorizons(source=brut)

    texte = str(brut).translate(_TRADUCTION)
    horizons = []
    en_clair = []
    for segment in _scinder_segments(texte):
        analyse = _parser_segment(segment)
        if analyse is None:
            en_clair.append(segment)
        else:
            formation, sommet, base = analyse
            horizons.append(
                HorizonFore(
                    formation=formation,
                    sommet_m=sommet,
                    base_m=base,
                    rang=len(horizons) + 1,
                    source=segment,
                )
            )
    return ResultatHorizons(
        horizons=horizons, segments_non_parsables=en_clair, source=brut
    )
