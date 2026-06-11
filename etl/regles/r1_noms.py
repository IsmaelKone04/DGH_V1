# -*- coding: utf-8 -*-
"""Règle R1 — normalisation des noms de puits et clé de rapprochement.

Spécification (CLAUDE.md §5, R1) : trim, majuscules, espaces internes
normalisés, harmonisation des tirets ; clé de rapprochement inter-feuilles.

La spécification initiale prévoyait une clé « upper(nom) sans espaces ».
L'analyse des noms réels des 4 feuilles (sonde 2.2.1.1) a montré qu'elle
laissait 66/54/43 orphelins à cause de tirets baladeurs et d'accents
inconstants — le même puits s'écrit « Buffalo 1-X » (1956, Doc 2011) et
« BUFFALO-1X » (Chrono), « Homard 1x » et « Homard 1-x », « Ayamé-1X » et
« AYAME 1X », « Independance 2A » et « Indépendance 3A » dans la même
feuille. La clé retenue est donc **renforcée** : majuscules, accents
retirés, seuls les caractères alphanumériques conservés. Vérifié sur le
fichier réel : zéro fusion de puits distincts au sein d'une feuille, et
+18/+27/+15 appariements corrects gagnés vers le pivot « Puits Chrono ».
"""

import re
import unicodedata

# Tirets typographiques harmonisés vers le tiret simple (R1).
_TIRETS = str.maketrans({"–": "-", "—": "-", "−": "-"})
# Espaces autour d'un tiret ou d'une barre oblique supprimés :
# « MAFIA -1 » → « MAFIA-1 », « EP - 1 » → « EP-1 », « LION A4 /LION-A4ST »
# → « LION A4/LION-A4ST » (graphies réelles relevées dans les 4 feuilles).
_MOTIF_SEPARATEUR_ESPACE = re.compile(r"\s*([-/])\s*")
# Séparateurs trahissant une cellule à noms multiples (puits + sidetrack,
# campagnes) : « EI -1 & EI-1A », « ACAJOU - 2X /ACAJOU-2X ST »,
# « WP-9, WP-9a, WP-9b & WP-9c », « Campagne BAOBAB: 4 puits ».
_MOTIF_COMPOSE = re.compile(r"[&/,:]")


def _sans_accents(texte):
    """Retire les signes diacritiques (é → e, É → E) — décomposition NFKD
    puis suppression des caractères combinants."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def normaliser_nom(brut):
    """R1 — nom canonique d'une graphie de puits.

    Trim (espaces, insécables, retours à la ligne), espaces internes
    réduits à un, majuscules, accents retirés, tirets typographiques
    harmonisés et espaces autour des tirets supprimés.

    Exemples réels : « Buffalo 1-X » → « BUFFALO 1-X » ; « MAFIA -1 » →
    « MAFIA-1 » ; « Ayamé-1X » → « AYAME-1X » ; « Gazelle P4\\n » →
    « GAZELLE P4 ».

    R10 : valeur absente ou blanche → ``None`` (jamais de chaîne vide).
    """
    if brut is None:
        return None
    texte = " ".join(str(brut).split())
    if not texte:
        return None
    texte = _sans_accents(texte).upper().translate(_TIRETS)
    return _MOTIF_SEPARATEUR_ESPACE.sub(r"\1", texte)


def cle_rapprochement(brut):
    """R1 — clé de rapprochement inter-feuilles d'une graphie de puits.

    Clé renforcée (voir docstring du module) : nom normalisé réduit à ses
    seuls caractères alphanumériques. « Buffalo 1-X », « BUFFALO-1X » et
    « BUFFALO 1X » partagent ainsi la clé « BUFFALO1X ».

    R10 : valeur absente ou blanche → ``None``.
    """
    nom = normaliser_nom(brut)
    if nom is None:
        return None
    cle = "".join(c for c in nom if c.isalnum())
    return cle or None


def est_nom_compose(brut):
    """R1 — vrai si la cellule porte plusieurs noms de puits (séparateurs
    « & », « / », « , », « : » relevés dans le fichier réel).

    Ces cellules (puits + sidetrack forés ensemble, campagnes) ne sont
    jamais découpées automatiquement : elles sont signalées pour le
    rapport d'arbitrage R9 — aucune décision métier n'est prise seule.
    """
    nom = normaliser_nom(brut)
    return bool(nom and _MOTIF_COMPOSE.search(nom))
