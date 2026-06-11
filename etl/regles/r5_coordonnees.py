# -*- coding: utf-8 -*-
"""Règle R5 — coordonnées : parseur DMS tolérant, bornes, contrôle croisé.

Spécification (CLAUDE.md §5, R5) :
- parseur DMS tolérant (apostrophes « ' ’ ′ », guillemets « " '' ” ″ »,
  virgules décimales, espaces, hémisphère avant/après) → degrés décimaux ;
- longitude Ouest = négative ; hémisphère implicite N (latitude) et W
  (longitude) — contexte Côte d'Ivoire, documenté ;
- bornes : latitude [1.0, 8.0], longitude [−9.0, −2.0] ; hors bornes →
  quarantaine ;
- contrôle croisé DMS ↔ X/Y métriques : écart > 500 m → quarantaine
  (cas IVCO-18 : Y=55444 au lieu de ≈554440).

Formes réelles couvertes (sondes 2.2.1.4 sur les 4 feuilles) :
« 5°11'27''.000 » (forme dominante, décimales APRÈS le guillemet),
« 4°52'33,584' », « 3°16'17.210 », « 5°05'59"969 », « 4°'27'10,860" »
(apostrophe parasite après °), « 4° 37' 36.395''N », « 4.391 033 13° »
(degrés décimaux à espaces), « Lat : 4°42’2,947’’N \\nLong: 4°26’46,1855’’W »
(cellule combinée de « Doc forage depuis 2011 »).

Restent en quarantaine (aucune décision automatique) : minutes à plus de
2 chiffres (« 04°16429,774''W »), chiffres éclatés (« 4°2 9' 32.781" »),
formes corrompues (« 4°56.56".129 », « 4''391'033.13° ») et cellules à
double DMS (puits composés BAOBAB).

Contrôle croisé — système de projection des X/Y du fichier, validé
empiriquement (sonde 2.2.1.4 : médiane d'écart 0,1 m sur 119 puits de
« Puits Chrono ») : Transverse Mercator « TM 5 NW » (méridien central 5°W,
k=0.9996, X0=500000) sur l'ellipsoïde Clarke 1880, SANS changement de
datum — les DMS et les X/Y du fichier sont exprimés dans le même
référentiel. EPSG:2165 (Locodjo 1965 / TM 5 NW) appliquerait un décalage
de datum vers WGS84 (médiane 416 m) que le fichier n'applique pas.
"""

import math
import re
from functools import lru_cache

from pyproj import Transformer

from etl.regles.communs import ValeurNormalisee

#: Projection des colonnes X/Y du fichier (voir docstring du module).
PROJECTION_TM5NW = (
    "+proj=tmerc +lat_0=0 +lon_0=-5 +k=0.9996 +x_0=500000 +y_0=0 "
    "+ellps=clrk80 +units=m +no_defs"
)
#: Bornes géographiques de la zone d'intérêt (CLAUDE.md §5, R5).
LATITUDE_MIN, LATITUDE_MAX = 1.0, 8.0
LONGITUDE_MIN, LONGITUDE_MAX = -9.0, -2.0
#: Tolérance du contrôle croisé DMS ↔ X/Y.
TOLERANCE_CROISEMENT_M = 500.0

# Caractères typographiques ramenés aux formes simples.
_TRADUCTION = str.maketrans(
    {"º": "°", "’": "'", "′": "'", "‘": "'", "”": '"', "“": '"', "″": '"'}
)
# Hémisphère : lettre isolée (pas au milieu d'un mot comme « LONG »).
_MOTIF_HEMISPHERE = re.compile(r"(?<![A-Z])([NSEW])(?![A-Z])")
# Étiquettes « Lat. : », « Long: »… en tête de valeur.
_MOTIF_ETIQUETTE = re.compile(r"^(?:LAT|LONG)(?:ITUDE)?\s*\.?\s*:?\s*", re.IGNORECASE)
# DMS : degrés ° minutes ' [secondes ["]] — décimales possibles partout.
_MOTIF_DMS = re.compile(
    r"^(\d{1,3})\s*°\s*(\d{1,2}(?:\.\d+)?)\s*"
    r"(?:'\s*(?:(\d{1,2}(?:\.\d+)?)\s*[\"']?\s*)?)?$"
)
# Degrés décimaux purs : « 4.39103313° ».
_MOTIF_DD = re.compile(r"^(\d{1,3}(?:\.\d+)?)\s*°?$")
# Degrés décimaux à espaces : « 4.391 033 13° » (AIGLE 1X).
_MOTIF_DD_ESPACES = re.compile(r"^\d{1,3}\.[\d ]+°?$")


def _pretraiter(brut):
    """Normalisations typographiques et corrections des formes réelles.

    Retourne (texte, hémisphère) où ``hémisphère`` est la lettre N/S/E/W
    trouvée (``None`` si absente, ``ValueError`` si contradictoire).
    """
    texte = " ".join(str(brut).replace("\xa0", " ").split())
    texte = texte.translate(_TRADUCTION).replace("''", '"').upper()
    texte = _MOTIF_ETIQUETTE.sub("", texte)
    lettres = set(_MOTIF_HEMISPHERE.findall(texte))
    if len(lettres) > 1:
        raise ValueError(f"hémisphères contradictoires : {sorted(lettres)}")
    texte = _MOTIF_HEMISPHERE.sub("", texte).strip()
    # Apostrophe parasite après le degré : « 4°'27'10,860" » → « 4°27'… »
    texte = re.sub(r"°\s*'\s*(?=\d)", "°", texte)
    # Virgule décimale : « 33,584 » → « 33.584 »
    texte = re.sub(r"(\d),(\d)", r"\1.\2", texte)
    # Décimales APRÈS le guillemet (forme dominante « 27''.000 » et
    # variante sans point « 59"969 ») → replacées avant : « 27.000" »
    texte = re.sub(r'(\d+)"\s*\.(\d+)', r'\1.\2"', texte)
    texte = re.sub(r'(\d+)"(\d+)', r'\1.\2"', texte)
    # Degrés décimaux à espaces : « 4.391 033 13° » → « 4.39103313° »
    if _MOTIF_DD_ESPACES.match(texte):
        texte = texte.replace(" ", "")
    return texte.strip(), (lettres.pop() if lettres else None)


def _en_degres_decimaux(texte):
    """Convertit le texte prétraité en degrés décimaux non signés, ou
    ``None`` si la forme n'est pas reconnue."""
    dms = _MOTIF_DMS.match(texte)
    if dms:
        degres = int(dms.group(1))
        minutes = float(dms.group(2))
        secondes = float(dms.group(3)) if dms.group(3) else 0.0
        if minutes >= 60 or secondes >= 60:
            return None
        return degres + minutes / 60 + secondes / 3600
    dd = _MOTIF_DD.match(texte)
    if dd:
        return float(dd.group(1))
    return None


def parser_coordonnee(brut, axe):
    """R5 — degrés décimaux signés d'une coordonnée source.

    ``axe`` : « latitude » ou « longitude ». Hémisphère par défaut : N
    (latitude) et W (longitude, donc négative) — contexte Côte d'Ivoire.
    Hors bornes (lat [1, 8], lon [−9, −2]) ou forme non reconnue →
    quarantaine ; source vide → ``None`` sans quarantaine (R10).
    """
    if brut is None or not str(brut).strip():
        return ValeurNormalisee(valeur=None, source=brut)
    try:
        texte, hemisphere = _pretraiter(brut)
    except ValueError as erreur:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"{axe} illisible ({erreur}) : « {brut} »",
        )
    if not texte:
        return ValeurNormalisee(valeur=None, source=brut)
    degres = _en_degres_decimaux(texte)
    if degres is None:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"{axe} : forme DMS non reconnue : « {brut} »",
        )
    if axe == "latitude":
        signe = -1.0 if hemisphere == "S" else 1.0
        borne_min, borne_max = LATITUDE_MIN, LATITUDE_MAX
    else:
        signe = 1.0 if hemisphere == "E" else -1.0  # W implicite → négatif
        borne_min, borne_max = LONGITUDE_MIN, LONGITUDE_MAX
    valeur = signe * degres
    if not borne_min <= valeur <= borne_max:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=(
                f"{axe} hors bornes [{borne_min}, {borne_max}] : "
                f"{valeur:.5f} (source « {brut} »)"
            ),
        )
    return ValeurNormalisee(valeur=valeur, source=brut)


def parser_coordonnees_combinees(brut):
    """R5 — cellule combinée « Lat : …N \\nLong: …W » de la feuille
    « Doc forage depuis 2011 » → dict {"latitude": …, "longitude": …}
    de :class:`~etl.regles.communs.ValeurNormalisee`."""
    if brut is None or not str(brut).strip():
        vide = ValeurNormalisee(valeur=None, source=brut)
        return {"latitude": vide, "longitude": vide}
    texte = " ".join(str(brut).replace("\xa0", " ").split())
    correspondance = re.match(
        r"(?i)^.*?lat[^0-9]*?(\d.*?)\s*long[^0-9]*?(\d.*)$", texte
    )
    if not correspondance:
        en_quarantaine = ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"coordonnées combinées sans étiquettes Lat/Long : « {brut} »",
        )
        return {"latitude": en_quarantaine, "longitude": en_quarantaine}
    return {
        "latitude": parser_coordonnee(correspondance.group(1), "latitude"),
        "longitude": parser_coordonnee(correspondance.group(2), "longitude"),
    }


def parser_metrique(brut):
    """R5 — valeur métrique X/Y : nombres, textes à unités (« 463960 m »,
    « 556272.0 m E »), espaces de milliers (« 408 717m »), virgule
    décimale (« 531023,2 E »). Deux valeurs concurrentes dans la cellule
    (« 552611,625 (552618,510) ») → quarantaine (aucun choix automatique).
    """
    if brut is None:
        return ValeurNormalisee(valeur=None, source=brut)
    if isinstance(brut, (int, float)):
        return ValeurNormalisee(valeur=float(brut), source=brut)
    texte = " ".join(str(brut).replace("\xa0", " ").split())
    if not texte:
        return ValeurNormalisee(valeur=None, source=brut)
    if "(" in texte:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"valeur métrique double (laquelle retenir ?) : « {brut} »",
        )
    nettoye = re.sub(r"(?i)\s*m?\s*[EN]?\s*$", "", texte)  # unités/suffixes
    nettoye = re.sub(r"(\d),(\d)", r"\1.\2", nettoye)  # virgule décimale
    nettoye = re.sub(r"(\d) (?=\d)", r"\1", nettoye)  # espaces de milliers
    try:
        return ValeurNormalisee(valeur=float(nettoye), source=brut)
    except ValueError:
        return ValeurNormalisee(
            valeur=None,
            source=brut,
            en_quarantaine=True,
            motif=f"valeur métrique illisible : « {brut} »",
        )


@lru_cache(maxsize=1)
def _transformateur():
    """Transformateur degrés décimaux → TM 5 NW (construit une seule fois)."""
    return Transformer.from_crs("EPSG:4326", PROJECTION_TM5NW, always_xy=True)


def ecart_croisement_m(latitude_dd, longitude_dd, x_m, y_m):
    """R5 — écart (mètres) entre la position DMS projetée en TM 5 NW et
    les X/Y métriques du fichier. Un écart > ``TOLERANCE_CROISEMENT_M``
    (500 m) signe une incohérence → quarantaine (cas IVCO-18)."""
    x_projete, y_projete = _transformateur().transform(longitude_dd, latitude_dd)
    return math.hypot(x_projete - x_m, y_projete - y_m)


def croisement_conforme(latitude_dd, longitude_dd, x_m, y_m):
    """R5 — vrai si DMS et X/Y désignent le même point à la tolérance
    près (500 m)."""
    return (
        ecart_croisement_m(latitude_dd, longitude_dd, x_m, y_m)
        <= TOLERANCE_CROISEMENT_M
    )
