# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R1 (sous-tâche 2.2.1.1).

Toutes les graphies testées sont relevées telles quelles dans le fichier
Excel réel (sonde 2.2.1.1) — aucun cas inventé.
"""

import pytest

from etl.regles.r1_noms import cle_rapprochement, est_nom_compose, normaliser_nom


class TestNormaliserNom:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # Espaces parasites (queue, insécable, retour à la ligne)
            ("WP-2 ", "WP-2"),
            ("Paon 5 A ST 1\xa0", "PAON 5 A ST 1"),
            ("Gazelle P4\n", "GAZELLE P4"),
            (" LION A4 /LION-A4ST", "LION A4/LION-A4ST"),
            # Majuscules
            ("Baobab wis-I2", "BAOBAB WIS-I2"),
            ("BALEINE-1bis", "BALEINE-1BIS"),
            # Tirets : espaces autour supprimés
            ("MAFIA -1", "MAFIA-1"),
            ("EP - 1", "EP-1"),
            ("ACAJOU - 2X", "ACAJOU-2X"),
            ("Baleine  -2A", "BALEINE-2A"),
            # Accents retirés
            ("Ayamé-1X", "AYAME-1X"),
            ("Pélican-1X", "PELICAN-1X"),
            ("Muréne-1X", "MURENE-1X"),
            ("Indépendance 3A", "INDEPENDANCE 3A"),
            # Espaces internes multiples réduits
            (
                "BAOBAB WIN-1  &                   BAOBAB WIN-1A",
                "BAOBAB WIN-1 & BAOBAB WIN-1A",
            ),
        ],
    )
    def test_graphies_reelles(self, brut, attendu):
        assert normaliser_nom(brut) == attendu

    @pytest.mark.parametrize("brut", [None, "", "   ", "\n", "\xa0"])
    def test_valeur_absente_donne_none(self, brut):
        """R10 : absent reste absent — jamais de chaîne vide."""
        assert normaliser_nom(brut) is None


class TestCleRapprochement:
    @pytest.mark.parametrize(
        ("graphie_a", "graphie_b"),
        [
            # Cas Buffalo 1-X (CLAUDE.md 2.2.1.1) : tiret déplacé entre feuilles
            ("Buffalo 1-X", "BUFFALO-1X"),
            # Tiret présent/absent
            ("Homard 1x", "Homard 1-x"),
            ("Paon-6A", "PAON 6A"),
            ("Aigle-1X", "AIGLE 1X"),
            # Accent + tiret
            ("Ayamé-1X", "AYAME 1X"),
            # Espaces parasites
            ("WP-2 ", "WP-2"),
            ("Gazelle P4\n", "GAZELLE-P4"),
            # Composés : mêmes puits, espacements différents
            (" EI-2 & EI - 2A", "EI 2  & EI - 2A"),
        ],
    )
    def test_graphies_equivalentes_partagent_la_cle(self, graphie_a, graphie_b):
        assert cle_rapprochement(graphie_a) == cle_rapprochement(graphie_b)

    @pytest.mark.parametrize(
        ("graphie_a", "graphie_b"),
        [
            # Puits distincts réels : la clé ne doit JAMAIS les fusionner
            ("VITRE-1", "VITRE-2"),
            ("Mahi A1", "Mahi A2"),
            ("B1-5X", "B1-7X"),
            ("BAOBAB DCS -P9", "BAOBAB DCS -P10"),
            ("CACHALOT -1X DEEP", "CACHALOT -1X SHALLOW"),
        ],
    )
    def test_puits_distincts_gardent_des_cles_distinctes(self, graphie_a, graphie_b):
        assert cle_rapprochement(graphie_a) != cle_rapprochement(graphie_b)

    def test_cle_vitre_1(self):
        assert cle_rapprochement("VITRE-1") == "VITRE1"

    @pytest.mark.parametrize("brut", [None, "", "   ", "---"])
    def test_valeur_absente_ou_sans_alphanumerique_donne_none(self, brut):
        assert cle_rapprochement(brut) is None


class TestEstNomCompose:
    @pytest.mark.parametrize(
        "brut",
        [
            "EI -1 &  EI-1A",
            "ACAJOU - 2X /ACAJOU-2X ST",
            "WP-9, WP-9a, WP-9b & WP-9c          ",
            "Campagne BAOBAB: 4 puits",
            "Opal/ Opal ST",
        ],
    )
    def test_cellules_multi_puits_reelles(self, brut):
        assert est_nom_compose(brut) is True

    @pytest.mark.parametrize(
        "brut",
        ["VITRE-1", "Buffalo 1-X", "LAPIS RD (WIS I4R) ", "Paon 3 AR ST 2", None],
    )
    def test_noms_simples(self, brut):
        assert est_nom_compose(brut) is False
