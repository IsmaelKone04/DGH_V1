# -*- coding: utf-8 -*-
"""Configuration des URLs SIGFOR."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.authentication import SessionAuthentication, TokenAuthentication

from apps.api.permissions import EstAuthentifie

_schema_kwargs = {
    "authentication_classes": [SessionAuthentication, TokenAuthentication],
    "permission_classes": [EstAuthentifie],
}

urlpatterns = [
    path("", RedirectView.as_view(url="/puits/accueil/", permanent=False)),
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
