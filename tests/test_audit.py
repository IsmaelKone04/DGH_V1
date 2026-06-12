# -*- coding: utf-8 -*-
"""Tests du journal d'audit (sous-tâche 3.2.1.1).

Vérifie que django-simple-history crée des enregistrements d'historique
(avant/après) sur les modèles Puits, Forage, ForageHorizon et référentiels,
et que l'utilisateur auteur est bien conservé (via _history_user).
"""

import pytest
from django.contrib.auth import get_user_model

from apps.comptes.models import RoleUtilisateur
from apps.puits.models import Forage, ForageHorizon, Puits, StatutPuits, TypePuits
from apps.referentiels.models import Bloc, Contracteur, Formation, Operateur, Rig

Utilisateur = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def admin(db):
    return Utilisateur.objects.create_superuser(
        username="admin_audit",
        email="audit@sigfor.ci",
        password="AuditPass#9999",
        role=RoleUtilisateur.ADMIN,
    )


@pytest.fixture
def bloc(db):
    return Bloc.objects.create(code="CI-998", zone="OFFSHORE")


@pytest.fixture
def operateur(db):
    return Operateur.objects.create(nom="OPERATEUR_AUDIT_TEST")


@pytest.fixture
def formation(db):
    return Formation.objects.create(nom="FORMATION_AUDIT_TEST")


@pytest.fixture
def puits(db, bloc, operateur):
    return Puits.objects.create(
        nom="AUDIT-1",
        bloc=bloc,
        operateur=operateur,
        statut=StatutPuits.GAZ,
        type_puits=TypePuits.EXPLORATION,
    )


@pytest.fixture
def forage(db, puits, operateur):
    return Forage.objects.create(puits=puits, operateur=operateur, annee=2020)


# ---------------------------------------------------------------------------
# Référentiels
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHistoriqueReferentiels:
    def test_bloc_creation_enregistree(self, bloc):
        assert bloc.history.count() == 1
        assert bloc.history.first().history_type == "+"

    def test_bloc_modification_enregistree(self, bloc):
        bloc.zone = "ONSHORE"
        bloc.save()
        assert bloc.history.count() == 2
        dernier = bloc.history.first()
        assert dernier.history_type == "~"
        assert dernier.zone == "ONSHORE"

    def test_bloc_valeur_avant_apres(self, bloc):
        """L'entrée précédente conserve l'ancienne valeur (OFFSHORE → ONSHORE)."""
        bloc.zone = "ONSHORE"
        bloc.save()
        dernier = bloc.history.first()
        precedent = dernier.prev_record
        assert precedent is not None
        assert precedent.zone == "OFFSHORE"

    def test_operateur_creation_enregistree(self, operateur):
        assert operateur.history.count() == 1
        assert operateur.history.first().history_type == "+"

    def test_contracteur_audit(self, db):
        c = Contracteur.objects.create(nom="Schlumberger")
        c.nom = "SLB"
        c.save()
        assert c.history.count() == 2

    def test_rig_audit(self, db):
        r = Rig.objects.create(nom="Rig Offshore 1")
        assert r.history.count() == 1

    def test_formation_audit(self, formation):
        assert formation.history.count() == 1
        assert formation.history.first().nom == "FORMATION_AUDIT_TEST"

    def test_auteur_conserve_via_history_user(self, admin, bloc):
        """Quand _history_user est positionné, il est stocké dans l'entrée."""
        bloc._history_user = admin
        bloc.zone = "ONSHORE"
        bloc.save()
        dernier = bloc.history.first()
        assert dernier.history_user == admin


# ---------------------------------------------------------------------------
# Puits
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHistoriquePuits:
    def test_creation_enregistree(self, puits):
        assert puits.history.count() == 1
        assert puits.history.first().history_type == "+"

    def test_modification_statut_enregistree(self, puits):
        puits.statut = StatutPuits.HUILE
        puits.save()
        assert puits.history.count() == 2
        assert puits.history.first().statut == StatutPuits.HUILE

    def test_avant_apres_statut(self, puits):
        puits.statut = StatutPuits.SEC
        puits.save()
        dernier = puits.history.first()
        assert dernier.statut == StatutPuits.SEC
        assert dernier.prev_record.statut == StatutPuits.GAZ

    def test_suppression_logique_enregistree(self, puits):
        puits.est_supprime = True
        puits.save()
        assert puits.history.count() == 2
        assert puits.history.first().est_supprime is True

    def test_auteur_conserve(self, admin, puits):
        puits._history_user = admin
        puits.statut = StatutPuits.ABANDON
        puits.save()
        assert puits.history.first().history_user == admin


# ---------------------------------------------------------------------------
# Forage
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHistoriqueForage:
    def test_creation_enregistree(self, forage):
        assert forage.history.count() == 1
        assert forage.history.first().history_type == "+"

    def test_modification_annee_enregistree(self, forage):
        forage.annee = 2021
        forage.save()
        assert forage.history.count() == 2
        assert forage.history.first().annee == 2021

    def test_avant_apres_annee(self, forage):
        forage.annee = 2022
        forage.save()
        dernier = forage.history.first()
        assert dernier.annee == 2022
        assert dernier.prev_record.annee == 2020


# ---------------------------------------------------------------------------
# ForageHorizon
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHistoriqueForageHorizon:
    def test_creation_enregistree(self, forage, formation):
        horizon = ForageHorizon.objects.create(
            forage=forage,
            formation=formation,
            prof_sommet_m=4000,
            prof_base_m=4500,
            rang=1,
        )
        assert horizon.history.count() == 1
        assert horizon.history.first().history_type == "+"

    def test_modification_profondeur_enregistree(self, forage, formation):
        horizon = ForageHorizon.objects.create(
            forage=forage,
            formation=formation,
            prof_sommet_m=4000,
            prof_base_m=4500,
            rang=1,
        )
        horizon.prof_base_m = 4600
        horizon.save()
        assert horizon.history.count() == 2
        assert horizon.history.first().prof_base_m == 4600
        assert horizon.history.first().prev_record.prof_base_m == 4500
