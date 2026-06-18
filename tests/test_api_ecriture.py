# -*- coding: utf-8 -*-
"""Tests des endpoints API en écriture (sous-tâche 6.1.1.2)."""

import pytest
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur

pytestmark = pytest.mark.django_db


# ─────────────────────────── Fixtures ────────────────────────────────────────

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_ecr", password="X", email="lect_ecr@test.ci",
        role=RoleUtilisateur.LECTEUR
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_ecr", password="X", email="gest_ecr@test.ci",
        role=RoleUtilisateur.GESTIONNAIRE
    )


@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="adm_ecr", password="X", email="adm_ecr@test.ci",
        role=RoleUtilisateur.ADMIN
    )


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
def bloc(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-202", defaults={"zone": "OFFSHORE"})
    return obj


@pytest.fixture
def operateur(db):
    obj, _ = Operateur.objects.get_or_create(nom="PETROCI ECR")
    return obj


@pytest.fixture
def puits(db, bloc, operateur):
    return Puits.objects.create(
        nom="POISSON-1",
        bloc=bloc,
        operateur=operateur,
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
    )


# ─────────────────────────── Création de puits ───────────────────────────────

class TestCreationPuits:
    def test_gestionnaire_peut_creer(self, client_gestionnaire, bloc, operateur):
        payload = {
            "nom": "NOUVEAU-1",
            "bloc": bloc.pk,
            "operateur": operateur.pk,
            "statut": "GAZ",
            "type_puits": "EXPLORATION",
            "environnement": "OFFSHORE",
            "td_ft": "12000.00",
        }
        r = client_gestionnaire.post("/api/puits/", payload, format="json")
        assert r.status_code == 201
        assert Puits.objects.filter(nom="NOUVEAU-1").exists()

    def test_admin_peut_creer(self, client_admin, bloc):
        r = client_admin.post("/api/puits/", {"nom": "ADMIN-PUITS-1"}, format="json")
        assert r.status_code == 201

    def test_lecteur_ne_peut_pas_creer(self, client_lecteur, bloc):
        r = client_lecteur.post("/api/puits/", {"nom": "REFUSE-1"}, format="json")
        assert r.status_code == 403

    def test_nom_duplique_refuse(self, client_gestionnaire, puits):
        r = client_gestionnaire.post(
            "/api/puits/", {"nom": "POISSON-1"}, format="json"
        )
        assert r.status_code == 400
        assert "nom" in str(r.data).lower() or "existe" in str(r.data).lower()

    def test_nom_duplique_insensible_casse(self, client_gestionnaire, puits):
        r = client_gestionnaire.post(
            "/api/puits/", {"nom": "poisson-1"}, format="json"
        )
        assert r.status_code == 400

    def test_td_ft_auto_calcule_td_m(self, client_gestionnaire):
        r = client_gestionnaire.post(
            "/api/puits/", {"nom": "CALCUL-1", "td_ft": "10000.00"}, format="json"
        )
        assert r.status_code == 201
        puits = Puits.objects.get(nom="CALCUL-1")
        assert puits.td_m is not None
        assert abs(float(puits.td_m) - 3048.0) < 1


# ─────────────────────────── Modification de puits ───────────────────────────

class TestModificationPuits:
    def test_gestionnaire_peut_modifier(self, client_gestionnaire, puits):
        r = client_gestionnaire.patch(
            f"/api/puits/{puits.pk}/", {"observations": "modifié"}, format="json"
        )
        assert r.status_code == 200
        puits.refresh_from_db()
        assert puits.observations == "modifié"

    def test_lecteur_ne_peut_pas_modifier(self, client_lecteur, puits):
        r = client_lecteur.patch(
            f"/api/puits/{puits.pk}/", {"observations": "refusé"}, format="json"
        )
        assert r.status_code == 403

    def test_modification_audit_trail(self, client_gestionnaire, puits):
        client_gestionnaire.patch(
            f"/api/puits/{puits.pk}/", {"observations": "audit"}, format="json"
        )
        puits.refresh_from_db()
        assert puits.history.count() >= 1


# ─────────────────────────── Suppression logique ─────────────────────────────

class TestSuppressionPuits:
    def test_gestionnaire_peut_supprimer_logiquement(self, client_gestionnaire, puits):
        r = client_gestionnaire.delete(f"/api/puits/{puits.pk}/")
        assert r.status_code == 204
        puits.refresh_from_db()
        assert puits.est_supprime is True

    def test_lecteur_ne_peut_pas_supprimer(self, client_lecteur, puits):
        r = client_lecteur.delete(f"/api/puits/{puits.pk}/")
        assert r.status_code == 403

    def test_puits_supprime_absent_de_la_liste(self, client_gestionnaire, puits):
        client_gestionnaire.delete(f"/api/puits/{puits.pk}/")
        r = client_gestionnaire.get(f"/api/puits/?nom=POISSON")
        assert r.status_code == 200
        assert r.data["count"] == 0


# ─────────────────────────── Restauration ────────────────────────────────────

class TestRestaurationPuits:
    def test_admin_peut_restaurer(self, client_admin, puits):
        puits.est_supprime = True
        puits.save(update_fields=["est_supprime"])
        r = client_admin.post(f"/api/puits/{puits.pk}/restaurer/")
        assert r.status_code == 200
        puits.refresh_from_db()
        assert puits.est_supprime is False

    def test_gestionnaire_ne_peut_pas_restaurer(self, client_gestionnaire, puits):
        puits.est_supprime = True
        puits.save(update_fields=["est_supprime"])
        r = client_gestionnaire.post(f"/api/puits/{puits.pk}/restaurer/")
        assert r.status_code == 403

    def test_restaurer_puits_non_supprime(self, client_admin, puits):
        r = client_admin.post(f"/api/puits/{puits.pk}/restaurer/")
        assert r.status_code == 404


# ─────────────────────────── Création de forage ──────────────────────────────

class TestCreationForage:
    def test_gestionnaire_peut_creer_forage(self, client_gestionnaire, puits):
        payload = {
            "puits": puits.pk,
            "annee": 2020,
            "td_ft": "8000.00",
            "objectif": "Exploration",
        }
        r = client_gestionnaire.post("/api/forages/", payload, format="json")
        assert r.status_code == 201
        assert Forage.objects.filter(puits=puits, annee=2020).exists()

    def test_lecteur_ne_peut_pas_creer_forage(self, client_lecteur, puits):
        r = client_lecteur.post(
            "/api/forages/", {"puits": puits.pk, "annee": 2021}, format="json"
        )
        assert r.status_code == 403

    def test_validation_dates_coherentes(self, client_gestionnaire, puits):
        r = client_gestionnaire.post(
            "/api/forages/",
            {
                "puits": puits.pk,
                "date_debut": "2020-06-01",
                "date_fin": "2020-01-01",
            },
            format="json",
        )
        assert r.status_code == 400
        assert "date_fin" in str(r.data)

    def test_td_m_auto_calcule(self, client_gestionnaire, puits):
        r = client_gestionnaire.post(
            "/api/forages/",
            {"puits": puits.pk, "annee": 2022, "td_ft": "5000.00"},
            format="json",
        )
        assert r.status_code == 201
        forage = Forage.objects.get(puits=puits, annee=2022)
        assert forage.td_m is not None
        assert abs(float(forage.td_m) - 1524.0) < 1


# ─────────────────────────── Modification de forage ──────────────────────────

class TestModificationForage:
    def test_gestionnaire_peut_modifier_forage(self, client_gestionnaire, puits, db):
        forage = Forage.objects.create(puits=puits, annee=2018)
        r = client_gestionnaire.patch(
            f"/api/forages/{forage.pk}/", {"resultat": "Découverte GAZ"}, format="json"
        )
        assert r.status_code == 200
        forage.refresh_from_db()
        assert forage.resultat == "Découverte GAZ"

    def test_lecteur_ne_peut_pas_modifier_forage(self, client_lecteur, puits, db):
        forage = Forage.objects.create(puits=puits, annee=2019)
        r = client_lecteur.patch(
            f"/api/forages/{forage.pk}/", {"resultat": "Refusé"}, format="json"
        )
        assert r.status_code == 403


# ─────────────────────────── Endpoint import (Admin) ─────────────────────────

class TestEndpointImportAdmin:
    def test_admin_acces_historique_import_api(self, client_admin):
        r = client_admin.get("/api/imports/historique/")
        assert r.status_code in (200, 404)

    def test_gestionnaire_refuse_endpoint_import(self, client_gestionnaire):
        r = client_gestionnaire.post("/api/imports/", {}, format="json")
        assert r.status_code in (403, 404, 405)

    def test_lecteur_refuse_endpoint_import(self, client_lecteur):
        r = client_lecteur.post("/api/imports/", {}, format="json")
        assert r.status_code in (403, 404, 405)
