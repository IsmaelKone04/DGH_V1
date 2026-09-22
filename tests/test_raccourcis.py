# -*- coding: utf-8 -*-
"""Tests des raccourcis clavier (correction #33).

Scénarios couverts :
- Le fichier JS existe et contient les raccourcis attendus
- Le modal d'aide est présent dans base.html
- Le bouton "?" est présent dans la navbar
- Les URLs SIGFOR_URLS sont injectées dans base.html
- Le rendu Django contient les éléments raccourcis
- Le fichier CSS contient le style kbd-sigfor
"""

from pathlib import Path

import pytest

from tests.conftest import connecter
from django.test import Client

from apps.comptes.models import RoleUtilisateur, Utilisateur

# ─────────────────────────── Chemins ─────────────────────────────────────────

RACINE = Path(__file__).resolve().parent.parent
JS_RACCOURCIS = RACINE / "static" / "js" / "raccourcis.js"
CSS_SIGFOR    = RACINE / "static" / "css" / "sigfor.css"
BASE_TEMPLATE = RACINE / "templates" / "base.html"


# ─────────────────────────── Fichier JS ──────────────────────────────────────

class TestFichierJS:
    """Vérifie le contenu du module raccourcis.js."""

    def setup_method(self):
        self.contenu = JS_RACCOURCIS.read_text(encoding="utf-8")

    def test_fichier_existe(self):
        assert JS_RACCOURCIS.is_file()

    def test_raccourci_aide(self):
        """La touche '?' déclenche le modal d'aide."""
        assert "cle === '?'" in self.contenu

    def test_raccourci_recherche(self):
        """La touche '/' focalise la recherche."""
        assert "cle === '/'" in self.contenu

    def test_raccourci_escape(self):
        """La touche Escape ferme le modal ou quitte le focus."""
        assert "cle === 'Escape'" in self.contenu

    def test_sequence_g_accueil(self):
        """Séquence g+h → accueil."""
        assert "case 'h'" in self.contenu
        assert "accueil" in self.contenu

    def test_sequence_g_puits(self):
        """Séquence g+p → liste puits."""
        assert "case 'p'" in self.contenu
        assert "puits" in self.contenu

    def test_sequence_g_forages(self):
        """Séquence g+f → liste forages."""
        assert "case 'f'" in self.contenu
        assert "forages" in self.contenu

    def test_sequence_g_carte(self):
        """Séquence g+c → carte."""
        assert "case 'c'" in self.contenu
        assert "carte" in self.contenu

    def test_protection_champs_saisie(self):
        """Les raccourcis sont désactivés si le focus est dans un champ de saisie."""
        assert "dansChamSaisie" in self.contenu
        assert "textarea" in self.contenu

    def test_timer_sequence_g(self):
        """Un timer réinitialise la séquence g si aucune touche ne suit."""
        assert "setTimeout" in self.contenu
        assert "attenteG" in self.contenu

    def test_pas_de_modificateurs(self):
        """Les raccourcis sont ignorés avec Ctrl/Alt/Meta."""
        assert "ctrlKey" in self.contenu
        assert "altKey" in self.contenu
        assert "metaKey" in self.contenu


# ─────────────────────────── Template base.html ──────────────────────────────

class TestBaseTemplate:
    """Vérifie que base.html intègre les éléments raccourcis."""

    def setup_method(self):
        self.contenu = BASE_TEMPLATE.read_text(encoding="utf-8")

    def test_modal_present(self):
        """Le modal d'aide des raccourcis est dans base.html."""
        assert "modal-raccourcis" in self.contenu

    def test_modal_titre(self):
        """Le modal a un titre."""
        assert "Raccourcis clavier" in self.contenu

    def test_bouton_aide(self):
        """Le bouton '?' d'ouverture du modal est présent dans la navbar."""
        assert "data-bs-target=\"#modal-raccourcis\"" in self.contenu

    def test_sigfor_urls(self):
        """Le bloc SIGFOR_URLS est injecté pour la navigation JS."""
        assert "SIGFOR_URLS" in self.contenu

    def test_inclusion_js(self):
        """Le script raccourcis.js est inclus."""
        assert "raccourcis.js" in self.contenu

    def test_kbd_elements(self):
        """Les éléments <kbd> sont utilisés dans le modal."""
        assert "<kbd" in self.contenu

    def test_raccourci_slash_documente(self):
        """La touche '/' est documentée dans le modal."""
        idx_modal = self.contenu.index("modal-raccourcis")
        section_modal = self.contenu[idx_modal:]
        assert "recherche" in section_modal.lower()

    def test_sequences_g_documentees(self):
        """Les séquences g+lettre sont documentées."""
        idx_modal = self.contenu.index("modal-raccourcis")
        section_modal = self.contenu[idx_modal:]
        assert "accueil" in section_modal.lower()
        assert "puits" in section_modal.lower()
        assert "forages" in section_modal.lower()
        assert "carte" in section_modal.lower()


# ─────────────────────────── CSS ─────────────────────────────────────────────

class TestCSS:
    """Vérifie le style des touches clavier."""

    def test_kbd_sigfor_present(self):
        contenu = CSS_SIGFOR.read_text(encoding="utf-8")
        assert ".kbd-sigfor" in contenu

    def test_kbd_sigfor_border(self):
        contenu = CSS_SIGFOR.read_text(encoding="utf-8")
        idx = contenu.index(".kbd-sigfor")
        section = contenu[idx:idx + 300]
        assert "border" in section
        assert "border-radius" in section


# ─────────────────────────── Rendu Django ────────────────────────────────────

@pytest.mark.django_db
class TestRenduRaccourcis:
    """Vérifie le rendu HTML des raccourcis en contexte Django authentifié."""

    @pytest.fixture(autouse=True)
    def setup(self, db):
        self.client = Client()
        self.admin = Utilisateur.objects.create_user(
            username="rcc_admin",
            email="rcc_admin@test.ci",
            password="TestPass123!",
            role=RoleUtilisateur.ADMIN,
        )
        connecter(self.client, self.admin)
        session = self.client.session
        session["_2fa_verifie"] = True
        session.save()

    def test_modal_raccourcis_dans_rendu(self):
        """Le modal d'aide est rendu dans la page."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"modal-raccourcis" in resp.content

    def test_bouton_aide_dans_rendu(self):
        """Le bouton '?' est rendu dans la navbar."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"modal-raccourcis" in resp.content

    def test_sigfor_urls_dans_rendu(self):
        """SIGFOR_URLS est injecté dans la page."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"SIGFOR_URLS" in resp.content

    def test_script_raccourcis_dans_rendu(self):
        """Le script raccourcis.js est référencé dans la page."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"raccourcis.js" in resp.content

    def test_urls_accueil_presentes(self):
        """L'URL accueil est bien injectée dans SIGFOR_URLS."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b'"accueil"' in resp.content or b"accueil" in resp.content

    def test_kbd_dans_rendu(self):
        """Les éléments <kbd> sont dans le rendu."""
        resp = self.client.get("/puits/")
        assert resp.status_code == 200
        assert b"<kbd" in resp.content

    def test_page_non_authentifie_pas_de_modal(self):
        """Un utilisateur non authentifié ne voit pas le modal ni le JS."""
        client_anon = Client()
        resp = client_anon.get("/puits/", follow=True)
        assert b"modal-raccourcis" not in resp.content
        assert b"raccourcis.js" not in resp.content
