# -*- coding: utf-8 -*-
"""Décorateurs de contrôle d'accès SIGFOR (3.1.1.2)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def permission_requise(codename):
    """Redirige les non-authentifiés vers la connexion ; lève
    PermissionDenied (→ 403) pour les authentifiés sans le droit demandé.

    Usage : @permission_requise("puits.add_puits")
    """

    def decorateur(vue):
        @login_required
        @wraps(vue)
        def wrapper(request, *args, **kwargs):
            if not request.user.has_perm(codename):
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return wrapper

    return decorateur
