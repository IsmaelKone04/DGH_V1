# -*- coding: utf-8 -*-
"""Tests d'extraction sur le fichier Excel réel (sous-tâche 2.1.1.4).

Vérifient, lecteur par lecteur : les compteurs attendus (297 / 296 / 304 /
100 lignes utiles), la traçabilité « zéro ligne perdue » (comptabilité
exhaustive de toutes les lignes de chaque feuille), la restitution brute
(formules lues comme valeurs, graphies conservées), la propagation des
fusions et les contrôles de format (``ValueError``) utiles à l'import
récurrent de la Phase 5.
"""

from pathlib import Path

import openpyxl
import pytest

from etl.extraction import (
    FEUILLE_1956,
    FEUILLE_CHRONO,
    FEUILLE_DOC_2011,
    FEUILLE_PAR_BLOCS,
    lire_doc_forage_2011,
    lire_puits_1956,
    lire_puits_chrono,
    lire_puits_par_blocs,
)

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)

pytestmark = pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)


@pytest.fixture(scope="session")
def chrono():
    return lire_puits_chrono(CHEMIN_REEL)


@pytest.fixture(scope="session")
def f1956():
    return lire_puits_1956(CHEMIN_REEL)


@pytest.fixture(scope="session")
def par_blocs():
    return lire_puits_par_blocs(CHEMIN_REEL)


@pytest.fixture(scope="session")
def doc2011():
    return lire_doc_forage_2011(CHEMIN_REEL)


def _nb_lignes_feuille(feuille):
    """Nombre total de lignes de la feuille (dimension Excel brute)."""
    wb = openpyxl.load_workbook(CHEMIN_REEL, read_only=True)
    try:
        return wb[feuille].max_row
    finally:
        wb.close()


class TestPuitsChrono:
    def test_compteurs_attendus(self, chrono):
        assert chrono.ligne_entete == 4
        assert chrono.nb_lignes_utiles == 297  # ≈297 attendu (CLAUDE.md §6)
        assert chrono.df["PUITS"].nunique() == 297  # aucun doublon de nom

    def test_zero_ligne_perdue(self, chrono):
        """Toute ligne sous l'en-tête est soit utile, soit comptée vide."""
        total_sous_entete = _nb_lignes_feuille(FEUILLE_CHRONO) - chrono.ligne_entete
        assert (
            chrono.nb_lignes_utiles + chrono.nb_lignes_vides_ignorees
            == total_sous_entete
        )

    def test_tracabilite_ligne_excel(self, chrono):
        """Chaque ligne porte son numéro Excel d'origine, strictement
        croissant et postérieur à l'en-tête."""
        lignes = chrono.df["ligne_excel"]
        assert lignes.is_monotonic_increasing
        assert lignes.iloc[0] > chrono.ligne_entete

    def test_formule_lue_comme_valeur(self, chrono):
        """Règle R6 : « =M5*0.3048 » est restituée comme valeur calculée."""
        td_m = chrono.df.loc[chrono.df["PUITS"] == "VITRE-2", "TD m"].iloc[0]
        assert td_m == pytest.approx(3537 * 0.3048)

    def test_en_tetes_nettoyes(self, chrono):
        """Les espaces parasites des en-têtes (« PUITS  ») sont réduits."""
        assert "PUITS" in chrono.df.columns
        assert "BLOCS" in chrono.df.columns
        assert chrono.df.columns[-1] == "ligne_excel"


class TestPuits1956:
    def test_compteurs_attendus(self, f1956):
        assert f1956.ligne_entete == 8  # ligne BASSE de l'en-tête double
        assert f1956.nb_lignes_utiles == 296  # ≈295 attendu (CLAUDE.md §6)
        assert f1956.df["PUITS"].nunique() == 296

    def test_zero_ligne_perdue(self, f1956):
        total_sous_entete = _nb_lignes_feuille(FEUILLE_1956) - f1956.ligne_entete
        assert (
            f1956.nb_lignes_utiles + f1956.nb_lignes_vides_ignorees == total_sous_entete
        )

    def test_en_tetes_combines_sur_deux_lignes(self, f1956):
        """Étiquettes hautes reportées puis combinées avec la ligne basse."""
        colonnes = list(f1956.df.columns)
        assert "DATE FORAGE Debut" in colonnes
        assert "DATE FORAGE Fin" in colonnes
        assert "TD feet" in colonnes
        assert "COÜT USD" in colonnes
        # Colonnes d'hémisphère homonymes → dédoublonnées par suffixe.
        assert "COOR. TETES DE PUITS" in colonnes
        assert "COOR. TETES DE PUITS_2" in colonnes
        # Fusion verticale R7:R8 : l'étiquette n'est pas doublée.
        assert "HORIZONS FORES" in colonnes

    def test_restitution_brute_vitre1(self, f1956):
        """VITRE-1 porte CI-303 dans cette feuille (divergence connue avec
        « Puits Chrono » : décision réservée au rapport d'arbitrage R9)."""
        vitre1 = f1956.df[f1956.df["PUITS"] == "VITRE-1"].iloc[0]
        assert vitre1["BLOC"] == "CI-303"
        assert vitre1["STATUT Résultats"] == "SEC"


class TestPuitsParBlocs:
    def test_compteurs_attendus(self, par_blocs):
        assert par_blocs.ligne_entete == 2
        assert par_blocs.nb_lignes_utiles == 304  # ≈300 attendu (CLAUDE.md §6)
        assert par_blocs.df["PUITS"].nunique() == 302

    def test_zero_ligne_perdue(self, par_blocs):
        total_sous_entete = (
            _nb_lignes_feuille(FEUILLE_PAR_BLOCS) - par_blocs.ligne_entete
        )
        assert (
            par_blocs.nb_lignes_utiles + par_blocs.nb_lignes_vides_ignorees
            == total_sous_entete
        )

    def test_en_tetes_distinguent_tetes_et_fonds(self, par_blocs):
        """Les groupes fusionnés de la ligne 1 désambiguïsent les deux
        paires LATITUDE/LONGITUDE (têtes vs fonds de puits)."""
        colonnes = list(par_blocs.df.columns)
        assert "COORDONNEES TETE DE PUITS LATITUDE (N)" in colonnes
        assert "COORDONNEES FONDS DE PUITS LATITUDE" in colonnes

    def test_propagation_bloc_fusionne(self, par_blocs):
        """Les 11 puits BALEINE/BAL des lignes Excel 288-298 héritent du
        bloc CI-802 et de l'opérateur ENI (fusion U288:U298 / W288:W298)."""
        zone = par_blocs.df[
            (par_blocs.df["ligne_excel"] >= 288) & (par_blocs.df["ligne_excel"] <= 298)
        ]
        assert len(zone) == 11
        assert set(zone["BLOCS"]) == {"CI-802"}
        assert set(zone["OPERATEUR"]) == {"ENI"}

    def test_pas_de_propagation_hors_fusion(self, par_blocs):
        """R10 : une cellule vide HORS fusion reste absente — les 2 lignes
        résiduelles sans nom (Excel 305-306) n'héritent d'aucun bloc."""
        sans_nom = par_blocs.df[par_blocs.df["PUITS"].isna()]
        assert sorted(sans_nom["ligne_excel"]) == [305, 306]
        assert sans_nom["BLOCS"].isna().all()
        assert any("sans nom" in a for a in par_blocs.avertissements)

    def test_graphies_brutes_conservees(self, par_blocs):
        """La normalisation des blocs relève de R4 : les graphies sources
        (« CI - 11 », « 508 ») sont restituées telles quelles."""
        graphies = {str(b) for b in par_blocs.df["BLOCS"].dropna()}
        assert "CI - 11" in graphies
        assert "508" in graphies


class TestDocForage2011:
    def test_compteurs_attendus(self, doc2011):
        assert doc2011.nb_sections == 14  # 2011 → 2025, sans 2020
        assert doc2011.nb_entetes_repetes_ignores == 10
        assert doc2011.nb_lignes_utiles == 100
        assert int(doc2011.df["Nom du puits"].notna().sum()) == 90  # forages nommés

    def test_zero_ligne_perdue(self, doc2011):
        """173 lignes = données + vides + 14 marqueurs + 11 en-têtes
        (1 canonique + 10 répétés) + 1 ligne de titre."""
        total = _nb_lignes_feuille(FEUILLE_DOC_2011)
        comptees = (
            doc2011.nb_lignes_utiles
            + doc2011.nb_lignes_vides_ignorees
            + doc2011.nb_sections
            + doc2011.nb_entetes_repetes_ignores
            + 1  # en-tête canonique (ligne 6)
            + 1  # titre (ligne 2, signalé en avertissement)
        )
        assert comptees == total

    def test_annees_rattachees(self, doc2011):
        annees = set(doc2011.df["annee_section"])
        assert annees == set(range(2011, 2026)) - {2020}
        par_annee = doc2011.df["annee_section"].value_counts()
        assert par_annee[2011] == 3
        assert par_annee[2015] == 19

    def test_rattachement_premiere_et_derniere_section(self, doc2011):
        df = doc2011.df
        assert (
            df.loc[df["Nom du puits"] == "Buffalo 1-X", "annee_section"].iloc[0] == 2011
        )
        assert (
            df.loc[df["Nom du puits"] == "MAKAIRE-1X", "annee_section"].iloc[0] == 2025
        )

    def test_propagation_rig_fusionne(self, doc2011):
        """Fusion de données G13:G15 : Mahi A1, Mahi A2 et FA5 partagent le
        même rig (« Jack up/Sapphire Driller »)."""
        zone = doc2011.df[
            (doc2011.df["ligne_excel"] >= 13) & (doc2011.df["ligne_excel"] <= 15)
        ]
        rigs = set(zone["Type et nom du rig"])
        assert len(zone) == 3
        assert len(rigs) == 1

    def test_avertissements_de_tracabilite(self, doc2011):
        """Sous-totaux sans nom, totaux parasites du marqueur ligne 10 et
        titre ligne 2 : signalés, jamais perdus en silence."""
        textes = " | ".join(doc2011.avertissements)
        assert "sans nom de puits" in textes
        assert "[10]" in textes  # totaux parasites sur la ligne de section
        assert "[2]" in textes  # titre avant la première section


class TestControlesFormatImport:
    """Contrôles de format (Phase 5) : un fichier inattendu est rejeté
    proprement par ``ValueError``, jamais lu de travers en silence."""

    @pytest.fixture()
    def classeur_etranger(self, tmp_path):
        """Classeur valide mais sans aucune des feuilles attendues."""
        chemin = tmp_path / "etranger.xlsx"
        wb = openpyxl.Workbook()
        wb.active.title = "Autre chose"
        wb.save(chemin)
        return chemin

    @pytest.mark.parametrize(
        "lecteur",
        [
            lire_puits_chrono,
            lire_puits_1956,
            lire_puits_par_blocs,
            lire_doc_forage_2011,
        ],
    )
    def test_feuille_absente_rejetee(self, classeur_etranger, lecteur):
        with pytest.raises(ValueError, match="absente du classeur"):
            lecteur(classeur_etranger)

    def test_entete_introuvable_rejete(self, tmp_path):
        chemin = tmp_path / "sans_entete.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = FEUILLE_CHRONO
        ws["A1"] = "contenu sans rapport"
        wb.save(chemin)
        with pytest.raises(ValueError, match="en-tête introuvable"):
            lire_puits_chrono(chemin)

    def test_entete_double_sans_ligne_haute_rejete(self, tmp_path):
        """En-tête sur 2 lignes attendu : s'il est détecté en ligne 1, il
        n'a pas de ligne haute → format inattendu."""
        chemin = tmp_path / "entete_ligne_1.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = FEUILLE_PAR_BLOCS
        for colonne, valeur in enumerate(["N°", "PUITS", "BLOCS"], start=1):
            ws.cell(row=1, column=colonne, value=valeur)
        wb.save(chemin)
        with pytest.raises(ValueError, match="ligne haute"):
            lire_puits_par_blocs(chemin)

    def test_doc_2011_sans_section_rejete(self, tmp_path):
        chemin = tmp_path / "sans_section.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = FEUILLE_DOC_2011
        ws["B1"] = "Nom du puits"  # en-tête présent mais aucune section
        wb.save(chemin)
        with pytest.raises(ValueError, match="aucune section annuelle"):
            lire_doc_forage_2011(chemin)
