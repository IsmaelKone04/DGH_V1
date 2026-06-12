# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R5 (sous-tâche 2.2.1.4).

Toutes les graphies DMS testées sont relevées telles quelles dans le
fichier réel (sondes 2.2.1.4) + intégration : contrôle croisé sur les cas
réels VITRE-2 (cohérent) et IVCO-18 (Y tronqué → quarantaine).
"""

from pathlib import Path

import pytest

from etl.extraction import lire_puits_chrono, lire_puits_par_blocs
from etl.regles.r5_coordonnees import (
    TOLERANCE_CROISEMENT_M,
    croisement_conforme,
    ecart_croisement_m,
    parser_coordonnee,
    parser_coordonnees_combinees,
    parser_metrique,
)

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


class TestParserLatitude:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # Forme dominante : décimales APRÈS le double guillemet
            ("5°11'27''.000", 5 + 11 / 60 + 27 / 3600),
            ("5°00'54''.060", 5 + 0 / 60 + 54.060 / 3600),
            # Virgule décimale + typographique
            ("4°42’2,947’’N", 4 + 42 / 60 + 2.947 / 3600),
            ("4° 37' 36.395''N", 4 + 37 / 60 + 36.395 / 3600),
            # Décimales sans point après le guillemet (GAZELLE-2)
            ("5°05'59\"969", 5 + 5 / 60 + 59.969 / 3600),
            # Apostrophe parasite après le degré (LION-A5)
            ("5°'01'40,493\"", 5 + 1 / 60 + 40.493 / 3600),
            # Degrés décimaux à espaces (AIGLE 1X)
            ("4.391 033 13° ", 4.39103313),
            # Hémisphère avant la valeur
            ("N 5° 06’ 28.91”", 5 + 6 / 60 + 28.91 / 3600),
            # Sans secondes
            ("5° 01'48\"", 5 + 1 / 60 + 48 / 3600),
        ],
    )
    def test_graphies_reelles(self, brut, attendu):
        resultat = parser_coordonnee(brut, "latitude")
        assert resultat.valeur == pytest.approx(attendu, abs=1e-9)
        assert resultat.en_quarantaine is False
        assert resultat.source == brut

    def test_hemisphere_nord_implicite(self):
        """Sans lettre d'hémisphère, la latitude est Nord (positive)."""
        assert parser_coordonnee("5°15'21''.000", "latitude").valeur > 0


class TestParserLongitude:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # Ouest implicite → négative (CLAUDE.md §5, R5)
            ("3°45'46''.000", -(3 + 45 / 60 + 46 / 3600)),
            ("5°02'47''.000", -(5 + 2 / 60 + 47 / 3600)),
            # Ouest explicite, virgule décimale
            ("4°26’46,1855’’W", -(4 + 26 / 60 + 46.1855 / 3600)),
            ("3°31’08,76’’W", -(3 + 31 / 60 + 8.76 / 3600)),
            # Minuscule réelle (« w » ×5 dans la feuille 1956)
            ("4° 40' 42''w", -(4 + 40 / 60 + 42 / 3600)),
            # Degrés décimaux à espaces (AIGLE 1X)
            ("6.567 255 71° ", -6.56725571),
        ],
    )
    def test_graphies_reelles(self, brut, attendu):
        resultat = parser_coordonnee(brut, "longitude")
        assert resultat.valeur == pytest.approx(attendu, abs=1e-9)
        assert resultat.en_quarantaine is False


class TestBornesEtQuarantaine:
    @pytest.mark.parametrize(
        ("brut", "axe"),
        [
            ("9°00'00''", "latitude"),  # > 8
            ("0°30'00''", "latitude"),  # < 1
            ("1°00'00''", "longitude"),  # −1 > −2
            ("9°30'00'' W", "longitude"),  # < −9
            ("3°00'00'' E", "longitude"),  # Est → +3, hors zone
        ],
    )
    def test_hors_bornes_en_quarantaine(self, brut, axe):
        resultat = parser_coordonnee(brut, axe)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert "hors bornes" in resultat.motif

    @pytest.mark.parametrize(
        "brut",
        [
            "04°16429,774''W",  # minutes à 5 chiffres (AYAME 1X)
            "4°2 9' 32.781\" W",  # chiffres éclatés (LAPIS RD)
            '4°56.56".129',  # forme corrompue (A1-1X)
            "4''391'033.13°",  # ponctuation inversée (AIGLE 1X, variante)
            # Double DMS d'un puits composé (BAOBAB DCN -P5)
            "4°56'33,196''                 4°56'33,949''",
            "Onshore",  # texte étranger dans une colonne coordonnée
            "4°70'00''",  # minutes >= 60
            "4°10'75''",  # secondes >= 60
        ],
    )
    def test_formes_non_reconnues_en_quarantaine(self, brut):
        resultat = parser_coordonnee(brut, "latitude")
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True

    def test_hemispheres_contradictoires_en_quarantaine(self):
        resultat = parser_coordonnee("4°00'00'' N W", "latitude")
        assert resultat.en_quarantaine is True
        assert "contradictoires" in resultat.motif

    @pytest.mark.parametrize("brut", [None, "", "   ", "\xa0"])
    def test_valeur_vide_reste_null_sans_quarantaine(self, brut):
        """R10 : inconnu reste NULL."""
        resultat = parser_coordonnee(brut, "latitude")
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False


class TestCoordonneesCombinees:
    def test_cellule_reelle_doc_2011(self):
        """Première ligne réelle de Doc 2011 (Buffalo 1-X)."""
        brut = "Lat\xa0: 4°42’2,947’’N \nLong: 4°26’46,1855’’W "
        resultat = parser_coordonnees_combinees(brut)
        assert resultat["latitude"].valeur == pytest.approx(4 + 42 / 60 + 2.947 / 3600)
        assert resultat["longitude"].valeur == pytest.approx(
            -(4 + 26 / 60 + 46.1855 / 3600)
        )

    @pytest.mark.parametrize(
        "brut",
        [
            "Lat. 04°38'44''N  \nLong.  05°01'38''W ",
            "Lat. : 05° 06' 28.91''N \n Long.: 03° 42' 29.88''W ",
            "Lat: 005° 01'48\"\nLong. : 004° 40'38\"",  # sans hémisphères
        ],
    )
    def test_variantes_reelles_parsees(self, brut):
        resultat = parser_coordonnees_combinees(brut)
        assert resultat["latitude"].valeur is not None
        assert resultat["longitude"].valeur is not None
        assert resultat["longitude"].valeur < 0  # Ouest

    def test_sans_etiquettes_en_quarantaine(self):
        resultat = parser_coordonnees_combinees("4°42'2''N 4°26'46''W")
        assert resultat["latitude"].en_quarantaine is True
        assert resultat["longitude"].en_quarantaine is True

    def test_vide_reste_null(self):
        resultat = parser_coordonnees_combinees(None)
        assert resultat["latitude"].valeur is None
        assert resultat["latitude"].en_quarantaine is False


class TestParserMetrique:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            (637124, 637124.0),
            (573840.0625, 573840.0625),
            ("408 717m", 408717.0),
            ("463960 m", 463960.0),
            (" 553057.522 m", 553057.522),
            ("548800.0m", 548800.0),
            ("556272.0 m E", 556272.0),
            ("531023,2 E", 531023.2),
            ("547653,5 N", 547653.5),
        ],
    )
    def test_formes_reelles(self, brut, attendu):
        resultat = parser_metrique(brut)
        assert resultat.valeur == pytest.approx(attendu)
        assert resultat.en_quarantaine is False

    def test_double_valeur_en_quarantaine(self):
        """« 552611,625 (552618,510) » : deux candidates → aucun choix
        automatique."""
        resultat = parser_metrique("552611,625 (552618,510)")
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True

    def test_texte_etranger_en_quarantaine(self):
        assert parser_metrique("Onshore").en_quarantaine is True

    @pytest.mark.parametrize("brut", [None, "", "       "])
    def test_vide_reste_null(self, brut):
        resultat = parser_metrique(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False


class TestControleCroise:
    def test_vitre_2_coherent(self):
        """VITRE-2 (valeurs réelles de Puits Chrono) : DMS et X/Y
        désignent le même point."""
        lat = parser_coordonnee("5°11'27''.000", "latitude").valeur
        lon = parser_coordonnee("3°45'46''.000", "longitude").valeur
        assert ecart_croisement_m(lat, lon, 637124.0, 573840.0625) < 50
        assert croisement_conforme(lat, lon, 637124.0, 573840.0625) is True

    def test_ivco_18_detecte(self):
        """Cas IVCO-18 (CLAUDE.md §5) : Y=55444 au lieu de ≈554440 →
        écart de ~500 km, très au-delà de la tolérance de 500 m."""
        lat = parser_coordonnee("5°00'54''.060", "latitude").valeur
        lon = parser_coordonnee("3°34'43''.830", "longitude").valeur
        ecart = ecart_croisement_m(lat, lon, 657557.0, 55444.0)
        assert ecart > 100 * TOLERANCE_CROISEMENT_M
        assert croisement_conforme(lat, lon, 657557.0, 55444.0) is False


@pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)
class TestSurFichierReel:
    def test_ivco_18_depuis_la_feuille(self):
        """Le contrôle croisé rejette IVCO-18 à partir des valeurs lues
        directement dans « Puits par blocs »."""
        blocs = lire_puits_par_blocs(CHEMIN_REEL).df
        ligne = blocs[blocs["PUITS"] == "IVCO-18"].iloc[0]
        lat = parser_coordonnee(
            ligne["COORDONNEES TETE DE PUITS LATITUDE (N)"], "latitude"
        )
        lon = parser_coordonnee(
            ligne["COORDONNEES TETE DE PUITS LONGITUDE (W)"], "longitude"
        )
        x = parser_metrique(ligne["COORDONNEES TETE DE PUITS X (mE)"])
        y = parser_metrique(ligne["COORDONNEES TETE DE PUITS Y (mN)"])
        assert not any(
            r.en_quarantaine for r in (lat, lon, x, y)
        )  # valeurs lisibles une à une…
        assert croisement_conforme(lat.valeur, lon.valeur, x.valeur, y.valeur) is False

    def test_vitre_2_depuis_la_feuille(self):
        """…et valide VITRE-2 à partir de « Puits Chrono »."""
        chrono = lire_puits_chrono(CHEMIN_REEL).df
        ligne = chrono[chrono["PUITS"] == "VITRE-2"].iloc[0]
        lat = parser_coordonnee(ligne["LATITUDE"], "latitude")
        lon = parser_coordonnee(ligne["LONGITUDE"], "longitude")
        x = parser_metrique(ligne["X (m)"])
        y = parser_metrique(ligne["Y (m)"])
        assert croisement_conforme(lat.valeur, lon.valeur, x.valeur, y.valeur) is True

    def test_taux_de_lecture_des_dms_chrono(self):
        """Le parseur lit la grande majorité des DMS réels de Puits
        Chrono ; le reste part en quarantaine motivée (jamais en
        silence)."""
        chrono = lire_puits_chrono(CHEMIN_REEL).df
        resultats = [
            parser_coordonnee(v, axe)
            for axe, colonne in (("latitude", "LATITUDE"), ("longitude", "LONGITUDE"))
            for v in chrono[colonne].dropna()
        ]
        lus = sum(1 for r in resultats if r.valeur is not None)
        en_quarantaine = [r for r in resultats if r.en_quarantaine]
        # Cellules à espaces seuls → NULL sans quarantaine (R10)
        blancs = sum(1 for r in resultats if r.valeur is None and not r.en_quarantaine)
        assert lus + len(en_quarantaine) + blancs == len(resultats)
        assert all(r.motif for r in en_quarantaine)
        # ≥ 95 % de lecture (mesuré : 555/569, les 13 restantes étant les
        # doubles DMS des puits composés et les formes corrompues)
        assert lus / len(resultats) >= 0.95
