# -*- coding: utf-8 -*-
"""Tests de la recherche globale unifiée (#10)."""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_rech",
        email="lecteur_rech@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_ivco(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-11")
    p, _ = Puits.objects.get_or_create(nom="IVCO-TEST-RG", defaults={"statut": StatutPuits.GAZ, "bloc": bloc})
    return p


@pytest.fixture
def puits_alpha(db):
    p, _ = Puits.objects.get_or_create(nom="ALPHA-TEST-RG", defaults={"statut": StatutPuits.SEC})
    return p


@pytest.fixture
def bloc_ci520(db):
    b, _ = Bloc.objects.get_or_create(code="CI-520")
    return b


@pytest.fixture
def forage_ivco(db, puits_ivco):
    f, _ = Forage.objects.get_or_create(puits=puits_ivco, annee=2015)
    return f


URL = "puits:recherche_globale"


def test_recherche_redirige_non_authentifie(client):
    rep = client.get(reverse(URL))
    assert rep.status_code == 302
    assert "/connexion/" in rep["Location"]


def test_recherche_sans_terme_affiche_page(client, lecteur):
    """Sans terme, la page s'affiche vide (pas d'erreur)."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL))
    assert rep.status_code == 200
    assert rep.context["nb_total"] == 0
    assert rep.context["q"] == ""


def test_recherche_terme_court_renvoie_zero(client, lecteur, puits_ivco):
    """Un terme d'un seul caractère ne déclenche pas la recherche."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=I")
    assert rep.status_code == 200
    assert rep.context["nb_total"] == 0


def test_recherche_trouve_puits_par_nom(client, lecteur, puits_ivco):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=IVCO-TEST")
    assert rep.status_code == 200
    assert rep.context["nb_total"] >= 1
    noms = [p.nom for p in rep.context["resultats_puits"]]
    assert "IVCO-TEST-RG" in noms


def test_recherche_insensible_casse(client, lecteur, puits_ivco):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=ivco-test")
    noms = [p.nom for p in rep.context["resultats_puits"]]
    assert "IVCO-TEST-RG" in noms


def test_recherche_trouve_bloc(client, lecteur, bloc_ci520):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=CI-5")
    assert rep.status_code == 200
    codes = [b.code for b in rep.context["resultats_blocs"]]
    assert "CI-520" in codes


def test_recherche_forages_separement_si_puits_absent(client, lecteur, puits_alpha, forage_ivco):
    """
    Forages dont le puits ne figure pas dans resultats_puits apparaissent
    dans resultats_forages.
    """
    connecter(client, lecteur)
    # Recherche sur "IVCO-TEST" : puits_ivco sera dans resultats_puits
    # => le forage_ivco NE doit PAS apparaître dans resultats_forages (doublon évité)
    rep = client.get(reverse(URL) + "?q=IVCO-TEST")
    puits_ids = {p.pk for p in rep.context["resultats_puits"]}
    for f in rep.context["resultats_forages"]:
        assert f.puits_id not in puits_ids


def test_recherche_terme_inexistant(client, lecteur):
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=ZZZZINEXISTANT")
    assert rep.context["nb_total"] == 0
    assert b"Aucun r\xc3\xa9sultat" in rep.content


def test_recherche_navbar_present_dans_base(client, lecteur):
    """La barre de recherche est présente dans toutes les pages (base.html)."""
    connecter(client, lecteur)
    rep = client.get(reverse("accueil"))
    assert b'name="q"' in rep.content
    assert b"recherche" in rep.content


def test_recherche_puits_supprimes_exclus(client, lecteur):
    """Les puits supprimés logiquement n'apparaissent pas dans les résultats."""
    Puits.objects.create(nom="DELETED-1", est_supprime=True)
    connecter(client, lecteur)
    rep = client.get(reverse(URL) + "?q=DELETED")
    noms = [p.nom for p in rep.context["resultats_puits"]]
    assert "DELETED-1" not in noms
