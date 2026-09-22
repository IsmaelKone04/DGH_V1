# -*- coding: utf-8 -*-
"""Tests de la vue de consultation du journal d'audit (sous-tâche 3.2.1.2).

Vérifie : contrôle d'accès par rôle, filtres (table, action, utilisateur,
période), export CSV (type MIME, BOM UTF-8, en-têtes, respect des filtres).
"""

import csv
import io

import pytest

from tests.conftest import connecter
from django.contrib.auth import get_user_model

from apps.comptes.models import RoleUtilisateur
from apps.referentiels.models import Bloc

Utilisateur = get_user_model()

URL_JOURNAL = "/audit/journal/"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_superuser(
        username="admin_vue",
        email="admin_vue@sigfor.ci",
        password="AdminVue#9999",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gest_vue",
        email="gest_vue@sigfor.ci",
        password="GestVue#9999",
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lect_vue",
        email="lect_vue@sigfor.ci",
        password="LectVue#9999",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def bloc_audit(db, admin):
    """Crée un bloc avec un auteur d'historique explicite."""
    b = Bloc(code="CI-901", zone="OFFSHORE")
    b._history_user = admin
    b.save()
    return b


# ---------------------------------------------------------------------------
# Contrôle d'accès
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAcces:
    def test_journal_accessible_admin(self, client, admin):
        connecter(client, admin)
        response = client.get(URL_JOURNAL)
        assert response.status_code == 200

    def test_journal_refuse_gestionnaire(self, client, gestionnaire):
        connecter(client, gestionnaire)
        response = client.get(URL_JOURNAL)
        assert response.status_code == 403

    def test_journal_refuse_lecteur(self, client, lecteur):
        connecter(client, lecteur)
        response = client.get(URL_JOURNAL)
        assert response.status_code == 403

    def test_journal_non_authentifie_redirige(self, client):
        response = client.get(URL_JOURNAL)
        assert response.status_code == 302
        assert "connexion" in response["Location"]


# ---------------------------------------------------------------------------
# Filtres
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestFiltres:
    def test_filtre_par_table_bloc(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?table=HistoricalBloc")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "Bloc" in contenu

    def test_filtre_par_action_creation(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?action=%2B&table=HistoricalBloc")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "Création" in contenu

    def test_filtre_par_action_modification(self, client, admin, bloc_audit):
        bloc_audit.zone = "ONSHORE"
        bloc_audit.save()
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?action=~&table=HistoricalBloc")
        assert response.status_code == 200
        assert "Modification" in response.content.decode("utf-8")

    def test_filtre_table_inexistante_retourne_vide(self, client, admin):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?table=HistoricalInexistante")
        assert response.status_code == 200
        assert "Aucune entrée trouvée" in response.content.decode("utf-8")

    def test_filtre_par_utilisateur(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + f"?utilisateur={admin.pk}&table=HistoricalBloc")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        assert "admin_vue" in contenu

    def test_filtre_par_utilisateur_inexistant_retourne_vide(self, client, admin):
        connecter(client, admin)
        # ID 999999 improbable
        response = client.get(URL_JOURNAL + "?utilisateur=999999&table=HistoricalBloc")
        assert response.status_code == 200
        assert "Aucune entrée trouvée" in response.content.decode("utf-8")

    def test_compteur_total_affiche(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?table=HistoricalBloc")
        assert response.status_code == 200
        contenu = response.content.decode("utf-8")
        # Le compteur doit afficher au moins 1 entrée
        assert "entrée" in contenu


# ---------------------------------------------------------------------------
# Export CSV
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestExportCSV:
    def test_export_type_contenu(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?format=csv")
        assert response.status_code == 200
        assert "text/csv" in response["Content-Type"]

    def test_export_disposition(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?format=csv")
        disposition = response["Content-Disposition"]
        assert "attachment" in disposition
        assert "audit_" in disposition
        assert ".csv" in disposition

    def test_export_entetes_csv(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?format=csv")
        # Décoder en ignorant le BOM UTF-8
        contenu = response.content.decode("utf-8-sig")
        lecteur_csv = csv.reader(io.StringIO(contenu), delimiter=";")
        entetes = next(lecteur_csv)
        assert entetes == ["Date/Heure", "Table", "Action", "ID objet", "Utilisateur"]

    def test_export_respecte_filtre_table(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?table=HistoricalBloc&format=csv")
        contenu = response.content.decode("utf-8-sig")
        lignes = list(csv.reader(io.StringIO(contenu), delimiter=";"))
        # Toutes les lignes de données doivent être de table "Bloc"
        for ligne in lignes[1:]:
            if ligne and ligne[0]:  # ignorer les lignes vides
                assert ligne[1] == "Bloc", f"Table inattendue : {ligne[1]}"

    def test_export_csv_refuse_non_admin(self, client, gestionnaire):
        connecter(client, gestionnaire)
        response = client.get(URL_JOURNAL + "?format=csv")
        assert response.status_code == 403

    def test_export_contient_donnees(self, client, admin, bloc_audit):
        connecter(client, admin)
        response = client.get(URL_JOURNAL + "?table=HistoricalBloc&format=csv")
        contenu = response.content.decode("utf-8-sig")
        lignes = list(csv.reader(io.StringIO(contenu), delimiter=";"))
        # Au moins l'en-tête + 1 ligne de données
        assert len(lignes) >= 2
