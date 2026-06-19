# -*- coding: utf-8 -*-
"""Tests de l'authentification à deux facteurs TOTP (correction #24)."""

import pyotp
import pytest
from django.urls import reverse

from apps.comptes.models import DisposifTOTP, RoleUtilisateur, Utilisateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="admin_2fa",
        email="admin_2fa@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire_user(db):
    return Utilisateur.objects.create_user(
        username="gest_2fa",
        email="gest_2fa@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur_user(db):
    return Utilisateur.objects.create_user(
        username="lecteur_2fa",
        email="lecteur_2fa@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def secret_totp():
    return pyotp.random_base32()


@pytest.fixture
def dispositif_actif(db, admin_user, secret_totp):
    """Dispositif TOTP actif pour admin_user."""
    d = DisposifTOTP.objects.create(
        utilisateur=admin_user,
        secret=secret_totp,
    )
    d.activer()
    return d


# ---------------------------------------------------------------------------
# Tests du modèle DisposifTOTP
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestDisposifTOTP:

    def test_creation_dispositif(self, admin_user, secret_totp):
        """Un dispositif peut être créé et lié à un utilisateur."""
        d = DisposifTOTP.objects.create(utilisateur=admin_user, secret=secret_totp)
        assert not d.est_active
        assert d.date_activation is None

    def test_activation(self, admin_user, secret_totp):
        """activer() passe est_active à True et renseigne date_activation."""
        d = DisposifTOTP.objects.create(utilisateur=admin_user, secret=secret_totp)
        d.activer()
        assert d.est_active
        assert d.date_activation is not None

    def test_verifier_code_valide(self, admin_user, secret_totp):
        """verifier_code() retourne True pour un code OTP valide."""
        d = DisposifTOTP(utilisateur=admin_user, secret=secret_totp)
        code_valide = pyotp.TOTP(secret_totp).now()
        assert d.verifier_code(code_valide)

    def test_verifier_code_invalide(self, admin_user, secret_totp):
        """verifier_code() retourne False pour un code incorrect."""
        d = DisposifTOTP(utilisateur=admin_user, secret=secret_totp)
        assert not d.verifier_code("000000")

    def test_unicite_par_utilisateur(self, admin_user, secret_totp):
        """Un seul dispositif par utilisateur (OneToOne)."""
        DisposifTOTP.objects.create(utilisateur=admin_user, secret=secret_totp)
        from django.db import IntegrityError
        with pytest.raises(IntegrityError):
            DisposifTOTP.objects.create(utilisateur=admin_user, secret=pyotp.random_base32())

    def test_necessite_2fa_admin(self, admin_user):
        """necessite_2fa() retourne True pour ADMIN."""
        assert admin_user.necessite_2fa()

    def test_necessite_2fa_gestionnaire(self, gestionnaire_user):
        """necessite_2fa() retourne True pour GESTIONNAIRE."""
        assert gestionnaire_user.necessite_2fa()

    def test_necessite_2fa_lecteur(self, lecteur_user):
        """necessite_2fa() retourne False pour LECTEUR."""
        assert not lecteur_user.necessite_2fa()


# ---------------------------------------------------------------------------
# Tests du middleware
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestMiddleware2FA:

    def test_lecteur_non_bloque(self, client, lecteur_user):
        """Un Lecteur accède aux pages sans être bloqué par la 2FA."""
        client.force_login(lecteur_user)
        response = client.get("/puits/accueil/", follow=False)
        # Pas de redirection vers 2fa/
        assert "/2fa/" not in response.get("Location", "")

    def test_admin_sans_dispositif_redirige_vers_setup(self, client, admin_user):
        """Un Admin sans dispositif 2FA est redirigé vers le setup."""
        client.force_login(admin_user)
        response = client.get("/puits/accueil/")
        assert response.status_code == 302
        assert "/2fa/setup/" in response["Location"]

    def test_admin_avec_dispositif_non_verifie_redirige_vers_verifier(
        self, client, admin_user, dispositif_actif
    ):
        """Un Admin avec dispositif actif mais session non vérifiée → verifier."""
        client.force_login(admin_user)
        response = client.get("/puits/accueil/")
        assert response.status_code == 302
        assert "/2fa/verifier/" in response["Location"]

    def test_admin_avec_session_verifiee_passe(self, client, admin_user, dispositif_actif):
        """Un Admin dont la session porte ``_2fa_verifie`` accède librement."""
        client.force_login(admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get("/puits/accueil/")
        # Ne redirige pas vers 2fa/
        assert "/2fa/" not in response.get("Location", "")

    def test_url_setup_non_bloquee(self, client, admin_user):
        """L'URL /comptes/2fa/setup/ n'est pas bloquée par le middleware."""
        client.force_login(admin_user)
        response = client.get("/comptes/2fa/setup/")
        # Doit afficher le formulaire (200), pas une redirection infinie
        assert response.status_code == 200

    def test_url_verifier_non_bloquee(self, client, admin_user, dispositif_actif):
        """L'URL /comptes/2fa/verifier/ n'est pas bloquée par le middleware."""
        client.force_login(admin_user)
        response = client.get("/comptes/2fa/verifier/")
        assert response.status_code == 200


# ---------------------------------------------------------------------------
# Tests des vues 2FA
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestVueSetup2FA:

    def test_get_affiche_qrcode(self, client, admin_user):
        """GET /2fa/setup/ affiche le template avec le QR code."""
        client.force_login(admin_user)
        response = client.get("/comptes/2fa/setup/")
        assert response.status_code == 200
        assert b"qr_b64" in response.content or b"QR" in response.content
        assert "comptes/2fa_setup.html" in [t.name for t in response.templates]

    def test_post_code_valide_active_dispositif(self, client, admin_user):
        """POST avec code valide active le dispositif et marque la session."""
        client.force_login(admin_user)
        # Charger le setup pour obtenir le secret en session
        client.get("/comptes/2fa/setup/")
        session = client.session
        secret = session.get("_2fa_secret_provisoire")
        assert secret is not None

        code = pyotp.TOTP(secret).now()
        response = client.post("/comptes/2fa/setup/", {"code_otp": code})
        assert response.status_code == 302

        dispositif = DisposifTOTP.objects.get(utilisateur=admin_user)
        assert dispositif.est_active

        # Session marquée comme vérifiée
        assert client.session.get("_2fa_verifie") is True

    def test_post_code_invalide_reaffiche_formulaire(self, client, admin_user):
        """POST avec code invalide reaffiche le formulaire avec erreur."""
        client.force_login(admin_user)
        client.get("/comptes/2fa/setup/")
        response = client.post("/comptes/2fa/setup/", {"code_otp": "000000"})
        assert response.status_code == 200
        assert not DisposifTOTP.objects.filter(utilisateur=admin_user, est_active=True).exists()


@pytest.mark.django_db
class TestVueVerifier2FA:

    def test_get_affiche_formulaire(self, client, admin_user, dispositif_actif):
        """GET /2fa/verifier/ affiche le formulaire de saisie."""
        client.force_login(admin_user)
        response = client.get("/comptes/2fa/verifier/")
        assert response.status_code == 200
        assert "comptes/2fa_verifier.html" in [t.name for t in response.templates]

    def test_post_code_valide_marque_session(self, client, admin_user, dispositif_actif):
        """POST avec code valide marque ``_2fa_verifie`` dans la session."""
        client.force_login(admin_user)
        code = pyotp.TOTP(dispositif_actif.secret).now()
        response = client.post("/comptes/2fa/verifier/", {"code_otp": code})
        assert response.status_code == 302
        assert client.session.get("_2fa_verifie") is True

    def test_post_code_invalide_pas_de_session(self, client, admin_user, dispositif_actif):
        """POST avec code invalide ne marque pas la session."""
        client.force_login(admin_user)
        response = client.post("/comptes/2fa/verifier/", {"code_otp": "000000"})
        assert response.status_code == 200
        assert not client.session.get("_2fa_verifie")

    def test_sans_dispositif_redirige_vers_setup(self, client, admin_user):
        """GET verifier sans dispositif renvoie vers le setup."""
        client.force_login(admin_user)
        response = client.get("/comptes/2fa/verifier/")
        assert response.status_code == 302
        assert "/2fa/setup/" in response["Location"]


@pytest.mark.django_db
class TestVueDesactiver2FA:

    def test_post_code_valide_desactive(self, client, admin_user, dispositif_actif):
        """POST avec code valide désactive le dispositif."""
        client.force_login(admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        code = pyotp.TOTP(dispositif_actif.secret).now()
        client.post("/comptes/2fa/desactiver/", {"code_otp": code})
        dispositif_actif.refresh_from_db()
        assert not dispositif_actif.est_active

    def test_post_code_invalide_ne_desactive_pas(self, client, admin_user, dispositif_actif):
        """POST avec code invalide ne désactive pas le dispositif."""
        client.force_login(admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        client.post("/comptes/2fa/desactiver/", {"code_otp": "000000"})
        dispositif_actif.refresh_from_db()
        assert dispositif_actif.est_active

    def test_get_redirige(self, client, admin_user, dispositif_actif):
        """GET sur /2fa/desactiver/ redirige (POST uniquement)."""
        client.force_login(admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get("/comptes/2fa/desactiver/")
        assert response.status_code == 302
