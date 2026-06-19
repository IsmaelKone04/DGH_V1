# -*- coding: utf-8 -*-
"""Tests des KPI améliorés du tableau de bord (#9)."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_kpi",
        email="lecteur_kpi@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    u = Utilisateur.objects.create_user(
        username="gest_kpi",
        email="gest_kpi@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )
    from django.contrib.auth.models import Permission
    u.user_permissions.add(Permission.objects.get(codename="change_puits"))
    return u


@pytest.fixture
def puits_gaz(db):
    return Puits.objects.create(nom="KPI-GAZ-1", statut=StatutPuits.GAZ)


@pytest.fixture
def puits_sec(db):
    return Puits.objects.create(nom="KPI-SEC-1", statut=StatutPuits.SEC)


@pytest.fixture
def puits_inconnu(db):
    return Puits.objects.create(nom="KPI-INC-1", statut=StatutPuits.INCONNU)


@pytest.fixture
def forage_complet(db, puits_gaz):
    return Forage.objects.create(
        puits=puits_gaz,
        annee=2020,
        duree_jours=Decimal("45.0"),
        budget_afe_usd=Decimal("1000000.00"),
        cout_reel_usd=Decimal("1100000.00"),
    )


@pytest.fixture
def forage_sans_finances(db, puits_sec):
    return Forage.objects.create(
        puits=puits_sec,
        annee=2019,
        duree_jours=Decimal("30.0"),
    )


def test_accueil_contient_taux_succes(client, lecteur, puits_gaz, puits_sec):
    """Le contexte expose taux_succes et nb_succes."""
    client.force_login(lecteur)
    rep = client.get(reverse("puits:accueil"))
    assert rep.status_code == 200
    assert rep.context["taux_succes"] is not None
    assert rep.context["nb_succes"] >= 1
    assert rep.context["nb_avec_statut"] >= 2


def test_taux_succes_calcul_correct(client, lecteur, puits_gaz, puits_sec, puits_inconnu):
    """taux_succes = nb_succes / nb_avec_statut * 100 (INCONNU exclu du dénominateur)."""
    client.force_login(lecteur)
    rep = client.get(reverse("puits:accueil"))
    # 1 GAZ (succès) / 2 classés (GAZ + SEC, INCONNU exclu) → 50 %
    assert rep.context["nb_avec_statut"] == 2
    assert rep.context["nb_succes"] == 1
    assert rep.context["taux_succes"] == 50


def test_accueil_duree_moy_presente(client, lecteur, forage_complet, forage_sans_finances):
    """duree_moy est la moyenne des duree_jours renseignées."""
    client.force_login(lecteur)
    rep = client.get(reverse("puits:accueil"))
    assert rep.context["duree_moy"] is not None
    # (45 + 30) / 2 = 37.5
    assert abs(rep.context["duree_moy"] - 37.5) < 0.1


def test_accueil_finances_visibles_gestionnaire(client, gestionnaire, forage_complet):
    """Un gestionnaire voit les données financières (somme_afe_fmt, somme_cout_fmt)."""
    client.force_login(gestionnaire)
    rep = client.get(reverse("puits:accueil"))
    assert rep.context["somme_afe_fmt"] is not None
    assert rep.context["somme_cout_fmt"] is not None
    assert rep.context["ratio_cout_afe"] is not None
    # 1 100 000 / 1 000 000 = 110 %
    assert rep.context["ratio_cout_afe"] == 110


def test_accueil_finances_masquees_lecteur_html(client, lecteur, forage_complet):
    """Le HTML du tableau de bord ne montre pas les montants réels à un Lecteur."""
    client.force_login(lecteur)
    rep = client.get(reverse("puits:accueil"))
    contenu = rep.content.decode()
    # Le montant formaté ne doit pas apparaître en clair dans la page
    assert "1.1 M$" not in contenu
    assert "1.0 M$" not in contenu
    # Les cartes floues sont affichées
    assert "accès Gestionnaire+" in contenu


def test_accueil_sans_forages(client, lecteur):
    """Sans forage, duree_moy est None et taux_succes est None si aucun puits."""
    client.force_login(lecteur)
    rep = client.get(reverse("puits:accueil"))
    assert rep.context["duree_moy"] is None
    assert rep.context["taux_succes"] is None


def test_fmt_millions_usd():
    """Test unitaire du formateur de montant."""
    from apps.puits.views import _fmt_millions_usd
    assert _fmt_millions_usd(None) is None
    assert _fmt_millions_usd(Decimal("2500000")) == "2.5 M$"
    assert _fmt_millions_usd(Decimal("750000")) == "750 K$"
    assert _fmt_millions_usd(Decimal("500")) == "500 $"
