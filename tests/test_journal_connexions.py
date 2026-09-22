# -*- coding: utf-8 -*-
"""Tests du journal de connexions par utilisateur (correction #25)."""

import pytest

from tests.conftest import connecter
from django.contrib.auth.signals import user_logged_in, user_login_failed, user_logged_out
from django.test import RequestFactory
from django.urls import reverse

from apps.comptes.models import (
    EvenementConnexion,
    JournalConnexion,
    RoleUtilisateur,
    Utilisateur,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="admin_journal",
        email="admin_journal@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def lecteur_user(db):
    return Utilisateur.objects.create_user(
        username="lecteur_journal",
        email="lecteur_journal@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def factory():
    return RequestFactory()


# ---------------------------------------------------------------------------
# Tests du modèle JournalConnexion
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestModeleJournalConnexion:

    def test_creation_entree_connexion(self, admin_user):
        """Une entrée de connexion peut être créée et retrouvée."""
        entree = JournalConnexion.objects.create(
            utilisateur=admin_user,
            nom_utilisateur=admin_user.username,
            adresse_ip="192.168.1.10",
            action=EvenementConnexion.CONNEXION,
        )
        assert entree.pk is not None
        assert entree.date_heure is not None
        assert str(admin_user.username) in str(entree)

    def test_creation_entree_echec_sans_utilisateur(self, db):
        """Un échec peut être enregistré sans utilisateur (compte inconnu)."""
        entree = JournalConnexion.objects.create(
            utilisateur=None,
            nom_utilisateur="inconnu",
            adresse_ip="10.0.0.1",
            action=EvenementConnexion.ECHEC,
        )
        assert entree.utilisateur is None
        assert entree.action == EvenementConnexion.ECHEC

    def test_action_invalide_rejetee(self, admin_user):
        """Une action hors des choices lève une IntegrityError (CHECK constraint)."""
        import django.db
        with pytest.raises(django.db.IntegrityError):
            with django.db.transaction.atomic():
                JournalConnexion.objects.create(
                    utilisateur=admin_user,
                    nom_utilisateur=admin_user.username,
                    action="INVALIDE",
                )

    def test_tri_par_date_decroissante(self, admin_user):
        """Les entrées sont triées par date_heure décroissante."""
        for action in [EvenementConnexion.CONNEXION, EvenementConnexion.DECONNEXION]:
            JournalConnexion.objects.create(
                utilisateur=admin_user,
                nom_utilisateur=admin_user.username,
                action=action,
            )
        entrees = list(JournalConnexion.objects.filter(utilisateur=admin_user))
        assert entrees[0].date_heure >= entrees[1].date_heure


# ---------------------------------------------------------------------------
# Tests des signaux
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestSignauxConnexion:

    def test_signal_connexion_reussie(self, admin_user, factory):
        """Le signal user_logged_in crée une entrée CONNEXION dans le journal."""
        request = factory.get("/")
        request.META["REMOTE_ADDR"] = "1.2.3.4"
        request.META["HTTP_USER_AGENT"] = "TestBrowser/1.0"

        avant = JournalConnexion.objects.count()
        user_logged_in.send(sender=Utilisateur, request=request, user=admin_user)
        assert JournalConnexion.objects.count() == avant + 1

        entree = JournalConnexion.objects.latest("date_heure")
        assert entree.action == EvenementConnexion.CONNEXION
        assert entree.utilisateur == admin_user
        assert entree.adresse_ip == "1.2.3.4"
        assert entree.user_agent == "TestBrowser/1.0"

    def test_signal_echec_connexion(self, admin_user, factory):
        """Le signal user_login_failed crée une entrée ECHEC dans le journal."""
        request = factory.post("/comptes/connexion/")
        request.META["REMOTE_ADDR"] = "5.6.7.8"

        avant = JournalConnexion.objects.count()
        credentials = {"username": admin_user.username, "password": "mauvais"}
        user_login_failed.send(sender=Utilisateur, credentials=credentials, request=request)
        assert JournalConnexion.objects.count() == avant + 1

        entree = JournalConnexion.objects.latest("date_heure")
        assert entree.action == EvenementConnexion.ECHEC
        assert entree.utilisateur == admin_user  # compte retrouvé par username

    def test_signal_echec_compte_inconnu(self, db, factory):
        """Un échec avec un nom inconnu crée une entrée ECHEC avec utilisateur=NULL."""
        request = factory.post("/comptes/connexion/")
        credentials = {"username": "fantome", "password": "x"}
        avant = JournalConnexion.objects.count()
        user_login_failed.send(sender=type("U", (), {}), credentials=credentials, request=request)
        assert JournalConnexion.objects.count() == avant + 1

        entree = JournalConnexion.objects.latest("date_heure")
        assert entree.action == EvenementConnexion.ECHEC
        assert entree.utilisateur is None
        assert entree.nom_utilisateur == "fantome"

    def test_signal_deconnexion(self, admin_user, factory):
        """Le signal user_logged_out crée une entrée DECONNEXION dans le journal."""
        request = factory.post("/comptes/deconnexion/")
        request.META["REMOTE_ADDR"] = "9.9.9.9"

        avant = JournalConnexion.objects.count()
        user_logged_out.send(sender=Utilisateur, request=request, user=admin_user)
        assert JournalConnexion.objects.count() == avant + 1

        entree = JournalConnexion.objects.latest("date_heure")
        assert entree.action == EvenementConnexion.DECONNEXION
        assert entree.utilisateur == admin_user

    def test_ip_xff(self, admin_user, factory):
        """L'IP est extraite de X-Forwarded-For si présent."""
        request = factory.get("/")
        request.META["REMOTE_ADDR"] = "127.0.0.1"
        request.META["HTTP_X_FORWARDED_FOR"] = "203.0.113.1, 10.0.0.1"

        user_logged_in.send(sender=Utilisateur, request=request, user=admin_user)
        entree = JournalConnexion.objects.latest("date_heure")
        assert entree.adresse_ip == "203.0.113.1"


# ---------------------------------------------------------------------------
# Tests de la vue journal_connexions
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestVueJournalConnexions:

    def _creer_entrees(self, admin_user, lecteur_user):
        JournalConnexion.objects.create(
            utilisateur=admin_user,
            nom_utilisateur=admin_user.username,
            action=EvenementConnexion.CONNEXION,
            adresse_ip="1.1.1.1",
        )
        JournalConnexion.objects.create(
            utilisateur=lecteur_user,
            nom_utilisateur=lecteur_user.username,
            action=EvenementConnexion.ECHEC,
            adresse_ip="2.2.2.2",
        )
        JournalConnexion.objects.create(
            utilisateur=admin_user,
            nom_utilisateur=admin_user.username,
            action=EvenementConnexion.DECONNEXION,
            adresse_ip="1.1.1.1",
        )

    def test_acces_admin_ok(self, client, admin_user):
        """Un Admin accède au journal."""
        connecter(client, admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get(reverse("comptes:journal_connexions"))
        assert response.status_code == 200
        assert "comptes/admin/journal_connexions.html" in [t.name for t in response.templates]

    def test_acces_lecteur_interdit(self, client, lecteur_user):
        """Un Lecteur est redirigé (403 → login)."""
        connecter(client, lecteur_user)
        response = client.get(reverse("comptes:journal_connexions"))
        assert response.status_code in (302, 403)

    def test_filtre_utilisateur(self, client, admin_user, lecteur_user):
        """Le filtre utilisateur_id filtre les résultats."""
        self._creer_entrees(admin_user, lecteur_user)
        connecter(client, admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get(
            reverse("comptes:journal_connexions"),
            {"utilisateur_id": admin_user.pk},
        )
        assert response.status_code == 200
        entrees = list(response.context["page"].object_list)
        assert all(e.utilisateur_id == admin_user.pk for e in entrees)

    def test_filtre_action(self, client, admin_user, lecteur_user):
        """Le filtre action retourne uniquement les entrées du type demandé."""
        self._creer_entrees(admin_user, lecteur_user)
        connecter(client, admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get(
            reverse("comptes:journal_connexions"),
            {"action": EvenementConnexion.ECHEC},
        )
        entrees = list(response.context["page"].object_list)
        assert all(e.action == EvenementConnexion.ECHEC for e in entrees)

    def test_sans_filtres_affiche_tout(self, client, admin_user, lecteur_user):
        """La vue sans filtre affiche toutes les entrées (template rendu correctement)."""
        self._creer_entrees(admin_user, lecteur_user)
        connecter(client, admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        response = client.get(reverse("comptes:journal_connexions"))
        assert response.status_code == 200
        # Au moins les 3 entrées créées + celles de force_login
        assert response.context["page"].paginator.count >= 3
