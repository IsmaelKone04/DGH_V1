# -*- coding: utf-8 -*-
"""Tests des écrans d'authentification et des permissions par rôle (3.1.1.2).

Couverture :
- ConnexionView : succès, échec, verrouillage après 5 essais (django-axes)
- DeconnexionView : POST → redirect, session invalidée
- ChangerMotDePasseView : accès non authentifié → redirect login ; succès ;
  mot de passe trop faible → rejet
- Décorateur permission_requise : non authentifié → redirect ; chaque rôle
  testé sur les actions interdites (PermissionDenied) et autorisées (200)
- Configuration session : SESSION_COOKIE_AGE et SESSION_SAVE_EVERY_REQUEST
"""

import pytest

from tests.conftest import connecter
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory

from apps.comptes.decorators import permission_requise
from apps.comptes.models import RoleUtilisateur

Utilisateur = get_user_model()
MDP = "MotDePasse#2026"
URL_CONNEXION = "/comptes/connexion/"
URL_DECONNEXION = "/comptes/deconnexion/"
URL_CHANGER_MDP = "/comptes/changer-mot-de-passe/"


# ---------------------------------------------------------------------------
# Connexion
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestConnexionView:
    def test_affiche_le_formulaire(self, client):
        response = client.get(URL_CONNEXION)
        assert response.status_code == 200
        assert "form" in response.context

    def test_connexion_valide_redirige(self, client, lecteur):
        response = client.post(
            URL_CONNEXION,
            {"username": "lecteur", "password": MDP},
        )
        # Après connexion : redirect (302) sans suivre la redirection
        assert response.status_code == 302
        # Vérifier que l'utilisateur est authentifié sur la requête
        assert client.session.get("_auth_user_id")

    def test_connexion_invalide_affiche_erreur(self, client, lecteur):
        response = client.post(
            URL_CONNEXION,
            {"username": "lecteur", "password": "mauvais"},
        )
        assert response.status_code == 200
        assert response.context["form"].errors

    def test_connexion_redirige_si_deja_authentifie(self, client, lecteur):
        connecter(client, lecteur)
        response = client.get(URL_CONNEXION)
        # redirect_authenticated_user = True
        assert response.status_code == 302

    def test_verrouillage_apres_5_echecs(self, client, db):
        """Après 5 échecs, axes bloque même le bon mot de passe (→ 403)."""
        Utilisateur.objects.create_user(
            username="cible_lock",
            email="cible_lock@sigfor.ci",
            password=MDP,
            role=RoleUtilisateur.LECTEUR,
        )
        donnees_faux = {"username": "cible_lock", "password": "mauvais_mdp"}
        for _ in range(5):
            client.post(URL_CONNEXION, donnees_faux)

        # Tentative avec le bon MDP : axes bloque → 429 (Too Many Requests)
        response = client.post(
            URL_CONNEXION,
            {"username": "cible_lock", "password": MDP},
        )
        assert response.status_code == 429


# ---------------------------------------------------------------------------
# Déconnexion
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDeconnexionView:
    def test_deconnexion_post_redirige(self, client, lecteur):
        connecter(client, lecteur)
        response = client.post(URL_DECONNEXION)
        assert response.status_code == 302
        assert not response.wsgi_request.user.is_authenticated

    def test_session_invalide_apres_deconnexion(self, client, lecteur):
        connecter(client, lecteur)
        client.post(URL_DECONNEXION)
        # La page de connexion doit être accessible sans redirection
        response = client.get(URL_CONNEXION)
        assert response.status_code == 200

    def test_deconnexion_get_refusee(self, client, lecteur):
        """Django 5.2 : LogoutView n'accepte pas GET → 405 Method Not Allowed."""
        connecter(client, lecteur)
        response = client.get(URL_DECONNEXION)
        assert response.status_code == 405


# ---------------------------------------------------------------------------
# Changement de mot de passe
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestChangerMotDePasseView:
    def test_non_authentifie_redirige_vers_connexion(self, client):
        response = client.get(URL_CHANGER_MDP)
        assert response.status_code == 302
        assert "connexion" in response.url

    def test_affiche_formulaire_si_authentifie(self, client, lecteur):
        connecter(client, lecteur)
        response = client.get(URL_CHANGER_MDP)
        assert response.status_code == 200
        assert "form" in response.context

    def test_changement_valide_redirige(self, client, lecteur):
        connecter(client, lecteur)
        nouveau_mdp = "NouveauMdp#9876"
        response = client.post(
            URL_CHANGER_MDP,
            {
                "old_password": MDP,
                "new_password1": nouveau_mdp,
                "new_password2": nouveau_mdp,
            },
        )
        assert response.status_code == 302
        assert "changement-reussi" in response.url

    def test_mauvais_ancien_mdp_rejete(self, client, lecteur):
        connecter(client, lecteur)
        response = client.post(
            URL_CHANGER_MDP,
            {
                "old_password": "mauvais",
                "new_password1": "NouveauMdp#9876",
                "new_password2": "NouveauMdp#9876",
            },
        )
        assert response.status_code == 200
        assert response.context["form"].errors

    def test_mdp_trop_court_rejete(self, client, lecteur):
        connecter(client, lecteur)
        response = client.post(
            URL_CHANGER_MDP,
            {
                "old_password": MDP,
                "new_password1": "court",
                "new_password2": "court",
            },
        )
        assert response.status_code == 200
        assert response.context["form"].errors


# ---------------------------------------------------------------------------
# Décorateur permission_requise
# ---------------------------------------------------------------------------


def _vue_ok(request):
    return HttpResponse("ok", status=200)


@pytest.mark.django_db
class TestDecorateurPermissionRequise:
    def test_non_authentifie_redirige(self):
        rf = RequestFactory()
        request = rf.get("/")
        request.user = AnonymousUser()
        vue = permission_requise("puits.view_puits")(_vue_ok)
        response = vue(request)
        assert response.status_code == 302
        assert "connexion" in response.url

    @pytest.mark.parametrize(
        ("role", "permission", "interdit"),
        [
            # Lecteur : peut uniquement consulter
            (RoleUtilisateur.LECTEUR, "puits.add_puits", True),
            (RoleUtilisateur.LECTEUR, "puits.change_puits", True),
            (RoleUtilisateur.LECTEUR, "puits.delete_puits", True),
            (RoleUtilisateur.LECTEUR, "comptes.peut_importer", True),
            (RoleUtilisateur.LECTEUR, "puits.view_puits", False),  # autorise
            # Gestionnaire : pas de suppression ni d'import ni de comptes
            (RoleUtilisateur.GESTIONNAIRE, "puits.delete_puits", True),
            (RoleUtilisateur.GESTIONNAIRE, "comptes.peut_importer", True),
            (RoleUtilisateur.GESTIONNAIRE, "comptes.change_utilisateur", True),
            (RoleUtilisateur.GESTIONNAIRE, "puits.add_puits", False),  # autorise
            (RoleUtilisateur.GESTIONNAIRE, "referentiels.change_bloc", False),  # autorise
            # Admin : tout le perimetre
            (RoleUtilisateur.ADMIN, "puits.delete_puits", False),  # autorise
            (RoleUtilisateur.ADMIN, "comptes.peut_importer", False),  # autorise
            (RoleUtilisateur.ADMIN, "comptes.change_utilisateur", False),  # autorise
        ],
    )
    def test_permission_par_role(self, role, permission, interdit):
        rf = RequestFactory()
        request = rf.get("/")
        utilisateur = Utilisateur.objects.create_user(
            username=f"t_{role}_{permission.replace('.', '_')}",
            email=f"t_{role}@sigfor.ci",
            password="x",
            role=role,
        )
        # Recharger pour vider le cache has_perm
        request.user = Utilisateur.objects.get(pk=utilisateur.pk)
        vue = permission_requise(permission)(_vue_ok)

        if interdit:
            with pytest.raises(PermissionDenied):
                vue(request)
        else:
            response = vue(request)
            assert response.status_code == 200


# ---------------------------------------------------------------------------
# Configuration session
# ---------------------------------------------------------------------------


def test_session_cookie_age(settings):
    """SESSION_COOKIE_AGE doit être exactement 3600 (60 min)."""
    assert settings.SESSION_COOKIE_AGE == 3600


def test_session_save_every_request(settings):
    """SESSION_SAVE_EVERY_REQUEST doit être True (renouvellement à chaque requête)."""
    assert settings.SESSION_SAVE_EVERY_REQUEST is True
