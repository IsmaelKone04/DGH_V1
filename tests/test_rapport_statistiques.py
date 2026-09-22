# -*- coding: utf-8 -*-
"""Tests rapport statistique puits (4.3.2.1)."""

import datetime

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur

URL = reverse("puits:rapport_statistiques")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_stat", email="lect_stat@sigfor.ci",
        password="Test1234!", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def jeu_puits(db):
    """3 puits actifs + 1 supprimé pour tester les compteurs."""
    bloc1, _ = Bloc.objects.get_or_create(code="CI-501")
    bloc2, _ = Bloc.objects.get_or_create(code="CI-502")
    oper, _ = Operateur.objects.get_or_create(nom="TOTAL-STAT")

    p1 = Puits.objects.create(
        nom="STAT-1", statut=StatutPuits.GAZ, type_puits=TypePuits.EXPLORATION,
        bloc=bloc1, operateur=oper,
        date_fin_forage=datetime.date(1980, 6, 1),
    )
    p2 = Puits.objects.create(
        nom="STAT-2", statut=StatutPuits.HUILE, type_puits=TypePuits.DEVELOPPEMENT,
        bloc=bloc1, operateur=oper,
        date_fin_forage=datetime.date(2005, 3, 15),
    )
    p3 = Puits.objects.create(
        nom="STAT-3", statut=StatutPuits.GAZ, type_puits=TypePuits.EXPLORATION,
        bloc=bloc2,
        date_fin_forage=datetime.date(2018, 11, 20),
    )
    # Puits supprimé — ne doit PAS apparaître dans les statistiques
    Puits.objects.create(
        nom="STAT-SUPP", statut=StatutPuits.SEC, type_puits=TypePuits.PRODUCTION,
        est_supprime=True,
    )
    return [p1, p2, p3]


# ---------------------------------------------------------------------------
# Tests d'accès
# ---------------------------------------------------------------------------

class TestAccesRapport:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(URL)
        assert r.status_code == 302
        assert "/connexion/" in r["Location"]

    @pytest.mark.django_db
    def test_lecteur_acces_200(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(URL)
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_template_utilise(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(URL)
        assert "puits/rapport_statistiques.html" in [t.name for t in r.templates]


# ---------------------------------------------------------------------------
# Tests des compteurs
# ---------------------------------------------------------------------------

class TestCompteurs:

    @pytest.mark.django_db
    def test_total_exclut_supprimes(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        assert r.context["total"] == 3

    @pytest.mark.django_db
    def test_par_statut_gaz_deux(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        totaux_statut = {s["label"]: s["total"] for s in r.context["par_statut"]}
        assert totaux_statut.get("Gaz", 0) == 2
        assert totaux_statut.get("Huile", 0) == 1

    @pytest.mark.django_db
    def test_par_type_exploration_deux(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        totaux_type = {t["label"]: t["total"] for t in r.context["par_type"]}
        assert totaux_type.get("Exploration", 0) == 2
        assert totaux_type.get("Développement", 0) == 1

    @pytest.mark.django_db
    def test_par_bloc_ci501_deux(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        totaux_bloc = {b["label"]: b["total"] for b in r.context["par_bloc"]}
        assert totaux_bloc.get("CI-501", 0) == 2
        assert totaux_bloc.get("CI-502", 0) == 1

    @pytest.mark.django_db
    def test_par_operateur_total(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        totaux_oper = {o["label"]: o["total"] for o in r.context["par_operateur"]}
        assert totaux_oper.get("TOTAL-STAT", 0) == 2
        assert totaux_oper.get("Non renseigné", 0) == 1

    @pytest.mark.django_db
    def test_par_decennie(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        labels = [d["label"] for d in r.context["par_decennie"]]
        assert "1980s" in labels
        assert "2000s" in labels
        assert "2010s" in labels

    @pytest.mark.django_db
    def test_sans_date_fin_forage(self, client, lecteur, db):
        """Un puits sans date_fin_forage doit apparaître dans 'Date inconnue'."""
        Utilisateur.objects.filter(username="lect_stat").first() or lecteur
        Puits.objects.create(nom="SANS-DATE", statut=StatutPuits.INCONNU)
        connecter(client, lecteur)
        r = client.get(URL)
        labels = [d["label"] for d in r.context["par_decennie"]]
        assert "Date inconnue" in labels

    @pytest.mark.django_db
    def test_base_vide_total_zero(self, client, lecteur, db):
        """Base sans puits actifs → total=0, template affiche message."""
        connecter(client, lecteur)
        r = client.get(URL)
        assert r.context["total"] == 0
        assert "Aucun puits actif" in r.content.decode()


# ---------------------------------------------------------------------------
# Tests du rendu HTML
# ---------------------------------------------------------------------------

class TestRenduHTML:

    @pytest.mark.django_db
    def test_titre_dans_page(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(URL)
        assert "Rapport statistique" in r.content.decode()

    @pytest.mark.django_db
    def test_sections_presentes(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        contenu = r.content.decode()
        assert "Par statut" in contenu
        assert "Par type" in contenu
        assert "Par bloc" in contenu
        assert "Par opérateur" in contenu
        assert "Par décennie" in contenu

    @pytest.mark.django_db
    def test_lien_retour_liste(self, client, lecteur):
        connecter(client, lecteur)
        r = client.get(URL)
        assert "/puits/" in r.content.decode()
