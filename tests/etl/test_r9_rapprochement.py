# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R9 (sous-tâche 2.2.1.1).

Cas synthétiques construits sur des graphies réelles + un test
d'intégration sur le fichier Excel réel (divergence de bloc de VITRE-1).
"""

from pathlib import Path

import pytest

from etl.extraction import lire_puits_1956, lire_puits_chrono
from etl.regles.r9_rapprochement import (
    construire_table_rapprochement,
    detecter_conflits_attribut,
    detecter_doublons_intra_feuille,
)

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


class TestTableRapprochement:
    def test_graphies_reunies_par_cle(self):
        table = construire_table_rapprochement(
            {
                "Puits Chrono": ["BUFFALO-1X", "VITRE-1"],
                "Puits forés depuis 1956": ["Buffalo 1-X"],
                "Doc forage depuis 2011": ["Buffalo 1-X"],
            }
        )
        buffalo = table["BUFFALO1X"]
        assert buffalo.feuilles == [
            "Doc forage depuis 2011",
            "Puits Chrono",
            "Puits forés depuis 1956",
        ]
        assert buffalo.graphies_par_feuille["Puits Chrono"] == ["BUFFALO-1X"]
        # VITRE-1 n'est vu que dans une feuille
        assert table["VITRE1"].feuilles == ["Puits Chrono"]

    def test_noms_vides_ignores(self):
        """R10 : les lignes sans nom relèvent de la quarantaine, pas du
        rapprochement."""
        table = construire_table_rapprochement({"Puits Chrono": [None, "  ", "WP-2 "]})
        assert list(table) == ["WP2"]

    def test_doublons_intra_feuille(self):
        """Cas réel : « Rossignol-1X » apparaît deux fois dans la feuille
        « Doc forage depuis 2011 » (deux forages du même puits)."""
        table = construire_table_rapprochement(
            {
                "Doc forage depuis 2011": ["Rossignol-1X", "Rossignol-1X", "Lapis"],
                "Puits Chrono": ["ROSSIGNOL 1X"],
            }
        )
        doublons = detecter_doublons_intra_feuille(table)
        assert doublons == {
            "Doc forage depuis 2011": {"ROSSIGNOL1X": ["Rossignol-1X", "Rossignol-1X"]}
        }


class TestConflitsAttribut:
    def test_divergence_detectee_valeurs_conservees(self):
        """Cas VITRE-1 : blocs concurrents entre feuilles → conflit consigné
        avec les valeurs brutes et leurs feuilles d'origine, sans décision."""
        conflits = detecter_conflits_attribut(
            {
                "Puits Chrono": {"VITRE1": "CI-520"},
                "Puits forés depuis 1956": {"VITRE1": "CI-303"},
            },
            attribut="bloc",
        )
        assert len(conflits) == 1
        conflit = conflits[0]
        assert conflit.cle == "VITRE1"
        assert conflit.attribut == "bloc"
        assert conflit.valeurs_par_feuille == {
            "Puits Chrono": "CI-520",
            "Puits forés depuis 1956": "CI-303",
        }

    def test_pas_de_conflit_si_valeurs_egales_apres_normalisation(self):
        """Les graphies « CI -520 » / « CI-520 » ne sont pas un conflit dès
        lors qu'un normaliseur (futur R4) est fourni."""
        conflits = detecter_conflits_attribut(
            {
                "Puits Chrono": {"VITRE2": "CI -520"},
                "Puits par blocs": {"VITRE2": "CI-520"},
            },
            attribut="bloc",
            normaliser=lambda v: str(v).replace(" ", ""),
        )
        assert conflits == []

    def test_valeur_absente_ne_cree_pas_de_conflit(self):
        """R10 : inconnu ≠ divergent."""
        conflits = detecter_conflits_attribut(
            {
                "Puits Chrono": {"WP2": "CI-11", "MAFIA1": None},
                "Puits par blocs": {"WP2": None, "MAFIA1": "CI-01"},
            },
            attribut="bloc",
        )
        assert conflits == []

    def test_conflit_a_trois_feuilles(self):
        conflits = detecter_conflits_attribut(
            {
                "a": {"K": "X"},
                "b": {"K": "Y"},
                "c": {"K": "X"},
            },
            attribut="statut",
        )
        assert len(conflits) == 1
        assert conflits[0].valeurs_par_feuille == {"a": "X", "b": "Y", "c": "X"}


@pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)
class TestSurFichierReel:
    def test_divergence_bloc_vitre_1(self):
        """Le conflit documenté du cahier des charges est bien détecté sur
        le fichier réel : VITRE-1 → CI-520 (Chrono) vs CI-303 (1956)."""
        chrono = lire_puits_chrono(CHEMIN_REEL).df
        f1956 = lire_puits_1956(CHEMIN_REEL).df
        conflits = detecter_conflits_attribut(
            {
                "Puits Chrono": {
                    "VITRE1": chrono.loc[chrono["PUITS"] == "VITRE-1", "BLOCS"].iloc[0]
                },
                "Puits forés depuis 1956": {
                    "VITRE1": f1956.loc[f1956["PUITS"] == "VITRE-1", "BLOC"].iloc[0]
                },
            },
            attribut="bloc",
        )
        assert len(conflits) == 1
        valeurs = conflits[0].valeurs_par_feuille
        assert valeurs["Puits forés depuis 1956"] == "CI-303"
        assert "520" in str(valeurs["Puits Chrono"])
