# -*- coding: utf-8 -*-
"""Tests de la vue de consultation de quarantaine (#19).

Couvre : accès (rôles), filtres (feuille, règle, texte), stats, template.
"""

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport

URL = "imports:quarantaine"

RAPPORT_JSON_EXEMPLE = {
    "nb_lus": 10,
    "nb_nouveaux": 3,
    "nb_mis_a_jour": 2,
    "nb_inchanges": 3,
    "nb_quarantaine": 4,
    "quarantaine_details": [
        {"feuille": "Puits Chrono", "ligne": 5, "regle": "R2", "motif": "Statut inconnu", "valeur": "ACTIF"},
        {"feuille": "Puits Chrono", "ligne": 8, "regle": "R4", "motif": "Bloc non reconnu", "valeur": "CI ZZZ"},
        {"feuille": "Puits forés depuis 1956", "ligne": 12, "regle": "R5", "motif": "Latitude hors bornes", "valeur": "15.0"},
        {"feuille": "Puits forés depuis 1956", "ligne": 20, "regle": "R2", "motif": "Statut inconnu", "valeur": "INCONNUE"},
    ],
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_q(db):
    return Utilisateur.objects.create_user(
        username="admin_q19",
        email="admin_q19@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire_q(db):
    return Utilisateur.objects.create_user(
        username="gest_q19",
        email="gest_q19@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def entree_quarantaine(db, admin_q):
    return HistoriqueImport.objects.create(
        utilisateur=admin_q,
        nom_fichier="test_q19.xlsx",
        statut=StatutImport.CONFIRME,
        nb_quarantaine=4,
        rapport_json=RAPPORT_JSON_EXEMPLE,
    )


@pytest.fixture
def entree_vide(db, admin_q):
    """Import sans aucune quarantaine."""
    return HistoriqueImport.objects.create(
        utilisateur=admin_q,
        nom_fichier="vide_q19.xlsx",
        statut=StatutImport.CONFIRME,
        nb_quarantaine=0,
        rapport_json={"nb_lus": 5, "quarantaine_details": []},
    )


# ---------------------------------------------------------------------------
# Tests de contrôle d'accès
# ---------------------------------------------------------------------------

class TestAccesQuarantaine:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, entree_quarantaine):
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        assert r.status_code in (302, 403)

    @pytest.mark.django_db
    def test_gestionnaire_refuse(self, client, gestionnaire_q, entree_quarantaine):
        connecter(client, gestionnaire_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_acces_200(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_404_si_import_inexistant(self, client, admin_q):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": 99999}))
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Tests du contexte (données transmises au template)
# ---------------------------------------------------------------------------

class TestContexteQuarantaine:

    @pytest.mark.django_db
    def test_cles_contexte_presentes(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        for cle in ("entree", "lignes", "nb_total", "nb_affiches",
                    "feuilles_dispo", "regles_dispo", "stats_regle", "stats_feuille"):
            assert cle in r.context, f"Clé manquante : {cle}"

    @pytest.mark.django_db
    def test_nb_total_correct(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        assert r.context["nb_total"] == 4

    @pytest.mark.django_db
    def test_sans_filtre_toutes_lignes_affichees(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        assert r.context["nb_affiches"] == 4

    @pytest.mark.django_db
    def test_feuilles_dispo_correctes(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        feuilles = r.context["feuilles_dispo"]
        assert "Puits Chrono" in feuilles
        assert "Puits forés depuis 1956" in feuilles

    @pytest.mark.django_db
    def test_regles_dispo_correctes(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        regles = r.context["regles_dispo"]
        assert "R2" in regles
        assert "R4" in regles
        assert "R5" in regles

    @pytest.mark.django_db
    def test_stats_regle_comptees(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        stats = r.context["stats_regle"]
        assert stats.get("R2") == 2
        assert stats.get("R4") == 1
        assert stats.get("R5") == 1

    @pytest.mark.django_db
    def test_stats_feuille_comptees(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_quarantaine.pk}))
        stats = r.context["stats_feuille"]
        assert stats.get("Puits Chrono") == 2
        assert stats.get("Puits forés depuis 1956") == 2

    @pytest.mark.django_db
    def test_quarantaine_vide_200(self, client, admin_q, entree_vide):
        connecter(client, admin_q)
        r = client.get(reverse(URL, kwargs={"pk": entree_vide.pk}))
        assert r.status_code == 200
        assert r.context["nb_total"] == 0


# ---------------------------------------------------------------------------
# Tests des filtres
# ---------------------------------------------------------------------------

class TestFiltresQuarantaine:

    @pytest.mark.django_db
    def test_filtre_feuille(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"feuille": "Puits Chrono"},
        )
        assert r.context["nb_affiches"] == 2
        for ligne in r.context["lignes"]:
            assert ligne["feuille"] == "Puits Chrono"

    @pytest.mark.django_db
    def test_filtre_regle(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"regle": "R2"},
        )
        assert r.context["nb_affiches"] == 2
        for ligne in r.context["lignes"]:
            assert ligne["regle"] == "R2"

    @pytest.mark.django_db
    def test_filtre_texte_motif(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"q": "Bloc non reconnu"},
        )
        assert r.context["nb_affiches"] == 1
        assert r.context["lignes"][0]["regle"] == "R4"

    @pytest.mark.django_db
    def test_filtre_texte_valeur(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"q": "CI ZZZ"},
        )
        assert r.context["nb_affiches"] == 1

    @pytest.mark.django_db
    def test_filtre_texte_insensible_casse(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"q": "statut inconnu"},
        )
        assert r.context["nb_affiches"] == 2

    @pytest.mark.django_db
    def test_filtres_cumules_feuille_et_regle(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"feuille": "Puits Chrono", "regle": "R2"},
        )
        assert r.context["nb_affiches"] == 1

    @pytest.mark.django_db
    def test_filtre_sans_resultats(self, client, admin_q, entree_quarantaine):
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"q": "inexistant_xyz_999"},
        )
        assert r.context["nb_affiches"] == 0
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_stats_inchangees_apres_filtre(self, client, admin_q, entree_quarantaine):
        """Les stats globales ne doivent pas être affectées par les filtres."""
        connecter(client, admin_q)
        r = client.get(
            reverse(URL, kwargs={"pk": entree_quarantaine.pk}),
            {"regle": "R2"},
        )
        assert r.context["nb_total"] == 4
        assert r.context["stats_regle"].get("R2") == 2


# ---------------------------------------------------------------------------
# Tests du template
# ---------------------------------------------------------------------------

class TestTemplateQuarantaine:

    CONTEXTE = {
        "entree": type("E", (), {
            "pk": 1,
            "nom_fichier": "test.xlsx",
            "date_import": __import__("datetime").datetime(2026, 1, 15, 10, 30),
            "get_statut_display": lambda self: "Import confirmé",
            "nb_quarantaine": 2,
        })(),
        "lignes": [
            {"feuille": "Feuille1", "ligne": 3, "regle": "R2", "motif": "Statut inconnu", "valeur": "XYZ"},
            {"feuille": "Feuille2", "ligne": 7, "regle": "R5", "motif": "Latitude hors bornes", "valeur": "99.0"},
        ],
        "nb_total": 2,
        "nb_affiches": 2,
        "feuilles_dispo": ["Feuille1", "Feuille2"],
        "regles_dispo": ["R2", "R5"],
        "filtre_feuille": "",
        "filtre_regle": "",
        "filtre_q": "",
        "stats_regle": {"R2": 1, "R5": 1},
        "stats_feuille": {"Feuille1": 1, "Feuille2": 1},
    }

    @pytest.mark.django_db
    def test_titre_present(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Rapport de quarantaine" in html

    @pytest.mark.django_db
    def test_nom_fichier_affiche(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "test.xlsx" in html

    @pytest.mark.django_db
    def test_colonnes_presentes(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        for col in ("Feuille", "Ligne", "Règle", "Motif", "Valeur source"):
            assert col in html, f"Colonne manquante : {col}"

    @pytest.mark.django_db
    def test_lignes_affichees(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Statut inconnu" in html
        assert "Latitude hors bornes" in html

    @pytest.mark.django_db
    def test_stats_par_regle_affichees(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Par règle ETL" in html
        assert "R2" in html
        assert "R5" in html

    @pytest.mark.django_db
    def test_stats_par_feuille_affichees(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Par feuille Excel" in html

    @pytest.mark.django_db
    def test_message_quarantaine_vide(self):
        ctx = {
            **self.CONTEXTE,
            "lignes": [],
            "nb_total": 0,
            "nb_affiches": 0,
            "stats_regle": {},
            "stats_feuille": {},
        }
        html = render_to_string("imports/quarantaine.html", ctx)
        assert "Aucune ligne en quarantaine" in html

    @pytest.mark.django_db
    def test_lien_exporter_excel_present(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Exporter Excel" in html

    @pytest.mark.django_db
    def test_filtres_presents(self):
        html = render_to_string("imports/quarantaine.html", self.CONTEXTE)
        assert "Feuille" in html
        assert "Règle ETL" in html
        assert "Recherche" in html
