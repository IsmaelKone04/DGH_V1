# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R4 (sous-tâche 2.2.1.3).

Graphies issues du fichier réel (sonde 2.2.1.3, table validée 0.4.1.3 §3)
+ test d'intégration : sur les 4 feuilles réelles, seules « onshore » part
en quarantaine et les 40 blocs canoniques coïncident avec le référentiel
semé par la migration ``referentiels.0002_donnees_initiales``.
"""

import importlib
from pathlib import Path

import pytest

from etl.extraction import (
    lire_doc_forage_2011,
    lire_puits_1956,
    lire_puits_chrono,
    lire_puits_par_blocs,
)
from etl.regles.r4_blocs import normaliser_bloc

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


class TestGraphiesReelles:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # Format canonique déjà propre
            ("CI-520", "CI-520"),
            ("CI-802", "CI-802"),
            # Espaces variables autour du tiret
            ("CI - 11", "CI-11"),
            ("CI -520", "CI-520"),
            ("CI - 520", "CI-520"),
            ("CI  -505", "CI-505"),
            ("CI- 103", "CI-103"),
            ("CI - 705", "CI-705"),
            # Underscore (graphies découvertes dans Doc 2011)
            ("CI-_101", "CI-101"),
            ("CI-_27", "CI-27"),
            # Sans séparateur du tout
            ("CI 100", "CI-100"),
            ("CI100", "CI-100"),
            # Casse
            ("ci-520", "CI-520"),
            ("Ci - 26", "CI-26"),
            # Zéros de tête conservés (0.4.1.3 §3.3 : CI-01 ≠ CI-1)
            ("CI-01", "CI-01"),
            ("CI - 01", "CI-01"),
            ("CI-02", "CI-02"),
            # Numéros nus complétés (arbitrage 0.4.1.3 §3.2)
            ("508", "CI-508"),
            ("519", "CI-519"),
        ],
    )
    def test_chaque_graphie_reelle(self, brut, attendu):
        resultat = normaliser_bloc(brut)
        assert resultat.valeur == attendu
        assert resultat.en_quarantaine is False
        assert resultat.source == brut  # graphie brute toujours conservée

    def test_zero_de_tete_distinct(self):
        """CI-01 et CI-1 restent deux codes différents."""
        assert normaliser_bloc("CI - 01").valeur != normaliser_bloc("CI-1").valeur


class TestQuarantaineEtR10:
    @pytest.mark.parametrize(
        "brut",
        [
            "onshore",  # cas réel arbitré (1956) : pas un bloc
            "CI-5208",  # plus de 3 chiffres
            "BLOC A",  # graphie inédite
            "CI-",  # préfixe sans numéro
        ],
    )
    def test_graphies_non_reconnues_en_quarantaine(self, brut):
        resultat = normaliser_bloc(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert brut in resultat.motif

    @pytest.mark.parametrize("brut", [None, "", "   ", "\xa0"])
    def test_valeur_vide_reste_null_sans_quarantaine(self, brut):
        """R10 : inconnu reste NULL."""
        resultat = normaliser_bloc(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False


@pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)
class TestSurFichierReel:
    @pytest.fixture(scope="class")
    def resultats(self):
        series = [
            lire_puits_chrono(CHEMIN_REEL).df["BLOCS"],
            lire_puits_1956(CHEMIN_REEL).df["BLOC"],
            lire_puits_par_blocs(CHEMIN_REEL).df["BLOCS"],
            lire_doc_forage_2011(CHEMIN_REEL).df["Bloc"],
        ]
        return [
            normaliser_bloc(valeur) for serie in series for valeur in serie.dropna()
        ]

    def test_quarantaine_uniquement_onshore(self, resultats):
        """Sur les 4 feuilles, une seule valeur part en quarantaine :
        « onshore » (1956)."""
        motifs = [str(r.source).strip() for r in resultats if r.en_quarantaine]
        assert motifs == ["onshore"]

    def test_les_40_blocs_canoniques_coincident_avec_le_referentiel(self, resultats):
        """Les blocs normalisés du fichier = exactement les 40 blocs semés
        en base par la migration 0002 (cohérence ETL ↔ référentiel)."""
        migration = importlib.import_module(
            "apps.referentiels.migrations.0002_donnees_initiales"
        )
        canoniques = {r.valeur for r in resultats if r.valeur is not None}
        assert canoniques == set(migration.BLOCS)
        assert len(canoniques) == 40
