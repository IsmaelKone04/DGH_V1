# -*- coding: utf-8 -*-
"""Tests rapport financier AFE vs coût réel (4.3.2.2)."""

from decimal import Decimal

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits

URL = reverse("puits:rapport_financier")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_fin", email="lect_fin@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    u = Utilisateur.objects.create_user(
        username="gest_fin", email="gest_fin@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.GESTIONNAIRE,
    )
    from django.contrib.auth.models import Permission
    u.user_permissions.add(Permission.objects.get(codename="change_puits"))
    return u


@pytest.fixture
def puits_base(db):
    return Puits.objects.create(nom="FIN-1")


@pytest.fixture
def forages_financiers(db, puits_base):
    """Deux forages avec données financières, un sans."""
    f1 = Forage.objects.create(
        puits=puits_base, annee=2015,
        budget_afe_usd=Decimal("10000000.00"),
        cout_reel_usd=Decimal("12000000.00"),
    )
    f2 = Forage.objects.create(
        puits=puits_base, annee=2018,
        budget_afe_usd=Decimal("8000000.00"),
        cout_reel_usd=Decimal("7500000.00"),
    )
    # Forage sans finances — ne doit PAS apparaître
    Forage.objects.create(puits=puits_base, annee=2020)
    return [f1, f2]


# ---------------------------------------------------------------------------
# Tests d'accès et permissions
# ---------------------------------------------------------------------------

class TestAccesRapportFinancier:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(URL)
        assert r.status_code == 302
        assert "/connexion/" in r["Location"]

    @pytest.mark.django_db
    def test_lecteur_interdit_403(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(URL)
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_acces_200(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_template_utilise(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert "puits/rapport_financier.html" in [t.name for t in r.templates]


# ---------------------------------------------------------------------------
# Tests des données affichées
# ---------------------------------------------------------------------------

class TestDonneesFinancieres:

    @pytest.mark.django_db
    def test_nb_forages_exclut_sans_finances(self, client, gestionnaire, forages_financiers):
        connecter(client, gestionnaire)
        r = client.get(URL)
        # 2 forages avec données ; 1 sans données → exclu
        assert r.context["nb_forages"] == 2

    @pytest.mark.django_db
    def test_base_vide_affiche_message(self, client, gestionnaire, db):
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert r.context["nb_forages"] == 0
        assert "Aucun forage" in r.content.decode()

    @pytest.mark.django_db
    def test_ecart_depassement_positif(self, client, gestionnaire, forages_financiers):
        """AFE=10M, Réel=12M → écart=+2M (dépassement)."""
        connecter(client, gestionnaire)
        r = client.get(URL)
        lignes = r.context["lignes"]
        l2015 = next(l for l in lignes if l["annee"] == 2015)
        assert l2015["ecart"] == Decimal("2000000.00")
        assert l2015["pct"] == pytest.approx(20.0, abs=0.1)

    @pytest.mark.django_db
    def test_ecart_economie_negatif(self, client, gestionnaire, forages_financiers):
        """AFE=8M, Réel=7.5M → écart=-500K (économie)."""
        connecter(client, gestionnaire)
        r = client.get(URL)
        lignes = r.context["lignes"]
        l2018 = next(l for l in lignes if l["annee"] == 2018)
        assert l2018["ecart"] == Decimal("-500000.00")
        assert l2018["pct"] < 0

    @pytest.mark.django_db
    def test_totaux_calcules(self, client, gestionnaire, forages_financiers):
        """Total AFE=18M, Total Réel=19.5M, Écart=+1.5M."""
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert r.context["total_afe"] == Decimal("18000000.00")
        assert r.context["total_reel"] == Decimal("19500000.00")
        assert r.context["total_ecart"] == Decimal("1500000.00")

    @pytest.mark.django_db
    def test_forage_afe_seulement_inclus(self, client, gestionnaire, puits_base, db):
        """Un forage avec seulement l'AFE (pas de coût réel) doit apparaître."""
        Forage.objects.create(
            puits=puits_base, annee=2022,
            budget_afe_usd=Decimal("5000000.00"),
        )
        connecter(client, gestionnaire)
        r = client.get(URL)
        lignes = r.context["lignes"]
        l = next((l for l in lignes if l["annee"] == 2022), None)
        assert l is not None
        assert l["afe"] == Decimal("5000000.00")
        assert l["reel"] is None
        assert l["ecart"] is None

    @pytest.mark.django_db
    def test_forage_reel_seulement_inclus(self, client, gestionnaire, puits_base, db):
        """Un forage avec seulement le coût réel (pas d'AFE) doit apparaître."""
        Forage.objects.create(
            puits=puits_base, annee=2023,
            cout_reel_usd=Decimal("3000000.00"),
        )
        connecter(client, gestionnaire)
        r = client.get(URL)
        lignes = r.context["lignes"]
        l = next((l for l in lignes if l["annee"] == 2023), None)
        assert l is not None
        assert l["reel"] == Decimal("3000000.00")
        assert l["afe"] is None
        assert l["ecart"] is None


# ---------------------------------------------------------------------------
# Tests du rendu HTML
# ---------------------------------------------------------------------------

class TestRenduHTML:

    @pytest.mark.django_db
    def test_titre_rapport_financier(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert "Rapport financier" in r.content.decode()

    @pytest.mark.django_db
    def test_colonnes_afe_reel_presentes(self, client, gestionnaire, forages_financiers):
        connecter(client, gestionnaire)
        r = client.get(URL)
        contenu = r.content.decode()
        assert "AFE" in contenu
        assert "réel" in contenu.lower() or "Coût" in contenu

    @pytest.mark.django_db
    def test_lien_retour_liste(self, client, gestionnaire):
        connecter(client, gestionnaire)
        r = client.get(URL)
        assert "/puits/" in r.content.decode()
