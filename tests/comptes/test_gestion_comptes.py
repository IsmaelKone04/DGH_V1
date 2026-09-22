# -*- coding: utf-8 -*-
"""Tests de la gestion des comptes utilisateurs (sous-tâche 3.1.2.1).

Couverture :
- liste_utilisateurs : accès Admin (200) ; Lecteur/Gestionnaire (403) ; non-auth (redirect)
- creer_utilisateur : création valide ; MDP trop faible ; MDP non confirmé ;
  username déjà pris ; refus Lecteur/Gestionnaire
- modifier_utilisateur : modification valide ; changement Admin→autre autorisé
  (≥ 2 admins restants) ; refusé (< 2 admins restants) ; refus Lecteur
- basculer_activation : désactivation non-admin ; désactivation bloquée (≤ 2 admins) ;
  activation d'un compte désactivé ; refus de désactiver son propre compte ; GET = redirect
- reinitialiser_mdp : réinitialisation valide ; MDP trop faible ; refus Lecteur
"""

import pytest

from tests.conftest import connecter
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password

from apps.comptes.models import RoleUtilisateur

Utilisateur = get_user_model()

MDP = "MotDePasse#2026"

URL_LISTE = "/comptes/admin/utilisateurs/"
URL_CREER = "/comptes/admin/utilisateurs/creer/"


def _url_modifier(pk):
    return f"/comptes/admin/utilisateurs/{pk}/modifier/"


def _url_activation(pk):
    return f"/comptes/admin/utilisateurs/{pk}/activation/"


def _url_reinit_mdp(pk):
    return f"/comptes/admin/utilisateurs/{pk}/reinitialiser-mdp/"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin1(db):
    return Utilisateur.objects.create_user(
        username="admin1", email="admin1@sigfor.ci", password=MDP, role=RoleUtilisateur.ADMIN
    )


@pytest.fixture
def admin2(db):
    return Utilisateur.objects.create_user(
        username="admin2", email="admin2@sigfor.ci", password=MDP, role=RoleUtilisateur.ADMIN
    )


@pytest.fixture
def admin3(db):
    return Utilisateur.objects.create_user(
        username="admin3", email="admin3@sigfor.ci", password=MDP, role=RoleUtilisateur.ADMIN
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest", email="gest@sigfor.ci", password=MDP, role=RoleUtilisateur.GESTIONNAIRE
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect", email="lect@sigfor.ci", password=MDP, role=RoleUtilisateur.LECTEUR
    )


# ---------------------------------------------------------------------------
# liste_utilisateurs
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestListeUtilisateurs:
    def test_admin_acces_ok(self, client, admin1):
        connecter(client, admin1)
        response = client.get(URL_LISTE)
        assert response.status_code == 200
        assert "utilisateurs" in response.context

    def test_lecteur_acces_refuse(self, client, lecteur):
        connecter(client, lecteur)
        response = client.get(URL_LISTE)
        assert response.status_code == 403

    def test_gestionnaire_acces_refuse(self, client, gestionnaire):
        connecter(client, gestionnaire)
        response = client.get(URL_LISTE)
        assert response.status_code == 403

    def test_non_authentifie_redirige(self, client):
        response = client.get(URL_LISTE)
        assert response.status_code == 302
        assert "connexion" in response.url


# ---------------------------------------------------------------------------
# creer_utilisateur
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCreerUtilisateur:
    def test_affiche_formulaire(self, client, admin1):
        connecter(client, admin1)
        response = client.get(URL_CREER)
        assert response.status_code == 200
        assert "formulaire" in response.context

    def test_creation_valide(self, client, admin1):
        connecter(client, admin1)
        response = client.post(
            URL_CREER,
            {
                "username": "nouveau",
                "email": "nouveau@sigfor.ci",
                "first_name": "Jean",
                "last_name": "Martin",
                "role": RoleUtilisateur.LECTEUR,
                "mot_de_passe": "MotPasse#9999",
                "confirmer_mdp": "MotPasse#9999",
            },
        )
        assert response.status_code == 302
        assert Utilisateur.objects.filter(username="nouveau").exists()

    def test_mdp_trop_court_rejete(self, client, admin1):
        connecter(client, admin1)
        response = client.post(
            URL_CREER,
            {
                "username": "x",
                "email": "x@sigfor.ci",
                "role": RoleUtilisateur.LECTEUR,
                "mot_de_passe": "court",
                "confirmer_mdp": "court",
            },
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors

    def test_mdp_non_confirme_rejete(self, client, admin1):
        connecter(client, admin1)
        response = client.post(
            URL_CREER,
            {
                "username": "x2",
                "email": "x2@sigfor.ci",
                "role": RoleUtilisateur.LECTEUR,
                "mot_de_passe": "MotPasse#9999",
                "confirmer_mdp": "AutreMotPasse#111",
            },
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors

    def test_username_deja_pris_rejete(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.post(
            URL_CREER,
            {
                "username": lecteur.username,
                "email": "autre@sigfor.ci",
                "role": RoleUtilisateur.LECTEUR,
                "mot_de_passe": "MotPasse#9999",
                "confirmer_mdp": "MotPasse#9999",
            },
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors

    def test_lecteur_acces_refuse(self, client, lecteur):
        connecter(client, lecteur)
        response = client.get(URL_CREER)
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# modifier_utilisateur
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestModifierUtilisateur:
    def test_affiche_formulaire(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.get(_url_modifier(lecteur.pk))
        assert response.status_code == 200
        assert "formulaire" in response.context
        assert "utilisateur_cible" in response.context

    def test_modification_nom_valide(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.post(
            _url_modifier(lecteur.pk),
            {
                "first_name": "Alice",
                "last_name": "Dupont",
                "email": lecteur.email,
                "role": RoleUtilisateur.LECTEUR,
            },
        )
        assert response.status_code == 302
        lecteur.refresh_from_db()
        assert lecteur.first_name == "Alice"

    def test_changement_role_admin_vers_autre_autorise_si_3_admins(
        self, client, admin1, admin2, admin3
    ):
        """Avec 3 admins actifs, on peut ramener admin3 → Gestionnaire (reste 2 admins)."""
        connecter(client, admin1)
        response = client.post(
            _url_modifier(admin3.pk),
            {
                "first_name": admin3.first_name,
                "last_name": admin3.last_name,
                "email": admin3.email,
                "role": RoleUtilisateur.GESTIONNAIRE,
            },
        )
        assert response.status_code == 302
        admin3.refresh_from_db()
        assert admin3.role == RoleUtilisateur.GESTIONNAIRE

    def test_changement_role_admin_vers_autre_refuse_si_2_admins(
        self, client, admin1, admin2
    ):
        """Avec exactement 2 admins actifs, changer l'un → Gestionnaire laisserait 1 admin → refusé."""
        connecter(client, admin1)
        response = client.post(
            _url_modifier(admin2.pk),
            {
                "first_name": admin2.first_name,
                "last_name": admin2.last_name,
                "email": admin2.email,
                "role": RoleUtilisateur.GESTIONNAIRE,
            },
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors
        admin2.refresh_from_db()
        assert admin2.role == RoleUtilisateur.ADMIN  # inchangé

    def test_lecteur_acces_refuse(self, client, lecteur, admin1):
        connecter(client, lecteur)
        response = client.get(_url_modifier(admin1.pk))
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# basculer_activation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestBasculerActivation:
    def test_desactivation_lecteur_ok(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.post(_url_activation(lecteur.pk))
        assert response.status_code == 302
        lecteur.refresh_from_db()
        assert not lecteur.is_active

    def test_activation_compte_desactive(self, client, admin1, lecteur):
        lecteur.is_active = False
        lecteur.save()
        connecter(client, admin1)
        response = client.post(_url_activation(lecteur.pk))
        assert response.status_code == 302
        lecteur.refresh_from_db()
        assert lecteur.is_active

    def test_refus_desactiver_son_propre_compte(self, client, admin1):
        connecter(client, admin1)
        response = client.post(_url_activation(admin1.pk))
        assert response.status_code == 302
        admin1.refresh_from_db()
        assert admin1.is_active  # inchangé

    def test_refus_desactiver_admin_si_2_admins_seulement(self, client, admin1, admin2):
        """Seulement 2 admins actifs : désactiver admin2 laisserait 1 → interdit."""
        connecter(client, admin1)
        response = client.post(_url_activation(admin2.pk))
        assert response.status_code == 302
        admin2.refresh_from_db()
        assert admin2.is_active  # inchangé (règle respectée)

    def test_desactivation_admin_ok_si_3_admins(self, client, admin1, admin2, admin3):
        """3 admins actifs : désactiver admin3 laisse 2 admins → autorisé."""
        connecter(client, admin1)
        response = client.post(_url_activation(admin3.pk))
        assert response.status_code == 302
        admin3.refresh_from_db()
        assert not admin3.is_active  # désactivé avec succès

    def test_get_redirige_sans_action(self, client, admin1, lecteur):
        """Un GET sur l'URL d'activation ne doit rien modifier."""
        connecter(client, admin1)
        response = client.get(_url_activation(lecteur.pk))
        assert response.status_code == 302
        lecteur.refresh_from_db()
        assert lecteur.is_active  # inchangé

    def test_lecteur_acces_refuse(self, client, lecteur, gestionnaire):
        connecter(client, lecteur)
        response = client.post(_url_activation(gestionnaire.pk))
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# reinitialiser_mdp
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestReinitialiserMDP:
    def test_affiche_formulaire(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.get(_url_reinit_mdp(lecteur.pk))
        assert response.status_code == 200
        assert "formulaire" in response.context

    def test_reinitialisation_valide(self, client, admin1, lecteur):
        nouveau = "NouveauMdp#8888"
        connecter(client, admin1)
        response = client.post(
            _url_reinit_mdp(lecteur.pk),
            {"new_password1": nouveau, "new_password2": nouveau},
        )
        assert response.status_code == 302
        lecteur.refresh_from_db()
        assert check_password(nouveau, lecteur.password)

    def test_mdp_trop_court_rejete(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.post(
            _url_reinit_mdp(lecteur.pk),
            {"new_password1": "court", "new_password2": "court"},
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors

    def test_mdp_non_confirme_rejete(self, client, admin1, lecteur):
        connecter(client, admin1)
        response = client.post(
            _url_reinit_mdp(lecteur.pk),
            {"new_password1": "NouveauMdp#8888", "new_password2": "Autre#9999"},
        )
        assert response.status_code == 200
        assert response.context["formulaire"].errors

    def test_lecteur_acces_refuse(self, client, lecteur, gestionnaire):
        connecter(client, lecteur)
        response = client.get(_url_reinit_mdp(gestionnaire.pk))
        assert response.status_code == 403
