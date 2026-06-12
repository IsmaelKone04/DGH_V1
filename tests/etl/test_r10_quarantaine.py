# -*- coding: utf-8 -*-
"""Tests de la règle R10 et de la structure de quarantaine
(sous-tâche 2.2.1.7).

Vérifient : la distinction stricte NULL (inconnu) vs 0 (zéro réel), la
conservation intégrale ``valeur_source`` (sérialisable JSON sur les
4 feuilles réelles complètes), et le collecteur de quarantaine branché
sur les sorties réelles des règles R2/R6.
"""

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from etl.extraction import (
    lire_doc_forage_2011,
    lire_puits_1956,
    lire_puits_chrono,
    lire_puits_par_blocs,
)
from etl.quarantaine import COLONNES_RAPPORT, EntreeQuarantaine, Quarantaine
from etl.regles.r2_statuts import normaliser_statut
from etl.regles.r6_unites import interpreter_profondeur_eau, parser_nombre
from etl.regles.r10_manquants import (
    construire_valeur_source,
    est_vide,
    normaliser_vide,
    serialiser_pour_json,
)

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def chrono():
    return lire_puits_chrono(CHEMIN_REEL).df


class TestDistinctionNullZero:
    """R10 : NULL = inconnu, 0 = zéro réel — jamais confondus."""

    @pytest.mark.parametrize("brut", [None, "", "   ", "\n", float("nan")])
    def test_vides(self, brut):
        assert est_vide(brut) is True
        assert normaliser_vide(brut) is None

    @pytest.mark.parametrize("brut", [0, 0.0, "0", False, "SEC", 42, -1.5])
    def test_non_vides(self, brut):
        """0 / 0.0 / « 0 » sont des valeurs réelles (la feuille Puits
        Chrono contient des TD ft à 0)."""
        assert est_vide(brut) is False
        assert normaliser_vide(brut) == brut

    def test_zero_reel_traverse_les_regles(self):
        """parser_nombre conserve le 0 réel — jamais transformé en NULL."""
        resultat = parser_nombre(0)
        assert resultat.valeur == 0
        assert resultat.valeur is not None
        assert resultat.en_quarantaine is False

    def test_vide_jamais_zero(self):
        """Une cellule vide ne devient jamais 0 (aucun défaut métier)."""
        assert parser_nombre(None).valeur is None
        assert parser_nombre("").valeur is None


class TestSerialisationValeurSource:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            (None, None),
            (float("nan"), None),  # NaN pandas = cellule vide
            ("CI - 11", "CI - 11"),  # graphie brute conservée telle quelle
            (3537, 3537),
            (1078.0776, 1078.0776),
            (True, True),
            (datetime(2014, 2, 6, 0, 0), "2014-02-06T00:00:00"),
            (date(2014, 2, 6), "2014-02-06"),
        ],
    )
    def test_types_natifs(self, brut, attendu):
        assert serialiser_pour_json(brut) == attendu

    def test_scalaires_numpy(self):
        """Les colonnes typées des DataFrames produisent des scalaires
        numpy, non sérialisables en JSON nativement."""
        import numpy as np

        assert serialiser_pour_json(np.int64(297)) == 297
        assert serialiser_pour_json(np.float64(2.5)) == 2.5
        assert serialiser_pour_json(np.float64("nan")) is None

    def test_type_inconnu_en_texte(self):
        """Jamais d'exception : un type inattendu devient du texte."""
        assert serialiser_pour_json(complex(1, 2)) == "(1+2j)"

    def test_construire_valeur_source_depuis_dict(self):
        source = construire_valeur_source(
            {"PUITS": "VITRE-2", "TD ft": 3537, "DEBUT": datetime(1957, 10, 16)}
        )
        assert source == {
            "PUITS": "VITRE-2",
            "TD ft": 3537,
            "DEBUT": "1957-10-16T00:00:00",
        }
        json.dumps(source)  # sérialisable sans exception

    def test_sous_ensemble_de_colonnes(self):
        source = construire_valeur_source(
            {"PUITS": "VITRE-2", "TD ft": 3537}, colonnes=["PUITS"]
        )
        assert source == {"PUITS": "VITRE-2"}

    def test_lignes_reelles_des_4_feuilles(self):
        """Conservation intégrale : chaque ligne brute des 4 feuilles
        réelles est sérialisable en JSON sans exception ni perte de
        colonne (champ valeur_source du chargement)."""
        lecteurs = (
            lire_puits_chrono,
            lire_puits_1956,
            lire_puits_par_blocs,
            lire_doc_forage_2011,
        )
        for lecteur in lecteurs:
            df = lecteur(CHEMIN_REEL).df
            for _, ligne in df.iterrows():
                source = construire_valeur_source(ligne)
                assert set(source) == set(df.columns)
                json.dumps(source, ensure_ascii=False)


class TestQuarantaine:
    def test_absorber_un_resultat_en_quarantaine(self):
        """Une graphie de statut hors table (R2) est consignée avec
        feuille, ligne, colonne, règle, motif et valeur brute."""
        quarantaine = Quarantaine()
        resultat = normaliser_statut("MISE EN PROD")  # graphie réelle écartée
        assert (
            quarantaine.absorber(
                resultat,
                feuille="Puits Chrono",
                ligne_excel=42,
                colonne="STATUT",
                regle="R2",
            )
            is True
        )
        assert len(quarantaine) == 1
        entree = quarantaine.entrees[0]
        assert entree == EntreeQuarantaine(
            feuille="Puits Chrono",
            ligne_excel=42,
            colonne="STATUT",
            regle="R2",
            motif=resultat.motif,
            valeur_brute="MISE EN PROD",
        )

    def test_absorber_ignore_les_valeurs_valides(self):
        """Ni les valeurs normalisées ni les vides (R10) ne sont
        consignés."""
        quarantaine = Quarantaine()
        for brut in ("SEC", None):
            assert (
                quarantaine.absorber(
                    normaliser_statut(brut),
                    feuille="Puits Chrono",
                    ligne_excel=5,
                    colonne="STATUT",
                    regle="R2",
                )
                is False
            )
        assert len(quarantaine) == 0

    def test_absorber_profondeur_eau(self):
        """Le collecteur accepte aussi les résultats R6 (ProfondeurEau)."""
        quarantaine = Quarantaine()
        resultat = interpreter_profondeur_eau(-1.838, unite="m")  # cas réel
        assert (
            quarantaine.absorber(
                resultat,
                feuille="Doc forage depuis 2011",
                ligne_excel=64,
                colonne="Tranche d’eau (m)",
                regle="R6",
            )
            is True
        )
        assert "négative" in quarantaine.entrees[0].motif

    def test_compteurs(self):
        quarantaine = Quarantaine()
        quarantaine.ajouter(
            feuille="Puits Chrono",
            ligne_excel=1,
            colonne="STATUT",
            regle="R2",
            motif="x",
            valeur_brute="a",
        )
        quarantaine.ajouter(
            feuille="Puits Chrono",
            ligne_excel=2,
            colonne="TD ft",
            regle="R6",
            motif="y",
            valeur_brute="b",
        )
        quarantaine.ajouter(
            feuille="Puits par blocs",
            ligne_excel=3,
            colonne="WD (m)",
            regle="R6",
            motif="z",
            valeur_brute="c",
        )
        assert quarantaine.compteurs_par_feuille() == {
            "Puits Chrono": 2,
            "Puits par blocs": 1,
        }
        assert quarantaine.compteurs_par_regle() == {"R2": 1, "R6": 2}

    def test_vers_dataframe(self):
        """Le rapport tabulaire porte les colonnes fixes et des valeurs
        sérialisées (dates -> ISO)."""
        quarantaine = Quarantaine()
        quarantaine.ajouter(
            feuille="Puits forés depuis 1956",
            ligne_excel=100,
            colonne="DATE FORAGE Fin",
            regle="R7",
            motif="date hors bornes",
            valeur_brute=datetime(2083, 2, 27),
        )
        df = quarantaine.vers_dataframe()
        assert list(df.columns) == list(COLONNES_RAPPORT)
        assert df.iloc[0]["valeur_brute"] == "2083-02-27T00:00:00"
        assert df.iloc[0]["ligne_excel"] == 100

    def test_vers_dataframe_vide(self):
        """Une exécution sans quarantaine produit un rapport vide mais
        correctement typé (colonnes présentes)."""
        df = Quarantaine().vers_dataframe()
        assert list(df.columns) == list(COLONNES_RAPPORT)
        assert len(df) == 0


class TestIntegrationFichierReel:
    def test_quarantaine_td_ft_chrono(self, chrono):
        """Les 15 cellules TD ft non transformables (2.2.1.5) sont toutes
        consignées avec leur ligne Excel d'origine — aucun rejet
        silencieux."""
        quarantaine = Quarantaine()
        for _, ligne in chrono.iterrows():
            quarantaine.absorber(
                parser_nombre(ligne["TD ft"], suffixes=("'", "FT")),
                feuille="Puits Chrono",
                ligne_excel=int(ligne["ligne_excel"]),
                colonne="TD ft",
                regle="R6",
            )
        assert len(quarantaine) == 15
        assert quarantaine.compteurs_par_feuille() == {"Puits Chrono": 15}
        assert quarantaine.compteurs_par_regle() == {"R6": 15}
        for entree in quarantaine.entrees:
            assert entree.ligne_excel > 0
            assert entree.motif
            assert not est_vide(entree.valeur_brute)  # un vide n'est jamais rejeté
        # le rapport s'exporte sans exception
        df = quarantaine.vers_dataframe()
        assert len(df) == 15
        json.dumps(df.to_dict(orient="records"), ensure_ascii=False)
