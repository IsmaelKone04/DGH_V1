# -*- coding: utf-8 -*-
"""Permissions DRF basées sur les rôles SIGFOR (Phase 6.1.1.1)."""

from rest_framework.permissions import BasePermission

from apps.comptes.models import RoleUtilisateur


class EstAuthentifie(BasePermission):
    """Tout utilisateur authentifié (LECTEUR, GESTIONNAIRE, ADMIN)."""

    message = "Authentification requise pour accéder à l'API SIGFOR."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)


class EstGestionnaire(BasePermission):
    """Réservé aux rôles GESTIONNAIRE et ADMIN."""

    message = "Accès réservé aux Gestionnaires et Administrateurs."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (RoleUtilisateur.GESTIONNAIRE, RoleUtilisateur.ADMIN)
        )


class EstAdmin(BasePermission):
    """Réservé au rôle ADMIN."""

    message = "Accès réservé aux Administrateurs."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == RoleUtilisateur.ADMIN
        )
