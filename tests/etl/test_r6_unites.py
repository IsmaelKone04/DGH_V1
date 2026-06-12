# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R6 — unités et dérivés (sous-tâche 2.2.1.5).

Toutes les graphies testées sont relevées telles quelles dans le fichier
réel (sondes 2.2.1.5) ; les tests d'intégration vérifient la comptabilité
exacte lues + quarantaine + blancs = total sur les colonnes réelles.
"""

from datetime import date
from pathlib import Path

import pytest

from etl.extraction import (
    lire_doc_forage_2011,
    lire_puits_chrono,
    lire_puits_par_blocs,
)
from etl.regles.r6_unites import (
    PIEDS_EN_METRES,
    calculer_duree_jours,
    convertir_ft_en_m,
    ecart_td_m,
    interpreter_profondeur_eau,
    parser_duree_jours,
    parser_nombre,
)

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def chrono():
    return lire_puits_chrono(CHEMIN_REEL).df


@pytest.fixture(scope="module")
def par_blocs():
    return lire_puits_par_blocs(CHEMIN_REEL).df


@pytest.fixture(scope="module")
def doc_2011():
    return lire_doc_forage_2011(CHEMIN_REEL).df


class TestParserNombre:
    """Graphies réelles des colonnes TD / KB / profondeurs."""

    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            (9518, 9518),  # entier natif (majorité des cellules)
            (4069.08, 4069.08),  # flottant natif
            ("10072'", 10072.0),  # pieds avec apostrophe (Puits Chrono)
            ("3 785", 3785.0),  # milliers à espace (fuel Doc 2011)
            ("6\xa0464", 6464.0),  # milliers à espace insécable
            ("1 090", 1090.0),  # tranche d'eau Doc 2011
            ("3152,7", 3152.7),  # virgule décimale (TD m, Puits par blocs)
            ("97,5", 97.5),  # KB/RT (Puits par blocs)
            ("2480", 2480.0),  # nombre stocké en texte
        ],
    )
    def test_formes_reelles_lues(self, brut, attendu):
        resultat = parser_nombre(brut, suffixes=("'", "FT"))
        assert resultat.valeur == pytest.approx(attendu)
        assert resultat.en_quarantaine is False
        assert resultat.source == brut

    @pytest.mark.parametrize(
        ("brut", "extrait_motif"),
        [
            ("?", "valeur inconnue"),  # TD feet, feuille 1956
            ("#VALUE!", "erreur de formule Excel"),  # WD m, Puits Chrono
            ("11647 TVD", "TVD"),  # TD feet, feuille 1956
            ("3300/2965TVD", "TVD"),  # TD mètre, feuille 1956
            ("9683 (10275)", "parenthèses"),  # TD feet, feuille 1956
            # doubles valeurs juxtaposées (Puits Chrono / Puits par blocs)
            ("9518                         9793", "plusieurs valeurs"),
            ("8400  / 11385", "plusieurs valeurs"),
            ("80/82", "plusieurs valeurs"),  # KB/RT, Puits par blocs
            ("35m3/j", "format numérique non reconnu"),  # fuel Doc 2011
            ("113 jours à la date du 17 janv.13", "format numérique non reconnu"),
        ],
    )
    def test_formes_ambigues_en_quarantaine(self, brut, extrait_motif):
        resultat = parser_nombre(brut, suffixes=("'", "FT"))
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert extrait_motif in resultat.motif
        assert resultat.source == brut

    def test_vide_reste_null_sans_quarantaine(self):
        """R10 : l'inconnu reste NULL, jamais de quarantaine pour un vide."""
        for brut in (None, "", "   "):
            resultat = parser_nombre(brut)
            assert resultat.valeur is None
            assert resultat.en_quarantaine is False

    def test_booleen_ignore(self):
        assert parser_nombre(True).valeur is None

    def test_le_suffixe_nest_retire_quen_fin_de_cellule(self):
        """« 408 717m » (origine R5) : suffixe « m » toléré."""
        assert parser_nombre("408 717m", suffixes=("m",)).valeur == 408717.0


class TestConversionTd:
    """R6 : pieds = source de vérité, mètres = ft × 0.3048 recalculés."""

    def test_facteur_exact(self):
        assert PIEDS_EN_METRES == 0.3048

    def test_conversion_vitre_2(self):
        """VITRE-2 (ligne 5 Puits Chrono) : TD 3537 ft -> 1078.0776 m,
        valeur identique à la formule Excel embarquée ``=M5*0.3048``."""
        assert convertir_ft_en_m(3537) == pytest.approx(1078.0776)

    def test_conversion_none(self):
        assert convertir_ft_en_m(None) is None

    def test_ecart_divergence_saphir_1xb(self):
        """SAPHIR-1XB (ligne 234) : 4680 ft mais 15354.144 m dans le
        fichier — la divergence est mesurée pour le rapport, le recalcul
        fait foi."""
        assert ecart_td_m(4680, 15354.144) == pytest.approx(13927.68, abs=0.01)

    def test_ecart_absent_si_valeur_manquante(self):
        assert ecart_td_m(None, 1000.0) is None
        assert ecart_td_m(1000.0, None) is None

    def test_divergences_reelles_chrono(self, chrono):
        """26 lignes réelles de Puits Chrono ont un TD m divergent du
        recalcul (écart > 1 m) — comptage exact relevé par sonde."""
        comparables = divergents = 0
        for _, ligne in chrono.iterrows():
            ft = parser_nombre(ligne["TD ft"], suffixes=("'", "FT")).valeur
            m = parser_nombre(ligne["TD m"], suffixes=("m",)).valeur
            ecart = ecart_td_m(ft, m)
            if ecart is not None:
                comparables += 1
                if ecart > 1.0:
                    divergents += 1
        assert comparables == 279
        assert divergents == 26

    def test_comptabilite_td_ft_chrono(self, chrono):
        """Zéro perte sur la colonne TD ft : 280 lues + 15 quarantaine
        + 2 blancs = 297."""
        lus = quarantaine = blancs = 0
        for brut in chrono["TD ft"]:
            resultat = parser_nombre(brut, suffixes=("'", "FT"))
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.valeur is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, quarantaine, blancs) == (280, 15, 2)
        assert lus + quarantaine + blancs == len(chrono)


class TestProfondeurEau:
    def test_mention_onshore_alimente_environnement(self):
        """CLAUDE.md R6 : « Onshore » dans une colonne de profondeur ->
        environnement='ONSHORE', profondeur NULL (pas de 0 inventé)."""
        for graphie in ("Onshore", "onshore", " ONSHORE "):
            resultat = interpreter_profondeur_eau(graphie, unite="m")
            assert resultat.environnement == "ONSHORE"
            assert resultat.profondeur_m is None
            assert resultat.en_quarantaine is False

    def test_conversion_pieds_vers_metres(self):
        """92 ft (minimum réel de Puits Chrono) -> 28.0416 m."""
        resultat = interpreter_profondeur_eau(92, unite="ft")
        assert resultat.profondeur_m == pytest.approx(28.0416)
        assert resultat.environnement is None

    def test_metres_conserves(self):
        assert interpreter_profondeur_eau(30, unite="m").profondeur_m == 30.0

    def test_erreur_formule_en_quarantaine(self):
        resultat = interpreter_profondeur_eau("#VALUE!", unite="m")
        assert resultat.en_quarantaine is True
        assert "erreur de formule" in resultat.motif

    def test_profondeur_negative_en_quarantaine(self):
        """Cas réel Doc 2011 : tranche d'eau -1.838 m."""
        resultat = interpreter_profondeur_eau(-1.838, unite="m")
        assert resultat.en_quarantaine is True
        assert "négative" in resultat.motif

    def test_vide_reste_null(self):
        resultat = interpreter_profondeur_eau(None, unite="m")
        assert resultat.profondeur_m is None
        assert resultat.environnement is None
        assert resultat.en_quarantaine is False

    def test_unite_inconnue_refusee(self):
        with pytest.raises(ValueError):
            interpreter_profondeur_eau(30, unite="km")

    def test_comptabilite_wd_chrono(self, chrono):
        """Profondeur d'eau (ft) de Puits Chrono : 284 valeurs converties,
        13 « Onshore », aucune perte."""
        lus = onshore = quarantaine = blancs = 0
        for brut in chrono["Profondeur d'eau (ft)"]:
            resultat = interpreter_profondeur_eau(brut, unite="ft")
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.environnement == "ONSHORE":
                onshore += 1
            elif resultat.profondeur_m is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, onshore, quarantaine, blancs) == (284, 13, 0, 0)
        assert lus + onshore + quarantaine + blancs == len(chrono)

    def test_comptabilite_wd_par_blocs(self, par_blocs):
        """WD (m) de Puits par blocs : 286 lues, 13 onshore (dont 2
        « onshore » minuscules), 3 « #VALUE! » en quarantaine, 2 blancs."""
        lus = onshore = quarantaine = blancs = 0
        for brut in par_blocs["WD (m)"]:
            resultat = interpreter_profondeur_eau(brut, unite="m")
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.environnement == "ONSHORE":
                onshore += 1
            elif resultat.profondeur_m is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, onshore, quarantaine, blancs) == (286, 13, 3, 2)
        assert lus + onshore + quarantaine + blancs == len(par_blocs)

    def test_comptabilite_tranche_eau_doc_2011(self, doc_2011):
        """Tranche d'eau Doc 2011 : 75 lues, 1 quarantaine (valeur
        négative réelle), 24 blancs."""
        lus = quarantaine = blancs = 0
        for brut in doc_2011["Tranche d’eau (m)"]:
            resultat = interpreter_profondeur_eau(brut, unite="m")
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.profondeur_m is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, quarantaine, blancs) == (75, 1, 24)


class TestDuree:
    def test_duree_recalculee_depuis_les_dates(self):
        assert calculer_duree_jours(date(2014, 2, 4), date(2014, 3, 20)) == 44

    def test_duree_absente_si_date_manquante(self):
        """Cas réel Emerald (Doc 2011) : date de fin absente."""
        assert calculer_duree_jours(date(2015, 2, 4), None) is None
        assert calculer_duree_jours(None, date(2015, 2, 4)) is None

    def test_duree_absente_si_periode_inversee(self):
        """Période incohérente : déjà en quarantaine via R7, pas de
        durée négative produite."""
        assert calculer_duree_jours(date(2015, 2, 4), date(2015, 1, 1)) is None

    def test_duree_fichier_negative_en_quarantaine(self):
        """Cas réel Emerald : durée -42039 dans le fichier."""
        resultat = parser_duree_jours(-42039)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert "durée négative" in resultat.motif

    def test_duree_fichier_valide(self):
        assert parser_duree_jours(173).valeur == 173

    def test_duree_fichier_vide(self):
        resultat = parser_duree_jours(None)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False

    def test_comptabilite_duree_doc_2011(self, doc_2011):
        """Durée (jours) Doc 2011 : 72 lues, 3 quarantaine (durée
        négative, #VALUE!, texte), 25 blancs."""
        lus = quarantaine = blancs = 0
        for brut in doc_2011["Durée (jours)"]:
            resultat = parser_duree_jours(brut)
            if resultat.en_quarantaine:
                quarantaine += 1
            elif resultat.valeur is None:
                blancs += 1
            else:
                lus += 1
        assert (lus, quarantaine, blancs) == (72, 3, 25)
