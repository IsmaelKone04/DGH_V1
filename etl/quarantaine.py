# -*- coding: utf-8 -*-
"""Structure de quarantaine de l'ETL (CLAUDE.md §5, sous-tâche 2.2.1.7).

Toute valeur non transformable par une règle R1-R10 est consignée ici —
jamais de rejet silencieux : chaque entrée porte la feuille source, le
numéro de ligne Excel, la colonne, la règle concernée, le motif et la
valeur brute (traçabilité 100 %).

Le collecteur :class:`Quarantaine` absorbe les sorties de toutes les
règles (``ValeurNormalisee`` de R2-R7, ``ProfondeurEau`` de R6 — tout
objet exposant ``en_quarantaine`` / ``motif`` / ``source``). Les
segments en clair de R8 et les conflits de R9 n'en font pas partie :
ils alimentent respectivement ``observations`` et le rapport
d'arbitrage (2.3.1.2).
"""

from dataclasses import dataclass

import pandas as pd

from etl.regles.r10_manquants import serialiser_pour_json

# Colonnes du rapport de quarantaine (livrable b de chaque exécution ETL).
COLONNES_RAPPORT = (
    "feuille",
    "ligne_excel",
    "colonne",
    "regle",
    "motif",
    "valeur_brute",
)


@dataclass(frozen=True)
class EntreeQuarantaine:
    """Une valeur mise en quarantaine : où, pourquoi, et quoi."""

    feuille: str
    ligne_excel: int | None
    colonne: str
    regle: str  # « R2 », « R5 »… règle ayant levé la quarantaine
    motif: str
    valeur_brute: object  # valeur source conservée telle quelle (R10)


class Quarantaine:
    """Collecteur des entrées de quarantaine d'une exécution ETL."""

    def __init__(self):
        self.entrees = []

    def __len__(self):
        return len(self.entrees)

    def ajouter(self, *, feuille, ligne_excel, colonne, regle, motif, valeur_brute):
        """Consigne une entrée de quarantaine explicite."""
        self.entrees.append(
            EntreeQuarantaine(
                feuille=feuille,
                ligne_excel=ligne_excel,
                colonne=colonne,
                regle=regle,
                motif=motif,
                valeur_brute=valeur_brute,
            )
        )

    def absorber(self, resultat, *, feuille, ligne_excel, colonne, regle):
        """Consigne le résultat d'une règle s'il est en quarantaine.

        ``resultat`` : tout objet exposant ``en_quarantaine``, ``motif``
        et ``source`` (``ValeurNormalisee``, ``ProfondeurEau``…).
        Retourne ``True`` si une entrée a été consignée.
        """
        if not resultat.en_quarantaine:
            return False
        self.ajouter(
            feuille=feuille,
            ligne_excel=ligne_excel,
            colonne=colonne,
            regle=regle,
            motif=resultat.motif,
            valeur_brute=resultat.source,
        )
        return True

    def compteurs_par_feuille(self):
        """{feuille: nombre d'entrées} — alimente le rapport de migration."""
        compteurs = {}
        for entree in self.entrees:
            compteurs[entree.feuille] = compteurs.get(entree.feuille, 0) + 1
        return compteurs

    def compteurs_par_regle(self):
        """{règle: nombre d'entrées}."""
        compteurs = {}
        for entree in self.entrees:
            compteurs[entree.regle] = compteurs.get(entree.regle, 0) + 1
        return compteurs

    def vers_dataframe(self):
        """Rapport tabulaire (colonnes fixes :data:`COLONNES_RAPPORT`),
        valeurs brutes sérialisées pour l'export Excel/JSON."""
        lignes = [
            {
                "feuille": entree.feuille,
                "ligne_excel": entree.ligne_excel,
                "colonne": entree.colonne,
                "regle": entree.regle,
                "motif": entree.motif,
                "valeur_brute": serialiser_pour_json(entree.valeur_brute),
            }
            for entree in self.entrees
        ]
        return pd.DataFrame(lignes, columns=list(COLONNES_RAPPORT))
