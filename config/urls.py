# -*- coding: utf-8 -*-
"""Configuration des URLs SIGFOR."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comptes/", include("apps.comptes.urls")),
    path("audit/", include("apps.audit.urls")),
    path("referentiels/", include("apps.referentiels.urls")),
    path("puits/", include("apps.puits.urls")),
    path("imports/", include("apps.imports.urls")),
    path("api/", include("apps.api.urls")),
]
