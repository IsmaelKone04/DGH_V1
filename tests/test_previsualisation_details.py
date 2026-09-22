# -*- coding: utf-8 -*-
"""Tests de la prévisualisation enrichie avec les nouveaux puits (#20).

Couvre : présence de nouveaux_puits_details dans le dry-run,
affichage dans le template, comportement si aucun nouveau puits.
"""

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport

URL_PREVISU = "imports:previsualiser"

RAPPORT_AVEC_NOUVEAUX = {
    "nb_lus": 5,
    "nb_nouveaux": 2,
    "nb_mis_a_jour": 1,
    "nb_inchanges": 2,
    "nb_quarantaine": 0,
    "quarantaine_details": [],
    "mises_a_jour_details": [],
    "nouveaux_puits_details": [
        {"nom": "TEST-1", "bloc": "CI-101", "statut": "GAZ", "type": "EXPLORATION", "environnement": "OFFSHORE"},
        {"nom": "ALPHA-2", "bloc": "CI-520", "statut": "HUILE", "type": "DEVELOPPEMENT", "environnement": "ONSHORE"},
    ],
}

RAPPORT_SANS_NOUVEAUX = {
    "nb_lus": 3,
    "nb_nouveaux": 0,
    "nb_mis_a_jour": 1,
    "nb_inchanges": 2,
    "nb_quarantaine": 0,
    "quarantaine_details": [],
    "mises_a_jour_details": [],
    "nouveaux_puits_details": [],
}

RAPPORT_SANS_CLE = {
    "nb_lus": 3,
    "nb_nouveaux": 2,
    "nb_mis_a_jour": 0,
    "nb_inchanges": 0,
    "nb_quarantaine": 0,
    "quarantaine_details": [],
    "mises_a_jour_details": [],
    # Pas de clé nouveaux_puits_details (anciens rapports sans #20)
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_p20(db):
    return Utilisateur.objects.create_user(
        username="admin_p20",
        email="admin_p20@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def entree_avec_nouveaux(db, admin_p20):
    return HistoriqueImport.objects.create(
        utilisateur=admin_p20,
        nom_fichier="previsu_p20.xlsx",
        statut=StatutImport.DRY_RUN,
        nb_puits_lus=5,
        nb_puits_nouveaux=2,
        nb_puits_mis_a_jour=1,
        nb_puits_inchanges=2,
        nb_quarantaine=0,
        rapport_json=RAPPORT_AVEC_NOUVEAUX,
    )


@pytest.fixture
def entree_sans_nouveaux(db, admin_p20):
    return HistoriqueImport.objects.create(
        utilisateur=admin_p20,
        nom_fichier="previsu_sans_nouveaux.xlsx",
        statut=StatutImport.DRY_RUN,
        nb_puits_lus=3,
        nb_puits_nouveaux=0,
        nb_puits_mis_a_jour=1,
        nb_puits_inchanges=2,
        nb_quarantaine=0,
        rapport_json=RAPPORT_SANS_NOUVEAUX,
    )


@pytest.fixture
def entree_sans_cle(db, admin_p20):
    """Rapport sans la clé nouveaux_puits_details (rétro-compatibilité)."""
    return HistoriqueImport.objects.create(
        utilisateur=admin_p20,
        nom_fichier="previsu_sans_cle.xlsx",
        statut=StatutImport.DRY_RUN,
        nb_puits_lus=3,
        nb_puits_nouveaux=2,
        nb_puits_mis_a_jour=0,
        nb_puits_inchanges=0,
        nb_quarantaine=0,
        rapport_json=RAPPORT_SANS_CLE,
    )


# ---------------------------------------------------------------------------
# Tests : contenu du rapport dry-run
# ---------------------------------------------------------------------------

class TestRapportDryRunNouveauxPuits:

    @pytest.mark.django_db
    def test_rapport_contient_clef_nouveaux_puits_details(self, entree_avec_nouveaux):
        """La clé nouveaux_puits_details doit être présente dans le rapport."""
        rapport = entree_avec_nouveaux.rapport_json
        assert "nouveaux_puits_details" in rapport

    @pytest.mark.django_db
    def test_nb_nouveaux_puits_correct(self, entree_avec_nouveaux):
        details = entree_avec_nouveaux.rapport_json["nouveaux_puits_details"]
        assert len(details) == 2

    @pytest.mark.django_db
    def test_champs_present_dans_detail(self, entree_avec_nouveaux):
        detail = entree_avec_nouveaux.rapport_json["nouveaux_puits_details"][0]
        for cle in ("nom", "bloc", "statut", "type", "environnement"):
            assert cle in detail, f"Clé manquante : {cle}"

    @pytest.mark.django_db
    def test_valeurs_correctes(self, entree_avec_nouveaux):
        details = entree_avec_nouveaux.rapport_json["nouveaux_puits_details"]
        noms = [d["nom"] for d in details]
        assert "TEST-1" in noms
        assert "ALPHA-2" in noms

    @pytest.mark.django_db
    def test_rapport_sans_nouveaux_liste_vide(self, entree_sans_nouveaux):
        details = entree_sans_nouveaux.rapport_json.get("nouveaux_puits_details", [])
        assert details == []


# ---------------------------------------------------------------------------
# Tests : vue previsualiser
# ---------------------------------------------------------------------------

class TestVuePrevisualisationNouveauxPuits:

    @pytest.mark.django_db
    def test_previsu_200_avec_nouveaux(self, client, admin_p20, entree_avec_nouveaux):
        connecter(client, admin_p20)
        r = client.get(reverse(URL_PREVISU, kwargs={"pk": entree_avec_nouveaux.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_previsu_200_sans_nouveaux(self, client, admin_p20, entree_sans_nouveaux):
        connecter(client, admin_p20)
        r = client.get(reverse(URL_PREVISU, kwargs={"pk": entree_sans_nouveaux.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_previsu_200_sans_cle(self, client, admin_p20, entree_sans_cle):
        """Rétro-compatibilité : un rapport sans nouveaux_puits_details ne doit pas planter."""
        connecter(client, admin_p20)
        r = client.get(reverse(URL_PREVISU, kwargs={"pk": entree_sans_cle.pk}))
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Tests : template
# ---------------------------------------------------------------------------

def _ctx_base(entree):
    return {"entree": entree}


class TestTemplatePrevisualisation:

    CONTEXTE_AVEC = {
        "entree": type("E", (), {
            "pk": 1,
            "nom_fichier": "test.xlsx",
            "statut": "DRY_RUN",
            "nb_puits_lus": 5,
            "nb_puits_nouveaux": 2,
            "nb_puits_mis_a_jour": 1,
            "nb_puits_inchanges": 2,
            "nb_quarantaine": 0,
            "rapport_json": RAPPORT_AVEC_NOUVEAUX,
            "message_erreur": "",
        })(),
    }

    CONTEXTE_SANS = {
        "entree": type("E", (), {
            "pk": 2,
            "nom_fichier": "test2.xlsx",
            "statut": "DRY_RUN",
            "nb_puits_lus": 3,
            "nb_puits_nouveaux": 0,
            "nb_puits_mis_a_jour": 1,
            "nb_puits_inchanges": 2,
            "nb_quarantaine": 0,
            "rapport_json": RAPPORT_SANS_NOUVEAUX,
            "message_erreur": "",
        })(),
    }

    @pytest.mark.django_db
    def test_titre_nouveaux_puits_present(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "Nouveaux puits à créer" in html

    @pytest.mark.django_db
    def test_nom_puits_affiche(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "TEST-1" in html
        assert "ALPHA-2" in html

    @pytest.mark.django_db
    def test_colonnes_affichees(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        for col in ("Nom", "Bloc", "Statut", "Type", "Environnement"):
            assert col in html, f"Colonne manquante : {col}"

    @pytest.mark.django_db
    def test_bloc_affiche(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "CI-101" in html
        assert "CI-520" in html

    @pytest.mark.django_db
    def test_section_absente_si_aucun_nouveau(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_SANS)
        assert "Nouveaux puits à créer" not in html

    @pytest.mark.django_db
    def test_compteurs_toujours_affiches(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "Puits lus" in html
        assert "Nouveaux" in html
        assert "Mis à jour" in html

    @pytest.mark.django_db
    def test_boutons_confirmation_presents(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "Confirmer" in html
        assert "Annuler" in html

    @pytest.mark.django_db
    def test_header_vert_tableau_nouveaux(self):
        html = render_to_string("imports/previsualisation.html", self.CONTEXTE_AVEC)
        assert "table-success" in html
