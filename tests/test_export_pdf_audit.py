# -*- coding: utf-8 -*-
"""Tests de l'export PDF du journal d'audit (correction #26)."""

import pytest

from tests.conftest import connecter
from unittest.mock import patch, MagicMock
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="admin_pdf",
        email="admin_pdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire_user(db):
    return Utilisateur.objects.create_user(
        username="gest_pdf",
        email="gest_pdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


# ---------------------------------------------------------------------------
# Tests de la vue — export PDF
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestExportPdfAudit:

    def _login_admin(self, client, admin_user):
        connecter(client, admin_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()

    def test_export_pdf_retourne_pdf(self, client, admin_user):
        """L'export PDF retourne un Content-Type application/pdf."""
        self._login_admin(client, admin_user)
        reponse = client.get(reverse("audit:journal"), {"format": "pdf"})
        assert reponse.status_code == 200
        assert reponse["Content-Type"] == "application/pdf"

    def test_export_pdf_header_disposition(self, client, admin_user):
        """Le PDF est proposé en téléchargement avec un nom de fichier audit_*.pdf."""
        self._login_admin(client, admin_user)
        reponse = client.get(reverse("audit:journal"), {"format": "pdf"})
        assert reponse.status_code == 200
        disposition = reponse.get("Content-Disposition", "")
        assert "attachment" in disposition
        assert "audit_" in disposition
        assert ".pdf" in disposition

    def test_export_pdf_non_vide(self, client, admin_user):
        """Le corps de la réponse PDF n'est pas vide (PDF généré)."""
        self._login_admin(client, admin_user)
        reponse = client.get(reverse("audit:journal"), {"format": "pdf"})
        assert len(reponse.content) > 100  # Un PDF valide contient au moins l'en-tête %PDF-

    def test_export_pdf_acces_interdit_gestionnaire(self, client, gestionnaire_user):
        """Un Gestionnaire ne peut pas accéder à l'export PDF (403)."""
        connecter(client, gestionnaire_user)
        session = client.session
        session["_2fa_verifie"] = True
        session.save()
        reponse = client.get(reverse("audit:journal"), {"format": "pdf"})
        assert reponse.status_code in (302, 403)

    def test_export_pdf_acces_interdit_anonyme(self, client):
        """Un utilisateur non authentifié est redirigé."""
        reponse = client.get(reverse("audit:journal"), {"format": "pdf"})
        assert reponse.status_code == 302

    def test_export_pdf_avec_filtres_actifs(self, client, admin_user):
        """L'export PDF avec filtres retourne quand même un PDF valide."""
        self._login_admin(client, admin_user)
        reponse = client.get(
            reverse("audit:journal"),
            {"format": "pdf", "action": "+", "table": "HistoricalPuits"},
        )
        assert reponse.status_code == 200
        assert reponse["Content-Type"] == "application/pdf"

    def test_export_pdf_erreur_pisa_retourne_500(self, client, admin_user):
        """Une erreur xhtml2pdf retourne un HTTP 500 avec message explicite."""
        self._login_admin(client, admin_user)

        # Simuler un échec de pisa.CreatePDF
        mock_result = MagicMock()
        mock_result.err = 1

        with patch("xhtml2pdf.pisa.CreatePDF", return_value=mock_result):
            reponse = client.get(reverse("audit:journal"), {"format": "pdf"})

        assert reponse.status_code == 500

    def test_bouton_pdf_present_dans_template(self, client, admin_user):
        """Le bouton 'Exporter PDF' est présent dans le template du journal."""
        self._login_admin(client, admin_user)
        reponse = client.get(reverse("audit:journal"))
        assert reponse.status_code == 200
        contenu = reponse.content.decode("utf-8")
        assert "format=pdf" in contenu
        assert "Exporter PDF" in contenu


# ---------------------------------------------------------------------------
# Tests de la fonction _export_pdf directement
# ---------------------------------------------------------------------------

class TestFonctionExportPdf:

    def test_export_pdf_retourne_httpresponse(self):
        """_export_pdf retourne un HttpResponse avec le bon content-type."""
        from apps.audit.views import _export_pdf
        entrees = []
        reponse = _export_pdf(entrees, "")
        assert reponse.status_code == 200
        assert reponse["Content-Type"] == "application/pdf"

    def test_export_pdf_avec_entrees(self):
        """_export_pdf génère un PDF non vide même avec des entrées."""
        from apps.audit.views import _export_pdf
        from datetime import datetime, timezone

        entrees = [
            {
                "table": "Puits",
                "table_cle": "HistoricalPuits",
                "action": "Création",
                "action_code": "+",
                "date": datetime(2024, 6, 1, 10, 0, 0, tzinfo=timezone.utc),
                "utilisateur": None,
                "objet_id": 42,
            }
        ]
        reponse = _export_pdf(entrees, "Table : Puits · Action : Création")
        assert reponse.status_code == 200
        assert len(reponse.content) > 100
