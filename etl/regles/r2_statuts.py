# -*- coding: utf-8 -*-
"""Règle R2 — normalisation des statuts de puits.

Spécification (CLAUDE.md §5, R2) : table de correspondance construite à
partir des valeurs distinctes réellement trouvées dans le fichier Excel
(analyse 0.4.1.2, table validée 0.4.1.3 §1 — y compris les arbitrages
« positif » → POSITIF, « ABANDON » → ABANDON, « CONDENSAT » →
GAZ_CONDENSAT). Valeur hors table → quarantaine ; valeur vide → NULL (R10).

Vérifié sur le fichier réel (sonde 2.2.1.2) : les 826 statuts renseignés
des 3 feuilles concernées sont tous couverts — zéro quarantaine attendue.
"""

from etl.regles.communs import normaliser_par_table

#: Valeurs canoniques (alimenteront les ``choices`` Django du modèle Puits).
STATUTS_CANONIQUES = (
    "SEC",
    "GAZ",
    "HUILE",
    "GAZ_HUILE",
    "GAZ_CONDENSAT",
    "POSITIF",
    "EN_SERVICE",
    "ABANDON",
    "INCONNU",
)


def normaliser_statut(brut):
    """R2 — statut canonique d'une graphie source.

    Exemples réels : « sec » → SEC ; « Negatif » → SEC ; « GAZ  » → GAZ ;
    « GAZ / HUILE » → GAZ_HUILE ; « positif » → POSITIF ; « NA » → INCONNU.

    Retourne un :class:`~etl.regles.communs.ValeurNormalisee` (quarantaine
    si graphie inconnue, ``None`` sans quarantaine si source vide).
    """
    return normaliser_par_table(brut, "statuts", "statut")
