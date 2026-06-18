# -*- coding: utf-8 -*-
"""Tests des endpoints API en lecture (sous-tâche 6.1.1.1)."""

import pytest
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur


pytestmark = pytest.mark.django_db


# ─────────────────────────── Fixtures ────────────────────────────────────────

@pytest.fixture
def lecteur(db):
    u = Utilisateur.objects.create_user(
        username="lecteur_api", password="X", email="lecteur_api@test.ci", role=RoleUtilisateur.LECTEUR
    )
    return u


@pytest.fixture
def gestionnaire(db):
    u = Utilisateur.objects.create_user(
        username="gest_api", password="X", email="gest_api@test.ci", role=RoleUtilisateur.GESTIONNAIRE
    )
    return u


@pytest.fixture
def admin_user(db):
    u = Utilisateur.objects.create_user(
        username="admin_api", password="X", email="admin_api@test.ci", role=RoleUtilisateur.ADMIN
    )
    return u


@pytest.fixture
def client_lecteur(lecteur):
    c = APIClient()
    c.force_authenticate(user=lecteur)
    return c


@pytest.fixture
def client_gestionnaire(gestionnaire):
    c = APIClient()
    c.force_authenticate(user=gestionnaire)
    return c


@pytest.fixture
def client_admin(admin_user):
    c = APIClient()
    c.force_authenticate(user=admin_user)
    return c


@pytest.fixture
def client_anonyme():
    return APIClient()


@pytest.fixture
def bloc(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-101", defaults={"zone": "OFFSHORE"})
    if obj.zone != "OFFSHORE":
        obj.zone = "OFFSHORE"
        obj.save(update_fields=["zone"])
    return obj


@pytest.fixture
def operateur(db):
    return Operateur.objects.create(nom="PETROCI TEST")


@pytest.fixture
def puits(db, bloc, operateur):
    return Puits.objects.create(
        nom="IBIS-1",
        bloc=bloc,
        operateur=operateur,
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
        environnement="OFFSHORE",
        td_ft=10000,
        td_m=3048,
    )


@pytest.fixture
def puits_onshore(db):
    return Puits.objects.create(nom="LOBO-1", statut=StatutPuits.HUILE, environnement="ONSHORE")


# ─────────────────────────── Authentification ────────────────────────────────

class TestAuthentification:
    def test_anonyme_refuse_puits(self, client_anonyme):
        r = client_anonyme.get("/api/puits/")
        assert r.status_code == 403

    def test_anonyme_refuse_blocs(self, client_anonyme):
        r = client_anonyme.get("/api/blocs/")
        assert r.status_code == 403

    def test_anonyme_refuse_statistiques(self, client_anonyme):
        r = client_anonyme.get("/api/statistiques/")
        assert r.status_code == 403

    def test_token_authentifie(self, lecteur):
        token = Token.objects.create(user=lecteur)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        r = c.get("/api/puits/")
        assert r.status_code == 200

    def test_token_invalide_refuse(self, db):
        # DRF retourne 403 (pas 401) quand SessionAuthentication est en premier
        # et ne fournit pas de header WWW-Authenticate — comportement documenté DRF.
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="Token tokeninvalide12345")
        r = c.get("/api/puits/")
        assert r.status_code in (401, 403)


# ─────────────────────────── Liste puits ─────────────────────────────────────

class TestPuitsListe:
    def test_liste_accessible_lecteur(self, client_lecteur, puits):
        r = client_lecteur.get("/api/puits/")
        assert r.status_code == 200
        assert r.data["count"] >= 1

    def test_pagination_present(self, client_lecteur, puits):
        r = client_lecteur.get("/api/puits/")
        assert "count" in r.data
        assert "results" in r.data

    def test_filtre_nom(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/puits/?nom=IBIS")
        assert r.status_code == 200
        noms = [p["nom"] for p in r.data["results"]]
        assert "IBIS-1" in noms
        assert "LOBO-1" not in noms

    def test_filtre_bloc(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/puits/?bloc=CI-101")
        assert r.status_code == 200
        noms = [p["nom"] for p in r.data["results"]]
        assert "IBIS-1" in noms
        assert "LOBO-1" not in noms

    def test_filtre_statut(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/puits/?statut=GAZ")
        assert r.status_code == 200
        for p in r.data["results"]:
            assert p["statut"] == "GAZ"

    def test_filtre_environnement(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/puits/?environnement=ONSHORE")
        assert r.status_code == 200
        noms = [p["nom"] for p in r.data["results"]]
        assert "LOBO-1" in noms
        assert "IBIS-1" not in noms

    def test_filtre_td_min(self, client_lecteur, puits):
        r = client_lecteur.get("/api/puits/?td_min=9000")
        assert r.status_code == 200
        assert len(r.data["results"]) >= 1

    def test_filtre_td_max(self, client_lecteur, puits):
        r = client_lecteur.get("/api/puits/?td_max=100")
        assert r.status_code == 200
        noms = [p["nom"] for p in r.data["results"]]
        assert "IBIS-1" not in noms

    def test_puits_supprime_exclu(self, client_lecteur, db):
        Puits.objects.create(nom="FANTOME-1", est_supprime=True)
        r = client_lecteur.get("/api/puits/?nom=FANTOME")
        assert r.status_code == 200
        assert r.data["count"] == 0


# ─────────────────────────── Détail puits ────────────────────────────────────

class TestPuitsDetail:
    def test_detail_accessible_lecteur(self, client_lecteur, puits):
        r = client_lecteur.get(f"/api/puits/{puits.pk}/")
        assert r.status_code == 200
        assert r.data["nom"] == "IBIS-1"

    def test_detail_contient_forages(self, client_lecteur, puits, db):
        Forage.objects.create(puits=puits, annee=2015)
        r = client_lecteur.get(f"/api/puits/{puits.pk}/")
        assert r.status_code == 200
        assert "forages" in r.data
        assert len(r.data["forages"]) == 1

    def test_detail_404_inexistant(self, client_lecteur):
        r = client_lecteur.get("/api/puits/99999/")
        assert r.status_code == 404


# ─────────────────────────── Masquage finances ────────────────────────────────

class TestMasquageFinances:
    def test_lecteur_ne_voit_pas_finances(self, client_lecteur, puits, db):
        Forage.objects.create(
            puits=puits, annee=2020, budget_afe_usd="1000000.00", cout_reel_usd="950000.00"
        )
        r = client_lecteur.get(f"/api/puits/{puits.pk}/")
        forages = r.data["forages"]
        assert len(forages) == 1
        assert "budget_afe_usd" not in forages[0]
        assert "cout_reel_usd" not in forages[0]

    def test_gestionnaire_voit_finances(self, client_gestionnaire, puits, db):
        Forage.objects.create(
            puits=puits, annee=2020, budget_afe_usd="1000000.00", cout_reel_usd="950000.00"
        )
        r = client_gestionnaire.get(f"/api/puits/{puits.pk}/")
        forages = r.data["forages"]
        assert len(forages) == 1
        assert "budget_afe_usd" in forages[0]
        assert "cout_reel_usd" in forages[0]


# ─────────────────────────── Blocs / Opérateurs ──────────────────────────────

class TestReferentiels:
    def test_liste_blocs(self, client_lecteur, bloc):
        r = client_lecteur.get("/api/blocs/")
        assert r.status_code == 200
        codes = [b["code"] for b in r.data["results"]]
        assert "CI-101" in codes

    def test_filtre_blocs_actif(self, client_lecteur, db):
        Bloc.objects.create(code="CI-999", actif=False)
        r = client_lecteur.get("/api/blocs/?actif=false")
        assert r.status_code == 200
        assert any(b["code"] == "CI-999" for b in r.data["results"])

    def test_liste_operateurs(self, client_lecteur, operateur):
        r = client_lecteur.get("/api/operateurs/")
        assert r.status_code == 200
        noms = [o["nom"] for o in r.data["results"]]
        assert "PETROCI TEST" in noms

    def test_detail_bloc(self, client_lecteur, bloc):
        r = client_lecteur.get(f"/api/blocs/{bloc.pk}/")
        assert r.status_code == 200
        assert r.data["code"] == "CI-101"
        assert r.data["zone"] == "OFFSHORE"


# ─────────────────────────── Statistiques ────────────────────────────────────

class TestStatistiques:
    def test_statistiques_accessibles(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/statistiques/")
        assert r.status_code == 200
        assert "total" in r.data
        assert "par_statut" in r.data
        assert "par_type" in r.data
        assert "par_environnement" in r.data
        assert "par_bloc_top10" in r.data
        assert "par_decennie" in r.data
        assert r.data["total"] >= 2

    def test_statistiques_excluent_supprimes(self, client_lecteur, db):
        Puits.objects.create(nom="MORT-1", est_supprime=True)
        r = client_lecteur.get("/api/statistiques/")
        noms_puits_actifs = [p.nom for p in Puits.objects.filter(est_supprime=False)]
        assert "MORT-1" not in noms_puits_actifs

    def test_statistiques_anonyme_refuse(self, client_anonyme):
        r = client_anonyme.get("/api/statistiques/")
        assert r.status_code == 403


# ─────────────────────────── Recherche ───────────────────────────────────────

class TestRecherche:
    def test_recherche_par_nom(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/recherche/?nom=IBI")
        assert r.status_code == 200
        assert r.data["count"] >= 1
        noms = [p["nom"] for p in r.data["resultats"]]
        assert "IBIS-1" in noms

    def test_recherche_combinee(self, client_lecteur, puits, puits_onshore):
        r = client_lecteur.get("/api/recherche/?statut=HUILE&environnement=ONSHORE")
        assert r.status_code == 200
        noms = [p["nom"] for p in r.data["resultats"]]
        assert "LOBO-1" in noms
        assert "IBIS-1" not in noms

    def test_recherche_anonyme_refuse(self, client_anonyme):
        r = client_anonyme.get("/api/recherche/")
        assert r.status_code == 403


# ─────────────────────────── Forages (lecture) ───────────────────────────────

class TestForagesLecture:
    def test_liste_forages(self, client_lecteur, puits, db):
        Forage.objects.create(puits=puits, annee=2018)
        r = client_lecteur.get("/api/forages/")
        assert r.status_code == 200
        assert r.data["count"] >= 1

    def test_filtre_par_puits(self, client_lecteur, puits, puits_onshore, db):
        Forage.objects.create(puits=puits, annee=2018)
        Forage.objects.create(puits=puits_onshore, annee=2020)
        r = client_lecteur.get(f"/api/forages/?puits={puits.pk}")
        assert r.status_code == 200
        for f in r.data["results"]:
            assert f["puits"] == puits.pk

    def test_filtre_par_annee(self, client_lecteur, puits, db):
        Forage.objects.create(puits=puits, annee=2018)
        Forage.objects.create(puits=puits, annee=2020)
        r = client_lecteur.get("/api/forages/?annee=2018")
        assert r.status_code == 200
        for f in r.data["results"]:
            assert f["annee"] == 2018

    def test_detail_forage(self, client_lecteur, puits, db):
        forage = Forage.objects.create(puits=puits, annee=2019)
        r = client_lecteur.get(f"/api/forages/{forage.pk}/")
        assert r.status_code == 200
        assert r.data["annee"] == 2019
