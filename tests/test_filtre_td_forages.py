# -*- coding: utf-8 -*-
"""Tests du filtre profondeur TD (td_m) sur la liste forages (#12)."""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.referentiels.models import Bloc

URL = "puits:liste_forages"


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_td",
        email="lecteur_td@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_peu_profond(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-11")
    p, _ = Puits.objects.get_or_create(
        nom="FOXTROT-TEST-TD",
        defaults={"statut": StatutPuits.SEC, "bloc": bloc},
    )
    return p


@pytest.fixture
def puits_profond(db):
    p, _ = Puits.objects.get_or_create(
        nom="GOLF-TEST-TD",
        defaults={"statut": StatutPuits.GAZ},
    )
    return p


@pytest.fixture
def forage_1200m(db, puits_peu_profond):
    """Forage à TD = 1 200 m."""
    f, _ = Forage.objects.get_or_create(
        puits=puits_peu_profond,
        annee=2005,
        defaults={"td_m": 1200},
    )
    return f


@pytest.fixture
def forage_4500m(db, puits_profond):
    """Forage à TD = 4 500 m, démarré en 2012."""
    from datetime import date
    f, _ = Forage.objects.get_or_create(
        puits=puits_profond,
        annee=2012,
        defaults={"td_m": 4500, "date_debut": date(2012, 5, 10)},
    )
    return f


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_filtre_td_min_exclut_puits_peu_profonds(client, lecteur, forage_1200m, forage_4500m):
    """td_min=2000 exclut le forage à 1 200 m."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=2000")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "GOLF-TEST-TD" in noms
    assert "FOXTROT-TEST-TD" not in noms


def test_filtre_td_max_exclut_puits_profonds(client, lecteur, forage_1200m, forage_4500m):
    """td_max=3000 exclut le forage à 4 500 m."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_max=3000")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "FOXTROT-TEST-TD" in noms
    assert "GOLF-TEST-TD" not in noms


def test_filtre_td_plage_exacte(client, lecteur, forage_1200m, forage_4500m):
    """td_min=1000&td_max=2000 ne garde que le forage à 1 200 m."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=1000&td_max=2000")
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "FOXTROT-TEST-TD" in noms
    assert "GOLF-TEST-TD" not in noms


def test_filtre_td_plage_sans_resultats(client, lecteur, forage_1200m, forage_4500m):
    """td_min=6000 ne retourne aucun de nos deux forages."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=6000")
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "FOXTROT-TEST-TD" not in noms
    assert "GOLF-TEST-TD" not in noms


def test_filtre_td_invalide_ignore_silencieusement(client, lecteur, forage_1200m):
    """Une valeur non numérique n'entraîne pas d'erreur 500."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=pas-un-nombre")
    assert rep.status_code == 200
    assert rep.context["filtres"]["td_min"] == ""


def test_filtres_td_dans_contexte(client, lecteur):
    """Les valeurs td_min/td_max sont bien propagées dans le contexte."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=500&td_max=3000")
    assert rep.context["filtres"]["td_min"] == "500"
    assert rep.context["filtres"]["td_max"] == "3000"


def test_champs_td_presents_dans_template(client, lecteur):
    """Les champs HTML td_min et td_max sont présents dans la page."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL))
    assert b'name="td_min"' in rep.content
    assert b'name="td_max"' in rep.content


def test_filtre_td_cumule_avec_filtre_puits(client, lecteur, forage_1200m, forage_4500m):
    """td_max + filtre puits restreignent les deux dimensions simultanément."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?puits=FOXTROT-TEST&td_max=2000")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "FOXTROT-TEST-TD" in noms
    assert "GOLF-TEST-TD" not in noms


def test_filtre_td_cumule_avec_filtre_date(client, lecteur, forage_1200m, forage_4500m):
    """td_min + date_debut_min fonctionnent ensemble sans interférence."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?td_min=3000&date_debut_min=2010-01-01")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "GOLF-TEST-TD" in noms
    assert "FOXTROT-TEST-TD" not in noms
