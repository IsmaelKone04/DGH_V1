# -*- coding: utf-8 -*-
"""Admin du modèle Utilisateur (interface complète des rôles en Phase 3)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    """Admin standard de Django pour l'instant ; personnalisé en Phase 3."""
