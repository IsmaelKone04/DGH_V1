# -*- coding: utf-8 -*-
"""Tests du rollback d'import (correction #23)."""

import pytest

from tests.conftest import connecter
from django.urls import reverse
from django.utils import timezone

from apps.comptes.models import RoleUtilisateur, Utilisateur
from apps.imports.models import HistoriqueImport, StatutImport
from apps.imports.services import rollback_import
from apps.puits.models import Puits


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return Utilisateur.objects.create_user(
        username="admin_rollback",
        email="admin_rollback@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def lecteur_user(db):
    return Utilisateur.objects.create_user(
        username="lecteur_rollback",
        email="lecteur_rollback@sigfor.ci",
        password="Test1234!",
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def entree_confirmee(db, admin_user):
    """HistoriqueImport au statut CONFIRME, prêt pour rollback."""
    return HistoriqueImport.objects.create(
        utilisateur=admin_user,
        nom_fichier="test_import.xlsx",
        statut=StatutImport.CONFIRME,
        nb_puits_lus=2,
        nb_puits_nouveaux=1,
        nb_puits_mis_a_jour=1,
    )


@pytest.fixture
def puits_cree_par_import(db, entree_confirmee):
    """Puits créé par l'import (history_type='+' avec le bon motif)."""
    motif = f"Import: {entree_confirmee.nom_fichier} (id={entree_confirmee.pk})"[:100]
    puits = Puits(
        nom="ROLLBACK-1",
        statut="SEC",
        type_puits="EXPLORATION",
        environnement="ONSHORE",
    )
    puits._change_reason = motif
    puits.save()
    return puits


@pytest.fixture
def puits_mis_a_jour_par_import(db, entree_confirmee):
    """Puits existant avant l'import, mis à jour par lui."""
    motif = f"Import: {entree_confirmee.nom_fichier} (id={entree_confirmee.pk})"[:100]
    # État initial
    puits = Puits(
        nom="ROLLBACK-2",
        statut="SEC",
        type_puits="EXPLORATION",
        environnement="ONSHORE",
    )
    puits._change_reason = "État avant import"
    puits.save()
    # Mise à jour simulant l'import
    puits.statut = "GAZ"
    puits._change_reason = motif
    puits.save()
    return puits


# ---------------------------------------------------------------------------
# Tests du service rollback_import
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestRollbackService:

    def test_rollback_supprime_puits_cree(self, puits_cree_par_import, entree_confirmee):
        """Un puits créé par l'import doit être supprimé après rollback."""
        pk = puits_cree_par_import.pk
        rollback_import(entree_confirmee)
        assert not Puits.objects.filter(pk=pk).exists()

    def test_rollback_restaure_puits_mis_a_jour(self, puits_mis_a_jour_par_import, entree_confirmee):
        """Un puits mis à jour par l'import doit retrouver son statut d'origine."""
        pk = puits_mis_a_jour_par_import.pk
        rollback_import(entree_confirmee)
        puits = Puits.objects.get(pk=pk)
        # Le statut doit être revenu à "SEC" (état avant l'import)
        assert puits.statut == "SEC"

    def test_rollback_compteurs_retournes(self, puits_cree_par_import, puits_mis_a_jour_par_import, entree_confirmee):
        """Le service retourne des compteurs corrects."""
        compteurs = rollback_import(entree_confirmee)
        assert "nb_puits_supprimes" in compteurs
        assert "nb_puits_restaures" in compteurs
        assert "nb_forages" in compteurs
        assert compteurs["nb_puits_supprimes"] == 1
        assert compteurs["nb_puits_restaures"] == 1

    def test_rollback_sans_historique_ne_plante_pas(self, db, entree_confirmee):
        """Un rollback sans aucun puits lié ne lève pas d'exception."""
        compteurs = rollback_import(entree_confirmee)
        assert compteurs["nb_puits_supprimes"] == 0
        assert compteurs["nb_puits_restaures"] == 0


# ---------------------------------------------------------------------------
# Tests de la vue confirmer_rollback
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestVueRollback:

    def test_get_affiche_confirmation(self, client, admin_user, entree_confirmee):
        """GET sur /rollback/ affiche la page de confirmation."""
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        response = client.get(url)
        assert response.status_code == 200
        assert "imports/confirmer_rollback.html" in [t.name for t in response.templates]

    def test_get_refuse_si_non_confirme(self, client, admin_user, db):
        """GET sur rollback d'un import non confirmé redirige vers résultat."""
        entree = HistoriqueImport.objects.create(
            utilisateur=admin_user,
            nom_fichier="dry.xlsx",
            statut=StatutImport.DRY_RUN,
        )
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree.pk})
        response = client.get(url)
        assert response.status_code == 302

    def test_post_execute_rollback_et_redirige(self, client, admin_user, entree_confirmee):
        """POST sur /rollback/ exécute le rollback et redirige vers résultat."""
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        response = client.post(url)
        assert response.status_code == 302
        assert reverse("imports:resultat", kwargs={"pk": entree_confirmee.pk}) in response["Location"]

    def test_post_passe_statut_annule(self, client, admin_user, entree_confirmee):
        """Après POST rollback, le statut devient ANNULE."""
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        client.post(url)
        entree_confirmee.refresh_from_db()
        assert entree_confirmee.statut == StatutImport.ANNULE

    def test_post_enregistre_utilisateur_annulation(self, client, admin_user, entree_confirmee):
        """Après rollback, utilisateur_annulation et date_annulation sont renseignés."""
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        client.post(url)
        entree_confirmee.refresh_from_db()
        assert entree_confirmee.utilisateur_annulation == admin_user
        assert entree_confirmee.date_annulation is not None

    def test_lecteur_interdit(self, client, lecteur_user, entree_confirmee):
        """Un Lecteur ne peut pas accéder au rollback (403)."""
        connecter(client, lecteur_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        response = client.get(url)
        assert response.status_code == 403

    def test_non_authentifie_redirige(self, client, entree_confirmee):
        """Un utilisateur non connecté est redirigé vers la connexion."""
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        response = client.get(url)
        assert response.status_code == 302
        assert "/connexion/" in response["Location"] or "/login/" in response["Location"]

    def test_double_rollback_redirige_sans_action(self, client, admin_user, entree_confirmee):
        """Un second rollback sur un import déjà ANNULE redirige sans modifier les données."""
        # Premier rollback
        connecter(client, admin_user)
        url = reverse("imports:rollback", kwargs={"pk": entree_confirmee.pk})
        client.post(url)
        entree_confirmee.refresh_from_db()
        assert entree_confirmee.statut == StatutImport.ANNULE
        date_premiere_annulation = entree_confirmee.date_annulation

        # Second rollback → doit rediriger sans re-exécuter
        response = client.post(url)
        assert response.status_code == 302
        entree_confirmee.refresh_from_db()
        # Le statut et la date ne doivent pas changer
        assert entree_confirmee.statut == StatutImport.ANNULE
        assert entree_confirmee.date_annulation == date_premiere_annulation


# ---------------------------------------------------------------------------
# Tests du modèle HistoriqueImport — champs rollback
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestModeleRollback:

    def test_champs_rollback_nullables(self, db, admin_user):
        """Les champs de rollback sont null par défaut."""
        entree = HistoriqueImport.objects.create(
            utilisateur=admin_user,
            nom_fichier="test.xlsx",
            statut=StatutImport.CONFIRME,
        )
        assert entree.date_annulation is None
        assert entree.utilisateur_annulation is None
        assert entree.nb_puits_annules == 0
        assert entree.nb_forages_annules == 0

    def test_statut_annule_valide(self, db, admin_user):
        """Le statut ANNULE est accepté par le modèle."""
        entree = HistoriqueImport.objects.create(
            utilisateur=admin_user,
            nom_fichier="test.xlsx",
            statut=StatutImport.ANNULE,
            date_annulation=timezone.now(),
            utilisateur_annulation=admin_user,
            nb_puits_annules=3,
            nb_forages_annules=5,
        )
        assert entree.statut == StatutImport.ANNULE
        assert entree.nb_puits_annules == 3
        assert entree.nb_forages_annules == 5
