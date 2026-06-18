# -*- coding: utf-8 -*-
"""Tests du schéma OpenAPI et de l'UI Swagger (sous-tâche 6.1.2)."""

import pytest
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur

pytestmark = pytest.mark.django_db


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_sw", password="X", email="lecteur_sw@test.ci",
        role=RoleUtilisateur.LECTEUR
    )


@pytest.fixture
def client_auth(lecteur):
    c = APIClient()
    c.force_authenticate(user=lecteur)
    return c


@pytest.fixture
def client_anon():
    return APIClient()


class TestSchemaOpenAPI:
    def test_schema_accessible_authentifie(self, client_auth):
        r = client_auth.get("/api/schema/")
        assert r.status_code == 200

    def test_schema_json_valide(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        assert r.status_code == 200
        data = r.json()
        assert data["openapi"].startswith("3.")
        assert data["info"]["title"] == "API SIGFOR"
        assert data["info"]["version"] == "1.0.0"

    def test_schema_contient_endpoints_puits(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/puits/" in paths
        assert "/api/puits/{id}/" in paths

    def test_schema_contient_endpoints_forages(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/forages/" in paths

    def test_schema_contient_referentiels(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/blocs/" in paths
        assert "/api/operateurs/" in paths

    def test_schema_contient_statistiques(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/statistiques/" in paths

    def test_schema_contient_recherche(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/recherche/" in paths

    def test_schema_contient_endpoint_token(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/token/" in paths

    def test_schema_endpoint_restaurer_present(self, client_auth):
        r = client_auth.get("/api/schema/?format=json")
        paths = r.json()["paths"]
        assert "/api/puits/{id}/restaurer/" in paths


class TestSwaggerUI:
    def test_swagger_ui_accessible_authentifie(self, client_auth):
        r = client_auth.get("/api/docs/")
        assert r.status_code == 200

    def test_swagger_ui_contient_titre(self, client_auth):
        r = client_auth.get("/api/docs/")
        assert b"SIGFOR" in r.content or b"swagger" in r.content.lower()
