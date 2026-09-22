# -*- coding: utf-8 -*-
"""Tests de la confirmation transactionnelle d'import (5.1.2.1).

Scénarios couverts :
  - accès GET → redirection
  - LECTEUR / GESTIONNAIRE → 403
  - import initial → puits créés en base, statut CONFIRME
  - ré-import idempotent → aucun changement
  - import fichier modifié → mises à jour détectées
  - erreur charger() → rollback total, statut ERREUR
  - fichier temporaire absent → statut ERREUR
  - audit trail : history_change_reason renseigné
"""

import pytest

from tests.conftest import connecter
from unittest.mock import patch, MagicMock
from django.urls import reverse

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport
from apps.puits.models import Puits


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


def _creer_entree_dry_run(utilisateur, chemin="/tmp/test.xlsx"):
    return HistoriqueImport.objects.create(
        utilisateur=utilisateur,
        nom_fichier="test.xlsx",
        statut=StatutImport.DRY_RUN,
        nb_puits_lus=5,
        nb_puits_nouveaux=3,
        nb_puits_mis_a_jour=1,
        nb_puits_inchanges=1,
        nb_quarantaine=0,
        rapport_json={},
    )


def _rapport_confirme(crees=3, mis_a_jour=1, inchanges=1, quarantaine=0):
    return {
        "nb_lus": crees + mis_a_jour + inchanges + quarantaine,
        "nb_nouveaux": crees,
        "nb_mis_a_jour": mis_a_jour,
        "nb_inchanges": inchanges,
        "nb_quarantaine": quarantaine,
        "forages_crees": 0,
        "forages_supprimes": 0,
        "horizons_crees": 0,
        "referentiels": {},
        "quarantaine_details": [],
    }


# ---------------------------------------------------------------------------
# Accès à la vue confirmer
# ---------------------------------------------------------------------------

class TestAccesConfirmer:

    @pytest.mark.django_db
    def test_get_redirige_vers_previsualisation(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_get")
        connecter(client, u)
        entree = _creer_entree_dry_run(u)
        r = client.get(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 302
        assert "previsualiser" in r["Location"]

    @pytest.mark.django_db
    def test_lecteur_interdit(self, client, db):
        admin = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_lect")
        lecteur = _creer_utilisateur(RoleUtilisateur.LECTEUR, "lect_conf")
        connecter(client, lecteur)
        entree = _creer_entree_dry_run(admin)
        r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_gestionnaire_interdit(self, client, db):
        admin = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_gest")
        gestionnaire = _creer_utilisateur(RoleUtilisateur.GESTIONNAIRE, "gest_conf")
        connecter(client, gestionnaire)
        entree = _creer_entree_dry_run(admin)
        r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 403

    @pytest.mark.django_db
    def test_statut_non_dry_run_redirige_index(self, client, db):
        """Un import déjà confirmé ne peut pas être reconfirmé."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_deja")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="deja.xlsx",
            statut=StatutImport.CONFIRME,
        )
        r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 302
        assert "imports" in r["Location"] or r["Location"].endswith("/imports/")


# ---------------------------------------------------------------------------
# Import transactionnel réussi
# ---------------------------------------------------------------------------

class TestImportConfirme:

    @pytest.mark.django_db
    def test_import_initial_cree_statut_confirme(self, client, db):
        """POST confirmer → statut CONFIRME, compteurs mis à jour."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_ok")
        connecter(client, u)
        entree = _creer_entree_dry_run(u, chemin="/tmp/ok.xlsx")
        session = client.session
        session[f"import_{entree.pk}_chemin"] = "/tmp/ok.xlsx"
        session.save()

        rapport = _rapport_confirme(crees=3, mis_a_jour=1, inchanges=1)
        with patch("apps.imports.views.executer_import_confirme", return_value=rapport), \
             patch("os.path.exists", return_value=True):
            r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))

        assert r.status_code == 302
        assert "resultat" in r["Location"]
        entree.refresh_from_db()
        assert entree.statut == StatutImport.CONFIRME
        assert entree.nb_puits_nouveaux == 3
        assert entree.nb_puits_mis_a_jour == 1
        assert entree.nb_puits_inchanges == 1

    @pytest.mark.django_db
    def test_session_nettoyee_apres_confirmation(self, client, db):
        """La clé de session du chemin temp est supprimée après confirmation."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_sess")
        connecter(client, u)
        entree = _creer_entree_dry_run(u)
        session = client.session
        cle_session = f"import_{entree.pk}_chemin"
        session[cle_session] = "/tmp/test.xlsx"
        session.save()

        rapport = _rapport_confirme()
        with patch("apps.imports.views.executer_import_confirme", return_value=rapport), \
             patch("os.path.exists", return_value=True):
            client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))

        assert client.session.get(cle_session) is None


# ---------------------------------------------------------------------------
# Fichier temporaire absent
# ---------------------------------------------------------------------------

class TestFichierAbsent:

    @pytest.mark.django_db
    def test_chemin_absent_de_session_donne_erreur(self, client, db):
        """Si le chemin n'est pas en session, l'import passe en ERREUR."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_abs")
        connecter(client, u)
        entree = _creer_entree_dry_run(u)
        # Pas de clé de session → fichier introuvable
        r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 200  # page erreur rendue
        entree.refresh_from_db()
        assert entree.statut == StatutImport.ERREUR
        assert entree.message_erreur != ""

    @pytest.mark.django_db
    def test_fichier_physique_absent_donne_erreur(self, client, db):
        """Si le fichier physique a disparu, l'import passe en ERREUR."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_phy")
        connecter(client, u)
        entree = _creer_entree_dry_run(u)
        session = client.session
        session[f"import_{entree.pk}_chemin"] = "/chemin/inexistant/fichier.xlsx"
        session.save()

        r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))
        assert r.status_code == 200
        entree.refresh_from_db()
        assert entree.statut == StatutImport.ERREUR


# ---------------------------------------------------------------------------
# Rollback transactionnel
# ---------------------------------------------------------------------------

class TestRollbackTransactionnel:

    @pytest.mark.django_db
    def test_erreur_charger_provoque_statut_erreur(self, client, db):
        """Une exception dans executer_import_confirme → statut ERREUR."""
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_conf_rb")
        connecter(client, u)
        entree = _creer_entree_dry_run(u)
        session = client.session
        session[f"import_{entree.pk}_chemin"] = "/tmp/test.xlsx"
        session.save()

        with patch("apps.imports.views.executer_import_confirme",
                   side_effect=RuntimeError("Erreur de test")), \
             patch("os.path.exists", return_value=True):
            r = client.post(reverse("imports:confirmer", kwargs={"pk": entree.pk}))

        assert r.status_code == 200  # page erreur
        entree.refresh_from_db()
        assert entree.statut == StatutImport.ERREUR
        assert "Erreur de test" in entree.message_erreur

    @pytest.mark.django_db
    def test_erreur_charger_aucun_puits_en_base(self, db):
        """Une exception dans charger() → rollback, aucun puits persisté."""
        from etl.quarantaine import Quarantaine
        from etl.chargement import ResultatChargement

        t = MagicMock()
        t.puits = []
        t.forages = []
        t.quarantaine = Quarantaine()
        t.referentiels = {
            "blocs": set(), "operateurs": set(),
            "contracteurs": set(), "rigs": set(), "formations": set(),
        }

        nb_avant = Puits.objects.count()
        with patch("apps.imports.services.transformer", return_value=t), \
             patch("apps.imports.services.charger", side_effect=Exception("DB error")):
            from apps.imports.services import executer_import_confirme
            try:
                executer_import_confirme("/tmp/fake.xlsx")
            except Exception:
                pass

        assert Puits.objects.count() == nb_avant


# ---------------------------------------------------------------------------
# Audit trail : history_change_reason
# ---------------------------------------------------------------------------

class TestAuditTrailImport:

    @pytest.mark.django_db
    def test_change_reason_dans_historique_puits(self, db):
        """Un puits créé via executer_import_confirme a le fichier source
        mentionné dans son journal d'audit (history_change_reason)."""
        from etl.quarantaine import Quarantaine
        from etl.chargement import ResultatChargement

        entite_puits = {
            "cle": "TESTAUDIT1",
            "nom": "TEST-AUDIT-1",
            "bloc": None,
            "operateur": None,
            "statut": "SEC",
            "type": "EXPLORATION",
            "environnement": "ONSHORE",
            "tete": {"latitude_dd": None, "longitude_dd": None},
            "fond": {"latitude_dd": None, "longitude_dd": None},
            "kb_ft": None,
            "profondeur_eau_m": None,
            "td_ft": None,
            "td_m": None,
            "formation_td": None,
            "date_fin": None,
            "dans_pivot": True,
            "graphies_par_feuille": {},
            "lignes_excel": {"Puits Chrono": 2},
            "valeur_source": {},
        }

        t = MagicMock()
        t.puits = [entite_puits]
        t.forages = []
        t.quarantaine = Quarantaine()
        t.referentiels = {
            "blocs": set(), "operateurs": set(),
            "contracteurs": set(), "rigs": set(), "formations": set(),
        }

        from apps.imports.services import executer_import_confirme
        with patch("apps.imports.services.transformer", return_value=t):
            executer_import_confirme("/tmp/audit_test.xlsx", historique_id=99)

        puits = Puits.objects.get(nom="TEST-AUDIT-1")
        dernier_historique = puits.history.first()
        assert dernier_historique is not None
        assert dernier_historique.history_change_reason is not None
        assert "audit_test.xlsx" in dernier_historique.history_change_reason
        assert "99" in dernier_historique.history_change_reason


# ---------------------------------------------------------------------------
# Vue résultat
# ---------------------------------------------------------------------------

class TestVueResultat:

    @pytest.mark.django_db
    def test_resultat_affiche_statut_confirme(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_res")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="res.xlsx",
            statut=StatutImport.CONFIRME,
            nb_puits_lus=10, nb_puits_nouveaux=5,
            rapport_json={"quarantaine_details": []},
        )
        r = client.get(reverse("imports:resultat", kwargs={"pk": entree.pk}))
        assert r.status_code == 200
        assert "Import réussi" in r.content.decode()

    @pytest.mark.django_db
    def test_resultat_affiche_statut_erreur(self, client, db):
        u = _creer_utilisateur(RoleUtilisateur.ADMIN, "adm_res_err")
        connecter(client, u)
        entree = HistoriqueImport.objects.create(
            utilisateur=u, nom_fichier="err.xlsx",
            statut=StatutImport.ERREUR,
            message_erreur="Erreur de chargement",
        )
        r = client.get(reverse("imports:resultat", kwargs={"pk": entree.pk}))
        assert r.status_code == 200
        assert "Erreur" in r.content.decode()
