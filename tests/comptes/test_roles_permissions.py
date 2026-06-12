# -*- coding: utf-8 -*-
"""Tests du modèle Utilisateur enrichi, des rôles et de la matrice de
permissions (sous-tâche 3.1.1.1) — sur PostgreSQL de test (contraintes
CHECK réelles)."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError
from django.test import override_settings

from apps.comptes.models import RoleUtilisateur
from apps.comptes.permissions import (
    MATRICE_PERMISSIONS,
    NOMS_GROUPES,
    synchroniser_groupes,
)

Utilisateur = get_user_model()


def creer(nom, role, **extra):
    return Utilisateur.objects.create_user(
        username=nom,
        email=f"{nom}@sigfor.ci",
        password="MotDePasse#2026",
        role=role,
        **extra,
    )


@pytest.mark.django_db
class TestModeleUtilisateur:
    def test_role_par_defaut_lecteur(self):
        utilisateur = Utilisateur.objects.create_user(
            username="nouveau", email="nouveau@sigfor.ci", password="MotDePasse#2026"
        )
        assert utilisateur.role == RoleUtilisateur.LECTEUR

    def test_email_unique(self):
        creer("premier", RoleUtilisateur.LECTEUR)
        with pytest.raises(IntegrityError):
            Utilisateur.objects.create_user(
                username="second", email="premier@sigfor.ci", password="x"
            )

    def test_role_invalide_rejete_par_check(self):
        """La contrainte CHECK (ENUM applicatif) est réelle en base."""
        with pytest.raises(IntegrityError):
            Utilisateur.objects.create_user(
                username="pirate",
                email="pirate@sigfor.ci",
                password="x",
                role="SUPERMAN",
            )

    def test_nom_complet_et_est_actif(self):
        utilisateur = creer(
            "kone", RoleUtilisateur.GESTIONNAIRE, first_name="Ismaël", last_name="Koné"
        )
        assert utilisateur.nom_complet == "Ismaël Koné"
        assert str(utilisateur) == "Ismaël Koné"
        assert utilisateur.est_actif is True
        utilisateur.is_active = False
        utilisateur.save()
        assert utilisateur.est_actif is False  # désactivé, jamais supprimé


@pytest.mark.django_db
class TestAffectationGroupes:
    def test_groupe_affecte_a_la_creation(self):
        for role, nom_groupe in NOMS_GROUPES.items():
            utilisateur = creer(f"u_{role.lower()}", role)
            assert list(utilisateur.groups.values_list("name", flat=True)) == [
                nom_groupe
            ]

    def test_changement_de_role_bascule_le_groupe(self):
        utilisateur = creer("mobile", RoleUtilisateur.LECTEUR)
        utilisateur.role = RoleUtilisateur.ADMIN
        utilisateur.save()
        noms = set(utilisateur.groups.values_list("name", flat=True))
        assert noms == {"Administrateurs"}  # l'ancien groupe est retiré

    def test_groupes_hors_matrice_preserves(self):
        """La synchronisation ne touche jamais les groupes étrangers."""
        autre = Group.objects.create(name="Geologues")
        utilisateur = creer("geo", RoleUtilisateur.LECTEUR)
        utilisateur.groups.add(autre)
        utilisateur.role = RoleUtilisateur.GESTIONNAIRE
        utilisateur.save()
        noms = set(utilisateur.groups.values_list("name", flat=True))
        assert noms == {"Gestionnaires", "Geologues"}


@pytest.mark.django_db
class TestMatricePermissions:
    def test_groupes_alignes_sur_la_matrice(self):
        """Chaque groupe porte exactement les permissions de la matrice
        (8 / 24 / 36) — ni plus, ni moins."""
        for role, nom_groupe in NOMS_GROUPES.items():
            groupe = Group.objects.get(name=nom_groupe)
            codes = {
                f"{p.content_type.app_label}.{p.codename}"
                for p in groupe.permissions.select_related("content_type")
            }
            assert codes == set(MATRICE_PERMISSIONS[role]), nom_groupe
        assert len(MATRICE_PERMISSIONS["LECTEUR"]) == 8
        assert len(MATRICE_PERMISSIONS["GESTIONNAIRE"]) == 24
        assert len(MATRICE_PERMISSIONS["ADMIN"]) == 36

    def test_delete_utilisateur_accorde_a_personne(self):
        """Jamais de suppression physique d'un compte (3.1.2.1)."""
        for codes in MATRICE_PERMISSIONS.values():
            assert "comptes.delete_utilisateur" not in codes

    @pytest.mark.parametrize(
        ("role", "permission", "attendu"),
        [
            (RoleUtilisateur.LECTEUR, "puits.view_puits", True),
            (RoleUtilisateur.LECTEUR, "puits.add_puits", False),
            (RoleUtilisateur.LECTEUR, "puits.delete_puits", False),
            (RoleUtilisateur.LECTEUR, "comptes.peut_importer", False),
            (RoleUtilisateur.GESTIONNAIRE, "puits.add_puits", True),
            (RoleUtilisateur.GESTIONNAIRE, "referentiels.change_bloc", True),
            (RoleUtilisateur.GESTIONNAIRE, "puits.delete_puits", False),
            (RoleUtilisateur.GESTIONNAIRE, "comptes.peut_importer", False),
            (RoleUtilisateur.ADMIN, "puits.delete_puits", True),
            (RoleUtilisateur.ADMIN, "comptes.peut_importer", True),
            (RoleUtilisateur.ADMIN, "comptes.change_utilisateur", True),
        ],
    )
    def test_has_perm_par_role(self, role, permission, attendu):
        """La matrice est effective via les groupes Django (has_perm)."""
        utilisateur = creer(f"t_{role.lower()}_{permission.replace('.', '_')}", role)
        # has_perm met les permissions en cache : recharger l'instance.
        utilisateur = Utilisateur.objects.get(pk=utilisateur.pk)
        assert utilisateur.has_perm(permission) is attendu

    def test_code_inconnu_dans_la_matrice_leve_une_erreur(self):
        """Une divergence matrice <-> modèles ne passe jamais en
        silence (modèle renommé, codename erroné)."""
        from apps.comptes.permissions import _permissions_depuis_codes

        with pytest.raises(LookupError, match="puits.codename_fantome"):
            _permissions_depuis_codes({"puits.codename_fantome"})

    def test_synchronisation_rejouable_et_corrective(self):
        """Une dérive en base (permission excédentaire) est corrigée par
        la synchronisation — la matrice du code fait foi."""
        from django.contrib.auth.models import Permission

        lecteurs = Group.objects.get(name="Lecteurs")
        intruse = Permission.objects.get(
            content_type__app_label="puits", codename="delete_puits"
        )
        lecteurs.permissions.add(intruse)
        synchroniser_groupes()
        assert (
            not Group.objects.get(name="Lecteurs")
            .permissions.filter(pk=intruse.pk)
            .exists()
        )


@pytest.mark.django_db
class TestOptionFinances:
    def test_gestionnaire_et_admin_voient_toujours(self):
        for role in (RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.ADMIN):
            assert (
                creer(f"fin_{role.lower()}", role).peut_voir_donnees_financieres()
                is True
            )

    @override_settings(MASQUER_FINANCES_LECTEURS=True)
    def test_lecteur_masque_si_option_active(self):
        assert (
            creer(
                "fin_lecteur_masque", RoleUtilisateur.LECTEUR
            ).peut_voir_donnees_financieres()
            is False
        )

    @override_settings(MASQUER_FINANCES_LECTEURS=False)
    def test_lecteur_voit_si_option_desactivee(self):
        assert (
            creer(
                "fin_lecteur_visible", RoleUtilisateur.LECTEUR
            ).peut_voir_donnees_financieres()
            is True
        )
