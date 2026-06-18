# -*- coding: utf-8 -*-
"""Tests des rapports ETL (sous-tâche 2.3.1.2) : rapport de migration
Markdown + Excel, rapport d'arbitrage (cas réel VITRE-1), export Excel
de contrôle au format des feuilles actuelles, sur le fichier réel."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from etl.chargement import charger
from etl.rapports import (
    COLONNES_CONTROLE_CHRONO,
    construire_df_arbitrage,
    construire_df_controle_forages,
    construire_df_controle_puits,
    generer_markdown_migration,
    generer_rapports,
)
from etl.transformation import transformer

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def transformation():
    return transformer(CHEMIN_REEL)


class TestArbitrage:
    def test_conflit_vitre_1_present(self, transformation):
        """Le cas du cahier des charges : VITRE-1, bloc CI-520 (Chrono)
        vs CI-303 (1956) — les deux valeurs et leurs feuilles figurent
        au rapport, aucune n'est choisie."""
        df = construire_df_arbitrage(transformation)
        vitre = df[(df["cle_puits"] == "VITRE1") & (df["attribut"] == "bloc")]
        assert len(vitre) >= 2
        assert set(vitre["feuille"]) >= {
            "Puits Chrono",
            "Puits forés depuis 1956",
        }
        valeurs = " ".join(str(v) for v in vitre["valeur"])
        assert "520" in valeurs and "303" in valeurs

    def test_structure_et_completude(self, transformation):
        """Une ligne par valeur concurrente + une par nom composé :
        total cohérent avec les compteurs du pipeline."""
        df = construire_df_arbitrage(transformation)
        assert list(df.columns) == [
            "type",
            "cle_puits",
            "attribut",
            "feuille",
            "valeur",
        ]
        nb_lignes_conflits = sum(
            len(c.valeurs_par_feuille) for c in transformation.conflits
        )
        nb_composes = transformation.compteurs["noms_composes"]
        assert len(df) == nb_lignes_conflits + nb_composes
        assert (df["type"] == "nom composé (R1)").sum() == nb_composes


@pytest.mark.django_db
class TestRapportsComplets:
    def test_markdown_migration(self, transformation):
        chargement = charger(transformation)
        rendu = generer_markdown_migration(
            transformation, chargement, horodatage=datetime(2026, 6, 12, 10, 0)
        )
        assert "# Rapport de migration SIGFOR" in rendu
        assert "12/06/2026" in rendu
        # compteurs réels des 4 feuilles
        for feuille, nb in transformation.compteurs["lignes_par_feuille"].items():
            assert feuille in rendu
            assert str(nb) in rendu
        assert f"| Puits | {transformation.compteurs['puits']} |" in rendu
        assert f"| Puits créés | {chargement.puits_crees} |" in rendu
        assert "jamais perdue" in rendu

    def test_export_controle_puits(self, transformation):
        """370 puits au format exact des 17 colonnes de Puits Chrono ;
        VITRE-2 porte ses valeurs canoniques et ses bruts conservés."""
        charger(transformation)
        df = construire_df_controle_puits()
        assert list(df.columns) == list(COLONNES_CONTROLE_CHRONO)
        assert len(df) == 370
        vitre2 = df[df["PUITS"] == "VITRE-2"].iloc[0]
        assert vitre2["STATUT"] == "SEC"
        assert vitre2["BLOCS"] == "CI-520"
        assert vitre2["TD m"] == Decimal("1078.08")
        assert vitre2["Profondeur d'eau (ft)"] == "Onshore"  # brut conservé

    def test_export_controle_forages(self, transformation):
        charger(transformation)
        df = construire_df_controle_forages()
        assert len(df) >= 296
        assert df["Nom du puits"].notna().all()
        annees = set(df["Année"].dropna().astype(int))
        assert annees <= set(range(1956, 2026))

    def test_generation_des_3_livrables(self, transformation, tmp_path):
        """Les 3 fichiers sont écrits et relisibles ; le classeur de
        migration porte ses 3 feuilles, l'export de contrôle ses 2."""
        chargement = charger(transformation)
        chemins = generer_rapports(transformation, chargement, tmp_path)
        for chemin in chemins.values():
            assert chemin.exists() and chemin.stat().st_size > 0

        texte = chemins["markdown"].read_text(encoding="utf-8")
        assert "Rapport de migration SIGFOR" in texte

        rapport = openpyxl.load_workbook(chemins["excel"], read_only=True)
        assert rapport.sheetnames == ["Synthèse", "Quarantaine", "Arbitrage"]
        feuille_quarantaine = rapport["Quarantaine"]
        # en-tête + une ligne par entrée de quarantaine
        assert feuille_quarantaine.max_row == len(transformation.quarantaine) + 1
        rapport.close()

        controle = openpyxl.load_workbook(chemins["controle"], read_only=True)
        assert controle.sheetnames == [
            "Puits (format Chrono)",
            "Forages (format Doc 2011)",
        ]
        assert controle["Puits (format Chrono)"].max_row == 370 + 1
        assert controle["Forages (format Doc 2011)"].max_row >= 296 + 1
        controle.close()
