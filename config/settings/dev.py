# -*- coding: utf-8 -*-
"""Configuration de développement SIGFOR (base sigfor_dev, DEBUG actif)."""

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# Courriels affichés en console en développement (aucun envoi réel)
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
