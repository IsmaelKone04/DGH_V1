# -*- coding: utf-8 -*-
"""Tests du mode sombre (correction #31).

Scénarios couverts :
- Le template base.html contient le script anti-flash
- Le template base.html contient le bouton de bascule
- Le template base.html contient la fonction JS de bascule
- Le CSS sigfor.css contient les règles dark mode
- La page d'accueil se charge sans erreur (vérification de rendu)
"""

import re
from pathlib import Path

import pytest
from django.test import Client, TestCase

from apps.comptes.models import RoleUtilisateur, Utilisateur


# ─────────────────────────── Chemins ─────────────────────────────────────────

BASE_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "base.html"
SIGFOR_CSS = Path(__file__).resolve().parent.parent / "static" / "css" / "sigfor.css"


# ─────────────────────────── Contenu statique ────────────────────────────────

class TestContenuTemplate:
    """Vérifie que base.html contient les éléments du mode sombre."""

    def setup_method(self):
        self.contenu = BASE_TEMPLATE.read_text(encoding="utf-8")

    def test_script_anti_flash_present(self):
        """Le script anti-flash doit être dans <head> avant le CSS."""
        assert "sigfor-theme" in self.contenu
        assert "data-bs-theme" in self.contenu
        # Le script anti-flash doit apparaître AVANT le lien bootstrap CSS
        idx_script = self.contenu.index("sigfor-theme")
        idx_css = self.contenu.index("bootstrap@5.3.3/dist/css")
        assert idx_script < idx_css, "Le script anti-flash doit précéder la feuille CSS Bootstrap"

    def test_bouton_bascule_present(self):
        assert "btn-theme-toggle" in self.contenu
        assert "btn-theme-label" in self.contenu

    def test_fonction_js_bascule_presente(self):
        assert "sigforBasculerTheme" in self.contenu

    def test_attribut_data_bs_theme_sur_html(self):
        """Le script anti-flash doit écrire data-bs-theme sur documentElement."""
        assert "documentElement.setAttribute('data-bs-theme'" in self.contenu

    def test_preference_systeme_os_prise_en_compte(self):
        """Respecte la préférence OS via prefers-color-scheme."""
        assert "prefers-color-scheme" in self.contenu

    def test_persistance_localstorage(self):
        """Le choix est sauvegardé dans localStorage."""
        assert "localStorage.setItem('sigfor-theme'" in self.contenu
        assert "localStorage.getItem('sigfor-theme')" in self.contenu


class TestContenuCSS:
    """Vérifie que sigfor.css contient les règles dark mode."""

    def setup_method(self):
        self.contenu = SIGFOR_CSS.read_text(encoding="utf-8")

    def test_selecteur_dark_present(self):
        assert '[data-bs-theme="dark"]' in self.contenu

    def test_surcharge_couleur_body(self):
        assert 'background: #0f172a' in self.contenu

    def test_surcharge_carte(self):
        assert '.card' in self.contenu

    def test_surcharge_kpi(self):
        assert '.kpi-card' in self.contenu

    def test_classe_bouton_theme(self):
        assert '.btn-theme-toggle' in self.contenu

    def test_surcharge_form_filtres(self):
        assert '.form-filtres' in self.contenu

    def test_surcharge_tableau(self):
        assert '.table-hover' in self.contenu

    def test_surcharge_dropdown_navbar(self):
        assert '.navbar-sigfor .dropdown-menu' in self.contenu


# ─────────────────────────── Rendu Django ────────────────────────────────────

@pytest.mark.django_db
class TestRenduPage:
    """Vérifie que les pages se chargent correctement en mode authentifié."""

    @pytest.fixture(autouse=True)
    def setup(self, db):
        self.client = Client()
        self.admin = Utilisateur.objects.create_user(
            username="dm_admin",
            email="dm_admin@test.ci",
            password="TestPass123!",
            role=RoleUtilisateur.ADMIN,
        )
        self.client.force_login(self.admin)
        # Marquer la 2FA comme vérifiée pour ne pas être bloqué par le middleware
        session = self.client.session
        session["_2fa_verifie"] = True
        session.save()

    def test_accueil_contient_bouton_theme(self):
        response = self.client.get("/puits/accueil/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "btn-theme-toggle" in contenu
        assert "sigforBasculerTheme" in contenu

    def test_accueil_contient_script_anti_flash(self):
        response = self.client.get("/puits/accueil/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "localStorage.getItem('sigfor-theme')" in contenu
        assert "data-bs-theme" in contenu

    def test_accueil_contient_libelle_bouton(self):
        response = self.client.get("/puits/accueil/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "btn-theme-label" in contenu
        assert "Sombre" in contenu

    def test_liste_puits_contient_bouton_theme(self):
        response = self.client.get("/puits/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "btn-theme-toggle" in contenu

    def test_page_connexion_contient_script_anti_flash(self):
        """La page de connexion a son propre template avec le script anti-flash."""
        self.client.logout()
        response = self.client.get("/comptes/connexion/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        # Le script anti-flash est présent sur la page de connexion
        assert "localStorage.getItem('sigfor-theme')" in contenu
        assert "data-bs-theme" in contenu

    def test_page_connexion_sans_bouton_bascule(self):
        """La page de connexion n'a pas la navbar donc pas de bouton de bascule."""
        self.client.logout()
        response = self.client.get("/comptes/connexion/")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "btn-theme-toggle" not in contenu
