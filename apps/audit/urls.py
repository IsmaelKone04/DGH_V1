# -*- coding: utf-8 -*-
"""URLs de l'application audit — journal d'audit (3.2.1.2)."""

from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("journal/", views.journal, name="journal"),
]
