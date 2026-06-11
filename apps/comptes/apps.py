# -*- coding: utf-8 -*-
from django.apps import AppConfig


class ComptesConfig(AppConfig):
    """Comptes utilisateurs, rôles (Admin / Gestionnaire / Lecteur) et permissions."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.comptes"
    verbose_name = "Comptes et rôles"
