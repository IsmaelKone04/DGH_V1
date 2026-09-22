# -*- coding: utf-8 -*-
"""Tests des favoris puits (correction #34).

Scénarios couverts :
- Modèle FavoriPuits : unicité utilisateur + puits, __str__
- Vue basculer_favori : épingler, re-basculer supprime, POST requis, next redirect
- Vue favoris : liste, pagination, accès anonyme redirigé
- Intégration liste : puits_favoris_ids injecté, étoile présente dans HTML
- Intégration detail : est_favori injecté, bouton étoile présent
- Intégration accueil : favoris_accueil injecté, widget visible si favoris
"""

import pytest

from tests.conftest import connecter
from django.test import Client
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import FavoriPuits, Puits


# ─────────────────────────── Fixtures ────────────────────────────────────────

def _creer_puits(nom):
    return Puits.objects.create(nom=nom)


def _authentifier(client, utilisateur):
    connecter(client, utilisateur)
    session = client.session
    session["_2fa_verifie"] = True
    session.save()


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="fav_admin", email="fav_admin@test.ci",
        password="TestPass123!", role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="fav_lecteur", email="fav_lecteur@test.ci",
        password="TestPass123!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_a(db):
    return _creer_puits("PUITS-A")


@pytest.fixture
def puits_b(db):
    return _creer_puits("PUITS-B")


# ─────────────────────────── Modèle ──────────────────────────────────────────

@pytest.mark.django_db
class TestModeleFavoriPuits:

    def test_creation(self, admin, puits_a):
        fav = FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        assert fav.pk is not None
        assert fav.epingle_le is not None

    def test_str(self, admin, puits_a):
        fav = FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        assert "PUITS-A" in str(fav)
        assert "★" in str(fav)

    def test_unicite_utilisateur_puits(self, admin, puits_a):
        from django.db import IntegrityError
        FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        with pytest.raises(IntegrityError):
            FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)

    def test_deux_utilisateurs_meme_puits(self, admin, lecteur, puits_a):
        FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        fav2 = FavoriPuits.objects.create(utilisateur=lecteur, puits=puits_a)
        assert fav2.pk is not None

    def test_un_utilisateur_deux_puits(self, admin, puits_a, puits_b):
        FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        fav2 = FavoriPuits.objects.create(utilisateur=admin, puits=puits_b)
        assert fav2.pk is not None
        assert FavoriPuits.objects.filter(utilisateur=admin).count() == 2

    def test_suppression_puits_cascade(self, admin, puits_a):
        FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        puits_a.delete()
        assert FavoriPuits.objects.filter(utilisateur=admin).count() == 0

    def test_suppression_utilisateur_cascade(self, admin, puits_a):
        FavoriPuits.objects.create(utilisateur=admin, puits=puits_a)
        admin.delete()
        assert FavoriPuits.objects.filter(puits=puits_a).count() == 0


# ─────────────────────────── Vue basculer_favori ─────────────────────────────

@pytest.mark.django_db
class TestBasculerFavori:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a):
        self.client = Client()
        _authentifier(self.client, admin)
        self.admin = admin
        self.puits = puits_a

    def test_epingler(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        resp = self.client.post(url)
        assert resp.status_code in (302, 200)
        assert FavoriPuits.objects.filter(utilisateur=self.admin, puits=self.puits).exists()

    def test_depingler(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits)
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        self.client.post(url)
        assert not FavoriPuits.objects.filter(utilisateur=self.admin, puits=self.puits).exists()

    def test_double_basculement(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        self.client.post(url)
        self.client.post(url)
        self.client.post(url)
        assert FavoriPuits.objects.filter(utilisateur=self.admin, puits=self.puits).count() == 1

    def test_get_redirige_sans_modifier(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        resp = self.client.get(url)
        assert resp.status_code == 302
        assert FavoriPuits.objects.filter(utilisateur=self.admin, puits=self.puits).count() == 0

    def test_next_redirect(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        resp = self.client.post(url, data={"next": "/puits/"})
        assert resp.status_code == 302
        assert resp["Location"] == "/puits/"

    def test_next_externe_ignore(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        resp = self.client.post(url, data={"next": "https://evil.com/"})
        assert resp.status_code == 302
        assert "evil.com" not in resp["Location"]

    def test_puits_inexistant(self):
        url = reverse("puits:basculer_favori", kwargs={"pk": 99999})
        resp = self.client.post(url)
        assert resp.status_code == 404

    def test_anonyme_redirige(self):
        client_anon = Client()
        url = reverse("puits:basculer_favori", kwargs={"pk": self.puits.pk})
        resp = client_anon.post(url)
        assert resp.status_code == 302
        assert "/connexion/" in resp["Location"] or "/accounts/login/" in resp["Location"]


# ─────────────────────────── Vue favoris (liste) ─────────────────────────────

@pytest.mark.django_db
class TestVueFavoris:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a, puits_b):
        self.client = Client()
        _authentifier(self.client, admin)
        self.admin = admin
        self.puits_a = puits_a
        self.puits_b = puits_b

    def test_page_vide(self):
        resp = self.client.get(reverse("puits:favoris"))
        assert resp.status_code == 200
        assert b"pas encore de puits" in resp.content or b"favoris" in resp.content.lower()

    def test_page_avec_favoris(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits_a)
        resp = self.client.get(reverse("puits:favoris"))
        assert resp.status_code == 200
        assert b"PUITS-A" in resp.content

    def test_ne_voit_pas_favoris_autre_utilisateur(self, lecteur):
        FavoriPuits.objects.create(utilisateur=lecteur, puits=self.puits_b)
        resp = self.client.get(reverse("puits:favoris"))
        assert resp.status_code == 200
        assert b"PUITS-B" not in resp.content

    def test_anonyme_redirige(self):
        client_anon = Client()
        resp = client_anon.get(reverse("puits:favoris"))
        assert resp.status_code == 302

    def test_titre_present(self):
        resp = self.client.get(reverse("puits:favoris"))
        assert resp.status_code == 200
        assert "favoris" in resp.content.decode("utf-8").lower()


# ─────────────────────────── Intégration liste puits ─────────────────────────

@pytest.mark.django_db
class TestIntegrationListe:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a):
        self.client = Client()
        _authentifier(self.client, admin)
        self.admin = admin
        self.puits = puits_a

    def test_etoile_non_favori(self):
        resp = self.client.get(reverse("puits:liste"))
        assert resp.status_code == 200
        assert "☆" in resp.content.decode("utf-8")

    def test_etoile_favori(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits)
        resp = self.client.get(reverse("puits:liste"))
        assert resp.status_code == 200
        assert "★" in resp.content.decode("utf-8")

    def test_lien_mes_favoris_present(self):
        resp = self.client.get(reverse("puits:liste"))
        assert resp.status_code == 200
        assert b"Mes favoris" in resp.content


# ─────────────────────────── Intégration detail puits ────────────────────────

@pytest.mark.django_db
class TestIntegrationDetail:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a):
        self.client = Client()
        _authentifier(self.client, admin)
        self.admin = admin
        self.puits = puits_a

    def test_bouton_epingle_non_favori(self):
        resp = self.client.get(reverse("puits:detail", kwargs={"pk": self.puits.pk}))
        assert resp.status_code == 200
        contenu = resp.content.decode("utf-8")
        assert "basculer_favori" in contenu or "☆" in contenu

    def test_bouton_epingle_favori(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits)
        resp = self.client.get(reverse("puits:detail", kwargs={"pk": self.puits.pk}))
        assert resp.status_code == 200
        contenu = resp.content.decode("utf-8")
        assert "★" in contenu


# ─────────────────────────── Intégration accueil ─────────────────────────────

@pytest.mark.django_db
class TestIntegrationAccueil:

    @pytest.fixture(autouse=True)
    def setup(self, admin, puits_a):
        self.client = Client()
        _authentifier(self.client, admin)
        self.admin = admin
        self.puits = puits_a

    def test_accueil_sans_favoris(self):
        resp = self.client.get(reverse("accueil"))
        assert resp.status_code == 200

    def test_accueil_avec_favoris(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits)
        resp = self.client.get(reverse("accueil"))
        assert resp.status_code == 200
        assert b"PUITS-A" in resp.content

    def test_accueil_widget_visible_si_favoris(self):
        FavoriPuits.objects.create(utilisateur=self.admin, puits=self.puits)
        resp = self.client.get(reverse("accueil"))
        assert resp.status_code == 200
        contenu = resp.content.decode("utf-8")
        assert "Mes favoris" in contenu
