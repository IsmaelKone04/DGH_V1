# -*- coding: utf-8 -*-
"""URLs de l'application imports (5.1.1.1)."""

from django.urls import path

from . import views

app_name = "imports"

urlpatterns = [
    path("", views.index, name="index"),
    path("televerser/", views.televerser, name="televerser"),
    path("<int:pk>/previsualiser/", views.previsualiser, name="previsualiser"),
    path("<int:pk>/confirmer/", views.confirmer, name="confirmer"),
    path("<int:pk>/resultat/", views.resultat, name="resultat"),
    path("<int:pk>/annuler/", views.annuler, name="annuler"),
    path("<int:pk>/rollback/", views.confirmer_rollback, name="rollback"),
    path("<int:pk>/telecharger/rapport/", views.telecharger_rapport, name="telecharger_rapport"),
    path("<int:pk>/telecharger/quarantaine/", views.telecharger_quarantaine, name="telecharger_quarantaine"),
    path("<int:pk>/quarantaine/", views.quarantaine_import, name="quarantaine"),
]
