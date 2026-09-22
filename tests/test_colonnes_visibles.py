# -*- coding: utf-8 -*-
"""Tests de la sélection de colonnes visibles (#14).

Couvre les listes puits (puits:liste) et forages (puits:liste_forages).
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.puits.views import (
    _COLONNES_FORAGES_DEFAUT,
    _COLONNES_FORAGES_DISPO,
    _COLONNES_PUITS_DEFAUT,
    _COLONNES_PUITS_DISPO,
    _resoudre_colonnes,
)

URL_PUITS = "puits:liste"
URL_FORAGES = "puits:liste_forages"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur_cols",
        email="lecteur_cols@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def puits_cols(db):
    p, _ = Puits.objects.get_or_create(
        nom="PUITS-COL-TEST",
        defaults={"statut": StatutPuits.GAZ},
    )
    return p


@pytest.fixture
def forage_cols(db, puits_cols):
    f, _ = Forage.objects.get_or_create(
        puits=puits_cols,
        annee=2010,
        defaults={"td_m": 2500},
    )
    return f


# ---------------------------------------------------------------------------
# Tests unitaires : _resoudre_colonnes
# ---------------------------------------------------------------------------

class _MockQueryDict:
    def __init__(self, cols=""):
        self._cols = cols

    def get(self, key, default=""):
        if key == "cols":
            return self._cols
        return default


class MockRequest:
    """Simule request.GET pour tester _resoudre_colonnes sans HTTP."""
    def __init__(self, cols=""):
        self.GET = _MockQueryDict(cols=cols)


def test_resoudre_colonnes_defaut_sans_parametre():
    """Sans ?cols=, retourne les colonnes par défaut."""
    req = MockRequest(cols="")
    visibles, _ = _resoudre_colonnes(req, _COLONNES_FORAGES_DISPO, _COLONNES_FORAGES_DEFAUT, "puits")
    assert visibles == _COLONNES_FORAGES_DEFAUT


def test_resoudre_colonnes_subset_valide():
    """?cols=puits,bloc retourne exactement {puits, bloc}."""
    req = MockRequest(cols="puits,bloc")
    visibles, cols_str = _resoudre_colonnes(req, _COLONNES_FORAGES_DISPO, _COLONNES_FORAGES_DEFAUT, "puits")
    assert visibles == {"puits", "bloc"}
    assert "puits" in cols_str
    assert "bloc" in cols_str


def test_resoudre_colonnes_toujours_inclut_obligatoire():
    """Même si 'puits' est absent de ?cols=, il est toujours inclus."""
    req = MockRequest(cols="bloc,operateur")
    visibles, _ = _resoudre_colonnes(req, _COLONNES_FORAGES_DISPO, _COLONNES_FORAGES_DEFAUT, "puits")
    assert "puits" in visibles


def test_resoudre_colonnes_id_invalide_ignore():
    """Un ID de colonne inconnu est silencieusement ignoré."""
    req = MockRequest(cols="puits,colonne_inexistante,bloc")
    visibles, _ = _resoudre_colonnes(req, _COLONNES_FORAGES_DISPO, _COLONNES_FORAGES_DEFAUT, "puits")
    assert "colonne_inexistante" not in visibles
    assert "puits" in visibles
    assert "bloc" in visibles


def test_resoudre_colonnes_puits_defaut():
    """Les colonnes par défaut pour la liste puits incluent les 8 colonnes."""
    req = MockRequest(cols="")
    visibles, _ = _resoudre_colonnes(req, _COLONNES_PUITS_DISPO, _COLONNES_PUITS_DEFAUT, "nom")
    assert visibles == _COLONNES_PUITS_DEFAUT
    assert "nom" in visibles


# ---------------------------------------------------------------------------
# Tests HTTP : liste forages
# ---------------------------------------------------------------------------

def test_forages_colonnes_defaut_dans_contexte(client, lecteur, forage_cols):
    """Sans ?cols=, le contexte inclut les colonnes par défaut."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES))
    assert rep.status_code == 200
    assert rep.context["colonnes_visibles"] == _COLONNES_FORAGES_DEFAUT


def test_forages_colonnes_subset_via_param(client, lecteur, forage_cols):
    """?cols=puits,bloc limite colonnes_visibles à {puits, bloc}."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES) + "?cols=puits,bloc")
    assert rep.status_code == 200
    assert rep.context["colonnes_visibles"] == {"puits", "bloc"}


def test_forages_contracteur_masque_par_defaut(client, lecteur, forage_cols):
    """La colonne 'contracteur' est masquée dans les colonnes par défaut."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES))
    assert "contracteur" not in rep.context["colonnes_visibles"]


def test_forages_contracteur_visible_si_demande(client, lecteur, forage_cols):
    """?cols=puits,contracteur rend la colonne contracteur visible."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES) + "?cols=puits,contracteur")
    assert "contracteur" in rep.context["colonnes_visibles"]


def test_forages_puits_toujours_visible_meme_si_absent(client, lecteur, forage_cols):
    """Même sans 'puits' dans ?cols=, la colonne puits est présente."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES) + "?cols=bloc,operateur")
    assert "puits" in rep.context["colonnes_visibles"]


def test_forages_colonnes_disponibles_dans_contexte(client, lecteur):
    """colonnes_disponibles est transmis au template pour le sélecteur."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES))
    assert rep.context["colonnes_disponibles"] == _COLONNES_FORAGES_DISPO


def test_forages_selecteur_present_dans_page(client, lecteur):
    """Le widget de sélection de colonnes est présent dans la page HTML."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES))
    assert b"Colonnes" in rep.content
    assert b"chk-col-forages" in rep.content


def test_forages_cols_str_dans_filtres(client, lecteur, forage_cols):
    """cols_str est intégré dans filtres pour les liens de pagination/export."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_FORAGES) + "?cols=puits,td_m")
    assert rep.context["filtres"]["cols"] != ""


# ---------------------------------------------------------------------------
# Tests HTTP : liste puits
# ---------------------------------------------------------------------------

def test_puits_colonnes_defaut_dans_contexte(client, lecteur, puits_cols):
    """Sans ?cols=, le contexte inclut les colonnes par défaut."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS))
    assert rep.status_code == 200
    assert rep.context["colonnes_visibles"] == _COLONNES_PUITS_DEFAUT


def test_puits_colonnes_subset_via_param(client, lecteur, puits_cols):
    """?cols=nom,statut limite colonnes_visibles à {nom, statut}."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS) + "?cols=nom,statut")
    assert rep.context["colonnes_visibles"] == {"nom", "statut"}


def test_puits_nom_toujours_visible(client, lecteur, puits_cols):
    """Même sans 'nom' dans ?cols=, la colonne nom est présente."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS) + "?cols=bloc,statut")
    assert "nom" in rep.context["colonnes_visibles"]


def test_puits_selecteur_present_dans_page(client, lecteur):
    """Le widget de sélection de colonnes est présent dans la page HTML."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS))
    assert b"Colonnes" in rep.content
    assert b"chk-col-puits" in rep.content


def test_puits_colonne_masquee_absente_du_html(client, lecteur, puits_cols):
    """Une colonne masquée n'a pas son en-tête dans le HTML du tableau."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS) + "?cols=nom,statut")
    assert b"pchk_environnement" in rep.content
    assert b">Env.<" not in rep.content


def test_puits_colonnes_disponibles_dans_contexte(client, lecteur):
    """colonnes_disponibles est transmis au template pour le sélecteur."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS))
    assert rep.context["colonnes_disponibles"] == _COLONNES_PUITS_DISPO


def test_puits_cols_transmis_dans_params_filtres(client, lecteur, puits_cols):
    """Le param ?cols= est conservé dans params_filtres (liens pagination/export)."""
    connecter(client, lecteur)
    rep = client.get(reverse(URL_PUITS) + "?cols=nom,bloc,statut")
    assert "cols=nom" in rep.context["params_filtres"] or "cols=" in rep.context["params_filtres"]
