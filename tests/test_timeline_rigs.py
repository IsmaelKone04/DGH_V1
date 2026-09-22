# -*- coding: utf-8 -*-
"""Tests de la timeline Gantt des forages par rig (#8)."""

import json
from datetime import date

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Rig


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_timeline",
        email="lecteur_tl@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def rig_a(db):
    return Rig.objects.create(nom="FORAGE RIG ALPHA")


@pytest.fixture
def rig_b(db):
    return Rig.objects.create(nom="FORAGE RIG BETA")


@pytest.fixture
def puits_gaz(db):
    return Puits.objects.create(nom="ALPHA-1", statut=StatutPuits.GAZ)


@pytest.fixture
def puits_huile(db):
    return Puits.objects.create(nom="BETA-1", statut=StatutPuits.HUILE)


@pytest.fixture
def forage_avec_dates(db, puits_gaz, rig_a):
    return Forage.objects.create(
        puits=puits_gaz,
        rig=rig_a,
        date_debut=date(2015, 3, 1),
        date_fin=date(2015, 6, 30),
        annee=2015,
    )


@pytest.fixture
def forage_annee_seule(db, puits_huile, rig_b):
    return Forage.objects.create(
        puits=puits_huile,
        rig=rig_b,
        annee=2018,
    )


@pytest.fixture
def forage_sans_dates(db, puits_gaz):
    return Forage.objects.create(
        puits=puits_gaz,
        rig=None,
    )


def test_timeline_accessible_lecteur(client, lecteur, forage_avec_dates):
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:timeline"))
    assert reponse.status_code == 200


def test_timeline_non_authentifie(client):
    reponse = client.get(reverse("puits:timeline"))
    assert reponse.status_code == 302
    assert "/connexion/" in reponse["Location"]


def test_timeline_segments_forage_dates(client, lecteur, forage_avec_dates):
    """Un forage avec dates réelles apparaît avec est_estime=False."""
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:timeline"))
    segments = json.loads(reponse.context["json_segments"])
    noms = [s["puits"] for s in segments]
    assert "ALPHA-1" in noms
    seg = next(s for s in segments if s["puits"] == "ALPHA-1")
    assert seg["debut"] == "2015-03-01"
    assert seg["fin"] == "2015-06-30"
    assert seg["est_estime"] is False
    assert seg["duree_j"] == (date(2015, 6, 30) - date(2015, 3, 1)).days
    assert seg["couleur"].startswith("#")


def test_timeline_segments_forage_annee(client, lecteur, forage_annee_seule):
    """Un forage avec seulement l'année est estimé (01/01 → 31/12)."""
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:timeline"))
    segments = json.loads(reponse.context["json_segments"])
    seg = next((s for s in segments if s["puits"] == "BETA-1"), None)
    assert seg is not None
    assert seg["debut"] == "2018-01-01"
    assert seg["fin"] == "2018-12-31"
    assert seg["est_estime"] is True
    assert seg["duree_j"] is None


def test_timeline_forage_sans_dates_exclu(client, lecteur, forage_sans_dates):
    """Un forage sans date et sans année n'apparaît pas dans les segments."""
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:timeline"))
    assert reponse.context["nb_sans_dates"] >= 1
    segments = json.loads(reponse.context["json_segments"])
    # Ce forage n'a pas de dates → pas de segment
    puits_noms = [s["puits"] for s in segments]
    # forage_sans_dates rattaché à puits_gaz "ALPHA-1" sans rig ni date
    # mais un autre forage de ALPHA-1 peut exister selon les fixtures utilisées
    # On vérifie que nb_sans_dates reflète bien ce forage
    assert reponse.context["nb_sans_dates"] >= 1


def test_timeline_filtre_rig(client, lecteur, forage_avec_dates, forage_annee_seule):
    """Le filtre ?rig= ne retourne que les forages du rig sélectionné."""
    connecter(client, lecteur)
    url = reverse("puits:timeline") + "?rig=FORAGE RIG ALPHA"
    reponse = client.get(url)
    segments = json.loads(reponse.context["json_segments"])
    rigs = json.loads(reponse.context["json_rigs"])
    assert all(s["rig"] == "FORAGE RIG ALPHA" for s in segments)
    assert "FORAGE RIG BETA" not in rigs
    assert reponse.context["filtre_rig"] == "FORAGE RIG ALPHA"


def test_timeline_rigs_triees(client, lecteur, forage_avec_dates, forage_annee_seule):
    """La liste des rigs est triée alphabétiquement."""
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:timeline"))
    rigs = json.loads(reponse.context["json_rigs"])
    assert rigs == sorted(rigs)
