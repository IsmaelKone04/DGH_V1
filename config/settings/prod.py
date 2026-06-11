# -*- coding: utf-8 -*-
"""
Configuration de production SIGFOR.

DEBUG est interdit ; les durcissements complets (HSTS, cookies sécurisés,
en-têtes) seront finalisés en Phase 7 (`manage.py check --deploy` sans
avertissement).
"""

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # obligatoire en prod, sans défaut

# Durcissements de base (complétés en Phase 7)
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
