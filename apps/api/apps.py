# -*- coding: utf-8 -*-
"""Configuration de l'application api (Phase 6)."""

from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.api"
    verbose_name = "API REST"
