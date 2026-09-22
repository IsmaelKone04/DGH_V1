# -*- coding: utf-8 -*-
"""Tests CRUD des puits SIGFOR (4.1.2.1).

Couvre : liste, détail, créer, modifier, supprimer, restaurer
avec vérification des permissions par rôle et des validations métier.
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="admin_puits",
        email="admin_puits@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_puits",
        email="gest_puits@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_puits",
        email="lect_puits@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_actif(db):
    return Puits.objects.create(nom="PUITS-TEST-A", statut=StatutPuits.GAZ)


@pytest.fixture
def puits_supprime(db):
    return Puits.objects.create(nom="PUITS-TEST-S", est_supprime=True)


# ---------------------------------------------------------------------------
# Accès à la liste
# ---------------------------------------------------------------------------


class TestAccesListe:
    URL = "puits:liste"

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse(self.URL))
        assert r.status_code == 302
        assert "/comptes/connexion/" in r.url

    @pytest.mark.django_db
    def test_lecteur_peut_voir(self, client, lecteur, puits_actif):
        connecter(client, lecteur)
        r = client.get(reverse(self.URL))
        assert r.status_code == 200
        assert b"PUITS-TEST-A" in r.content

    @pytest.mark.django_db
    def test_supprime_masque_par_defaut(self, client, lecteur, puits_supprime):
        connecter(client, lecteur)
        r = client.get(reverse(self.URL))
        assert b"PUITS-TEST-S" not in r.content

    @pytest.mark.django_db
    def test_supprime_visible_avec_filtre(self, client, admin, puits_supprime):
        connecter(client, admin)
        r = client.get(reverse(self.URL), {"supprimes": "1", "q": "PUITS-TEST-S"})
        assert r.status_code == 200
        assert b"PUITS-TEST-S" in r.content

    @pytest.mark.django_db
    def test_filtre_par_nom(self, client, lecteur, puits_actif):
        Puits.objects.create(nom="AUTRE-PUITS-XYZ")
        connecter(client, lecteur)
        r = client.get(reverse(self.URL), {"q": "PUITS-TEST-A"})
        assert b"PUITS-TEST-A" in r.content
        assert b"AUTRE-PUITS-XYZ" not in r.content

    @pytest.mark.django_db
    def test_filtre_par_statut(self, client, lecteur, puits_actif):
        Puits.objects.create(nom="PUITS-SEC-777", statut=StatutPuits.SEC)
        connecter(client, lecteur)
        r = client.get(reverse(self.URL), {"statut": StatutPuits.GAZ})
        assert b"PUITS-TEST-A" in r.content
        assert b"PUITS-SEC-777" not in r.content


# ---------------------------------------------------------------------------
# Détail
# ---------------------------------------------------------------------------


class TestDetail:
    @pytest.mark.django_db
    def test_lecteur_peut_voir_detail(self, client, lecteur, puits_actif):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 200
        assert b"PUITS-TEST-A" in r.content

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, puits_actif):
        r = client.get(reverse("puits:detail", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_inexistant_404(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(reverse("puits:detail", kwargs={"pk": 99999}))
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Création
# ---------------------------------------------------------------------------


class TestCreer:
    URL = "puits:creer"
    DONNEES_VALIDES = {"nom": "NOUVEAU-PUITS-001"}

    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_creer(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(reverse(self.URL))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_creer(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.post(reverse(self.URL), self.DONNEES_VALIDES)
        assert r.status_code == 302
        assert Puits.objects.filter(nom="NOUVEAU-PUITS-001").exists()

    @pytest.mark.django_db
    def test_admin_peut_creer(self, client, admin):
        connecter(client, admin)
        r = client.post(reverse(self.URL), {"nom": "ADMIN-PUITS-002"})
        assert r.status_code == 302
        assert Puits.objects.filter(nom="ADMIN-PUITS-002").exists()

    @pytest.mark.django_db
    def test_doublon_exact_rejete(self, client, gestionnaire, puits_actif):
        connecter(client, gestionnaire)
        r = client.post(reverse(self.URL), {"nom": "PUITS-TEST-A"})
        assert r.status_code == 200
        assert Puits.objects.filter(nom="PUITS-TEST-A").count() == 1

    @pytest.mark.django_db
    def test_doublon_casse_rejete(self, client, gestionnaire, puits_actif):
        """L'unicité est insensible à la casse et aux espaces (règle R1)."""
        connecter(client, gestionnaire)
        r = client.post(reverse(self.URL), {"nom": "puits-test-a"})
        assert r.status_code == 200
        assert Puits.objects.filter(nom="puits-test-a").count() == 0

    @pytest.mark.django_db
    def test_doublon_espaces_multiples_rejete(self, client, gestionnaire, db):
        """Unicité insensible aux espaces multiples (règle R1) :
        'PUITS ESPACES TEST' et 'PUITS  ESPACES  TEST' partagent la même clé."""
        Puits.objects.create(nom="PUITS ESPACES TEST")
        connecter(client, gestionnaire)
        r = client.post(reverse(self.URL), {"nom": "PUITS  ESPACES  TEST"})
        assert r.status_code == 200
        assert Puits.objects.filter(nom="PUITS  ESPACES  TEST").count() == 0

    @pytest.mark.django_db
    def test_date_future_rejetee(self, client, gestionnaire):
        from datetime import date, timedelta

        connecter(client, gestionnaire)
        r = client.post(
            reverse(self.URL),
            {
                "nom": "PUITS-DATE-FUTURE",
                "date_fin_forage": date.today() + timedelta(days=1),
            },
        )
        assert r.status_code == 200
        assert not Puits.objects.filter(nom="PUITS-DATE-FUTURE").exists()

    @pytest.mark.django_db
    def test_td_m_calcule_automatiquement(self, client, gestionnaire):
        """td_m = td_ft × 0.3048 est calculé automatiquement (règle R6)."""
        connecter(client, gestionnaire)
        client.post(
            reverse(self.URL),
            {"nom": "PUITS-TD-TEST", "td_ft": "10000"},
        )
        p = Puits.objects.get(nom="PUITS-TD-TEST")
        assert p.td_ft is not None
        from decimal import Decimal

        expected = round(Decimal("10000") * Decimal("0.3048"), 2)
        assert p.td_m == expected

    @pytest.mark.django_db
    def test_get_formulaire_creer(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(reverse(self.URL))
        assert r.status_code == 200
        assert "Créer" in r.content.decode()


# ---------------------------------------------------------------------------
# Modification
# ---------------------------------------------------------------------------


class TestModifier:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_modifier(self, client, lecteur, puits_actif):
        connecter(client, lecteur)
        r = client.get(reverse("puits:modifier", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_modifier(self, client, gestionnaire, puits_actif):
        connecter(client, gestionnaire)
        r = client.post(
            reverse("puits:modifier", kwargs={"pk": puits_actif.pk}),
            {"nom": "PUITS-TEST-A-MODIFIE"},
        )
        assert r.status_code == 302
        puits_actif.refresh_from_db()
        assert puits_actif.nom == "PUITS-TEST-A-MODIFIE"

    @pytest.mark.django_db
    def test_modifier_td_recalcule_td_m(self, client, gestionnaire, puits_actif):
        connecter(client, gestionnaire)
        client.post(
            reverse("puits:modifier", kwargs={"pk": puits_actif.pk}),
            {"nom": "PUITS-TEST-A", "td_ft": "5000"},
        )
        puits_actif.refresh_from_db()
        from decimal import Decimal

        assert puits_actif.td_m == round(Decimal("5000") * Decimal("0.3048"), 2)

    @pytest.mark.django_db
    def test_modifier_inexistant_404(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(reverse("puits:modifier", kwargs={"pk": 99999}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_nom_propre_accepte_a_la_modification(
        self, client, gestionnaire, puits_actif
    ):
        """Un puits peut être enregistré avec son propre nom lors d'une modification."""
        connecter(client, gestionnaire)
        r = client.post(
            reverse("puits:modifier", kwargs={"pk": puits_actif.pk}),
            {"nom": "PUITS-TEST-A"},  # même nom → doit passer
        )
        assert r.status_code == 302


# ---------------------------------------------------------------------------
# Suppression logique
# ---------------------------------------------------------------------------


class TestSupprimer:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_supprimer(self, client, lecteur, puits_actif):
        connecter(client, lecteur)
        r = client.post(reverse("puits:supprimer", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_ne_peut_pas_supprimer(
        self, client, gestionnaire, puits_actif
    ):
        connecter(client, gestionnaire)
        r = client.post(reverse("puits:supprimer", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_peut_supprimer_logiquement(self, client, admin, puits_actif):
        connecter(client, admin)
        r = client.post(reverse("puits:supprimer", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 302
        puits_actif.refresh_from_db()
        assert puits_actif.est_supprime is True
        # L'objet subsiste en base (suppression logique uniquement)
        assert Puits.objects.filter(pk=puits_actif.pk).exists()

    @pytest.mark.django_db
    def test_get_refuse(self, client, admin, puits_actif):
        connecter(client, admin)
        r = client.get(reverse("puits:supprimer", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_deja_supprime_404(self, client, admin, puits_supprime):
        connecter(client, admin)
        r = client.post(reverse("puits:supprimer", kwargs={"pk": puits_supprime.pk}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_journal_audit_enregistre(self, client, admin, puits_actif):
        connecter(client, admin)
        client.post(reverse("puits:supprimer", kwargs={"pk": puits_actif.pk}))
        puits_actif.refresh_from_db()
        h = puits_actif.history.order_by("-history_date").first()
        assert h is not None
        assert h.history_type == "~"


# ---------------------------------------------------------------------------
# Restauration
# ---------------------------------------------------------------------------


class TestRestaurer:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_restaurer(self, client, lecteur, puits_supprime):
        connecter(client, lecteur)
        r = client.post(reverse("puits:restaurer", kwargs={"pk": puits_supprime.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_ne_peut_pas_restaurer(
        self, client, gestionnaire, puits_supprime
    ):
        connecter(client, gestionnaire)
        r = client.post(reverse("puits:restaurer", kwargs={"pk": puits_supprime.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_peut_restaurer(self, client, admin, puits_supprime):
        connecter(client, admin)
        r = client.post(reverse("puits:restaurer", kwargs={"pk": puits_supprime.pk}))
        assert r.status_code == 302
        puits_supprime.refresh_from_db()
        assert puits_supprime.est_supprime is False

    @pytest.mark.django_db
    def test_get_refuse(self, client, admin, puits_supprime):
        connecter(client, admin)
        r = client.get(reverse("puits:restaurer", kwargs={"pk": puits_supprime.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_non_supprime_404(self, client, admin, puits_actif):
        connecter(client, admin)
        r = client.post(reverse("puits:restaurer", kwargs={"pk": puits_actif.pk}))
        assert r.status_code == 404
