# -*- coding: utf-8 -*-
"""
Configuration commune SIGFOR (base) — partagée par dev et prod.

Toutes les valeurs sensibles ou dépendantes de l'environnement proviennent
du fichier .env (non versionné) lu par django-environ. Aucun secret ici.
"""

import datetime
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
    # Sécurité — verrouillage après 5 échecs (3.1.1.2)
    "axes",
    # Journal d'audit — django-simple-history (3.2.1.1)
    "simple_history",
    # Applications métier SIGFOR
    "apps.referentiels",
    "apps.puits",
    "apps.comptes",
    # Vue de consultation du journal d'audit (3.2.1.2)
    "apps.audit",
    # Import Excel récurrent réservé Admin (5.1.1.1)
    "apps.imports",
    # API REST (Phase 6)
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "apps.api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # AxesMiddleware doit être après Session et avant Auth (doc axes 7.x)
    "axes.middleware.AxesMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # HistoryRequestMiddleware : enregistre l'utilisateur et l'IP dans chaque entrée d'audit
    "simple_history.middleware.HistoryRequestMiddleware",
    # Middleware 2FA : bloque Admin/Gestionnaire jusqu'à vérification TOTP (#24)
    "apps.comptes.middleware.Middleware2FA",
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

# Backends d'authentification : AxesStandaloneBackend EN PREMIER pour que
# le verrouillage soit vérifié avant la validation du mot de passe.
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# --- Verrouillage après 5 échecs (3.1.1.2 — django-axes 7.x) ---
AXES_FAILURE_LIMIT = 5
AXES_LOCK_OUT_AT_FAILURE = True
AXES_COOLOFF_TIME = datetime.timedelta(hours=1)
AXES_RESET_ON_SUCCESS = True

# --- Sessions — expiration après 60 min d'inactivité (3.1.1.2) ---
SESSION_COOKIE_AGE = 3600
SESSION_SAVE_EVERY_REQUEST = True  # renouvelle le délai à chaque requête

# --- Authentification : URLs nommées ---
LOGIN_URL = "comptes:connexion"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "comptes:connexion"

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
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "media/"
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))

# --- Email (surcharge dans dev.py / prod.py) ---
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@sigfor.ci")
EMAIL_SUBJECT_PREFIX = "[SIGFOR] "

# ─────────────────────────── API REST (Phase 6) ──────────────────────────────
REST_FRAMEWORK = {
    # Authentification : session web + token API (Authorization: Token <tok>)
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    # Tous les endpoints sont protégés par défaut
    "DEFAULT_PERMISSION_CLASSES": [
        "apps.api.permissions.EstAuthentifie",
    ],
    # Pagination : 20 éléments par page
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # Schéma OpenAPI auto-généré par drf-spectacular (Phase 6.1.2)
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API SIGFOR",
    "DESCRIPTION": (
        "Système d'Information de Gestion des Forages Pétroliers (Côte d'Ivoire). "
        "Tous les endpoints sont documentés en français. "
        "Authentification : session Django ou token HTTP (`Authorization: Token <token>`)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_GENERATE_CHOICE_DESCRIPTION": True,
    # Environnement (Puits) et ZoneBloc (Bloc) ont les mêmes valeurs ONSHORE/OFFSHORE.
    # spectacular détecte le conflit de nommage mais génère un schéma techniquement correct.
    # On unifie sous un seul nom pour éliminer l'avertissement.
    "ENUM_NAME_OVERRIDES": {
        "ZoneEnvironnementEnum": "apps.puits.models.Environnement",
    },
}
