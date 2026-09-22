# -*- coding: utf-8 -*-
"""Tests du filtre date début/fin sur la liste forages (#11)."""

from datetime import date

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
        username="lecteur_date",
        email="lecteur_date@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_a(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-11")
    p, _ = Puits.objects.get_or_create(
        nom="DELTA-TEST-DATE",
        defaults={"statut": StatutPuits.GAZ, "bloc": bloc},
    )
    return p


@pytest.fixture
def puits_b(db):
    p, _ = Puits.objects.get_or_create(
        nom="ECHO-TEST-DATE",
        defaults={"statut": StatutPuits.SEC},
    )
    return p


@pytest.fixture
def forage_2010(db, puits_a):
    """Forage démarré le 2010-03-15."""
    f, _ = Forage.objects.get_or_create(
        puits=puits_a,
        annee=2010,
        defaults={"date_debut": date(2010, 3, 15), "date_fin": date(2010, 6, 20)},
    )
    return f


@pytest.fixture
def forage_2018(db, puits_b):
    """Forage démarré le 2018-07-01."""
    f, _ = Forage.objects.get_or_create(
        puits=puits_b,
        annee=2018,
        defaults={"date_debut": date(2018, 7, 1), "date_fin": date(2018, 11, 30)},
    )
    return f


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_liste_forages_accessible(client, lecteur):
    """La page de liste forages répond 200 sans filtre."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL))
    assert rep.status_code == 200


def test_filtre_date_min_exclut_forages_anterieurs(client, lecteur, forage_2010, forage_2018):
    """date_debut_min=2015-01-01 exclut le forage de 2010."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_min=2015-01-01")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "ECHO-TEST-DATE" in noms
    assert "DELTA-TEST-DATE" not in noms


def test_filtre_date_max_exclut_forages_posterieurs(client, lecteur, forage_2010, forage_2018):
    """date_debut_max=2015-12-31 exclut le forage de 2018."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_max=2015-12-31")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "DELTA-TEST-DATE" in noms
    assert "ECHO-TEST-DATE" not in noms


def test_filtre_plage_exacte_garde_un_forage(client, lecteur, forage_2010, forage_2018):
    """Plage 2010-01-01..2012-12-31 ne garde que le forage 2010."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_min=2010-01-01&date_debut_max=2012-12-31")
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "DELTA-TEST-DATE" in noms
    assert "ECHO-TEST-DATE" not in noms


def test_filtre_plage_sans_resultats(client, lecteur, forage_2010, forage_2018):
    """Plage 1990-01-01..1995-12-31 ne retourne aucun de nos deux forages."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_min=1990-01-01&date_debut_max=1995-12-31")
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "DELTA-TEST-DATE" not in noms
    assert "ECHO-TEST-DATE" not in noms


def test_filtre_date_invalide_ignore_silencieusement(client, lecteur, forage_2010):
    """Une date malformée ne provoque pas d'erreur 500 — elle est ignorée."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_min=pas-une-date")
    assert rep.status_code == 200
    # Le filtre invalide est réinitialisé dans filtres
    assert rep.context["filtres"]["date_debut_min"] == ""


def test_filtres_date_dans_contexte(client, lecteur):
    """Les valeurs des filtres date sont bien transmises au template."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?date_debut_min=2000-01-01&date_debut_max=2020-12-31")
    assert rep.context["filtres"]["date_debut_min"] == "2000-01-01"
    assert rep.context["filtres"]["date_debut_max"] == "2020-12-31"


def test_champs_date_presents_dans_template(client, lecteur):
    """Les champs HTML date_debut_min et date_debut_max sont présents dans la page."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL))
    assert b'name="date_debut_min"' in rep.content
    assert b'name="date_debut_max"' in rep.content


def test_filtre_date_cumule_avec_filtre_puits(client, lecteur, forage_2010, forage_2018):
    """Combiner date_debut_min et filtre puits restreint les deux dimensions."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?puits=DELTA-TEST&date_debut_min=2010-01-01")
    assert rep.status_code == 200
    noms = [f.puits.nom for f in rep.context["page_obj"].object_list]
    assert "DELTA-TEST-DATE" in noms
    assert "ECHO-TEST-DATE" not in noms
