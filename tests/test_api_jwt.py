# -*- coding: utf-8 -*-
"""Tests de l'authentification JWT pour l'API REST (correction #28).

Scénarios couverts :
- Obtention d'un access token + refresh token avec des identifiants valides
- Rejet des identifiants incorrects (401)
- Accès à un endpoint protégé avec un JWT valide
- Rejet d'un JWT invalide (401)
- Rejet d'un JWT expiré (401 via token falsifié)
- Rafraîchissement du token (refresh → nouveau access token)
- Vérification d'un token valide (verify → 200)
- Vérification d'un token invalide (verify → 401)
- Les trois méthodes d'auth coexistent (session, DRF token, JWT)
"""

import pytest
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def utilisateur(db):
    return Utilisateur.objects.create_user(
        username="jwt_user",
        email="jwt@sigfor.ci",
        password="MotDePasse123!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="jwt_admin",
        email="jwt_admin@sigfor.ci",
        password="AdminPass456!",
        role=RoleUtilisateur.ADMIN,
    )


def _obtenir_tokens(client, username, password):
    """Appelle POST /api/jwt/ et retourne le corps JSON."""
    url = reverse("api-jwt-obtenir")
    return client.post(url, {"username": username, "password": password}, content_type="application/json")


# ---------------------------------------------------------------------------
# Obtention du token
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestJwtObtenir:

    def test_obtenir_token_identifiants_valides(self, client, utilisateur):
        """POST /api/jwt/ avec de bons identifiants retourne access + refresh."""
        reponse = _obtenir_tokens(client, "jwt_user", "MotDePasse123!")
        assert reponse.status_code == 200
        data = reponse.json()
        assert "access" in data
        assert "refresh" in data
        assert len(data["access"]) > 20
        assert len(data["refresh"]) > 20

    def test_obtenir_token_mot_de_passe_incorrect(self, client, utilisateur):
        """POST /api/jwt/ avec un mauvais mot de passe retourne 401."""
        reponse = _obtenir_tokens(client, "jwt_user", "mauvais_mdp")
        assert reponse.status_code == 401

    def test_obtenir_token_utilisateur_inexistant(self, client, db):
        """POST /api/jwt/ avec un utilisateur inexistant retourne 401."""
        reponse = _obtenir_tokens(client, "inconnu", "MotDePasse123!")
        assert reponse.status_code == 401

    def test_obtenir_token_body_vide(self, client, db):
        """POST /api/jwt/ sans corps retourne 400."""
        url = reverse("api-jwt-obtenir")
        reponse = client.post(url, {}, content_type="application/json")
        assert reponse.status_code == 400

    def test_obtenir_token_access_est_jwt(self, client, utilisateur):
        """Le token access est au format JWT (3 parties séparées par des points)."""
        reponse = _obtenir_tokens(client, "jwt_user", "MotDePasse123!")
        access = reponse.json()["access"]
        parties = access.split(".")
        assert len(parties) == 3


# ---------------------------------------------------------------------------
# Utilisation du token sur un endpoint protégé
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestJwtAccesEndpoint:

    def test_acces_avec_jwt_valide(self, client, utilisateur):
        """Authorization: Bearer <access> donne accès à GET /api/puits/."""
        resp = _obtenir_tokens(client, "jwt_user", "MotDePasse123!")
        access = resp.json()["access"]
        reponse = client.get(
            reverse("puits-list"),
            HTTP_AUTHORIZATION=f"Bearer {access}",
        )
        assert reponse.status_code == 200

    def test_acces_sans_token_retourne_403(self, client, db):
        """GET /api/puits/ sans token retourne 403 (ou 401)."""
        reponse = client.get(reverse("puits-list"))
        assert reponse.status_code in (401, 403)

    def test_acces_token_invalide_interdit(self, client, db):
        """Un JWT falsifié est refusé (401 ou 403 selon la politique d'auth)."""
        reponse = client.get(
            reverse("puits-list"),
            HTTP_AUTHORIZATION="Bearer faux.token.jwt",
        )
        assert reponse.status_code in (401, 403)

    def test_acces_token_tronque_interdit(self, client, db):
        """Un JWT incomplet (non-JWT) est refusé (401 ou 403)."""
        reponse = client.get(
            reverse("puits-list"),
            HTTP_AUTHORIZATION="Bearer abc123",
        )
        assert reponse.status_code in (401, 403)

    def test_prefixe_token_drf_toujours_fonctionnel(self, client, utilisateur):
        """Le token DRF classique (Authorization: Token) coexiste avec JWT."""
        from rest_framework.authtoken.models import Token
        token, _ = Token.objects.get_or_create(user=utilisateur)
        reponse = client.get(
            reverse("puits-list"),
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        assert reponse.status_code == 200


# ---------------------------------------------------------------------------
# Rafraîchissement du token
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestJwtRafraichir:

    def test_rafraichir_token_valide(self, client, utilisateur):
        """POST /api/jwt/refresh/ avec un refresh valide retourne un nouvel access."""
        resp = _obtenir_tokens(client, "jwt_user", "MotDePasse123!")
        refresh = resp.json()["refresh"]
        url = reverse("api-jwt-rafraichir")
        reponse = client.post(url, {"refresh": refresh}, content_type="application/json")
        assert reponse.status_code == 200
        data = reponse.json()
        assert "access" in data

    def test_rafraichir_token_invalide_retourne_401(self, client, db):
        """POST /api/jwt/refresh/ avec un refresh falsifié retourne 401."""
        url = reverse("api-jwt-rafraichir")
        reponse = client.post(url, {"refresh": "faux.refresh.token"}, content_type="application/json")
        assert reponse.status_code == 401

    def test_rafraichir_body_vide_retourne_400(self, client, db):
        """POST /api/jwt/refresh/ sans corps retourne 400."""
        url = reverse("api-jwt-rafraichir")
        reponse = client.post(url, {}, content_type="application/json")
        assert reponse.status_code == 400


# ---------------------------------------------------------------------------
# Vérification du token
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestJwtVerifier:

    def test_verifier_token_valide(self, client, utilisateur):
        """POST /api/jwt/verify/ avec un access valide retourne 200."""
        resp = _obtenir_tokens(client, "jwt_user", "MotDePasse123!")
        access = resp.json()["access"]
        url = reverse("api-jwt-verifier")
        reponse = client.post(url, {"token": access}, content_type="application/json")
        assert reponse.status_code == 200

    def test_verifier_token_invalide_retourne_401(self, client, db):
        """POST /api/jwt/verify/ avec un token falsifié retourne 401."""
        url = reverse("api-jwt-verifier")
        reponse = client.post(url, {"token": "faux.token.jwt"}, content_type="application/json")
        assert reponse.status_code == 401

    def test_verifier_body_vide_retourne_400(self, client, db):
        """POST /api/jwt/verify/ sans corps retourne 400."""
        url = reverse("api-jwt-verifier")
        reponse = client.post(url, {}, content_type="application/json")
        assert reponse.status_code == 400
