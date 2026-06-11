# -*- coding: utf-8 -*-
"""Tests unitaires de la règle R2 (sous-tâche 2.2.1.2).

Chaque graphie testée est relevée telle quelle dans le fichier réel
(table validée 0.4.1.3 §1) — couverture exhaustive de toutes les graphies.
"""

from pathlib import Path

import pytest

from etl.extraction import lire_puits_1956, lire_puits_chrono, lire_puits_par_blocs
from etl.regles.r2_statuts import STATUTS_CANONIQUES, normaliser_statut

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


class TestGraphiesReelles:
    @pytest.mark.parametrize(
        ("brut", "attendu"),
        [
            # SEC et équivalents
            ("SEC", "SEC"),
            ("Sec", "SEC"),
            ("sec", "SEC"),
            ("Negatif", "SEC"),
            ("NEGATIF", "SEC"),
            # GAZ (dont espace final réel)
            ("GAZ", "GAZ"),
            ("gaz", "GAZ"),
            ("GAZ ", "GAZ"),
            # HUILE
            ("HUILE", "HUILE"),
            ("Huile", "HUILE"),
            # Mélanges
            ("GAZ / HUILE", "GAZ_HUILE"),
            ("GAZ & HUILE", "GAZ_HUILE"),
            ("GAZ / COND", "GAZ_CONDENSAT"),
            ("CONDENSAT", "GAZ_CONDENSAT"),
            # États / arbitrages 0.4.1.3 §1.2
            ("En service", "EN_SERVICE"),
            ("positif", "POSITIF"),
            ("ABANDON", "ABANDON"),
            ("NA", "INCONNU"),
        ],
    )
    def test_chaque_graphie_de_la_table(self, brut, attendu):
        resultat = normaliser_statut(brut)
        assert resultat.valeur == attendu
        assert resultat.en_quarantaine is False
        assert resultat.source == brut  # valeur brute toujours conservée

    def test_robustesse_espacement_separateur(self):
        """« GAZ/HUILE » compact = « GAZ / HUILE » espacé : même graphie."""
        assert normaliser_statut("GAZ/HUILE").valeur == "GAZ_HUILE"

    def test_canoniques_complets(self):
        attendues = {
            "SEC",
            "GAZ",
            "HUILE",
            "GAZ_HUILE",
            "GAZ_CONDENSAT",
            "POSITIF",
            "EN_SERVICE",
            "ABANDON",
            "INCONNU",
        }
        assert set(STATUTS_CANONIQUES) == attendues


class TestQuarantaineEtR10:
    def test_graphie_inconnue_en_quarantaine(self):
        resultat = normaliser_statut("PETROLE")
        assert resultat.valeur is None
        assert resultat.en_quarantaine is True
        assert "PETROLE" in resultat.motif
        assert resultat.source == "PETROLE"

    @pytest.mark.parametrize("brut", [None, "", "   ", "\xa0"])
    def test_valeur_vide_reste_null_sans_quarantaine(self, brut):
        """R10 : inconnu reste NULL — une cellule vide n'est pas une
        anomalie."""
        resultat = normaliser_statut(brut)
        assert resultat.valeur is None
        assert resultat.en_quarantaine is False


@pytest.mark.skipif(
    not CHEMIN_REEL.exists(),
    reason="fichier Excel source absent de donnees/ (non versionné)",
)
class TestSurFichierReel:
    def test_zero_quarantaine_sur_les_trois_feuilles(self):
        """Tous les statuts renseignés du fichier réel sont couverts par
        la table validée (vérifié par la sonde 2.2.1.2)."""
        series = [
            lire_puits_chrono(CHEMIN_REEL).df["STATUT"],
            lire_puits_1956(CHEMIN_REEL).df["STATUT Résultats"],
            lire_puits_par_blocs(CHEMIN_REEL).df["STATUS"],
        ]
        en_quarantaine = [
            resultat.motif
            for serie in series
            for resultat in map(normaliser_statut, serie.dropna())
            if resultat.en_quarantaine
        ]
        assert en_quarantaine == []
