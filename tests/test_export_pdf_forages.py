# -*- coding: utf-8 -*-
"""Tests export PDF de la liste des forages via WeasyPrint (#15).

Couvre : vue exporter_pdf_forages (HTTP) + template forage_liste_pdf.html.
"""

import sys
from unittest import mock

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.referentiels.models import Bloc, Operateur

URL = "puits:export_pdf_forages"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur_forpdf(db):
    return Utilisateur.objects.create_user(
        username="lect_forpdf",
        email="lect_forpdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire_forpdf(db):
    return Utilisateur.objects.create_user(
        username="gest_forpdf",
        email="gest_forpdf@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def donnees_forpdf(db):
    bloc, _ = Bloc.objects.get_or_create(code="CI-901")
    oper, _ = Operateur.objects.get_or_create(nom="OPER-FORPDF")
    p, _ = Puits.objects.get_or_create(
        nom="FORPDF-PUITS-1",
        defaults={"statut": StatutPuits.GAZ, "bloc": bloc, "operateur": oper},
    )
    f, _ = Forage.objects.get_or_create(
        puits=p,
        annee=2022,
        defaults={
            "td_m": 3200,
            "budget_afe_usd": 4000000,
            "cout_reel_usd": 4200000,
        },
    )
    return {"puits": p, "forage": f}


@pytest.fixture
def mock_weasy_forages(monkeypatch):
    """Remplace WeasyPrint dans sys.modules (GTK non dispo en test Windows)."""
    faux_instance = mock.MagicMock()
    faux_instance.write_pdf.return_value = b"%PDF-test"
    faux_module = mock.MagicMock()
    faux_module.HTML.return_value = faux_instance
    monkeypatch.setitem(sys.modules, "weasyprint", faux_module)
    return faux_module


# ---------------------------------------------------------------------------
# Tests HTTP : vue exporter_pdf_forages
# ---------------------------------------------------------------------------

class TestExportPDFForages:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse(URL))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces_200(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_content_type_pdf(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        r = client.get(reverse(URL))
        assert "application/pdf" in r["Content-Type"]

    @pytest.mark.django_db
    def test_content_disposition_attachment(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        r = client.get(reverse(URL))
        assert "attachment" in r["Content-Disposition"]
        assert ".pdf" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_nom_fichier_contient_forages(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        r = client.get(reverse(URL))
        assert "forages" in r["Content-Disposition"]

    @pytest.mark.django_db
    def test_contenu_pdf_retourne(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        r = client.get(reverse(URL))
        assert r.content == b"%PDF-test"

    @pytest.mark.django_db
    def test_weasyprint_appele_une_fois(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        connecter(client, lecteur_forpdf)
        client.get(reverse(URL))
        assert mock_weasy_forages.HTML.called
        mock_weasy_forages.HTML.return_value.write_pdf.assert_called_once()

    @pytest.mark.django_db
    def test_filtre_puits_transmis(self, client, lecteur_forpdf, donnees_forpdf, mock_weasy_forages):
        """Le filtre ?puits= est accepté sans erreur (export filtré)."""
        connecter(client, lecteur_forpdf)
        puits = donnees_forpdf["puits"]
        r = client.get(reverse(URL) + f"?puits={puits.nom}")
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Tests du template forage_liste_pdf.html
# ---------------------------------------------------------------------------

class TestTemplateForagesPDF:

    EN_TETES_COMPLETS = [
        "Puits", "Année", "Bloc", "Opérateur", "Rig", "Contracteur",
        "Date début", "Date fin", "TD (m)", "TD (ft)", "Durée (j)",
        "Résultat", "Objectif", "Budget AFE (USD)", "Coût réel (USD)",
    ]

    @pytest.mark.django_db
    def test_lecteur_finance_masquee(self):
        """Lecteur (13 colonnes) : Budget AFE et Coût réel absents."""
        en_tetes = self.EN_TETES_COMPLETS[:-2]
        lignes = [["FORPDF-PUITS-1", "2022", "CI-901", "OPER", "", "", "", "", "3200", "", "", "GAZ", "", ]]
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": en_tetes,
            "lignes": lignes,
            "total": 1,
            "filtres_actifs": {},
            "date_generation": "01/01/2026 10:00",
            "utilisateur": "lecteur@test.ci",
        })
        assert "Budget AFE" not in html
        assert "Coût réel" not in html

    @pytest.mark.django_db
    def test_gestionnaire_finance_visible(self):
        """Gestionnaire (15 colonnes) : Budget AFE et Coût réel présents."""
        lignes = [["FORPDF-PUITS-1", "2022", "CI-901", "OPER", "", "", "", "", "3200", "", "", "GAZ", "", "4000000", "4200000"]]
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS,
            "lignes": lignes,
            "total": 1,
            "filtres_actifs": {},
            "date_generation": "01/01/2026 10:00",
            "utilisateur": "gest@test.ci",
        })
        assert "Budget AFE" in html
        assert "Coût réel" in html

    @pytest.mark.django_db
    def test_total_forages_affiché(self):
        """Le total de forages est affiché dans la section résumé."""
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS[:13],
            "lignes": [["A"] * 13, ["B"] * 13],
            "total": 2,
            "filtres_actifs": {},
            "date_generation": "02/02/2026",
            "utilisateur": "test",
        })
        assert "2" in html
        assert "forage" in html

    @pytest.mark.django_db
    def test_message_aucun_forage(self):
        """Quand lignes est vide, le message d'absence s'affiche."""
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS[:13],
            "lignes": [],
            "total": 0,
            "filtres_actifs": {},
            "date_generation": "02/02/2026",
            "utilisateur": "test",
        })
        assert "Aucun forage" in html

    @pytest.mark.django_db
    def test_filtres_actifs_affiches(self):
        """Les filtres actifs sont affichés dans la section dédiée."""
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS[:13],
            "lignes": [],
            "total": 0,
            "filtres_actifs": {"bloc": "CI-901", "annee": "2022"},
            "date_generation": "02/02/2026",
            "utilisateur": "test",
        })
        assert "CI-901" in html
        assert "2022" in html

    @pytest.mark.django_db
    def test_sans_filtres_section_absente(self):
        """Sans filtres actifs, la section 'Filtres actifs' n'apparaît pas."""
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS[:13],
            "lignes": [],
            "total": 0,
            "filtres_actifs": {},
            "date_generation": "02/02/2026",
            "utilisateur": "test",
        })
        assert "Filtres actifs" not in html

    @pytest.mark.django_db
    def test_utilisateur_et_date_presents(self):
        """La date et le nom d'utilisateur apparaissent dans le document."""
        html = render_to_string("puits/forage_liste_pdf.html", {
            "en_tetes": self.EN_TETES_COMPLETS[:13],
            "lignes": [],
            "total": 0,
            "filtres_actifs": {},
            "date_generation": "15/06/2026 14:30",
            "utilisateur": "admin@sigfor.ci",
        })
        assert "15/06/2026 14:30" in html
        assert "admin@sigfor.ci" in html
