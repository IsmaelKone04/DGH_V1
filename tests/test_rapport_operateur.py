# -*- coding: utf-8 -*-
"""Tests du rapport par opérateur (#17).

Couvre : vue rapport_operateur (HTTP + données) + template rapport_operateur.html.
"""

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.referentiels.models import Bloc, Operateur

URL = "puits:rapport_operateur"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur_op(db):
    return Utilisateur.objects.create_user(
        username="lect_op17",
        email="lect_op17@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def donnees_op(db):
    """2 opérateurs, 3 puits, 2 forages avec durée et coût."""
    op1, _ = Operateur.objects.get_or_create(nom="OPER-A-17")
    op2, _ = Operateur.objects.get_or_create(nom="OPER-B-17")
    bloc, _ = Bloc.objects.get_or_create(code="CI-917")

    p1, _ = Puits.objects.get_or_create(
        nom="OP17-PUITS-1",
        defaults={"statut": StatutPuits.HUILE, "operateur": op1, "bloc": bloc, "est_supprime": False},
    )
    p2, _ = Puits.objects.get_or_create(
        nom="OP17-PUITS-2",
        defaults={"statut": StatutPuits.GAZ, "operateur": op1, "bloc": bloc, "est_supprime": False},
    )
    p3, _ = Puits.objects.get_or_create(
        nom="OP17-PUITS-3",
        defaults={"statut": StatutPuits.SEC, "operateur": op2, "bloc": bloc, "est_supprime": False},
    )

    f1, _ = Forage.objects.get_or_create(
        puits=p1,
        annee=2015,
        defaults={"operateur": op1, "duree_jours": 45, "cout_reel_usd": 1_000_000},
    )
    f2, _ = Forage.objects.get_or_create(
        puits=p3,
        annee=2018,
        defaults={"operateur": op2, "duree_jours": 30, "cout_reel_usd": 500_000},
    )

    return {"op1": op1, "op2": op2, "puits": [p1, p2, p3], "forages": [f1, f2]}


# ---------------------------------------------------------------------------
# Tests HTTP
# ---------------------------------------------------------------------------

class TestRapportOperateurHTTP:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse(URL))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces_200(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_context_lignes_present(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        assert "lignes" in r.context
        assert "totaux" in r.context
        assert "nb_operateurs" in r.context

    @pytest.mark.django_db
    def test_deux_operateurs_dans_lignes(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        noms = [l["operateur"] for l in r.context["lignes"]]
        assert "OPER-A-17" in noms
        assert "OPER-B-17" in noms

    @pytest.mark.django_db
    def test_nb_puits_correct(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        par_nom = {l["operateur"]: l for l in r.context["lignes"]}
        assert par_nom["OPER-A-17"]["nb_puits"] == 2
        assert par_nom["OPER-B-17"]["nb_puits"] == 1

    @pytest.mark.django_db
    def test_nb_forages_correct(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        par_nom = {l["operateur"]: l for l in r.context["lignes"]}
        assert par_nom["OPER-A-17"]["nb_forages"] == 1
        assert par_nom["OPER-B-17"]["nb_forages"] == 1

    @pytest.mark.django_db
    def test_duree_et_cout_aggreges(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        par_nom = {l["operateur"]: l for l in r.context["lignes"]}
        assert par_nom["OPER-A-17"]["duree_totale"] == 45
        assert par_nom["OPER-A-17"]["cout_total"] == 1_000_000

    @pytest.mark.django_db
    def test_totaux_coherents(self, client, lecteur_op, donnees_op):
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        totaux = r.context["totaux"]
        assert totaux["nb_puits"] == 3
        assert totaux["nb_forages"] == 2

    @pytest.mark.django_db
    def test_base_vide_200(self, client, lecteur_op):
        """Rapport sans données : 200 sans erreur."""
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_tri_decroissant_nb_puits(self, client, lecteur_op, donnees_op):
        """L'opérateur avec le plus de puits apparaît en premier."""
        connecter(client, lecteur_op)
        r = client.get(reverse(URL))
        lignes = r.context["lignes"]
        # Filtrer pour nos opérateurs de test
        nos = [l for l in lignes if l["operateur"] in ("OPER-A-17", "OPER-B-17")]
        assert nos[0]["operateur"] == "OPER-A-17"


# ---------------------------------------------------------------------------
# Tests du template
# ---------------------------------------------------------------------------

class TestTemplateRapportOperateur:

    CONTEXTE = {
        "lignes": [
            {"operateur": "TOTAL CI", "nb_puits": 5, "nb_forages": 3, "duree_totale": 120, "cout_total": 5_000_000},
            {"operateur": "PETROCI", "nb_puits": 2, "nb_forages": 1, "duree_totale": None, "cout_total": None},
        ],
        "totaux": {"nb_puits": 7, "nb_forages": 4, "duree_totale": 120, "cout_total": 5_000_000},
        "nb_operateurs": 2,
    }

    @pytest.mark.django_db
    def test_titre_present(self):
        html = render_to_string("puits/rapport_operateur.html", self.CONTEXTE)
        assert "Rapport par opérateur" in html

    @pytest.mark.django_db
    def test_operateurs_presentes(self):
        html = render_to_string("puits/rapport_operateur.html", self.CONTEXTE)
        assert "TOTAL CI" in html
        assert "PETROCI" in html

    @pytest.mark.django_db
    def test_colonnes_presentes(self):
        html = render_to_string("puits/rapport_operateur.html", self.CONTEXTE)
        assert "Puits actifs" in html
        assert "Forages" in html
        assert "Durée totale" in html
        assert "Coût total" in html

    @pytest.mark.django_db
    def test_valeurs_nulles_affichent_tiret(self):
        html = render_to_string("puits/rapport_operateur.html", self.CONTEXTE)
        # PETROCI a durée et coût NULL → "—"
        assert "—" in html

    @pytest.mark.django_db
    def test_message_aucun_operateur(self):
        ctx = {**self.CONTEXTE, "lignes": [], "nb_operateurs": 0}
        html = render_to_string("puits/rapport_operateur.html", ctx)
        assert "Aucun opérateur" in html

    @pytest.mark.django_db
    def test_ligne_total_presente(self):
        html = render_to_string("puits/rapport_operateur.html", self.CONTEXTE)
        assert "Total" in html
