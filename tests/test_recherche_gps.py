# -*- coding: utf-8 -*-
"""Tests de la recherche par coordonnées GPS (#13).

Deux puits à ~15 km l'un de l'autre, un troisième à ~156 km.
Centre de recherche = PUITS-GPS-A.
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits

URL = "puits:recherche_gps"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_gps",
        email="lecteur_gps@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_gps_a(db):
    """Puits A : lat=4.5, lon=-4.5 — point de référence."""
    p, _ = Puits.objects.get_or_create(
        nom="PUITS-GPS-A",
        defaults={
            "statut": StatutPuits.GAZ,
            "latitude_dd": 4.5,
            "longitude_dd": -4.5,
        },
    )
    return p


@pytest.fixture
def puits_gps_b(db):
    """Puits B : lat=4.6, lon=-4.6 — environ 15 km de A."""
    p, _ = Puits.objects.get_or_create(
        nom="PUITS-GPS-B",
        defaults={
            "statut": StatutPuits.HUILE,
            "latitude_dd": 4.6,
            "longitude_dd": -4.6,
        },
    )
    return p


@pytest.fixture
def puits_gps_c(db):
    """Puits C : lat=5.5, lon=-3.5 — environ 165 km de A."""
    p, _ = Puits.objects.get_or_create(
        nom="PUITS-GPS-C",
        defaults={
            "statut": StatutPuits.SEC,
            "latitude_dd": 5.5,
            "longitude_dd": -3.5,
        },
    )
    return p


@pytest.fixture
def puits_sans_coordonnees(db):
    """Puits sans coordonnées GPS — ne doit jamais apparaître."""
    p, _ = Puits.objects.get_or_create(
        nom="PUITS-GPS-NOCOORD",
        defaults={"statut": StatutPuits.SEC},
    )
    return p


# ---------------------------------------------------------------------------
# Tests d'accès
# ---------------------------------------------------------------------------

def test_recherche_gps_redirige_non_authentifie(client):
    rep = client.get(reverse(URL))
    assert rep.status_code == 302
    assert "/connexion/" in rep["Location"]


def test_recherche_gps_page_vide_accessible(client, lecteur):
    """Sans paramètres, la page s'affiche sans erreur."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL))
    assert rep.status_code == 200
    assert rep.context["recherche_effectuee"] is False


# ---------------------------------------------------------------------------
# Tests de validation des paramètres
# ---------------------------------------------------------------------------

def test_lat_invalide_affiche_erreur(client, lecteur):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=pas-un-nb&lon=-4.5&rayon_km=50")
    assert rep.status_code == 200
    assert "lat" in rep.context["erreurs"]
    assert rep.context["recherche_effectuee"] is False


def test_lon_hors_bornes_affiche_erreur(client, lecteur):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=10.0&rayon_km=50")
    assert rep.status_code == 200
    assert "lon" in rep.context["erreurs"]


def test_rayon_negatif_affiche_erreur(client, lecteur):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=-10")
    assert rep.status_code == 200
    assert "rayon_km" in rep.context["erreurs"]


def test_rayon_trop_grand_affiche_erreur(client, lecteur):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=9999")
    assert rep.status_code == 200
    assert "rayon_km" in rep.context["erreurs"]


def test_lat_hors_bornes_affiche_erreur(client, lecteur):
    """Latitude = 0.5 est hors de la zone CI [1.0, 8.0]."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=0.5&lon=-4.5&rayon_km=50")
    assert rep.status_code == 200
    assert "lat" in rep.context["erreurs"]


# ---------------------------------------------------------------------------
# Tests de recherche
# ---------------------------------------------------------------------------

def test_recherche_rayon_20km_trouve_puits_proches(
    client, lecteur, puits_gps_a, puits_gps_b, puits_gps_c
):
    """Rayon 20 km autour de A : A et B dedans, C dehors (~165 km)."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=20")
    assert rep.status_code == 200
    assert rep.context["recherche_effectuee"] is True
    noms = [p.nom for p in rep.context["resultats"]]
    assert "PUITS-GPS-A" in noms
    assert "PUITS-GPS-B" in noms
    assert "PUITS-GPS-C" not in noms


def test_recherche_rayon_200km_trouve_tous(
    client, lecteur, puits_gps_a, puits_gps_b, puits_gps_c
):
    """Rayon 200 km autour de A : les trois puits sont inclus."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=200")
    noms = [p.nom for p in rep.context["resultats"]]
    assert "PUITS-GPS-A" in noms
    assert "PUITS-GPS-B" in noms
    assert "PUITS-GPS-C" in noms


def test_recherche_puits_sans_coordonnees_exclus(
    client, lecteur, puits_gps_a, puits_sans_coordonnees
):
    """Les puits sans coordonnées GPS ne doivent jamais apparaître."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=500")
    noms = [p.nom for p in rep.context["resultats"]]
    assert "PUITS-GPS-NOCOORD" not in noms


def test_resultats_tries_par_distance(
    client, lecteur, puits_gps_a, puits_gps_b, puits_gps_c
):
    """Les résultats doivent être triés par distance croissante."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=200")
    resultats = rep.context["resultats"]
    distances = [p.distance_km for p in resultats]
    assert distances == sorted(distances)


def test_distance_annotee_raisonnable(client, lecteur, puits_gps_a, puits_gps_b):
    """La distance annotée entre A et B doit être entre 10 et 25 km."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=50")
    resultats = {p.nom: p.distance_km for p in rep.context["resultats"]}
    # A est au point d'origine (distance ≈ 0)
    assert resultats["PUITS-GPS-A"] < 1.0
    # B est à ~15 km
    assert 10.0 < resultats["PUITS-GPS-B"] < 25.0


def test_rayon_0_exclut_tout_sauf_origine(client, lecteur, puits_gps_a, puits_gps_b):
    """Rayon 1 km : seul le puits à l'origine exacte est inclus."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=1")
    noms = [p.nom for p in rep.context["resultats"]]
    assert "PUITS-GPS-A" in noms
    assert "PUITS-GPS-B" not in noms


def test_champs_formulaire_repopules(client, lecteur):
    """Les valeurs lat/lon/rayon sont reprises dans le formulaire après soumission."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5000&lon=-4.5000&rayon_km=50")
    assert b'value="4.5000"' in rep.content
    assert b'value="-4.5000"' in rep.content
    assert b'value="50"' in rep.content


def test_page_affiche_lien_detail_puits(client, lecteur, puits_gps_a):
    """Le lien « Voir » mène à la fiche détail du puits."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?lat=4.5&lon=-4.5&rayon_km=10")
    url_detail = reverse("puits:detail", kwargs={"pk": puits_gps_a.pk})
    assert url_detail.encode() in rep.content
