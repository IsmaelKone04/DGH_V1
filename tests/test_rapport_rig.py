# -*- coding: utf-8 -*-
"""Tests du rapport par rig — utilisation dans le temps (#18).

Couvre : vue rapport_rig (HTTP + données) + template rapport_rig.html.
"""

import pytest

from tests.conftest import connecter
from django.template.loader import render_to_string
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Forage, Puits, StatutPuits
from apps.referentiels.models import Bloc, Rig

URL = "puits:rapport_rig"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def lecteur_rig(db):
    return Utilisateur.objects.create_user(
        username="lect_rig18",
        email="lect_rig18@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def donnees_rig(db):
    """2 rigs, 3 puits, 3 forages avec années et durées distinctes."""
    rig1, _ = Rig.objects.get_or_create(nom="RIG-ALPHA-18")
    rig2, _ = Rig.objects.get_or_create(nom="RIG-BETA-18")
    bloc, _ = Bloc.objects.get_or_create(code="CI-918")

    p1, _ = Puits.objects.get_or_create(
        nom="RIG18-PUITS-1",
        defaults={"statut": StatutPuits.HUILE, "bloc": bloc, "est_supprime": False},
    )
    p2, _ = Puits.objects.get_or_create(
        nom="RIG18-PUITS-2",
        defaults={"statut": StatutPuits.GAZ, "bloc": bloc, "est_supprime": False},
    )
    p3, _ = Puits.objects.get_or_create(
        nom="RIG18-PUITS-3",
        defaults={"statut": StatutPuits.SEC, "bloc": bloc, "est_supprime": False},
    )

    f1, _ = Forage.objects.get_or_create(
        puits=p1, annee=2010,
        defaults={"rig": rig1, "duree_jours": 60},
    )
    f2, _ = Forage.objects.get_or_create(
        puits=p2, annee=2015,
        defaults={"rig": rig1, "duree_jours": 45},
    )
    f3, _ = Forage.objects.get_or_create(
        puits=p3, annee=2020,
        defaults={"rig": rig2, "duree_jours": 30},
    )

    return {"rig1": rig1, "rig2": rig2, "puits": [p1, p2, p3], "forages": [f1, f2, f3]}


# ---------------------------------------------------------------------------
# Tests HTTP
# ---------------------------------------------------------------------------

class TestRapportRigHTTP:

    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(reverse(URL))
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces_200(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_context_cles_presentes(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        assert "lignes" in r.context
        assert "totaux" in r.context
        assert "nb_rigs" in r.context
        assert "detail_par_rig" in r.context

    @pytest.mark.django_db
    def test_deux_rigs_dans_lignes(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        noms = [l["rig"] for l in r.context["lignes"]]
        assert "RIG-ALPHA-18" in noms
        assert "RIG-BETA-18" in noms

    @pytest.mark.django_db
    def test_nb_forages_par_rig_correct(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        par_nom = {l["rig"]: l for l in r.context["lignes"]}
        assert par_nom["RIG-ALPHA-18"]["nb_forages"] == 2
        assert par_nom["RIG-BETA-18"]["nb_forages"] == 1

    @pytest.mark.django_db
    def test_nb_puits_distincts_correct(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        par_nom = {l["rig"]: l for l in r.context["lignes"]}
        assert par_nom["RIG-ALPHA-18"]["nb_puits"] == 2
        assert par_nom["RIG-BETA-18"]["nb_puits"] == 1

    @pytest.mark.django_db
    def test_duree_totale_agregee(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        par_nom = {l["rig"]: l for l in r.context["lignes"]}
        assert par_nom["RIG-ALPHA-18"]["duree_totale"] == 105  # 60 + 45
        assert par_nom["RIG-BETA-18"]["duree_totale"] == 30

    @pytest.mark.django_db
    def test_premiere_derniere_annee(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        par_nom = {l["rig"]: l for l in r.context["lignes"]}
        assert par_nom["RIG-ALPHA-18"]["premiere_annee"] == 2010
        assert par_nom["RIG-ALPHA-18"]["derniere_annee"] == 2015

    @pytest.mark.django_db
    def test_nb_annees_actif_calcule(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        par_nom = {l["rig"]: l for l in r.context["lignes"]}
        # 2015 - 2010 + 1 = 6
        assert par_nom["RIG-ALPHA-18"]["nb_annees_actif"] == 6
        # 2020 - 2020 + 1 = 1
        assert par_nom["RIG-BETA-18"]["nb_annees_actif"] == 1

    @pytest.mark.django_db
    def test_totaux_coherents(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        totaux = r.context["totaux"]
        assert totaux["nb_forages"] == 3
        assert totaux["duree_totale"] == 135  # 60 + 45 + 30

    @pytest.mark.django_db
    def test_detail_par_rig_present(self, client, lecteur_rig, donnees_rig):
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        detail = r.context["detail_par_rig"]
        assert "RIG-ALPHA-18" in detail
        annees = [d["annee"] for d in detail["RIG-ALPHA-18"]]
        assert 2010 in annees
        assert 2015 in annees

    @pytest.mark.django_db
    def test_base_vide_200(self, client, lecteur_rig):
        """Rapport sans données : 200 sans erreur."""
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        assert r.status_code == 200

    @pytest.mark.django_db
    def test_tri_decroissant_nb_forages(self, client, lecteur_rig, donnees_rig):
        """Le rig avec le plus de forages apparaît en premier."""
        connecter(client, lecteur_rig)
        r = client.get(reverse(URL))
        lignes = r.context["lignes"]
        nos = [l for l in lignes if l["rig"] in ("RIG-ALPHA-18", "RIG-BETA-18")]
        assert nos[0]["rig"] == "RIG-ALPHA-18"


# ---------------------------------------------------------------------------
# Tests du template
# ---------------------------------------------------------------------------

class TestTemplateRapportRig:

    CONTEXTE = {
        "lignes": [
            {
                "rig": "FOXTROT-3", "nb_forages": 8, "nb_puits": 6,
                "duree_totale": 320, "premiere_annee": 2010,
                "derniere_annee": 2022, "nb_annees_actif": 13,
            },
            {
                "rig": "BRAVO-1", "nb_forages": 2, "nb_puits": 2,
                "duree_totale": None, "premiere_annee": None,
                "derniere_annee": None, "nb_annees_actif": None,
            },
        ],
        "totaux": {"nb_forages": 10, "nb_puits": 8, "duree_totale": 320},
        "detail_par_rig": {
            "FOXTROT-3": [{"annee": 2010, "nb": 3}, {"annee": 2015, "nb": 5}],
            "BRAVO-1": [],
        },
        "nb_rigs": 2,
    }

    @pytest.mark.django_db
    def test_titre_present(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "Rapport par rig" in html

    @pytest.mark.django_db
    def test_rigs_presentes(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "FOXTROT-3" in html
        assert "BRAVO-1" in html

    @pytest.mark.django_db
    def test_colonnes_presentes(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "Forages" in html
        assert "Puits distincts" in html
        assert "Durée totale" in html
        assert "1ère utilisation" in html
        assert "Dernière utilisation" in html
        assert "Années actif" in html

    @pytest.mark.django_db
    def test_valeurs_nulles_affichent_tiret(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "—" in html

    @pytest.mark.django_db
    def test_message_aucun_rig(self):
        ctx = {**self.CONTEXTE, "lignes": [], "nb_rigs": 0, "detail_par_rig": {}}
        html = render_to_string("puits/rapport_rig.html", ctx)
        assert "Aucun rig" in html

    @pytest.mark.django_db
    def test_detail_annees_present(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "2010" in html
        assert "2015" in html

    @pytest.mark.django_db
    def test_ligne_total_presente(self):
        html = render_to_string("puits/rapport_rig.html", self.CONTEXTE)
        assert "Total" in html
