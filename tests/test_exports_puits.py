# -*- coding: utf-8 -*-
"""Tests export Excel/CSV des puits filtrés (4.3.1.1)."""

import csv
import io

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits
from apps.referentiels.models import Bloc


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_export", email="lect_export@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_export", email="gest_export@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def jeu_puits(db):
    b1, _ = Bloc.objects.get_or_create(code="CI-101")
    b2, _ = Bloc.objects.get_or_create(code="CI-202")
    return [
        Puits.objects.create(nom="EXP-GAZ-1", statut=StatutPuits.GAZ,
                             bloc=b1, td_ft=10000, td_m=3048,
                             date_fin_forage="2010-03-01"),
        Puits.objects.create(nom="EXP-HUILE-1", statut=StatutPuits.HUILE,
                             bloc=b2, td_ft=8000, td_m=2438,
                             date_fin_forage="2015-06-15"),
        Puits.objects.create(nom="EXP-SUPPRIME", est_supprime=True,
                             bloc=b1, date_fin_forage="2005-01-01"),
    ]


# ---------------------------------------------------------------------------
# Export Excel
# ---------------------------------------------------------------------------

URL_EXCEL = reverse("puits:export_excel")
URL_CSV = reverse("puits:export_csv")


class TestExportExcel:
    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, jeu_puits):
        r = client.get(URL_EXCEL)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_content_type_xlsx(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        assert "spreadsheetml" in r["Content-Type"]

    @pytest.mark.django_db
    def test_content_disposition_xlsx(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        assert r["Content-Disposition"].startswith("attachment")
        assert ".xlsx" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_contenu_lisible_openpyxl(self, client, lecteur, jeu_puits):
        import openpyxl
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb.active
        # Ligne 1 = en-têtes
        noms_colonnes = [ws.cell(1, c).value for c in range(1, 5)]
        assert "Nom" in noms_colonnes
        assert "Bloc" in noms_colonnes

    @pytest.mark.django_db
    def test_puits_presents_dans_excel(self, client, lecteur, jeu_puits):
        import openpyxl
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb.active
        noms = [ws.cell(row, 1).value for row in range(2, ws.max_row + 1)]
        assert "EXP-GAZ-1" in noms
        assert "EXP-HUILE-1" in noms

    @pytest.mark.django_db
    def test_supprimes_exclus_par_defaut(self, client, lecteur, jeu_puits):
        import openpyxl
        connecter(client, lecteur)
        r = client.get(URL_EXCEL)
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb.active
        noms = [ws.cell(row, 1).value for row in range(2, ws.max_row + 1)]
        assert "EXP-SUPPRIME" not in noms

    @pytest.mark.django_db
    def test_filtre_statut_excel(self, client, lecteur, jeu_puits):
        import openpyxl
        connecter(client, lecteur)
        r = client.get(URL_EXCEL + "?statut=GAZ")
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb.active
        noms = [ws.cell(row, 1).value for row in range(2, ws.max_row + 1)]
        assert "EXP-GAZ-1" in noms
        assert "EXP-HUILE-1" not in noms

    @pytest.mark.django_db
    def test_td_numerique_dans_excel(self, client, lecteur, jeu_puits):
        import openpyxl
        connecter(client, lecteur)
        r = client.get(URL_EXCEL + "?q=EXP-GAZ-1")
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb.active
        # Colonne 7 = TD (ft)
        td_val = ws.cell(2, 7).value
        assert td_val == 10000.0


# ---------------------------------------------------------------------------
# Export CSV
# ---------------------------------------------------------------------------


class TestExportCSV:
    @pytest.mark.django_db
    def test_anonyme_redirige(self, client, jeu_puits):
        r = client.get(URL_CSV)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_content_type_csv(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        assert "text/csv" in r["Content-Type"]

    @pytest.mark.django_db
    def test_content_disposition_csv(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        assert ".csv" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_en_tetes_csv(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        contenu = r.content.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(contenu), delimiter=";")
        en_tetes = next(reader)
        assert "Nom" in en_tetes
        assert "Bloc" in en_tetes
        assert "TD (ft)" in en_tetes

    @pytest.mark.django_db
    def test_puits_presents_dans_csv(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        contenu = r.content.decode("utf-8-sig")
        assert "EXP-GAZ-1" in contenu
        assert "EXP-HUILE-1" in contenu

    @pytest.mark.django_db
    def test_supprimes_exclus_par_defaut(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        contenu = r.content.decode("utf-8-sig")
        assert "EXP-SUPPRIME" not in contenu

    @pytest.mark.django_db
    def test_filtre_statut_csv(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV + "?statut=HUILE")
        contenu = r.content.decode("utf-8-sig")
        assert "EXP-HUILE-1" in contenu
        assert "EXP-GAZ-1" not in contenu

    @pytest.mark.django_db
    def test_separateur_point_virgule(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL_CSV)
        contenu = r.content.decode("utf-8-sig")
        assert ";" in contenu
