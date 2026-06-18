# -*- coding: utf-8 -*-
"""Tests du pipeline consolidé (sous-tâche 2.2.2.1).

Exécution complète sur le fichier réel : compteurs exacts, traçabilité
zéro perte, conflits R9 attendus (VITRE-1), cas IVCO-18, idempotence.
"""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from etl.extraction import (
    FEUILLE_1956,
    FEUILLE_CHRONO,
    FEUILLE_DOC_2011,
    FEUILLE_PAR_BLOCS,
)
from etl.quarantaine import Quarantaine
from etl.transformation import _indexer_par_cle, _normaliser_texte, transformer

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def resultat():
    return transformer(CHEMIN_REEL)


class TestAides:
    def test_normaliser_texte(self):
        assert _normaliser_texte("  Esso   Exploration ").valeur == "Esso Exploration"
        assert _normaliser_texte(None).valeur is None
        assert _normaliser_texte("   ").valeur is None
        assert _normaliser_texte("PHILLIPS").en_quarantaine is False

    def test_indexation_nom_absent_et_doublon(self):
        """Ligne sans nom -> quarantaine R1 ; doublon de clé -> R9, la
        première occurrence est conservée."""
        df = pd.DataFrame(
            {
                "PUITS": ["VITRE-2", None, "Vitre 2"],
                "ligne_excel": [5, 6, 7],
            }
        )
        quarantaine = Quarantaine()
        index = _indexer_par_cle(df, FEUILLE_CHRONO, quarantaine)
        assert list(index) == ["VITRE2"]
        assert int(index["VITRE2"]["ligne_excel"]) == 5
        assert quarantaine.compteurs_par_regle() == {"R1": 1, "R9": 1}


class TestContracteur:
    def test_contracteur_alimente_le_referentiel(self):
        """La colonne CONTR DE FORAGE est vide dans le fichier actuel,
        mais un futur fichier (import récurrent, Phase 5) peut la
        renseigner : le pipeline doit alors alimenter le référentiel."""
        from etl.transformation import _construire_puits

        ligne = pd.Series(
            {
                "PUITS": "TEST-1",
                "STATUT Résultats": None,
                "STATUT Type": None,
                "BLOC": None,
                "OPERATEUR": None,
                "CONTR DE FORAGE": "  Foraco   International ",
                "FORMATION au T.D": None,
                "TD feet": None,
                "TD mêtre": None,
                "KB": None,
                "COÜT USD": None,
                "WD m": None,
                "DATE FORAGE Debut": None,
                "DATE FORAGE Fin": None,
                "ligne_excel": 9,
            }
        )
        referentiels = {
            nom: set()
            for nom in ("blocs", "operateurs", "contracteurs", "rigs", "formations")
        }
        collecte = {"statut": {}, "type": {}, "bloc": {}, "operateur": {}}
        puits = _construire_puits(
            "TEST1", {FEUILLE_1956: ligne}, Quarantaine(), collecte, referentiels
        )
        assert puits["contracteur"] == "Foraco International"
        assert referentiels["contracteurs"] == {"Foraco International"}


class TestCompteursReels:
    def test_compteurs_globaux(self, resultat):
        assert resultat.compteurs == {
            "lignes_par_feuille": {
                FEUILLE_CHRONO: 297,
                FEUILLE_1956: 296,
                FEUILLE_PAR_BLOCS: 304,
                FEUILLE_DOC_2011: 100,
            },
            "puits": 370,
            "puits_pivot": 297,
            "puits_hors_pivot": 73,
            "forages": 321,
            "horizons": 73,
            "quarantaine": 611,
            "conflits": 134,
            "arbitrages_appliques": 0,  # etl/arbitrages.yaml sans décision
            "noms_composes": 73,
        }

    def test_quarantaine_par_regle(self, resultat):
        # R6/R7 augmentent car les forages 1956 traitent aussi ces colonnes.
        assert resultat.quarantaine.compteurs_par_regle() == {
            "R1": 12,
            "R3": 10,
            "R4": 1,
            "R5": 235,
            "R6": 171,
            "R7": 182,
        }

    def test_referentiels(self, resultat):
        tailles = {nom: len(v) for nom, v in resultat.referentiels.items()}
        assert tailles == {
            "blocs": 36,
            "operateurs": 30,  # +3 opérateurs additionnels depuis 1956
            "contracteurs": 0,  # colonne CONTR DE FORAGE réellement vide
            "rigs": 27,
            "formations": 60,
        }
        assert all(b.startswith("CI-") for b in resultat.referentiels["blocs"])

    def test_conflits_par_attribut(self, resultat):
        compteurs = {}
        for conflit in resultat.conflits:
            compteurs[conflit.attribut] = compteurs.get(conflit.attribut, 0) + 1
        assert compteurs == {"bloc": 19, "statut": 43, "type": 57, "operateur": 15}


class TestTracabiliteZeroPerte:
    def test_doc_2011_chaque_ligne_chargee_ou_quarantainee(self, resultat):
        """Les 100 lignes de Doc 2011 sont soit intégrées (enrichissement ou
        nouveau forage), soit en quarantaine R1 (nom absent) : zéro perte."""
        sans_nom_doc = [
            e
            for e in resultat.quarantaine.entrees
            if e.feuille == FEUILLE_DOC_2011 and e.regle == "R1"
        ]
        enrichis = sum(1 for f in resultat.forages if f.get("_enrichi"))
        nouveaux_doc = sum(
            1 for f in resultat.forages
            if f.get("source") != "Puits forés depuis 1956"
        )
        assert enrichis + nouveaux_doc + len(sans_nom_doc) == 100

    def test_chaque_puits_pivot_est_construit(self, resultat):
        """Les 297 lignes du pivot produisent 297 puits dans_pivot
        (aucun doublon de clé dans Puits Chrono)."""
        pivots = [p for p in resultat.puits if p["dans_pivot"]]
        assert len(pivots) == 297
        assert len({p["cle"] for p in resultat.puits}) == len(resultat.puits)

    def test_valeur_source_conservee(self, resultat):
        """Chaque puits porte la ligne brute de chacune de ses feuilles
        d'origine (R10) ; chaque forage porte sa valeur_source non vide."""
        for puits in resultat.puits:
            assert set(puits["valeur_source"]) == set(puits["graphies_par_feuille"])
        for forage in resultat.forages:
            assert forage["valeur_source"]  # non vide pour tout forage

    def test_horizons_relies_aux_forages(self, resultat):
        cles_forages = {f["cle_puits"] for f in resultat.forages}
        for horizon in resultat.horizons:
            assert horizon["cle_puits"] in cles_forages
            if horizon["sommet_m"] is not None and horizon["base_m"] is not None:
                assert horizon["base_m"] > horizon["sommet_m"]


class TestCasReels:
    def test_vitre_2_complet(self, resultat):
        """VITRE-2 (1957, premier puits onshore) : tous les attributs
        normalisés attendus."""
        puits = next(p for p in resultat.puits if p["cle"] == "VITRE2")
        assert puits["nom"] == "VITRE-2"
        assert puits["statut"] == "SEC"
        assert puits["type"] == "EXPLORATION"
        assert puits["bloc"] == "CI-520"
        assert puits["td_ft"] == 3537
        assert puits["td_m"] == pytest.approx(1078.0776)  # recalculé R6
        assert puits["environnement"] == "ONSHORE"
        assert puits["profondeur_eau_m"] is None  # jamais de 0 inventé
        assert puits["date_debut"] == date(1957, 10, 16)
        assert puits["date_fin"] == date(1957, 11, 29)
        assert puits["tete"]["croisement_conforme"] is True

    def test_conflit_bloc_vitre_1(self, resultat):
        """Cas du cahier des charges : VITRE-1, bloc CI-520 (Chrono et
        Par blocs) contre CI-303 (1956) — aucune décision automatique."""
        conflit = next(
            c for c in resultat.conflits if c.cle == "VITRE1" and c.attribut == "bloc"
        )
        assert conflit.valeurs_par_feuille == {
            FEUILLE_CHRONO: "CI -520",
            FEUILLE_1956: "CI-303",
            FEUILLE_PAR_BLOCS: "CI-520",
        }
        # la valeur chargée reste celle du pivot
        puits = next(p for p in resultat.puits if p["cle"] == "VITRE1")
        assert puits["bloc"] == "CI-520"

    def test_ivco_18_croisement_en_quarantaine(self, resultat):
        """IVCO-18 (Y tronqué 55444) : croisement non conforme +
        entrée de quarantaine R5 dédiée."""
        puits = next(p for p in resultat.puits if p["cle"] == "IVCO18")
        assert puits["tete"]["croisement_conforme"] is False
        entrees = [
            e
            for e in resultat.quarantaine.entrees
            if e.colonne == "croisement DMS-XY"
            and e.ligne_excel == puits["lignes_excel"][FEUILLE_CHRONO]
        ]
        assert len(entrees) == 1
        assert "écart" in entrees[0].motif

    def test_puits_hors_pivot_traces(self, resultat):
        """Les puits absents du pivot conservent leur feuille d'origine
        (aucune ligne secondaire perdue)."""
        hors_pivot = [p for p in resultat.puits if not p["dans_pivot"]]
        assert len(hors_pivot) == 73
        for puits in hors_pivot:
            assert FEUILLE_CHRONO not in puits["graphies_par_feuille"]
            assert puits["graphies_par_feuille"]  # au moins une feuille
            assert puits["nom"]

    def test_forages_doc_2011(self, resultat):
        """Chaque forage porte sa clé puits ; les forages Doc 2011 ont
        une année de section entre 2011 et 2025."""
        assert all(f["cle_puits"] for f in resultat.forages)
        forages_doc = [
            f for f in resultat.forages
            if f.get("source") != "Puits forés depuis 1956"
        ]
        if forages_doc:
            annees_doc = {f["annee"] for f in forages_doc if f["annee"] is not None}
            assert min(annees_doc) >= 2011
            assert max(annees_doc) <= 2025
        # Forages 1956 couvrent 1957-2025 (dernières lignes datent de 2025).
        forages_1956 = [f for f in resultat.forages if f.get("source") == "Puits forés depuis 1956"]
        assert len(forages_1956) == 296


class TestIdempotence:
    def test_deux_executions_identiques(self, resultat):
        """Le pipeline est une fonction pure du fichier : une seconde
        exécution produit exactement les mêmes entités (rejouabilité)."""
        second = transformer(CHEMIN_REEL)
        assert second.compteurs == resultat.compteurs
        assert second.puits == resultat.puits
        assert second.forages == resultat.forages
        assert second.horizons == resultat.horizons
        assert second.referentiels == resultat.referentiels
        assert len(second.quarantaine) == len(resultat.quarantaine)
        assert second.quarantaine.entrees == resultat.quarantaine.entrees
        assert second.conflits == resultat.conflits
