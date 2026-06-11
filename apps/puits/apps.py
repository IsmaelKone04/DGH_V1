# -*- coding: utf-8 -*-
from django.apps import AppConfig


class PuitsConfig(AppConfig):
    """Entités métier centrales : puits, forages, horizons forés."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.puits"
    verbose_name = "Puits et forages"
