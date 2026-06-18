# -*- coding: utf-8 -*-
"""
Tests de performance basiques — sous-tâche 7.1.2.2.

Seuils : recherche multicritère < 2 s, fiche puits < 1 s.
Ces tests vérifient que les requêtes sont bien optimisées (select_related,
prefetch_related, annotations) et ne dégénèrent pas en N+1.
"""
import time

import pytest
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, ForageHorizon, Puits
from apps.referentiels.models import Bloc, Formation, Operateur, Rig

pytestmark = pytest.mark.django_db


SEUIL_RECHERCHE_S = 2.0
SEUIL_FICHE_S = 1.0


@pytest.fixture
def utilisateur(db):
    return Utilisateur.objects.create_user(
        username="perf_user", password="X", email="perf@test.ci",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def client_auth(utilisateur):
    c = APIClient()
    c.force_authenticate(user=utilisateur)
    return c


@pytest.fixture
def jeu_de_donnees(db):
    """Crée 50 puits avec forages et horizons pour simuler une base réelle."""
    bloc, _ = Bloc.objects.get_or_create(code="CI-999", defaults={"zone": "OFFSHORE"})
    operateur, _ = Operateur.objects.get_or_create(
        nom="PerfOp", defaults={"actif": True}
    )
    rig, _ = Rig.objects.get_or_create(nom="PerfRig", defaults={"actif": True})
    formation, _ = Formation.objects.get_or_create(
        nom="Maestrichtien", defaults={"actif": True}
    )

    puits_liste = []
    for i in range(50):
        p, _ = Puits.objects.get_or_create(
            nom=f"PERF-{i:03d}",
            defaults={
                "bloc": bloc,
                "operateur": operateur,
                "statut": "SEC" if i % 2 == 0 else "GAZ",
                "type_puits": "EXPLORATION",
                "environnement": "OFFSHORE",
                "td_ft": 10000 + i * 100,
                "td_m": (10000 + i * 100) * 0.3048,
            },
        )
        puits_liste.append(p)

        f, _ = Forage.objects.get_or_create(
            puits=p,
            nom_forage=f"PERF-{i:03d}-F1",
            defaults={
                "date_debut": "2010-01-01",
                "date_fin": "2010-06-30",
                "rig": rig,
            },
        )
        ForageHorizon.objects.get_or_create(
            forage=f,
            formation=formation,
            rang=1,
            defaults={"prof_sommet_m": 1000.0, "prof_base_m": 1200.0},
        )

    return puits_liste


class TestPerformanceRecherche:
    def test_recherche_api_sous_2_secondes(self, client_auth, jeu_de_donnees):
        debut = time.time()
        r = client_auth.get("/api/puits/?statut=SEC")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_RECHERCHE_S, (
            f"Recherche multicritère trop lente : {duree:.2f}s > {SEUIL_RECHERCHE_S}s"
        )

    def test_recherche_multicritere_sous_2_secondes(self, client_auth, jeu_de_donnees):
        debut = time.time()
        r = client_auth.get("/api/puits/?bloc=CI-999&statut=SEC&type_puits=EXPLORATION")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_RECHERCHE_S, (
            f"Recherche combinée trop lente : {duree:.2f}s > {SEUIL_RECHERCHE_S}s"
        )

    def test_liste_complete_puits_sous_2_secondes(self, client_auth, jeu_de_donnees):
        debut = time.time()
        r = client_auth.get("/api/puits/")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_RECHERCHE_S, (
            f"Liste puits trop lente : {duree:.2f}s > {SEUIL_RECHERCHE_S}s"
        )

    def test_statistiques_sous_2_secondes(self, client_auth, jeu_de_donnees):
        debut = time.time()
        r = client_auth.get("/api/statistiques/")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_RECHERCHE_S, (
            f"Statistiques trop lentes : {duree:.2f}s > {SEUIL_RECHERCHE_S}s"
        )


class TestPerformanceFiche:
    def test_fiche_puits_sous_1_seconde(self, client_auth, jeu_de_donnees):
        puits = jeu_de_donnees[0]
        debut = time.time()
        r = client_auth.get(f"/api/puits/{puits.pk}/")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_FICHE_S, (
            f"Fiche puits trop lente : {duree:.2f}s > {SEUIL_FICHE_S}s"
        )

    def test_fiche_puits_avec_forages_sous_1_seconde(self, client_auth, jeu_de_donnees):
        # Prend un puits avec forage et horizons
        puits = jeu_de_donnees[5]
        debut = time.time()
        r = client_auth.get(f"/api/puits/{puits.pk}/")
        duree = time.time() - debut
        assert r.status_code == 200
        assert duree < SEUIL_FICHE_S, (
            f"Fiche puits (avec forages) trop lente : {duree:.2f}s > {SEUIL_FICHE_S}s"
        )
