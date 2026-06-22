# -*- coding: utf-8 -*-
"""URLs des référentiels SIGFOR (4.1.1.1)."""

from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "referentiels"

urlpatterns = [
    path("", RedirectView.as_view(url="/referentiels/blocs/", permanent=False)),
    path("<str:type_ref>/", views.liste, name="liste"),
    path("<str:type_ref>/creer/", views.creer, name="creer"),
    path("<str:type_ref>/<int:pk>/modifier/", views.modifier, name="modifier"),
    path(
        "<str:type_ref>/<int:pk>/basculer/", views.basculer_actif, name="basculer_actif"
    ),
]
