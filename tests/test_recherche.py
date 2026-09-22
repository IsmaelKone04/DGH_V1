# -*- coding: utf-8 -*-
"""Tests de la recherche multicritère SIGFOR (4.2.1.1).

Couvre : recherche par nom (insensible casse/espaces), filtres énumérations,
filtres FK (bloc, opérateur), plage td_ft, plage période (annee), tri,
pagination, permissions par rôle.
"""

import pytest

from tests.conftest import connecter
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Environnement, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_rech",
        email="lect_rech@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def bloc_a(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-101")
    return obj


@pytest.fixture
def bloc_b(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-202")
    return obj


@pytest.fixture
def operateur_x(db):
    obj, _ = Operateur.objects.get_or_create(nom="OperateurX")
    return obj


@pytest.fixture
def jeu_puits(db, bloc_a, bloc_b, operateur_x):
    """Crée 5 puits couvrant les différents critères de recherche."""
    puits = [
        Puits.objects.create(
            nom="ALPHA-1",
            statut=StatutPuits.GAZ,
            type_puits=TypePuits.EXPLORATION,
            environnement=Environnement.OFFSHORE,
            bloc=bloc_a,
            operateur=operateur_x,
            td_ft=10000,
            td_m=3048,
            date_fin_forage="2010-06-15",
        ),
        Puits.objects.create(
            nom="BETA-2",
            statut=StatutPuits.HUILE,
            type_puits=TypePuits.DEVELOPPEMENT,
            environnement=Environnement.ONSHORE,
            bloc=bloc_b,
            td_ft=5000,
            td_m=1524,
            date_fin_forage="2018-03-20",
        ),
        Puits.objects.create(
            nom="GAMMA-3",
            statut=StatutPuits.SEC,
            type_puits=TypePuits.EXPLORATION,
            environnement=Environnement.OFFSHORE,
            bloc=bloc_a,
            td_ft=15000,
            td_m=4572,
            date_fin_forage="2005-11-01",
        ),
        Puits.objects.create(
            nom="ALPHA 1 BIS",
            statut=StatutPuits.GAZ,
            type_puits=TypePuits.EVALUATION,
            environnement=Environnement.OFFSHORE,
            bloc=bloc_a,
            td_ft=12000,
            td_m=3658,
            date_fin_forage="2022-01-10",
        ),
        Puits.objects.create(
            nom="DELTA-4",
            statut=StatutPuits.GAZ_HUILE,
            type_puits=TypePuits.PRODUCTION,
            environnement=Environnement.ONSHORE,
            bloc=bloc_b,
            td_ft=8000,
            td_m=2438,
            date_fin_forage="2015-07-30",
        ),
    ]
    return puits


URL = reverse("puits:liste")


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------


class TestPermissions:
    @pytest.mark.django_db
    def test_anonyme_redirige(self, client):
        r = client.get(URL)
        assert r.status_code == 302

    @pytest.mark.django_db
    def test_lecteur_acces(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL)
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Recherche par nom
# ---------------------------------------------------------------------------


class TestRechercheNom:
    @pytest.mark.django_db
    def test_casse_insensible(self, client, lecteur, jeu_puits):
        """« alpha » trouve ALPHA-1 et ALPHA 1 BIS."""
        connecter(client, lecteur)
        r = client.get(URL, {"q": "alpha"})
        noms = [p.nom for p in r.context["page_obj"]]
        assert "ALPHA-1" in noms
        assert "ALPHA 1 BIS" in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_espaces_insensible(self, client, lecteur, jeu_puits):
        """« ALPHA1BIS » (sans espaces) trouve « ALPHA 1 BIS » (espaces supprimés)."""
        connecter(client, lecteur)
        r = client.get(URL, {"q": "ALPHA1BIS"})
        noms = [p.nom for p in r.context["page_obj"]]
        assert "ALPHA 1 BIS" in noms

    @pytest.mark.django_db
    def test_partiel(self, client, lecteur, jeu_puits):
        """Recherche partielle « ETA » trouve BETA-2."""
        connecter(client, lecteur)
        r = client.get(URL, {"q": "ETA"})
        noms = [p.nom for p in r.context["page_obj"]]
        assert "BETA-2" in noms

    @pytest.mark.django_db
    def test_sans_resultat(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL, {"q": "INEXISTANT"})
        assert r.context["page_obj"].paginator.count == 0


# ---------------------------------------------------------------------------
# Filtres énumérations
# ---------------------------------------------------------------------------


class TestFiltresEnum:
    @pytest.mark.django_db
    def test_filtre_statut(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL, {"statut": "GAZ"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "ALPHA 1 BIS" in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_filtre_type(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL, {"type_puits": "EXPLORATION"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "GAMMA-3" in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_filtre_environnement(self, client, lecteur, jeu_puits):
        connecter(client, lecteur)
        r = client.get(URL, {"environnement": "ONSHORE"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "BETA-2" in noms
        assert "DELTA-4" in noms
        assert "ALPHA-1" not in noms


# ---------------------------------------------------------------------------
# Filtres FK
# ---------------------------------------------------------------------------


class TestFiltresFK:
    @pytest.mark.django_db
    def test_filtre_bloc(self, client, lecteur, jeu_puits, bloc_a):
        connecter(client, lecteur)
        r = client.get(URL, {"bloc": str(bloc_a.pk)})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "GAMMA-3" in noms
        assert "ALPHA 1 BIS" in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_filtre_operateur(self, client, lecteur, jeu_puits, operateur_x):
        connecter(client, lecteur)
        r = client.get(URL, {"operateur": str(operateur_x.pk)})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "BETA-2" not in noms


# ---------------------------------------------------------------------------
# Plage de profondeur
# ---------------------------------------------------------------------------


class TestFiltresProfondeur:
    @pytest.mark.django_db
    def test_td_min(self, client, lecteur, jeu_puits):
        """td_min=12000 → seuls GAMMA-3 (15000) et ALPHA 1 BIS (12000)."""
        connecter(client, lecteur)
        r = client.get(URL, {"td_min": "12000"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "GAMMA-3" in noms
        assert "ALPHA 1 BIS" in noms
        assert "ALPHA-1" not in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_td_max(self, client, lecteur, jeu_puits):
        """td_max=8000 → seuls BETA-2 (5000) et DELTA-4 (8000)."""
        connecter(client, lecteur)
        r = client.get(URL, {"td_max": "8000"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "BETA-2" in noms
        assert "DELTA-4" in noms
        assert "ALPHA-1" not in noms

    @pytest.mark.django_db
    def test_td_plage(self, client, lecteur, jeu_puits):
        """td_min=9000, td_max=11000 → seul ALPHA-1 (10000)."""
        connecter(client, lecteur)
        r = client.get(URL, {"td_min": "9000", "td_max": "11000"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert len(noms) == 1

    @pytest.mark.django_db
    def test_td_invalide_ignore(self, client, lecteur, jeu_puits):
        """Une valeur non numérique est ignorée sans erreur 500."""
        connecter(client, lecteur)
        r = client.get(URL, {"td_min": "abc"})
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Plage de période
# ---------------------------------------------------------------------------


class TestFiltresPeriode:
    @pytest.mark.django_db
    def test_annee_min(self, client, lecteur, jeu_puits):
        """annee_min=2018 → BETA-2 (2018) et ALPHA 1 BIS (2022)."""
        connecter(client, lecteur)
        r = client.get(URL, {"annee_min": "2018"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "BETA-2" in noms
        assert "ALPHA 1 BIS" in noms
        assert "GAMMA-3" not in noms

    @pytest.mark.django_db
    def test_annee_max(self, client, lecteur, jeu_puits):
        """annee_max=2010 → ALPHA-1 (2010) et GAMMA-3 (2005)."""
        connecter(client, lecteur)
        r = client.get(URL, {"annee_max": "2010"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "GAMMA-3" in noms
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_annee_plage(self, client, lecteur, jeu_puits):
        """annee_min=2014, annee_max=2019 → BETA-2 (2018) et DELTA-4 (2015)."""
        connecter(client, lecteur)
        r = client.get(URL, {"annee_min": "2014", "annee_max": "2019"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "BETA-2" in noms
        assert "DELTA-4" in noms
        assert "ALPHA-1" not in noms


# ---------------------------------------------------------------------------
# Tri
# ---------------------------------------------------------------------------


class TestTri:
    @pytest.mark.django_db
    def test_tri_nom_asc(self, client, lecteur, jeu_puits):
        """Tri nom ASC : BETA-2 avant GAMMA-3, résultat stable."""
        connecter(client, lecteur)
        r = client.get(URL, {"tri": "nom"})
        noms = [p.nom for p in r.context["page_obj"]]
        assert noms.index("BETA-2") < noms.index("GAMMA-3")
        assert noms.index("DELTA-4") < noms.index("GAMMA-3")

    @pytest.mark.django_db
    def test_tri_nom_desc(self, client, lecteur, jeu_puits):
        """Tri nom DESC : GAMMA-3 avant BETA-2."""
        connecter(client, lecteur)
        r = client.get(URL, {"tri": "-nom"})
        noms = [p.nom for p in r.context["page_obj"]]
        assert noms.index("GAMMA-3") < noms.index("BETA-2")
        assert noms.index("GAMMA-3") < noms.index("DELTA-4")

    @pytest.mark.django_db
    def test_tri_td_m_asc(self, client, lecteur, jeu_puits):
        """Tri td_m ASC : valeurs numériquement croissantes."""
        connecter(client, lecteur)
        r = client.get(URL, {"tri": "td_m"})
        tds = [p.td_m for p in r.context["page_obj"]]
        assert tds == sorted(tds)

    @pytest.mark.django_db
    def test_tri_invalide_defaut_nom(self, client, lecteur, jeu_puits):
        """Un paramètre tri inconnu applique le tri par défaut (nom asc)."""
        connecter(client, lecteur)
        r_def = client.get(URL, {"tri": "nom"})
        r_inv = client.get(URL, {"tri": "INCONNU"})
        assert [p.nom for p in r_def.context["page_obj"]] == [
            p.nom for p in r_inv.context["page_obj"]
        ]


# ---------------------------------------------------------------------------
# Combinaisons
# ---------------------------------------------------------------------------


class TestCombinaisons:
    @pytest.mark.django_db
    def test_nom_et_statut(self, client, lecteur, jeu_puits):
        """Recherche 'ALPHA' + statut=GAZ → ALPHA-1 et ALPHA 1 BIS, pas GAMMA-3."""
        connecter(client, lecteur)
        r = client.get(URL, {"q": "ALPHA", "statut": "GAZ"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert "ALPHA-1" in noms
        assert "ALPHA 1 BIS" in noms
        assert "GAMMA-3" not in noms

    @pytest.mark.django_db
    def test_bloc_et_environnement(self, client, lecteur, jeu_puits, bloc_a):
        connecter(client, lecteur)
        r = client.get(URL, {"bloc": str(bloc_a.pk), "environnement": "OFFSHORE"})
        noms = {p.nom for p in r.context["page_obj"]}
        assert all(n in {"ALPHA-1", "GAMMA-3", "ALPHA 1 BIS"} for n in noms)
        assert "BETA-2" not in noms

    @pytest.mark.django_db
    def test_contexte_filtres_preserve(self, client, lecteur, jeu_puits):
        """Le contexte retourne bien les valeurs des filtres actifs."""
        connecter(client, lecteur)
        r = client.get(URL, {"q": "ALPHA", "statut": "GAZ", "td_min": "5000", "annee_min": "2000"})
        assert r.context["recherche"] == "ALPHA"
        assert r.context["statut_actif"] == "GAZ"
        assert r.context["td_min"] == "5000"
        assert r.context["annee_min"] == "2000"
