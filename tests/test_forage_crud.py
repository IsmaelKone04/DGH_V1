# -*- coding: utf-8 -*-
"""Tests CRUD des forages SIGFOR (4.1.2.2).

Couvre : détail, créer, modifier, supprimer avec vérification
des permissions par rôle, validations métier R6/R7 et horizons inline.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.referentiels.models import Formation


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_user(
        username="admin_forage",
        email="admin_forage@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_forage",
        email="gest_forage@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_forage",
        email="lect_forage@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits(db):
    return Puits.objects.create(nom="PUITS-FORAGE-TEST", statut=StatutPuits.GAZ)


@pytest.fixture
def forage(db, puits):
    return Forage.objects.create(puits=puits, annee=2020)


@pytest.fixture
def formation(db):
    return Formation.objects.create(nom="Maestrichtien-Test")


# ---------------------------------------------------------------------------
# Détail forage
# ---------------------------------------------------------------------------


class TestForageDetail:
    @pytest.mark.django_db
    def test_lecteur_peut_voir(self, client, lecteur, forage, puits):
        connecter(client, lecteur)
        r = client.get(
            reverse(
                "puits:forage_detail", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, forage, puits):
        r = client.get(
            reverse(
                "puits:forage_detail", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_forage_inexistant_404(self, client, lecteur, puits):
        connecter(client, lecteur)
        r = client.get(
            reverse("puits:forage_detail", kwargs={"puits_pk": puits.pk, "pk": 99999})
        )
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_forage_autre_puits_404(self, client, lecteur, forage):
        autre_puits = Puits.objects.create(nom="AUTRE-PUITS-XYZ")
        connecter(client, lecteur)
        r = client.get(
            reverse(
                "puits:forage_detail",
                kwargs={"puits_pk": autre_puits.pk, "pk": forage.pk},
            )
        )
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Création forage
# ---------------------------------------------------------------------------


def _donnees_forage_valides():
    """Données POST minimales pour un forage valide + formset horizon vide.

    Le préfixe du formset est « horizons » (related_name du FK ForageHorizon.forage).
    """
    return {
        "annee": "2021",
        "horizons-TOTAL_FORMS": "3",
        "horizons-INITIAL_FORMS": "0",
        "horizons-MIN_NUM_FORMS": "0",
        "horizons-MAX_NUM_FORMS": "1000",
    }


class TestForageCreer:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_creer(self, client, lecteur, puits):
        connecter(client, lecteur)
        r = client.get(reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_creer(self, client, gestionnaire, puits):
        connecter(client, gestionnaire)
        r = client.post(
            reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}),
            _donnees_forage_valides(),
        )
        assert r.status_code == 302
        assert Forage.objects.filter(puits=puits, annee=2021).exists()

    @pytest.mark.django_db
    def test_admin_peut_creer(self, client, admin, puits):
        connecter(client, admin)
        r = client.post(
            reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}),
            _donnees_forage_valides(),
        )
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_td_m_calcule_r6(self, client, gestionnaire, puits):
        """td_m = td_ft × 0,3048 (règle R6)."""
        data = _donnees_forage_valides()
        data["td_ft"] = "10000"
        connecter(client, gestionnaire)
        client.post(reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}), data)
        f = Forage.objects.get(puits=puits, td_ft=Decimal("10000"))
        assert f.td_m == round(Decimal("10000") * Decimal("0.3048"), 2)

    @pytest.mark.django_db
    def test_duree_calculee_r6(self, client, gestionnaire, puits):
        """duree_jours = (date_fin - date_debut).days (règle R6)."""
        data = _donnees_forage_valides()
        data["date_debut"] = "2020-01-01"
        data["date_fin"] = "2020-04-10"
        connecter(client, gestionnaire)
        client.post(reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}), data)
        f = Forage.objects.get(puits=puits, date_debut=date(2020, 1, 1))
        assert f.duree_jours == Decimal((date(2020, 4, 10) - date(2020, 1, 1)).days)

    @pytest.mark.django_db
    def test_date_fin_avant_debut_rejete(self, client, gestionnaire, puits):
        data = _donnees_forage_valides()
        data["date_debut"] = "2020-06-01"
        data["date_fin"] = "2020-01-01"
        connecter(client, gestionnaire)
        r = client.post(
            reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}), data
        )
        assert r.status_code == 200
        assert not Forage.objects.filter(
            puits=puits, date_debut=date(2020, 6, 1)
        ).exists()

    @pytest.mark.django_db
    def test_date_debut_future_rejetee(self, client, gestionnaire, puits):
        data = _donnees_forage_valides()
        data["date_debut"] = str(date.today() + timedelta(days=5))
        connecter(client, gestionnaire)
        r = client.post(
            reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}), data
        )
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_puits_supprime_interdit(self, client, gestionnaire):
        puits_sup = Puits.objects.create(nom="PUITS-SUP-TEST", est_supprime=True)
        connecter(client, gestionnaire)
        r = client.get(reverse("puits:forage_creer", kwargs={"puits_pk": puits_sup.pk}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_get_formulaire(self, client, gestionnaire, puits):
        connecter(client, gestionnaire)
        r = client.get(reverse("puits:forage_creer", kwargs={"puits_pk": puits.pk}))
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Modification forage
# ---------------------------------------------------------------------------


class TestForageModifier:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_modifier(self, client, lecteur, forage, puits):
        connecter(client, lecteur)
        r = client.get(
            reverse(
                "puits:forage_modifier", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_peut_modifier(self, client, gestionnaire, forage, puits):
        data = _donnees_forage_valides()
        data["annee"] = "2022"
        connecter(client, gestionnaire)
        r = client.post(
            reverse(
                "puits:forage_modifier", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            ),
            data,
        )
        assert r.status_code == 302
        forage.refresh_from_db()
        assert forage.annee == 2022

    @pytest.mark.django_db
    def test_td_m_recalcule_sur_modif(self, client, gestionnaire, forage, puits):
        data = _donnees_forage_valides()
        data["td_ft"] = "5000"
        connecter(client, gestionnaire)
        client.post(
            reverse(
                "puits:forage_modifier", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            ),
            data,
        )
        forage.refresh_from_db()
        assert forage.td_m == round(Decimal("5000") * Decimal("0.3048"), 2)

    @pytest.mark.django_db
    def test_inexistant_404(self, client, gestionnaire, puits):
        connecter(client, gestionnaire)
        r = client.get(
            reverse("puits:forage_modifier", kwargs={"puits_pk": puits.pk, "pk": 99999})
        )
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Suppression forage
# ---------------------------------------------------------------------------


class TestForageSupprimer:
    @pytest.mark.django_db
    def test_lecteur_ne_peut_pas_supprimer(self, client, lecteur, forage, puits):
        connecter(client, lecteur)
        r = client.post(
            reverse(
                "puits:forage_supprimer", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_ne_peut_pas_supprimer(
        self, client, gestionnaire, forage, puits
    ):
        connecter(client, gestionnaire)
        r = client.post(
            reverse(
                "puits:forage_supprimer", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_peut_supprimer(self, client, admin, forage, puits):
        forage_pk = forage.pk
        connecter(client, admin)
        r = client.post(
            reverse(
                "puits:forage_supprimer", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 302
        assert not Forage.objects.filter(pk=forage_pk).exists()

    @pytest.mark.django_db
    def test_get_refuse(self, client, admin, forage, puits):
        connecter(client, admin)
        r = client.get(
            reverse(
                "puits:forage_supprimer", kwargs={"puits_pk": puits.pk, "pk": forage.pk}
            )
        )
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_inexistant_404(self, client, admin, puits):
        connecter(client, admin)
        r = client.post(
            reverse(
                "puits:forage_supprimer", kwargs={"puits_pk": puits.pk, "pk": 99999}
            )
        )
        assert r.status_code == 404
