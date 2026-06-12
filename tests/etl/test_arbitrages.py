# -*- coding: utf-8 -*-
"""Tests du mécanisme d'arbitrage versionné (sous-tâche 2.3.2.2) :
application d'une décision métier, sortie du rapport d'arbitrage,
comportement par défaut (fichier sans décision), rejouabilité."""

from pathlib import Path

import pytest

from etl.transformation import CHEMIN_ARBITRAGES, transformer

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


def puits_par_cle(transformation, cle):
    return next(p for p in transformation.puits if p["cle"] == cle)


@pytest.fixture(scope="module")
def sans_arbitrage():
    return transformer(CHEMIN_REEL)


class TestFichierVersionne:
    def test_fichier_par_defaut_sans_decision(self, sans_arbitrage):
        """Le fichier versionné actuel ne porte aucune décision : les
        134 conflits réels restent au rapport, rien n'est appliqué."""
        assert CHEMIN_ARBITRAGES.exists()
        assert sans_arbitrage.compteurs["arbitrages_appliques"] == 0
        assert sans_arbitrage.compteurs["conflits"] == 134
        # comportement pivot : VITRE-1 porte le bloc du Chrono (CI-520)
        assert puits_par_cle(sans_arbitrage, "VITRE1")["bloc"] == "CI-520"


class TestApplicationDecision:
    def test_decision_appliquee_et_conflit_resolu(self, tmp_path, sans_arbitrage):
        """Une décision métier (VITRE-1 -> CI-303, contre-pivot pour le
        test) est appliquée à l'entité et le conflit sort du rapport."""
        decisions = tmp_path / "arbitrages.yaml"
        decisions.write_text(
            "conflits:\n  VITRE1:\n    bloc: CI-303\n", encoding="utf-8"
        )
        avec = transformer(CHEMIN_REEL, chemin_arbitrages=decisions)
        assert avec.compteurs["arbitrages_appliques"] == 1
        assert avec.compteurs["conflits"] == sans_arbitrage.compteurs["conflits"] - 1
        assert puits_par_cle(avec, "VITRE1")["bloc"] == "CI-303"
        cles_bloc = {c.cle for c in avec.conflits if c.attribut == "bloc"}
        assert "VITRE1" not in cles_bloc

    def test_decision_multiple_meme_puits(self, tmp_path):
        """Plusieurs attributs arbitrés sur un même puits (cas ACAJOU-2X
        du rapport réel : statut et type divergents 1956/blocs)."""
        decisions = tmp_path / "arbitrages.yaml"
        decisions.write_text(
            "conflits:\n  ACAJOU2X:\n    statut: HUILE\n    type: DEVELOPPEMENT\n",
            encoding="utf-8",
        )
        avec = transformer(CHEMIN_REEL, chemin_arbitrages=decisions)
        assert avec.compteurs["arbitrages_appliques"] == 2
        entite = puits_par_cle(avec, "ACAJOU2X")
        assert entite["statut"] == "HUILE"
        assert entite["type"] == "DEVELOPPEMENT"

    def test_decision_sur_cle_inconnue_ignoree(self, tmp_path):
        """Une décision orpheline (clé hors conflit) n'invente rien :
        rien d'appliqué, aucun conflit retiré."""
        decisions = tmp_path / "arbitrages.yaml"
        decisions.write_text(
            "conflits:\n  PUITSINEXISTANT:\n    bloc: CI-999\n", encoding="utf-8"
        )
        avec = transformer(CHEMIN_REEL, chemin_arbitrages=decisions)
        assert avec.compteurs["arbitrages_appliques"] == 0
        assert avec.compteurs["conflits"] == 134

    def test_fichier_vide_neutre(self, tmp_path):
        decisions = tmp_path / "arbitrages.yaml"
        decisions.write_text("", encoding="utf-8")
        avec = transformer(CHEMIN_REEL, chemin_arbitrages=decisions)
        assert avec.compteurs["arbitrages_appliques"] == 0
