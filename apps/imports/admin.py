# -*- coding: utf-8 -*-
"""Administration des imports et webhooks."""

from django.contrib import admin

from .models import ConfigurationWebhook, HistoriqueImport


@admin.register(HistoriqueImport)
class HistoriqueImportAdmin(admin.ModelAdmin):
    list_display = [
        "nom_fichier", "utilisateur", "date_import", "statut",
        "nb_puits_nouveaux", "nb_puits_mis_a_jour", "nb_quarantaine",
    ]
    list_filter = ["statut", "date_import"]
    search_fields = ["nom_fichier", "utilisateur__username"]
    readonly_fields = [
        "date_import", "nb_puits_lus", "nb_puits_nouveaux", "nb_puits_mis_a_jour",
        "nb_puits_inchanges", "nb_quarantaine", "rapport_json", "message_erreur",
        "date_annulation", "utilisateur_annulation", "nb_puits_annules", "nb_forages_annules",
    ]


@admin.register(ConfigurationWebhook)
class ConfigurationWebhookAdmin(admin.ModelAdmin):
    """Interface de configuration des webhooks post-import (correction #30)."""

    list_display = ["url", "description", "actif", "date_creation"]
    list_filter = ["actif"]
    search_fields = ["url", "description"]
    readonly_fields = ["date_creation"]
    fieldsets = [
        (None, {
            "fields": ["url", "description", "actif"],
        }),
        ("Sécurité", {
            "fields": ["secret"],
            "description": (
                "Le secret HMAC est utilisé pour signer le payload "
                "(en-tête X-Sigfor-Signature: sha256=…). "
                "Laisser vide pour désactiver la signature."
            ),
        }),
        ("Métadonnées", {
            "fields": ["date_creation"],
        }),
    ]
