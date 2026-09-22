# -*- coding: utf-8 -*-
"""Tests du téléversement et contrôles fichier (5.1.1.1)."""

import io

import openpyxl
import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport

URL_INDEX = reverse("imports:index")
URL_TELEVERSER = reverse("imports:televerser")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _creer_utilisateur(role, username):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username}@sigfor.ci",
        password="Test1234!",
        role=role,
    )


def _xlsx_valide():
    """Génère un fichier .xlsx minimal avec les 4 feuilles attendues."""
    wb = openpyxl.Workbook()
    wb.active.title = "Puits Chrono"
    wb.create_sheet("Puits forés depuis 1956")
    wb.create_sheet("Puits par blocs")
    wb.create_sheet("Doc forage depuis 2011")
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _xlsx_feuille_manquante():
    """Fichier .xlsx sans la feuille 'Doc forage depuis 2011'."""
    wb = openpyxl.Workbook()
    wb.active.title = "Puits Chrono"
    wb.create_sheet("Puits forés depuis 1956")
    wb.create_sheet("Puits par blocs")
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# Accès à l'index
# ---------------------------------------------------------------------------

class TestAccesIndex:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(URL_INDEX)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_interdit(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.LECTEUR, "lect_imp")
        connecter(client, u)
        r = client.get(URL_INDEX)
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_interdit(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.GESTIONNAIRE, "gest_imp")
        connecter(client, u)
        r = client.get(URL_INDEX)
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_admin_acces_200(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_imp")
        connecter(client, u)
        r = client.get(URL_INDEX)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_template_index(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_imp2")
        connecter(client, u)
        r = client.get(URL_INDEX)
        assert "imports/index.html" in [t.name for t in r.templates]


# ---------------------------------------------------------------------------
# Contrôles du fichier téléversé
# ---------------------------------------------------------------------------

class TestControlesFichier:

    @pytest.mark.django_db
    def test_extension_invalide_rejetee(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_ext")
        connecter(client, u)
        f = io.BytesIO(b"contenu bidon")
        f.name = "test.csv"
        r = client.post(URL_TELEVERSER, {"fichier": f})
        assert r.status_code == 200
        contenu = r.content.decode()
        assert ".xlsx" in contenu or "xlsx" in contenu

    @pytest.mark.django_db
    def test_fichier_corrompu_rejetee(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_cor")
        connecter(client, u)
        f = io.BytesIO(b"PK\x03\x04ceci_nest_pas_un_vrai_xlsx")
        f.name = "corrompu.xlsx"
        r = client.post(URL_TELEVERSER, {"fichier": f})
        assert r.status_code == 200
        assert "corrompu" in r.content.decode().lower() or "valide" in r.content.decode().lower()

    @pytest.mark.django_db
    def test_feuille_manquante_rejetee(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_feu")
        connecter(client, u)
        buf = _xlsx_feuille_manquante()
        buf.name = "incomplet.xlsx"
        r = client.post(URL_TELEVERSER, {"fichier": buf})
        assert r.status_code == 200
        assert "manquante" in r.content.decode().lower() or "feuille" in r.content.decode().lower()

    @pytest.mark.django_db
    def test_lecteur_televerser_interdit(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.LECTEUR, "lect_tel")
        connecter(client, u)
        buf = _xlsx_valide()
        buf.name = "test.xlsx"
        r = client.post(URL_TELEVERSER, {"fichier": buf})
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_televerser_interdit(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.GESTIONNAIRE, "gest_tel")
        connecter(client, u)
        buf = _xlsx_valide()
        buf.name = "test.xlsx"
        r = client.post(URL_TELEVERSER, {"fichier": buf})
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_get_televerser_redirige(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_get")
        connecter(client, u)
        r = client.get(URL_TELEVERSER)
        assert r.status_code == 302


# ---------------------------------------------------------------------------
# Historique
# ---------------------------------------------------------------------------

class TestHistoriqueImport:

    @pytest.mark.django_db
    def test_historique_visible_admin(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_hist")
        connecter(client, u)
        HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="test.xlsx", statut="CONFIRME",
            nb_puits_lus=10, nb_puits_nouveaux=5,
        )
        r = client.get(URL_INDEX)
        assert "test.xlsx" in r.content.decode()

    @pytest.mark.django_db
    def test_page_vide_sans_historique(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "admin_vid")
        connecter(client, u)
        r = client.get(URL_INDEX)
        assert "Aucun import" in r.content.decode()
