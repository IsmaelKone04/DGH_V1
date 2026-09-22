# -*- coding: utf-8 -*-
"""URLs des puits SIGFOR (4.1.2.1)."""

from django.urls import path

from . import views

app_name = "puits"

urlpatterns = [
    # Tableau de bord — servi à la racine du site (config/urls.py, name="accueil")
    # Recherche globale (#10)
    path("recherche/", views.recherche_globale, name="recherche_globale"),
    # Recherche GPS par rayon (#13)
    path("recherche-gps/", views.recherche_gps, name="recherche_gps"),
    # Puits
    path("", views.liste, name="liste"),
    path("forages/", views.liste_forages, name="liste_forages"),
    path("forages/export/excel/", views.exporter_excel_forages, name="export_excel_forages"),
    path("forages/export/csv/", views.exporter_csv_forages, name="export_csv_forages"),
    path("forages/export/pdf/", views.exporter_pdf_forages, name="export_pdf_forages"),
    path("chronologique/", views.liste_chronologique, name="chronologique"),
    path("par-bloc/", views.liste_par_bloc, name="par_bloc"),
    path("carte/", views.carte_puits, name="carte"),
    path("rapports/timeline/", views.timeline_rigs, name="timeline"),
    path("rapports/statistiques/", views.rapport_statistiques, name="rapport_statistiques"),
    path("rapports/statistiques/export/pdf/", views.exporter_pdf_statistiques, name="export_pdf_statistiques"),
    path("rapports/operateur/", views.rapport_operateur, name="rapport_operateur"),
    path("rapports/rig/", views.rapport_rig, name="rapport_rig"),
    path("rapports/financier/", views.rapport_financier, name="rapport_financier"),
    path("export/excel/", views.exporter_excel, name="export_excel"),
    path("export/csv/", views.exporter_csv, name="export_csv"),
    path("<int:pk>/pdf/", views.exporter_pdf, name="export_pdf"),
    path("favoris/", views.favoris, name="favoris"),
    path("comparer/", views.comparer, name="comparer"),
    path("creer/", views.creer, name="creer"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/modifier/", views.modifier, name="modifier"),
    path("<int:pk>/favoris/basculer/", views.basculer_favori, name="basculer_favori"),
    path("<int:pk>/supprimer/", views.supprimer, name="supprimer"),
    path("<int:pk>/restaurer/", views.restaurer, name="restaurer"),
    # Forages (imbriqués sous un puits)
    path("<int:puits_pk>/forages/creer/", views.forage_creer, name="forage_creer"),
    path("<int:puits_pk>/forages/<int:pk>/", views.forage_detail, name="forage_detail"),
    path(
        "<int:puits_pk>/forages/<int:pk>/modifier/",
        views.forage_modifier,
        name="forage_modifier",
    ),
    path(
        "<int:puits_pk>/forages/<int:pk>/supprimer/",
        views.forage_supprimer,
        name="forage_supprimer",
    ),
]
