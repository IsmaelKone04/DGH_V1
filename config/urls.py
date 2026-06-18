# -*- coding: utf-8 -*-
"""Configuration des URLs SIGFOR."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comptes/", include("apps.comptes.urls")),
    path("audit/", include("apps.audit.urls")),
    path("referentiels/", include("apps.referentiels.urls")),
    path("puits/", include("apps.puits.urls")),
    path("imports/", include("apps.imports.urls")),
    path("api/", include("apps.api.urls")),
    # Swagger / OpenAPI (Phase 6.1.2.1) — accès authentifié uniquement
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
