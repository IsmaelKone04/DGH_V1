# -*- coding: utf-8 -*-
"""Règle R3 — normalisation des types de forage.

Spécification (CLAUDE.md §5, R3) : table de correspondance construite à
partir des valeurs distinctes réellement trouvées dans le fichier Excel
(analyse 0.4.1.2, table validée 0.4.1.3 §2 — y compris les fautes avérées
« Eploration » → EXPLORATION et « Pod » → PRODUCTION).

Restent volontairement HORS table (arbitrage 0.4.1.3 §2.2 → quarantaine) :
« Expl/Dével », « Expl/Eval » (reclassements métier à trancher cas par
cas), « MISE EN PROD », « RENDU/PROD » (états d'exploitation), « ABANDON »
dans la colonne TYPE (statut, pas un type). Vérifié sur le fichier réel
(sonde 2.2.1.2) : exactement ces 5 graphies (10 occurrences, toutes dans
« Puits par blocs ») partent en quarantaine.
"""

from etl.regles.communs import normaliser_par_table

#: Valeurs canoniques (alimenteront les ``choices`` Django du modèle Puits).
TYPES_CANONIQUES = (
    "EXPLORATION",
    "DEVELOPPEMENT",
    "EVALUATION",
    "PRODUCTION",
    "INJECTION",
)


def normaliser_type(brut):
    """R3 — type canonique d'une graphie source.

    Exemples réels : « Expl » → EXPLORATION ; « Eploration » →
    EXPLORATION ; « Dével » → DEVELOPPEMENT ; « Pod » → PRODUCTION ;
    « Inject » → INJECTION ; « Expl/Dével » → quarantaine.

    Retourne un :class:`~etl.regles.communs.ValeurNormalisee` (quarantaine
    si graphie inconnue, ``None`` sans quarantaine si source vide).
    """
    return normaliser_par_table(brut, "types", "type")
