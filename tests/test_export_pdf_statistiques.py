# -*- coding: utf-8 -*-
"""Tests export PDF du rapport statistique via WeasyPrint (#16).

Couvre : vue exporter_pdf_statistiques (HTTP) + template rapport_statistiques_pdf.html.
"""

import sys
from unittest import mock

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits
from apps.referentiels.models import Bloc, Operateur

URL = "puits:export_pdf_statistiques"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur_statpdf(db):
    return Utilisateur.objects.create_user(
        username="lect_statpdf",
        email="lect_statpdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire_statpdf(db):
    return Utilisateur.objects.create_user(
        username="gest_statpdf",
        email="gest_statpdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def donnees_statpdf(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-902")
    oper, _ = Operateur.objects.get_or_create(nom="OPER-STATPDF")
    p, _ = Puits.objects.get_or_create(
        nom="STATPDF-PUITS-1",
        defaults={
            "statut": StatutPuits.HUILE,
            "bloc": bloc,
            "operateur": oper,
            "est_supprime": False,
        },
    )
    return {"puits": p}


@pytest.fixture
def mock_weasy_statpdf(monkeypatch):
    """Remplace WeasyPrint dans sys.modules (GTK non dispo en test Windows)."""
    faux_instance = mock.MagicMock()
    faux_instance.write_pdf.return_value = b"%PDF-stats"
    faux_module = mock.MagicMock()
    faux_module.HTML.return_value = faux_instance
    monkeypatch.setitem(sys.modules, "weasyprint", faux_module)
    return faux_module


# ---------------------------------------------------------------------------
# Tests HTTP : vue exporter_pdf_statistiques
# ---------------------------------------------------------------------------

class TestExportPDFStatistiques:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse(URL))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces_200(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_gestionnaire_acces_200(self, client, gestionnaire_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, gestionnaire_statpdf)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_content_type_pdf(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert "application/pdf" in r["Content-Type"]

    @pytest.mark.django_db
    def test_content_disposition_attachment(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert "attachment" in r["Content-Disposition"]
        assert ".pdf" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_nom_fichier_contient_statistiques(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert "statistiques" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_contenu_pdf_retourne(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert r.content == b"%PDF-stats"

    @pytest.mark.django_db
    def test_weasyprint_appele_une_fois(self, client, lecteur_statpdf, donnees_statpdf, mock_weasy_statpdf):
        connecter(client, lecteur_statpdf)
        client.get(reverse(URL))
        assert mock_weasy_statpdf.HTML.called
        mock_weasy_statpdf.HTML.return_value.write_pdf.assert_called_once()

    @pytest.mark.django_db
    def test_base_vide_200(self, client, lecteur_statpdf, mock_weasy_statpdf):
        """Export PDF sur base vide : 200 sans erreur."""
        connecter(client, lecteur_statpdf)
        r = client.get(reverse(URL))
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Tests du template rapport_statistiques_pdf.html
# ---------------------------------------------------------------------------

class TestTemplateStatistiquesPDF:

    CONTEXTE_BASE = {
        "total": 3,
        "par_statut": [
            {"key": "HUILE", "label": "Huile", "total": 2},
            {"key": "GAZ", "label": "Gaz", "total": 1},
        ],
        "par_type": [
            {"key": "EXPLORATION", "label": "Exploration", "total": 3},
        ],
        "par_bloc": [
            {"label": "CI-902", "total": 2},
            {"label": "Sans bloc", "total": 1},
        ],
        "par_operateur": [
            {"label": "OPER-STATPDF", "total": 3},
        ],
        "par_decennie": [
            {"label": "1990s", "total": 1},
            {"label": "2000s", "total": 2},
        ],
        "date_generation": "19/06/2026 10:00",
        "utilisateur": "admin@sigfor.ci",
    }

    @pytest.mark.django_db
    def test_total_affiche(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "3" in html
        assert "puits actif" in html

    @pytest.mark.django_db
    def test_sections_presentes(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "Par statut" in html
        assert "Par type" in html
        assert "Par décennie" in html
        assert "Par opérateur" in html
        assert "Par bloc" in html

    @pytest.mark.django_db
    def test_donnees_statut_presentes(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "Huile" in html
        assert "Gaz" in html

    @pytest.mark.django_db
    def test_donnees_bloc_presentes(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "CI-902" in html
        assert "Sans bloc" in html

    @pytest.mark.django_db
    def test_donnees_decennie_presentes(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "1990s" in html
        assert "2000s" in html

    @pytest.mark.django_db
    def test_date_et_utilisateur_presents(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "19/06/2026 10:00" in html
        assert "admin@sigfor.ci" in html

    @pytest.mark.django_db
    def test_aucun_puits_message(self):
        contexte = {**self.CONTEXTE_BASE, "total": 0}
        html = render_to_string("puits/rapport_statistiques_pdf.html", contexte)
        assert "Aucun puits actif" in html

    @pytest.mark.django_db
    def test_titre_document_present(self):
        html = render_to_string("puits/rapport_statistiques_pdf.html", self.CONTEXTE_BASE)
        assert "Rapport statistique" in html
        assert "SIGFOR" in html
