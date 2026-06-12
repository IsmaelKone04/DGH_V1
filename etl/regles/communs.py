# -*- coding: utf-8 -*-
"""Mécanique commune aux règles à table de correspondance (R2, R3).

Charge ``etl/correspondances.yaml`` (tables validées en 0.4.1.3) et
normalise une valeur source vers sa valeur canonique, ou la destine à la
quarantaine si la graphie est inconnue — jamais de rejet silencieux,
jamais d'invention (R10).
"""

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

CHEMIN_CORRESPONDANCES = Path(__file__).resolve().parents[1] / "correspondances.yaml"

# Espaces autour des séparateurs « / » et « & » supprimés dans la clé de
# recherche : « GAZ / HUILE » et « GAZ/HUILE » sont la même graphie.
_MOTIF_SEPARATEUR = re.compile(r"\s*([/&])\s*")


@dataclass(frozen=True)
class ValeurNormalisee:
    """Résultat d'une règle de normalisation.

    - ``valeur`` : valeur canonique (texte pour R2/R3/R4, nombre pour
      R5/R6, ``datetime.date`` pour R7), ou ``None`` (source vide → R10,
      ou valeur en quarantaine) ;
    - ``source`` : valeur brute d'origine, toujours conservée (traçabilité) ;
    - ``en_quarantaine`` / ``motif`` : renseignés uniquement pour une
      valeur non transformable.
    """

    valeur: object
    source: object
    en_quarantaine: bool = False
    motif: str | None = None


@lru_cache(maxsize=1)
def charger_correspondances():
    """Charge les tables R2/R3 versionnées (une seule lecture par
    processus)."""
    with open(CHEMIN_CORRESPONDANCES, encoding="utf-8") as flux:
        return yaml.safe_load(flux)


def normaliser_cle_table(brut):
    """Clé de recherche d'une graphie source dans une table : espaces
    réduits, accents retirés, majuscules, espaces autour de « / » et
    « & » supprimés. Retourne ``None`` si la valeur est vide."""
    if brut is None:
        return None
    texte = " ".join(str(brut).split())
    if not texte:
        return None
    decompose = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in decompose if not unicodedata.combining(c)).upper()
    return _MOTIF_SEPARATEUR.sub(r"\1", texte)


def normaliser_par_table(brut, nom_table, libelle):
    """Normalise ``brut`` via la table ``nom_table`` du YAML validé.

    - source vide → ``ValeurNormalisee(None)`` sans quarantaine (R10 :
      inconnu reste NULL) ;
    - graphie présente dans la table → valeur canonique ;
    - graphie absente → quarantaine avec motif explicite (la valeur brute
      est conservée pour le rapport d'arbitrage).
    """
    cle = normaliser_cle_table(brut)
    if cle is None:
        return ValeurNormalisee(valeur=None, source=brut)
    table = charger_correspondances()[nom_table]
    if cle in table:
        return ValeurNormalisee(valeur=table[cle], source=brut)
    return ValeurNormalisee(
        valeur=None,
        source=brut,
        en_quarantaine=True,
        motif=f"{libelle} inconnu de la table validée : « {brut} »",
    )
