# -*- coding: utf-8 -*-
"""
Configuration commune SIGFOR (base) — partagée par dev et prod.

Toutes les valeurs sensibles ou dépendantes de l'environnement proviennent
du fichier .env (non versionné) lu par django-environ. Aucun secret ici.
"""

from pathlib import Path

import environ

# D:\SIGFOR (racine du projet — contrainte disque D, voir CLAUDE.md §0)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Lecture du fichier .env à la racine du projet
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = False  # surchargé dans dev.py ; jamais True en prod
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# --- Applications ---
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Applications métier SIGFOR
    "apps.referentiels",
    "apps.puits",
    "apps.comptes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Base de données : PostgreSQL uniquement (jamais SQLite, CLAUDE.md §2.6) ---
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", default="127.0.0.1"),
        "PORT": env("DB_PORT", default="5432"),
        "TEST": {"NAME": env("TEST_DB_NAME", default="sigfor_test")},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Modèle utilisateur personnalisé — défini AVANT la première migration
# (obligation Django) ; enrichi en Phase 3 avec les rôles SIGFOR.
AUTH_USER_MODEL = "comptes.Utilisateur"

# Option du cahier des charges (3.1.1.1) : masquer les données
# financières (AFE, coûts réels, rapports financiers) aux Lecteurs.
# Activée par défaut (prudence) ; modifiable via .env sans toucher au code.
MASQUER_FINANCES_LECTEURS = env.bool("MASQUER_FINANCES_LECTEURS", default=True)

# --- Validation des mots de passe ---
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalisation : application 100 % en français (CLAUDE.md §7.10) ---
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Abidjan"
USE_I18N = True
USE_TZ = True

# --- Fichiers statiques et médias (sur D: uniquement) ---
STATIC_URL = "static/"
STATIC_ROOT = env("STATIC_ROOT", default=str(BASE_DIR / "staticfiles"))
MEDIA_URL = "media/"
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))
