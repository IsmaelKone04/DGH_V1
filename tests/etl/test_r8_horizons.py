# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R8 — horizons forés (sous-tâche 2.2.1.6).

Les cellules testées sont relevées telles quelles dans la feuille
« Doc forage depuis 2011 » (sonde 2.2.1.6) — seule source réelle : la
colonne homonyme de la feuille 1956 est entièrement vide.
"""

from pathlib import Path

import pytest

from etl.extraction import lire_doc_forage_2011, lire_puits_1956
from etl.regles.r8_horizons import parser_horizons

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def doc_2011():
    return lire_doc_forage_2011(CHEMIN_REEL).df


class TestFormeCanonique:
    def test_cellule_canonique_complete(self):
        """Ligne 7 réelle : 6 segments « Formation: top-base » séparés
        par « ; » et un retour à la ligne."""
        brut = (
            "Paléoncène: 3750-4000; Maestrichtien: 4000-4500;\n"
            " Campanien: 4500-4650; Turonien: 4650-5050; "
            "Cenomanien: 5050-5200; Albien: 5200-5505"
        )
        resultat = parser_horizons(brut)
        assert resultat.segments_non_parsables == []
        assert [
            (h.formation, h.sommet_m, h.base_m, h.rang) for h in resultat.horizons
        ] == [
            ("Paléoncène", 3750.0, 4000.0, 1),
            ("Maestrichtien", 4000.0, 4500.0, 2),
            ("Campanien", 4500.0, 4650.0, 3),
            ("Turonien", 4650.0, 5050.0, 4),
            ("Cenomanien", 5050.0, 5200.0, 5),
            ("Albien", 5200.0, 5505.0, 6),
        ]

    def test_formation_composee_et_collages(self):
        """Ligne 12 réelle : « Santonien/Conacien » composé, collages
        sans espaces après les deux-points."""
        resultat = parser_horizons(
            "Campanien:1885-1900;Santonien/Conacien:1910-2081;Turonien: 2102-2408"
        )
        assert [h.formation for h in resultat.horizons] == [
            "Campanien",
            "Santonien/Conacien",
            "Turonien",
        ]
        assert resultat.horizons[1].sommet_m == 1910.0
        assert resultat.horizons[1].base_m == 2081.0

    def test_segment_vide_ignore(self):
        """Ligne 18 réelle : « ;  ; » produit un segment vide, ignoré."""
        resultat = parser_horizons("Paleocène : 633-863;  ; senonien: 1531- 1980")
        assert len(resultat.horizons) == 2
        assert resultat.segments_non_parsables == []


class TestRangesParentheses:
    def test_milliers_anglo_saxons(self):
        """Ligne 73 réelle : virgule = séparateur de milliers (3 chiffres),
        virgule hors parenthèses = séparateur de segments."""
        resultat = parser_horizons("Coniacian (4,643-4,926), Turonian (5,008-5,120)")
        assert [(h.formation, h.sommet_m, h.base_m) for h in resultat.horizons] == [
            ("Coniacian", 4643.0, 4926.0),
            ("Turonian", 5008.0, 5120.0),
        ]

    def test_milliers_a_espaces_et_unites(self):
        """Ligne 124 réelle : espaces de milliers, suffixes « m »
        irréguliers, libellé à qualificatif."""
        resultat = parser_horizons(
            "Santonien ( 2 493 m - 2 682m ) ,  Albien supérieur  (2 682m - 2970m ) "
        )
        assert [(h.formation, h.sommet_m, h.base_m) for h in resultat.horizons] == [
            ("Santonien", 2493.0, 2682.0),
            ("Albien supérieur", 2682.0, 2970.0),
        ]

    def test_tiret_cadratin(self):
        """Ligne 134 réelle : « – » (tiret cadratin) comme séparateur."""
        resultat = parser_horizons("Albien (3 005 m – 3 066m)")
        assert resultat.horizons[0].sommet_m == 3005.0
        assert resultat.horizons[0].base_m == 3066.0

    def test_parenthese_collee_a_la_formation(self):
        """Ligne 133 réelle : « Turonian( 3 291m -3 355m) » sans espace."""
        resultat = parser_horizons(
            "Turonian( 3 291m -3 355m), cenomanian (3 600 m - 3 665m)"
        )
        assert [(h.formation, h.sommet_m, h.base_m) for h in resultat.horizons] == [
            ("Turonian", 3291.0, 3355.0),
            ("cenomanian", 3600.0, 3665.0),
        ]

    def test_virgule_decimale_dans_un_range(self):
        """Virgule suivie de 1-2 chiffres = décimale (graphie « 2 883,5m »
        relevée ligne 146)."""
        resultat = parser_horizons("Albian (2 883,5 - 2 900,1m)")
        assert resultat.horizons[0].sommet_m == 2883.5
        assert resultat.horizons[0].base_m == 2900.1


class TestFormationsSansProfondeur:
    def test_liste_a_virgules(self):
        """Ligne 109 réelle : formations traversées sans profondeurs ->
        horizons à profondeurs NULL (R10 : l'inconnu reste NULL)."""
        resultat = parser_horizons("Cénomanian, Albian")
        assert [
            (h.formation, h.sommet_m, h.base_m, h.rang) for h in resultat.horizons
        ] == [
            ("Cénomanian", None, None, 1),
            ("Albian", None, None, 2),
        ]
        assert resultat.segments_non_parsables == []

    def test_formation_seule(self):
        """Lignes 121 et 38 réelles."""
        assert parser_horizons("Albien").horizons[0].formation == "Albien"
        assert (
            parser_horizons("SABLE TURONIEN").horizons[0].formation == "SABLE TURONIEN"
        )

    def test_formation_composee_a_barre(self):
        """Ligne 122 réelle : « Turonien / Cénomanien »."""
        resultat = parser_horizons("Turonien / Cénomanien")
        assert len(resultat.horizons) == 1
        assert resultat.horizons[0].formation == "Turonien / Cénomanien"

    def test_ranges_vides_explicites(self):
        """Ligne 14 réelle : « Maestrichtien:   -   » = formation sans
        profondeurs ; le segment à borne unique reste en clair."""
        brut = (
            "Miocène: 1999-2354; Paléoncène:2354-                              ; "
            "Maestrichtien:                         -              ; "
            "Albien:                      -                      "
        )
        resultat = parser_horizons(brut)
        assert [(h.formation, h.sommet_m, h.base_m) for h in resultat.horizons] == [
            ("Miocène", 1999.0, 2354.0),
            ("Maestrichtien", None, None),
            ("Albien", None, None),
        ]
        assert resultat.segments_non_parsables == ["Paléoncène:2354-"]


class TestSegmentsConservesEnClair:
    def test_profondeur_unique_ambigue(self):
        """Ligne 13 réelle : « Miocène: 1685 » — toit ou mur ? La même
        graphie désigne un toit ligne 50 et une base ligne 13 : aucune
        décision automatique, segment conservé en clair."""
        resultat = parser_horizons("Miocène: 1685; Paléoncène:1685-2012")
        assert len(resultat.horizons) == 1
        assert resultat.horizons[0].formation == "Paléoncène"
        assert resultat.segments_non_parsables == ["Miocène: 1685"]

    def test_range_inverse_reel(self):
        """Ligne 9 réelle : « Albien:3600-3550 » (base < sommet) — le
        CHECK base > sommet du modèle serait violé -> en clair."""
        resultat = parser_horizons("Cenomanien: 3525-3600; Albien:3600-3550")
        assert len(resultat.horizons) == 1
        assert resultat.segments_non_parsables == ["Albien:3600-3550"]

    def test_nombre_casse(self):
        """Ligne 153 réelle : « 23 28m » n'est pas un nombre (groupes de
        milliers invalides) — jamais recollé en 2328 (R10)."""
        resultat = parser_horizons("Albian  ( 1672 - 23 28m)")
        assert resultat.horizons == []
        assert resultat.segments_non_parsables == ["Albian  ( 1672 - 23 28m)"]

    def test_liste_a_puces_et_texte_narratif(self):
        """Ligne 37 réelle : seule la puce « o Cénomanien : 4 193 - 4 527
        m MD » est exploitable ; le préambule pollué de parenthèses et la
        puce à suffixe « ( TD) » restent en clair."""
        brut = (
            "Toit et mur  des objectifs     ( TVD/SS) "
            "o Turonien : 3 975 - 4 193  m MD\n"
            "o Cénomanien : 4 193 - 4 527 m MD\n"
            "o Albien : 4 527 - 4 679 m MD ( TD) \n"
        )
        resultat = parser_horizons(brut)
        assert [(h.formation, h.sommet_m, h.base_m) for h in resultat.horizons] == [
            ("Cénomanien", 4193.0, 4527.0)
        ]
        assert len(resultat.segments_non_parsables) == 2

    def test_toits_a_puces_etoiles(self):
        """Ligne 50 réelle : « *Turonien: 2380m » — profondeur unique
        (toit), conservée en clair, jamais transformée en range."""
        resultat = parser_horizons("*Turonien: 2380m\n*albien: 2733m")
        assert resultat.horizons == []
        assert resultat.segments_non_parsables == ["*Turonien: 2380m", "*albien: 2733m"]

    def test_virgule_de_milliers_non_scindee(self):
        """Ligne 90 réelle : « Turonian 4,832m » — la virgule entre
        chiffres ne scinde pas le segment."""
        resultat = parser_horizons("Turonian 4,832m ; Cénomanian 5,471m")
        assert resultat.horizons == []
        assert resultat.segments_non_parsables == [
            "Turonian 4,832m",
            "Cénomanian 5,471m",
        ]


class TestNombreMetres:
    """Cas limites du convertisseur interne de profondeurs."""

    def test_chaine_vide(self):
        from etl.regles.r8_horizons import _en_metres

        assert _en_metres("") is None
        assert _en_metres("   ") is None

    def test_nombre_malforme(self):
        from etl.regles.r8_horizons import _en_metres

        assert _en_metres("12.34.56") is None


class TestVidesEtComptabilite:
    def test_cellule_vide_sans_quarantaine(self):
        """R10 : une cellule vide ne produit ni horizon ni segment."""
        for brut in (None, "", "   "):
            resultat = parser_horizons(brut)
            assert resultat.horizons == []
            assert resultat.segments_non_parsables == []

    def test_colonne_1956_entierement_vide(self):
        """La colonne HORIZONS FORES de la feuille 1956 est vide : R8 ne
        s'applique qu'à Doc 2011."""
        f1956 = lire_puits_1956(CHEMIN_REEL).df
        for brut in f1956["HORIZONS FORES"]:
            resultat = parser_horizons(brut)
            assert resultat.horizons == []
            assert resultat.segments_non_parsables == []

    def test_comptabilite_doc_2011(self, doc_2011):
        """39 cellules réelles non vides -> 73 horizons + 25 segments en
        clair ; chaque cellule non vide produit au moins une sortie
        (zéro perte)."""
        cellules = total_horizons = total_clair = 0
        for brut in doc_2011["Horizons forés"]:
            resultat = parser_horizons(brut)
            if not resultat.horizons and not resultat.segments_non_parsables:
                assert brut is None or not str(brut).strip()
                continue
            cellules += 1
            total_horizons += len(resultat.horizons)
            total_clair += len(resultat.segments_non_parsables)
        assert (cellules, total_horizons, total_clair) == (39, 73, 25)

    def test_invariants_des_horizons_reels(self, doc_2011):
        """Tout horizon structuré respecte les contraintes du modèle :
        formation non vide, base > sommet quand les deux sont connus,
        rangs séquentiels à partir de 1."""
        for brut in doc_2011["Horizons forés"]:
            resultat = parser_horizons(brut)
            for i, horizon in enumerate(resultat.horizons, start=1):
                assert horizon.formation.strip()
                assert horizon.rang == i
                if horizon.sommet_m is not None and horizon.base_m is not None:
                    assert horizon.base_m > horizon.sommet_m

    def test_formations_distinctes_reelles(self, doc_2011):
        """25 graphies de formation distinctes alimentent le référentiel
        FORMATION (rapprochement des graphies = phase de chargement)."""
        formations = {
            h.formation
            for brut in doc_2011["Horizons forés"]
            for h in parser_horizons(brut).horizons
        }
        assert len(formations) == 25
        assert {"Maestrichtien", "Santonien/Conacien", "SABLE TURONIEN"} <= formations
