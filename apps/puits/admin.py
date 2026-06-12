# -*- coding: utf-8 -*-
"""Enregistrement des modèles puits dans l'admin Django (3.2.1.2)."""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Forage, ForageHorizon, Puits


@admin.register(Puits)
class PuitsAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "bloc", "statut", "type_puits", "operateur", "est_supprime")
    list_filter = ("statut", "type_puits", "est_supprime", "bloc")
    search_fields = ("nom",)
    ordering = ("nom",)


@admin.register(Forage)
class ForageAdmin(SimpleHistoryAdmin):
    list_display = ("puits", "annee", "operateur", "rig", "date_debut", "date_fin")
    list_filter = ("annee", "operateur")
    search_fields = ("puits__nom",)
    ordering = ("-annee",)


@admin.register(ForageHorizon)
class ForageHorizonAdmin(SimpleHistoryAdmin):
    list_display = ("forage", "formation", "prof_sommet_m", "prof_base_m", "rang")
    list_filter = ("formation",)
    search_fields = ("forage__puits__nom",)
    ordering = ("forage", "rang")
