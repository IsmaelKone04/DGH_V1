# -*- coding: utf-8 -*-
"""URLs de l'application api (Phase 6.1.1.1)."""

from django.urls import include, path
from rest_framework.authtoken import views as token_views
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"puits", views.PuitsViewSet, basename="puits")
router.register(r"forages", views.ForageViewSet, basename="forage")
router.register(r"blocs", views.BlocViewSet, basename="bloc")
router.register(r"operateurs", views.OperateurViewSet, basename="operateur")
router.register(r"contracteurs", views.ContracteurViewSet, basename="contracteur")
router.register(r"rigs", views.RigViewSet, basename="rig")
router.register(r"formations", views.FormationViewSet, basename="formation")

urlpatterns = [
    path("", include(router.urls)),
    path("statistiques/", views.StatistiquesView.as_view(), name="api-statistiques"),
    path("recherche/", views.RechercheView.as_view(), name="api-recherche"),
    # Authentification par token (obtenir un token avec username + password)
    path("token/", token_views.obtain_auth_token, name="api-token"),
]
