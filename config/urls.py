# -*- coding: utf-8 -*-
"""Configuration des URLs SIGFOR."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.authentication import SessionAuthentication, TokenAuthentication

from apps.api.permissions import EstAuthentifie
from apps.puits.views import accueil, service_worker

_schema_kwargs = {
    "authentication_classes": [SessionAuthentication, TokenAuthentication],
    "permission_classes": [EstAuthentifie],
}

urlpatterns = [
    # Tableau de bord à la racine du site — plus de redirection vers /puits/accueil/.
    path("", accueil, name="accueil"),
    path("sw.js", service_worker, name="service-worker"),
    path("admin/", admin.site.urls),
    path("comptes/", include("apps.comptes.urls")),
    path("audit/", include("apps.audit.urls")),
    path("referentiels/", include("apps.referentiels.urls")),
    path("puits/", include("apps.puits.urls")),
    path("imports/", include("apps.imports.urls")),
    path("api/", include("apps.api.urls")),
    # Swagger / OpenAPI (Phase 6.1.2.1) — accès authentifié uniquement
    path("api/schema/", SpectacularAPIView.as_view(**_schema_kwargs), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema", **_schema_kwargs),
        name="swagger-ui",
    ),
]
