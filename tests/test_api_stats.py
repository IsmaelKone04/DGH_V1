# -*- coding: utf-8 -*-
"""Tests de l'endpoint statistiques agrégées (correction #29).

Scénarios couverts :
- Accès interdit aux anonymes (403)
- Accès autorisé aux trois rôles (LECTEUR, GESTIONNAIRE, ADMIN)
- Structure de la réponse (clés attendues)
- Valeurs correctes sur un jeu de données maîtrisé
- Base vide → total=0, listes vides, td_moyen_m=None
- par_bloc_top10 limité à 10 entrées
- Accessibilité via /api/stats/ et /api/statistiques/
"""

import pytest
from rest_framework.test import APIClient

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.puits.models import Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Operateur

pytestmark = pytest.mark.django_db


# ─────────────────────────── Fixtures ────────────────────────────────────────

@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="stats_lecteur", email="stats_lecteur@test.ci",
        password="X", role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="stats_gest", email="stats_gest@test.ci",
        password="X", role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="stats_admin", email="stats_admin@test.ci",
        password="X", role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def client_lecteur(lecteur):
    c = APIClient()
    c.force_authenticate(user=lecteur)
    return c


@pytest.fixture
def client_gestionnaire(gestionnaire):
    c = APIClient()
    c.force_authenticate(user=gestionnaire)
    return c


@pytest.fixture
def client_admin(admin_user):
    c = APIClient()
    c.force_authenticate(user=admin_user)
    return c


@pytest.fixture
def client_anonyme():
    return APIClient()


@pytest.fixture
def bloc_offshore(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-101", defaults={"zone": "OFFSHORE"})
    return obj


@pytest.fixture
def bloc_onshore(db):
    obj, _ = Bloc.objects.get_or_create(code="CI-200", defaults={"zone": "ONSHORE"})
    return obj


@pytest.fixture
def operateur(db):
    return Operateur.objects.create(nom="OPTEST STATS")


@pytest.fixture
def jeu_puits(db, bloc_offshore, bloc_onshore, operateur):
    """Crée 4 puits avec des caractéristiques variées pour tester les agrégats."""
    puits = [
        Puits.objects.create(
            nom="IBIS-1",
            bloc=bloc_offshore,
            operateur=operateur,
            statut=StatutPuits.GAZ,
            type_puits=TypePuits.EXPLORATION,
            environnement="OFFSHORE",
            td_ft=10000,
            td_m=3048.0,
        ),
        Puits.objects.create(
            nom="IBIS-2",
            bloc=bloc_offshore,
            operateur=operateur,
            statut=StatutPuits.GAZ,
            type_puits=TypePuits.DEVELOPPEMENT,
            environnement="OFFSHORE",
            td_ft=12000,
            td_m=3657.6,
        ),
        Puits.objects.create(
            nom="LOBO-1",
            bloc=bloc_onshore,
            statut=StatutPuits.HUILE,
            type_puits=TypePuits.EXPLORATION,
            environnement="ONSHORE",
            td_ft=8000,
            td_m=2438.4,
        ),
        Puits.objects.create(
            nom="LOBO-2",
            bloc=bloc_onshore,
            statut=StatutPuits.SEC,
            type_puits=TypePuits.EXPLORATION,
            environnement="ONSHORE",
            td_ft=9000,
            td_m=2743.2,
        ),
    ]
    return puits


# ─────────────────────────── Accès et authentification ───────────────────────

class TestStatsAcces:

    def test_anonyme_refuse_stats(self, client_anonyme):
        """GET /api/stats/ sans authentification retourne 403."""
        r = client_anonyme.get("/api/stats/")
        assert r.status_code == 403

    def test_anonyme_refuse_statistiques(self, client_anonyme):
        """GET /api/statistiques/ sans authentification retourne 403."""
        r = client_anonyme.get("/api/statistiques/")
        assert r.status_code == 403

    def test_lecteur_peut_acceder_stats(self, client_lecteur, db):
        """Le rôle LECTEUR a accès à GET /api/stats/."""
        r = client_lecteur.get("/api/stats/")
        assert r.status_code == 200

    def test_gestionnaire_peut_acceder_stats(self, client_gestionnaire, db):
        """Le rôle GESTIONNAIRE a accès à GET /api/stats/."""
        r = client_gestionnaire.get("/api/stats/")
        assert r.status_code == 200

    def test_admin_peut_acceder_stats(self, client_admin, db):
        """Le rôle ADMIN a accès à GET /api/stats/."""
        r = client_admin.get("/api/stats/")
        assert r.status_code == 200

    def test_routes_equivalentes(self, client_lecteur, jeu_puits):
        """/api/stats/ et /api/statistiques/ retournent le même total."""
        r1 = client_lecteur.get("/api/stats/")
        r2 = client_lecteur.get("/api/statistiques/")
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.data["total"] == r2.data["total"]


# ─────────────────────────── Structure de la réponse ─────────────────────────

class TestStatsStructure:

    def test_cles_attendues_presentes(self, client_lecteur, db):
        """La réponse contient toutes les clés documentées."""
        r = client_lecteur.get("/api/stats/")
        assert r.status_code == 200
        data = r.data
        cles_attendues = [
            "total",
            "par_statut",
            "par_type",
            "par_environnement",
            "par_bloc_top10",
            "par_decennie",
            "td_moyen_m",
        ]
        for cle in cles_attendues:
            assert cle in data, f"Clé manquante : {cle}"

    def test_par_statut_est_liste(self, client_lecteur, db):
        """par_statut est une liste (potentiellement vide)."""
        r = client_lecteur.get("/api/stats/")
        assert isinstance(r.data["par_statut"], list)

    def test_par_type_est_liste(self, client_lecteur, db):
        """par_type est une liste."""
        assert isinstance(client_lecteur.get("/api/stats/").data["par_type"], list)

    def test_par_environnement_est_liste(self, client_lecteur, db):
        """par_environnement est une liste."""
        assert isinstance(client_lecteur.get("/api/stats/").data["par_environnement"], list)

    def test_par_bloc_top10_est_liste(self, client_lecteur, db):
        """par_bloc_top10 est une liste."""
        assert isinstance(client_lecteur.get("/api/stats/").data["par_bloc_top10"], list)

    def test_par_decennie_est_liste(self, client_lecteur, db):
        """par_decennie est une liste."""
        assert isinstance(client_lecteur.get("/api/stats/").data["par_decennie"], list)


# ─────────────────────────── Valeurs correctes ───────────────────────────────

class TestStatsValeurs:

    def test_total_puits_actifs(self, client_lecteur, jeu_puits):
        """total = nombre de puits non supprimés."""
        r = client_lecteur.get("/api/stats/")
        assert r.data["total"] == 4

    def test_puits_supprime_exclu_du_total(self, client_lecteur, jeu_puits):
        """Un puits supprimé logiquement n'est pas comptabilisé."""
        jeu_puits[0].est_supprime = True
        jeu_puits[0].save(update_fields=["est_supprime"])
        r = client_lecteur.get("/api/stats/")
        assert r.data["total"] == 3

    def test_par_statut_gaz_compte_2(self, client_lecteur, jeu_puits):
        """2 puits ont le statut GAZ dans le jeu de test."""
        r = client_lecteur.get("/api/stats/")
        statuts = {e["statut"]: e["nombre"] for e in r.data["par_statut"]}
        assert statuts.get("GAZ") == 2

    def test_par_statut_huile_compte_1(self, client_lecteur, jeu_puits):
        """1 puits a le statut HUILE."""
        r = client_lecteur.get("/api/stats/")
        statuts = {e["statut"]: e["nombre"] for e in r.data["par_statut"]}
        assert statuts.get("HUILE") == 1

    def test_par_type_exploration_compte_3(self, client_lecteur, jeu_puits):
        """3 puits sont de type EXPLORATION."""
        r = client_lecteur.get("/api/stats/")
        types = {e["type_puits"]: e["nombre"] for e in r.data["par_type"]}
        assert types.get("EXPLORATION") == 3

    def test_par_environnement_offshore_2_onshore_2(self, client_lecteur, jeu_puits):
        """2 puits OFFSHORE, 2 puits ONSHORE."""
        r = client_lecteur.get("/api/stats/")
        envs = {e["environnement"]: e["nombre"] for e in r.data["par_environnement"]}
        assert envs.get("OFFSHORE") == 2
        assert envs.get("ONSHORE") == 2

    def test_par_bloc_top10_max_10_entrees(self, client_lecteur, jeu_puits):
        """par_bloc_top10 contient au plus 10 entrées."""
        r = client_lecteur.get("/api/stats/")
        assert len(r.data["par_bloc_top10"]) <= 10

    def test_par_bloc_code_present(self, client_lecteur, jeu_puits):
        """Les entrées par_bloc_top10 contiennent le champ bloc__code."""
        r = client_lecteur.get("/api/stats/")
        assert len(r.data["par_bloc_top10"]) > 0
        assert "bloc__code" in r.data["par_bloc_top10"][0]

    def test_td_moyen_calcule(self, client_lecteur, jeu_puits):
        """td_moyen_m est la moyenne arrondie des td_m des 4 puits."""
        # (3048.0 + 3657.6 + 2438.4 + 2743.2) / 4 = 2971.8
        r = client_lecteur.get("/api/stats/")
        assert r.data["td_moyen_m"] is not None
        assert abs(r.data["td_moyen_m"] - 2971.8) < 1.0

    def test_td_moyen_null_si_aucun_td(self, client_lecteur, db):
        """td_moyen_m est None si aucun puits n'a de td_m renseigné."""
        Puits.objects.create(nom="SANS-TD-1")
        r = client_lecteur.get("/api/stats/")
        assert r.data["td_moyen_m"] is None


# ─────────────────────────── Base vide ───────────────────────────────────────

class TestStatsBaseVide:

    def test_total_zero_base_vide(self, client_lecteur, db):
        """Sur une base sans puits, total = 0."""
        r = client_lecteur.get("/api/stats/")
        assert r.status_code == 200
        assert r.data["total"] == 0

    def test_listes_vides_base_vide(self, client_lecteur, db):
        """Toutes les listes sont vides sur une base sans puits."""
        r = client_lecteur.get("/api/stats/")
        assert r.data["par_statut"] == []
        assert r.data["par_type"] == []
        assert r.data["par_environnement"] == []
        assert r.data["par_bloc_top10"] == []
        assert r.data["par_decennie"] == []

    def test_td_moyen_none_base_vide(self, client_lecteur, db):
        """td_moyen_m est None sur une base sans puits."""
        r = client_lecteur.get("/api/stats/")
        assert r.data["td_moyen_m"] is None
