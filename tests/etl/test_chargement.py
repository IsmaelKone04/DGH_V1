# -*- coding: utf-8 -*-
"""Tests du chargement transactionnel (sous-tâche 2.3.1.1).

Chargement du fichier réel complet dans la base PostgreSQL de test :
compteurs, intégrité des FK, idempotence (ré-exécution = 0 création),
rollback total en cas d'erreur, gardes des contraintes du modèle.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from apps.puits.models import Forage, ForageHorizon, Puits
from apps.referentiels.models import Bloc, Formation, Operateur, Rig
from etl.chargement import _decimal, charger
from etl.transformation import transformer

CHEMIN_REEL = Path(
    r"D:\SIGFOR\donnees\Base de données actualisée forages réalisés_2025 - VF(1).xlsx"
)


@pytest.fixture(scope="module")
def transformation():
    """Le pipeline est pur : une seule exécution pour tout le module."""
    return transformer(CHEMIN_REEL)


class TestConversionDecimale:
    def test_quantification(self):
        assert _decimal(1078.0776, 2) == Decimal("1078.08")
        assert _decimal(4.391033, 6) == Decimal("4.391033")
        assert _decimal(None, 2) is None


@pytest.mark.django_db
class TestChargementReel:
    def test_chargement_complet(self, transformation):
        # La data migration 1.3 précharge déjà les référentiels issus de
        # la Phase 0.4 : les blocs du pipeline existent tous déjà.
        blocs_avant = Bloc.objects.count()
        resultat = charger(transformation)
        assert resultat.referentiels["blocs"] == {
            "charges": 36,
            "crees": 0,
            "existants": 36,
        }
        assert Bloc.objects.count() == blocs_avant  # aucun doublon créé
        assert Operateur.objects.count() >= 27
        assert Rig.objects.count() >= 27
        assert Formation.objects.count() >= 60
        # Puits : 370 entités du pipeline, toutes créées.
        assert resultat.puits_crees == 370
        assert resultat.puits_mis_a_jour == 0
        assert Puits.objects.count() == 370
        # Forages et horizons (296 depuis 1956 + forages additionnels Doc 2011).
        assert resultat.forages_crees >= 296
        assert Forage.objects.count() >= 296
        assert ForageHorizon.objects.count() == resultat.horizons_crees

    def test_vitre_2_en_base(self, transformation):
        charger(transformation)
        puits = Puits.objects.get(nom="VITRE-2")
        assert puits.statut == "SEC"
        assert puits.type_puits == "EXPLORATION"
        assert puits.bloc.code == "CI-520"
        assert puits.environnement == "ONSHORE"
        assert puits.profondeur_eau_m is None  # Onshore : jamais de 0 inventé
        assert puits.td_ft == Decimal("3537.00")
        assert puits.td_m == Decimal("1078.08")  # recalculé R6
        assert str(puits.date_fin_forage) == "1957-11-29"
        assert puits.valeur_source["cle_r1"] == "VITRE2"
        assert puits.valeur_source["dans_pivot"] is True

    def test_td_zero_garde_par_la_contrainte(self, transformation):
        """Les TD à 0 du fichier violeraient ck_puits_td_ft_positif :
        NULL chargé + entrée de quarantaine CHARGEMENT."""
        resultat = charger(transformation)
        assert resultat.quarantaine_chargement > 0
        entrees = [
            e
            for e in transformation.quarantaine.entrees
            if e.regle == "CHARGEMENT" and e.colonne == "td_ft"
        ]
        assert entrees
        assert all("nulle ou négative" in e.motif for e in entrees)
        # aucun TD nul ou négatif n'est entré en base
        assert not Puits.objects.filter(td_ft__lte=0).exists()

    def test_horizons_relies(self, transformation):
        """Les horizons « Santonien/Conacien » (lignes 12 et 15 de Doc
        2011, rang 4 dans leur cellule) sont reliés à leur forage."""
        charger(transformation)
        horizons = ForageHorizon.objects.filter(formation__nom="Santonien/Conacien")
        assert horizons.count() == 2
        assert {h.rang for h in horizons} == {4}
        for horizon in horizons.select_related("forage__puits"):
            assert horizon.forage.puits.nom

    def test_forage_observations_horizons_en_clair(self, transformation):
        """Les segments R8 non parsables sont conservés en clair dans
        Forage.observations."""
        charger(transformation)
        assert Forage.objects.filter(
            observations__contains="Horizons non parsés (R8)"
        ).exists()

    def test_idempotence_re_execution(self, transformation):
        """Second chargement du même fichier : 0 puits créé, 370
        inchangés, forages remplacés à l'identique, référentiels
        existants réutilisés."""
        charger(transformation)
        second = charger(transformer(CHEMIN_REEL))
        assert second.puits_crees == 0
        assert second.puits_mis_a_jour == 0
        assert second.puits_inchanges == 370
        assert second.referentiels["blocs"] == {
            "charges": 36,
            "crees": 0,
            "existants": 36,
        }
        assert second.forages_supprimes >= 296  # remplacement (forages + horizons)
        assert Puits.objects.count() == 370
        assert Forage.objects.count() >= 296
        assert ForageHorizon.objects.count() == second.horizons_crees

    def test_upsert_corrige_une_derive(self, transformation):
        """Un puits modifié en base (dérive) est remis en conformité
        avec la source au rechargement : compté « mis à jour », pas
        recréé (clé d'upsert = nom normalisé R1)."""
        charger(transformation)
        puits = Puits.objects.get(nom="VITRE-2")
        puits.statut = "GAZ"
        puits.td_ft = None
        puits.save()
        second = charger(transformer(CHEMIN_REEL))
        assert second.puits_crees == 0
        assert second.puits_mis_a_jour == 1
        assert second.puits_inchanges == 369
        puits.refresh_from_db()
        assert puits.statut == "SEC"
        assert puits.td_ft == Decimal("3537.00")
        assert Puits.objects.count() == 370

    def test_rollback_total_en_cas_derreur(self, transformation, monkeypatch):
        """La transaction est unique : une erreur pendant les forages
        annule aussi les référentiels et les puits déjà insérés."""
        import etl.chargement as module

        def echec(*args, **kwargs):
            raise RuntimeError("panne simulée pendant le chargement des forages")

        blocs_avant = Bloc.objects.count()  # préchargés par la migration 1.3
        operateurs_avant = Operateur.objects.count()
        monkeypatch.setattr(module, "_charger_forages", echec)
        with pytest.raises(RuntimeError):
            charger(transformation)
        assert Puits.objects.count() == 0
        assert Bloc.objects.count() == blocs_avant
        assert Operateur.objects.count() == operateurs_avant
        assert Forage.objects.count() == 0
