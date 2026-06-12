# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R7 — dates (sous-tâche 2.2.1.5).

Toutes les graphies testées sont relevées telles quelles dans le fichier
réel (sondes 2.2.1.5). ``aujourd_hui`` est figé pour la stabilité des
tests (le fichier s'arrête au 2025-08-03).
"""

from datetime import date, datetime
from pathlib import Path

import pytest

from etl.extraction import lire_doc_forage_2011, lire_puits_1956, lire_puits_chrono
from etl.regles.r7_dates import DATE_MIN, controler_periode, parser_date

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)
AUJOURD_HUI = date(2026, 6, 12)


def parser(brut):
    return parser_date(brut, aujourd_hui=AUJOURD_HUI)


@pytest.fixture(scope="module")
def f1956():
    return lire_puits_1956(CHEMIN_REEL).df


@pytest.fixture(scope="module")
def doc_2011():
    return lire_doc_forage_2011(CHEMIN_REEL).df


class TestFormesNatives:
    def test_datetime_natif(self):
        """Majorité des cellules : datetime Excel -> date."""
        assert parser(datetime(2025, 8, 3)).valeur == date(2025, 8, 3)

    def test_date_native(self):
        assert parser(date(1957, 11, 29)).valeur == date(1957, 11, 29)

    def test_datetime_hors_borne_haute(self):
        """Cas réel B1-7X (feuille 1956) : fin de forage « 2083-02-27 »."""
        resultat = parser(datetime(2083, 2, 27))
        assert resultat.en_quarantaine is True
        assert "hors bornes" in resultat.motif

    def test_date_hors_borne_basse(self):
        resultat = parser(date(1955, 12, 31))
        assert resultat.en_quarantaine is True
        assert "hors bornes" in resultat.motif

    def test_bornes_incluses(self):
        assert parser(DATE_MIN).valeur == date(1956, 1, 1)
        assert parser(AUJOURD_HUI).valeur == AUJOURD_HUI


class TestFormesTexte:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # jj/mm/aa — pivot : ≤ 26 -> 20xx, sinon 19xx
            ("29/11/76", date(1976, 11, 29)),
            ("30/7/77", date(1977, 7, 30)),
            ("15/07/00", date(2000, 7, 15)),
            ("13/02/04", date(2004, 2, 13)),
            ("22/10/96", date(1996, 10, 22)),
            # jj/mm/aaaa
            ("08/01/2015", date(2015, 1, 8)),
            ("28/12/2003", date(2003, 12, 28)),
            # mois français (abréviations et collages réels)
            ("5 nov. 2014", date(2014, 11, 5)),
            ("18 nov.2011", date(2011, 11, 18)),
            ("14 juil.12", date(2012, 7, 14)),
            ("1er mars 2014", date(2014, 3, 1)),
            ("1er Aout 2014", date(2014, 8, 1)),
            ("04 déc. 2014", date(2014, 12, 4)),
            ("23 dec 2013", date(2013, 12, 23)),
            ("25 jan.2012", date(2012, 1, 25)),
            ("30 aout 2012", date(2012, 8, 30)),
            # mois anglais (2 cellules réelles de la feuille 1956)
            ("20 July 2012", date(2012, 7, 20)),
            ("25 July 2012", date(2012, 7, 25)),
        ],
    )
    def test_graphies_reelles_lues(self, brut, attendu):
        resultat = parser(brut)
        assert resultat.valeur == attendu
        assert resultat.en_quarantaine is False
        assert resultat.source == brut

    @pytest.mark.parametrize(
        ("brut", "extrait_motif"),
        [
            # plusieurs dates dans la même cellule : aucune décision
            # automatique entre valeurs concurrentes
            ("23/02/84             02/04/84", "plusieurs dates"),
            ("25/09/01              01/10/01", "plusieurs dates"),
            ("11/06/2001 (18/02/2002)", "plusieurs dates"),
            ("19/03/05                        (09/07/05)", "plusieurs dates"),
            ("13 fév. 2011\n25 mars 2011", "plusieurs dates"),
            ("20 aout 2016 au 25 septembre 2016", "plusieurs dates"),
            ("29 Fev. \n9 Juil. \n2 Dec.", "plusieurs dates"),
            # formes corrompues
            ("0/09/84", "date invalide"),
            ("270/3/1979", "format de date non reconnu"),
            ("0610/1993", "format de date non reconnu"),
            ("27 septembre au", "format de date non reconnu"),
            # date suivie d'un commentaire : arbitrage requis
            ("06/08/2004           (DCN PA1)", "format de date non reconnu"),
        ],
    )
    def test_formes_ambigues_en_quarantaine(self, brut, extrait_motif):
        resultat = parser(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert extrait_motif in resultat.motif
        assert resultat.source == brut

    def test_mois_inconnu_en_quarantaine(self):
        """Un nom de mois hors table (faute de frappe) -> quarantaine."""
        resultat = parser("5 nivose 2014")
        assert resultat.en_quarantaine is True
        assert "mois inconnu" in resultat.motif

    def test_jour_impossible_mois_francais(self):
        resultat = parser("31 fev 2014")
        assert resultat.en_quarantaine is True
        assert "date invalide" in resultat.motif

    def test_aujourd_hui_par_defaut(self):
        """Sans paramètre, la borne haute est la date du jour."""
        resultat = parser_date(datetime(1999, 1, 1))
        assert resultat.valeur == date(1999, 1, 1)

    def test_pivot_deux_chiffres_renvoye_hors_bornes(self):
        """« 31/12/27 » -> 1927 (pivot) -> hors bornes [1956, ...]."""
        resultat = parser("31/12/27")
        assert resultat.en_quarantaine is True
        assert "hors bornes" in resultat.motif

    def test_vide_reste_null_sans_quarantaine(self):
        """R10 : l'inconnu reste NULL."""
        for brut in (None, "", "   "):
            resultat = parser(brut)
            assert resultat.valeur is None
            assert resultat.en_quarantaine is False


class TestFormesNumeriques:
    def test_annee_seule_en_quarantaine(self):
        """Cas réels WP-1…WP-11, ARIES-1… (feuille 1956) : la cellule de
        fin ne contient que l'année — aucun jour/mois inventé (R10)."""
        for annee in (2006, 2007, 2009, 2010):
            resultat = parser(annee)
            assert resultat.valeur is None
            assert resultat.en_quarantaine is True
            assert "année seule" in resultat.motif

    def test_numero_de_serie_excel_converti(self):
        """Cas réels des feuilles Puits par blocs : cellule date stockée
        en nombre (41676 = 06/02/2014) — conversion déterministe."""
        assert parser(41676).valeur == date(2014, 2, 6)
        assert parser(41634).valeur == date(2013, 12, 26)
        assert parser(41676.0).valeur == date(2014, 2, 6)

    def test_petit_nombre_en_quarantaine(self):
        """Cas réel Doc 2011 : « 16 » — série Excel 1900, hors bornes."""
        resultat = parser(16)
        assert resultat.en_quarantaine is True
        assert "non interprétable" in resultat.motif

    def test_flottant_non_entier_en_quarantaine(self):
        assert parser(3.5).en_quarantaine is True

    def test_booleen_en_quarantaine(self):
        assert parser(True).en_quarantaine is True


class TestControlePeriode:
    def test_periode_coherente(self):
        assert controler_periode(date(2014, 2, 4), date(2014, 3, 20)) is None

    def test_meme_jour_accepte(self):
        assert controler_periode(date(2014, 2, 4), date(2014, 2, 4)) is None

    def test_inversion_detectee(self):
        """Cas réel A-12 (feuille 1956) : 1981-07-26 -> 1981-07-20."""
        motif = controler_periode(date(1981, 7, 26), date(1981, 7, 20))
        assert motif is not None
        assert "période incohérente" in motif

    def test_date_manquante_sans_erreur(self):
        """R10 : une date absente n'est pas une incohérence."""
        assert controler_periode(None, date(2014, 2, 4)) is None
        assert controler_periode(date(2014, 2, 4), None) is None


class TestFichierReel:
    def test_comptabilite_debut_chrono(self):
        """DEBUT de Puits Chrono : 291 lues + 6 quarantaine = 297."""
        chrono = lire_puits_chrono(CHEMIN_REEL).df
        lus = quarantaine = blancs = 0
        for brut in chrono["DEBUT"]:
            resultat = parser(brut)
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.valeur is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, quarantaine, blancs) == (291, 6, 0)
        assert lus + quarantaine + blancs == len(chrono)

    def test_comptabilite_dates_1956(self, f1956):
        """Début : 256 lues (dont les 2 mois anglais) + 17 quarantaine
        + 23 blancs ; Fin : 251 + 30 (dont 17 années seules et la borne
        2083 de B1-7X) + 15. Zéro ligne perdue."""
        bilans = {}
        for colonne in ("DATE FORAGE Debut", "DATE FORAGE Fin"):
            lus = quarantaine = blancs = 0
            for brut in f1956[colonne]:
                resultat = parser(brut)
                if resultat.en_quarantaine:
                    quarantaine += 1
                elif resultat.valeur is None:
                    blancs += 1
                else:
                    lus += 1
            assert lus + quarantaine + blancs == len(f1956)
            bilans[colonne] = (lus, quarantaine, blancs)
        assert bilans["DATE FORAGE Debut"] == (256, 17, 23)
        assert bilans["DATE FORAGE Fin"] == (251, 30, 15)

    def test_annees_seules_1956(self, f1956):
        """17 cellules de fin ne contiennent que l'année (WP-x, FA-x,
        ARIES-1, MARLIN-1X, SOUTH GRAND LAHOU-1X, ORCA-1X)."""
        motifs = [
            parser(brut).motif
            for brut in f1956["DATE FORAGE Fin"]
            if parser(brut).en_quarantaine
        ]
        assert sum("année seule" in m for m in motifs) == 17

    def test_b1_7x_hors_bornes(self, f1956):
        """B1-7X : fin « 2083-02-27 » -> quarantaine hors bornes."""
        ligne = f1956[f1956["PUITS"] == "B1-7X"].iloc[0]
        resultat = parser(ligne["DATE FORAGE Fin"])
        assert resultat.en_quarantaine is True
        assert "hors bornes" in resultat.motif

    def test_inversions_periode_1956(self, f1956):
        """4 inversions réelles fin < début dans la feuille 1956."""
        puits_inverses = []
        for _, ligne in f1956.iterrows():
            debut = parser(ligne["DATE FORAGE Debut"]).valeur
            fin = parser(ligne["DATE FORAGE Fin"]).valeur
            if controler_periode(debut, fin):
                puits_inverses.append(ligne["PUITS"])
        assert puits_inverses == ["A-12", "FOXTROT-2A", "Albacore 1-x", "MURENE-1X"]

    def test_comptabilite_dates_doc_2011(self, doc_2011):
        """Doc 2011 — Date début : 70 lues + 18 quarantaine + 12 blancs ;
        Date fin : 68 + 12 + 20."""
        bilans = {}
        for colonne in ("Date début", "Date fin"):
            lus = quarantaine = blancs = 0
            for brut in doc_2011[colonne]:
                resultat = parser(brut)
                if resultat.en_quarantaine:
                    quarantaine += 1
                elif resultat.valeur is None:
                    blancs += 1
                else:
                    lus += 1
            assert lus + quarantaine + blancs == len(doc_2011)
            bilans[colonne] = (lus, quarantaine, blancs)
        assert bilans["Date début"] == (70, 18, 12)
        assert bilans["Date fin"] == (68, 12, 20)
