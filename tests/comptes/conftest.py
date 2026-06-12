# -*- coding: utf-8 -*-
"""Fixtures partagées pour les tests de l'application comptes."""

import pytest
from django.contrib.auth import get_user_model

from apps.comptes.models import RoleUtilisateur

Utilisateur = get_user_model()

MDP = "MotDePasse#2026"


@pytest.fixture
def lecteur(db):
    return Utilisateur.objects.create_user(
        username="lecteur",
        email="lecteur@sigfor.ci",
        password=MDP,
        role=RoleUtilisateur.LECTEUR,
    )


@pytest.fixture
def gestionnaire(db):
    return Utilisateur.objects.create_user(
        username="gestionnaire",
        email="gestionnaire@sigfor.ci",
        password=MDP,
        role=RoleUtilisateur.GESTIONNAIRE,
    )


@pytest.fixture
def admin_sigfor(db):
    return Utilisateur.objects.create_user(
        username="admin_sigfor",
        email="admin@sigfor.ci",
        password=MDP,
        role=RoleUtilisateur.ADMIN,
    )
