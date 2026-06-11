# -*- coding: utf-8 -*-
from django.apps import AppConfig


class ReferentielsConfig(AppConfig):
    """Référentiels métier : blocs, opérateurs, contracteurs, rigs, formations."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.referentiels"
    verbose_name = "Référentiels"
