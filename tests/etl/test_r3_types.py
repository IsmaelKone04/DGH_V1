# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R3 (sous-tâche 2.2.1.2).

Chaque graphie testée est relevée telle quelle dans le fichier réel
(table validée 0.4.1.3 §2) — couverture exhaustive, y compris les 5
graphies arbitrées vers la quarantaine.
"""

from collections import Counter
from pathlib import Path

import pytest

from etl.extraction import lire_doc_forage_2011, lire_puits_par_blocs
from etl.regles.r3_types import TYPES_CANONIQUES, normaliser_type

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


class TestGraphiesReelles:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # EXPLORATION (dont la faute avérée « Eploration »)
            ("Expl", "EXPLORATION"),
            ("Explo", "EXPLORATION"),
            ("explo", "EXPLORATION"),
            ("EXPL", "EXPLORATION"),
            ("Exp", "EXPLORATION"),
            ("exploration", "EXPLORATION"),
            ("Eploration", "EXPLORATION"),
            # DEVELOPPEMENT
            ("Dével", "DEVELOPPEMENT"),
            ("Devel", "DEVELOPPEMENT"),
            ("DEV", "DEVELOPPEMENT"),
            # EVALUATION
            ("Eval", "EVALUATION"),
            ("EVAL", "EVALUATION"),
            ("évaluation", "EVALUATION"),
            # PRODUCTION (dont la faute arbitrée « Pod »)
            ("PROD", "PRODUCTION"),
            ("Prod", "PRODUCTION"),
            ("Pod", "PRODUCTION"),
            # INJECTION
            ("INJ", "INJECTION"),
            ("Inject", "INJECTION"),
        ],
    )
    def test_chaque_graphie_de_la_table(self, brut, attendu):
        resultat = normaliser_type(brut)
        assert resultat.valeur == attendu
        assert resultat.en_quarantaine is False
        assert resultat.source == brut

    def test_canoniques_complets(self):
        assert set(TYPES_CANONIQUES) == {
            "EXPLORATION",
            "DEVELOPPEMENT",
            "EVALUATION",
            "PRODUCTION",
            "INJECTION",
        }


class TestQuarantaineEtR10:
    @pytest.mark.parametrize(
        "brut",
        [
            # Les 5 graphies réelles arbitrées HORS table (0.4.1.3 §2.2)
            "Expl/Dével",
            "Expl/Eval",
            "MISE EN PROD",
            "RENDU/PROD",
            "ABANDON",
            # Graphie inédite
            "FORAGE",
        ],
    )
    def test_graphies_hors_table_en_quarantaine(self, brut):
        resultat = normaliser_type(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert brut in resultat.motif

    @pytest.mark.parametrize("brut", [None, "", "   "])
    def test_valeur_vide_reste_null_sans_quarantaine(self, brut):
        """R10 : inconnu reste NULL."""
        resultat = normaliser_type(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False


@pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)
class TestSurFichierReel:
    def test_quarantaine_exactement_les_cas_arbitres(self):
        """Sur « Puits par blocs », seuls les 5 cas arbitrés (10
        occurrences) partent en quarantaine — rien d'autre."""
        serie = lire_puits_par_blocs(CHEMIN_REEL).df["TYPE"].dropna()
        motifs = Counter(
            str(resultat.source).strip()
            for resultat in map(normaliser_type, serie)
            if resultat.en_quarantaine
        )
        assert motifs == Counter(
            {
                "Expl/Dével": 3,
                "Expl/Eval": 2,
                "MISE EN PROD": 3,
                "RENDU/PROD": 1,
                "ABANDON": 1,
            }
        )

    def test_fautes_doc_2011_normalisees(self):
        """« Eploration » (6) et « Pod » (2) de Doc 2011 sont récupérées
        sans quarantaine (arbitrage validé)."""
        serie = lire_doc_forage_2011(CHEMIN_REEL).df["Type"].dropna()
        resultats = [normaliser_type(v) for v in serie]
        assert sum(1 for r in resultats if str(r.source).strip() == "Eploration") == 6
        assert sum(1 for r in resultats if str(r.source).strip() == "Pod") == 2
        assert all(not r.en_quarantaine for r in resultats)
