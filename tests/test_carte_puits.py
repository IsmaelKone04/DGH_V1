# -*- coding: utf-8 -*-
"""Tests de la carte interactive Leaflet.js des puits (#7)."""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Environnement, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_carte",
        email="lecteur_carte@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_gps(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-9999", defaults={"zone": "OFFSHORE"})
    op, _ = Operateur.objects.get_or_create(nom="PETROCI-CARTE")
    return Puits.objects.create(
        nom="FOXTROT-1",
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
        environnement=Environnement.OFFSHORE,
        bloc=bloc,
        operateur=op,
        latitude_dd=4.5,
        longitude_dd=-3.8,
    )


@pytest.fixture
def puits_sans_coords(db):
    return Puits.objects.create(
        nom="INLAND-1",
        statut=StatutPuits.SEC,
    )


def test_carte_accessible_lecteur(client, lecteur, puits_gps, puits_sans_coords):
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:carte"))
    assert reponse.status_code == 200


def test_carte_contient_json_points(client, lecteur, puits_gps, puits_sans_coords):
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:carte"))
    assert b'id="donnees-points"' in reponse.content  # injecté via json_script
    # Vérifie le contexte Django
    data = reponse.context["points"]
    noms = [p["nom"] for p in data]
    assert "FOXTROT-1" in noms
    # Le puits sans coordonnées ne doit pas apparaître
    assert "INLAND-1" not in noms


def test_carte_nb_sans_coords(client, lecteur, puits_gps, puits_sans_coords):
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:carte"))
    assert reponse.context["nb_sans_coords"] == 1
    assert reponse.context["nb_points"] == 1


def test_carte_point_contient_champs_requis(client, lecteur, puits_gps):
    connecter(client, lecteur)
    reponse = client.get(reverse("puits:carte"))
    points = reponse.context["points"]
    assert len(points) >= 1
    p = next(x for x in points if x["nom"] == "FOXTROT-1")
    assert p["lat"] == pytest.approx(4.5)
    assert p["lon"] == pytest.approx(-3.8)
    assert p["statut"] == "GAZ"
    assert p["couleur"].startswith("#")
    assert "url" in p
    assert "bloc" in p
    assert "operateur" in p


def test_carte_non_authentifie(client):
    reponse = client.get(reverse("puits:carte"))
    assert reponse.status_code == 302
    assert "/connexion/" in reponse["Location"]
