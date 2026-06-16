# -*- coding: utf-8 -*-
"""URLs des puits SIGFOR (4.1.2.1)."""

from django.urls import path

from . import views

app_name = "puits"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("creer/", views.creer, name="creer"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/modifier/", views.modifier, name="modifier"),
    path("<int:pk>/supprimer/", views.supprimer, name="supprimer"),
    path("<int:pk>/restaurer/", views.restaurer, name="restaurer"),
]
