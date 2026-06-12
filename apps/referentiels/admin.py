# -*- coding: utf-8 -*-
"""Enregistrement des référentiels dans l'admin Django (1.1.2.2 + 3.2.1.2)."""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Bloc, Contracteur, Formation, Operateur, Rig


@admin.register(Bloc)
class BlocAdmin(SimpleHistoryAdmin):
    list_display = ("code", "zone", "actif", "modifie_le")
    list_filter = ("zone", "actif")
    search_fields = ("code",)
    ordering = ("code",)


@admin.register(Operateur)
class OperateurAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "actif", "modifie_le")
    list_filter = ("actif",)
    search_fields = ("nom",)
    ordering = ("nom",)


@admin.register(Contracteur)
class ContracteurAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "actif", "modifie_le")
    list_filter = ("actif",)
    search_fields = ("nom",)
    ordering = ("nom",)


@admin.register(Rig)
class RigAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "type_rig", "actif", "modifie_le")
    list_filter = ("actif",)
    search_fields = ("nom", "type_rig")
    ordering = ("nom",)


@admin.register(Formation)
class FormationAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "actif", "modifie_le")
    list_filter = ("actif",)
    search_fields = ("nom",)
    ordering = ("nom",)
