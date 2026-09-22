# -*- coding: utf-8 -*-
"""Tests de l'interface responsive mobile (correction #32).

Scénarios couverts :
- Le CSS contient les règles responsive aux 3 breakpoints (lg, md, sm)
- Les classes utilitaires responsive sont présentes dans le CSS
- Les templates clés portent les classes en-tete-page / actions / sg-*
- Les pages principales se chargent sans erreur en contexte authentifié
"""

from pathlib import Path

import pytest

from tests.conftest import connecter
from django.test import Client

from apps.comptes.models import RoleUtilisateur, Utilisateur

# ─────────────────────────── Chemins ─────────────────────────────────────────

SIGFOR_CSS = Path(__file__).resolve().parent.parent / "static" / "css" / "sigfor.css"
BASE_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "base.html"
LISTE_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "puits" / "liste.html"
DETAIL_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "puits" / "detail.html"
FORAGE_DETAIL_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "puits" / "forage_detail.html"
FORAGE_LISTE_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "puits" / "forage_liste.html"


# ─────────────────────────── CSS responsive ──────────────────────────────────

class TestCSSResponsive:
    """Vérifie que sigfor.css contient les règles responsive requises."""

    def setup_method(self):
        self.contenu = SIGFOR_CSS.read_text(encoding="utf-8")

    def test_breakpoint_lg_present(self):
        """Breakpoint navbar collapsed (≤ 991.98 px)."""
        assert "991.98px" in self.contenu

    def test_breakpoint_md_present(self):
        """Breakpoint tablette (≤ 768 px)."""
        assert "max-width: 768px" in self.contenu

    def test_breakpoint_sm_present(self):
        """Breakpoint téléphone (≤ 576 px)."""
        assert "max-width: 576px" in self.contenu

    def test_classe_sg_search_form(self):
        """Classe responsive pour la barre de recherche navbar."""
        assert ".sg-search-form" in self.contenu

    def test_classe_sg_user_zone(self):
        """Classe responsive pour la zone utilisateur navbar."""
        assert ".sg-user-zone" in self.contenu

    def test_classe_en_tete_page(self):
        """Classe pour les en-têtes de page responsive."""
        assert ".en-tete-page" in self.contenu

    def test_classe_actions(self):
        """Classe pour les groupes de boutons d'action."""
        assert ".en-tete-page .actions" in self.contenu

    def test_classe_btn_export_groupe(self):
        """Classe pour les groupes de boutons export."""
        assert ".btn-export-groupe" in self.contenu

    def test_bandeau_puits_responsive(self):
        """Le bandeau puits se stacked sur mobile."""
        assert ".bandeau-puits .sep" in self.contenu

    def test_kpi_mobile(self):
        """Les KPI sont adaptés sur téléphone."""
        # Dans le bloc @media (max-width: 576px)
        idx_576 = self.contenu.index("max-width: 576px")
        section_sm = self.contenu[idx_576:]
        assert ".kpi-card" in section_sm

    def test_form_filtres_mobile(self):
        """Les étiquettes de filtre sont compactes sur téléphone."""
        idx_576 = self.contenu.index("max-width: 576px")
        section_sm = self.contenu[idx_576:]
        assert ".form-filtres .input-group-text" in section_sm

    def test_pagination_mobile(self):
        """La pagination est adaptée sur téléphone."""
        idx_576 = self.contenu.index("max-width: 576px")
        section_sm = self.contenu[idx_576:]
        assert ".pagination .page-link" in section_sm


# ─────────────────────────── Templates ───────────────────────────────────────

class TestTemplatesResponsive:
    """Vérifie que les templates clés portent les classes responsive."""

    def test_base_html_sg_search_form(self):
        contenu = BASE_TEMPLATE.read_text(encoding="utf-8")
        assert "sg-search-form" in contenu

    def test_base_html_sg_user_zone(self):
        contenu = BASE_TEMPLATE.read_text(encoding="utf-8")
        assert "sg-user-zone" in contenu

    def test_liste_en_tete_page(self):
        contenu = LISTE_TEMPLATE.read_text(encoding="utf-8")
        assert "en-tete-page" in contenu

    def test_liste_actions(self):
        contenu = LISTE_TEMPLATE.read_text(encoding="utf-8")
        assert 'class="d-flex gap-2 actions"' in contenu

    def test_liste_btn_export_groupe(self):
        contenu = LISTE_TEMPLATE.read_text(encoding="utf-8")
        assert "btn-export-groupe" in contenu

    def test_detail_en_tete_page(self):
        contenu = DETAIL_TEMPLATE.read_text(encoding="utf-8")
        assert "en-tete-page" in contenu

    def test_detail_actions(self):
        contenu = DETAIL_TEMPLATE.read_text(encoding="utf-8")
        assert "actions" in contenu

    def test_forage_detail_en_tete_page(self):
        contenu = FORAGE_DETAIL_TEMPLATE.read_text(encoding="utf-8")
        assert "en-tete-page" in contenu

    def test_forage_liste_en_tete_page(self):
        contenu = FORAGE_LISTE_TEMPLATE.read_text(encoding="utf-8")
        assert "en-tete-page" in contenu

    def test_forage_liste_btn_export_groupe(self):
        contenu = FORAGE_LISTE_TEMPLATE.read_text(encoding="utf-8")
        assert "btn-export-groupe" in contenu


# ─────────────────────────── Rendu Django ────────────────────────────────────

@pytest.mark.django_db
class TestRenduResponsive:
    """Vérifie que les pages se chargent sans erreur et contiennent les classes responsive."""

    @pytest.fixture(autouse=True)
    def setup(self, db):
        self.client = Client()
        self.admin = Utilisateur.objects.create_user(
            username="resp_admin",
            email="resp_admin@test.ci",
            password="TestPass123!",
            role=RoleUtilisateur.ADMIN,
        )
        connecter(self.client, self.admin)
        session = self.client.session
        session["_2fa_verifie"] = True
        session.save()

    def test_accueil_ok(self):
        resp = self.client.get("/")
        assert resp.status_code == 200

    def test_liste_puits_contient_classe_responsive(self):
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"en-tete-page" in resp.content

    def test_liste_puits_contient_sg_search_form(self):
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"sg-search-form" in resp.content

    def test_liste_puits_contient_sg_user_zone(self):
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"sg-user-zone" in resp.content

    def test_liste_forages_ok(self):
        resp = self.client.get("/puits/forages/")
        assert resp.status_code == 200
        assert b"en-tete-page" in resp.content
