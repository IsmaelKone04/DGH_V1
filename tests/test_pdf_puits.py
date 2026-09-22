# -*- coding: utf-8 -*-
"""Tests export PDF fiche puits via WeasyPrint (4.3.1.2)."""

import sys
from unittest import mock

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, ForageHorizon, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Formation, Operateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_pdf", email="lect_pdf@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_pdf", email="gest_pdf@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def puits_avec_forage(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-101")
    oper, _ = Operateur.objects.get_or_create(nom="CNPC-PDF")
    form, _ = Formation.objects.get_or_create(nom="Maestrichtien-PDF")
    p = Puits.objects.create(
        nom="PDF-PUITS-1",
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
        bloc=bloc,
        operateur=oper,
        td_ft=12000,
        td_m=3658,
    )
    f = Forage.objects.create(
        puits=p, annee=2018, td_ft=12000, td_m=3658,
        budget_afe_usd=5000000, cout_reel_usd=5500000,
    )
    ForageHorizon.objects.create(
        forage=f, formation=form, prof_sommet_m=3500, prof_base_m=3658, rang=1
    )
    return p


@pytest.fixture
def mock_weasy(monkeypatch):
    """Remplace WeasyPrint dans sys.modules (GTK non dispo en test Windows)."""
    faux_instance = mock.MagicMock()
    faux_instance.write_pdf.return_value = b"%PDF-test"
    faux_module = mock.MagicMock()
    faux_module.HTML.return_value = faux_instance
    monkeypatch.setitem(sys.modules, "weasyprint", faux_module)
    return faux_module


# ---------------------------------------------------------------------------
# Tests de la vue d'export PDF
# ---------------------------------------------------------------------------

class TestExportPDF:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, puits_avec_forage):
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_content_type_pdf(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert "application/pdf" in r["Content-Type"]

    @pytest.mark.django_db
    def test_content_disposition_attachment(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert "attachment" in r["Content-Disposition"]
        assert ".pdf" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_nom_fichier_contient_nom_puits(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert "PDF-PUITS-1" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_pk_inexistant_404(self, client, lecteur, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": 99999}))
        assert r.status_code == 404

    @pytest.mark.django_db
    def test_contenu_pdf_retourne(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        r = client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert r.content == b"%PDF-test"

    @pytest.mark.django_db
    @pytest.mark.django_db
    def test_weasyprint_appele_une_fois(self, client, lecteur, puits_avec_forage, mock_weasy):
        connecter(client, lecteur)
        client.get(reverse("puits:export_pdf", kwargs={"pk": puits_avec_forage.pk}))
        assert mock_weasy.HTML.called
        mock_weasy.HTML.return_value.write_pdf.assert_called_once()


# ---------------------------------------------------------------------------
# Tests du template (masquage données financières)
# ---------------------------------------------------------------------------

class TestTemplatePDF:

    @pytest.mark.django_db
    def test_lecteur_finance_masquee(self, puits_avec_forage):
        """Lecteur : peut_voir_finances=False → AFE/Coût absent du HTML."""
        p = puits_avec_forage
        forages = p.forages.select_related("operateur", "rig", "contracteur").prefetch_related("horizons__formation")
        html = render_to_string("puits/fiche_pdf.html", {
            "puits": p,
            "forages": forages,
            "peut_voir_finances": False,
            "date_generation": "01/01/2026 10:00",
            "utilisateur": "lecteur@test.ci",
        })
        assert "AFE" not in html
        assert "Coût réel" not in html

    @pytest.mark.django_db
    def test_gestionnaire_finance_visible(self, puits_avec_forage):
        """Gestionnaire : peut_voir_finances=True → AFE/Coût présents dans le HTML."""
        p = puits_avec_forage
        forages = p.forages.select_related("operateur", "rig", "contracteur").prefetch_related("horizons__formation")
        html = render_to_string("puits/fiche_pdf.html", {
            "puits": p,
            "forages": forages,
            "peut_voir_finances": True,
            "date_generation": "01/01/2026 10:00",
            "utilisateur": "gest@test.ci",
        })
        assert "AFE" in html
        assert "Coût réel" in html

    @pytest.mark.django_db
    def test_nom_puits_dans_template(self, puits_avec_forage):
        p = puits_avec_forage
        html = render_to_string("puits/fiche_pdf.html", {
            "puits": p,
            "forages": [],
            "peut_voir_finances": False,
            "date_generation": "01/01/2026",
            "utilisateur": "test",
        })
        assert "PDF-PUITS-1" in html

    @pytest.mark.django_db
    def test_horizons_dans_template(self, puits_avec_forage):
        p = puits_avec_forage
        forages = p.forages.select_related("operateur", "rig", "contracteur").prefetch_related("horizons__formation")
        html = render_to_string("puits/fiche_pdf.html", {
            "puits": p,
            "forages": forages,
            "peut_voir_finances": False,
            "date_generation": "01/01/2026",
            "utilisateur": "test",
        })
        assert "Maestrichtien-PDF" in html
        assert "3500" in html

    @pytest.mark.django_db
    def test_puits_supprime_affiche_badge(self, db):
        p = Puits.objects.create(nom="SUPP-PDF", est_supprime=True)
        html = render_to_string("puits/fiche_pdf.html", {
            "puits": p,
            "forages": [],
            "peut_voir_finances": False,
            "date_generation": "01/01/2026",
            "utilisateur": "test",
        })
        assert "SUPPRIMÉ" in html
