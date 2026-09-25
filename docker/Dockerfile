# ─────────────────────────────────────────────────────────────────────────────
# STAGE 1 : construction des dépendances Python
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Dépendances système nécessaires à la compilation (WeasyPrint, psycopg2, pyproj)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libcairo2-dev \
    libpango1.0-dev \
    libgdk-pixbuf-xlib-2.0-dev \
    libffi-dev \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt


# ─────────────────────────────────────────────────────────────────────────────
# STAGE 2 : image de production
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

WORKDIR /app

# Bibliothèques runtime uniquement (pas de build-essential)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libffi8 \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# Copier les paquets Python compilés depuis le stage builder
COPY --from=builder /install /usr/local

# Créer un utilisateur non-root (sécurité)
RUN useradd --no-create-home --shell /bin/false sigfor

# Copier le code source
COPY --chown=sigfor:sigfor . .

# Répertoires pour les fichiers collectés (montés en volumes en production)
RUN mkdir -p /app/staticfiles /app/media /app/tmp/imports \
    && chown -R sigfor:sigfor /app/staticfiles /app/media /app/tmp

# Script de démarrage (migrations + gunicorn)
COPY --chown=sigfor:sigfor docker/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Collecter les fichiers statiques
RUN python manage.py collectstatic --noinput --settings=config.settings.prod \
    || echo "collectstatic ignoré (secrets manquants en build time)"

# pip/setuptools/wheel ne servent qu'à l'installation (stage builder) : les
# retirer de l'image de production réduit sa taille et sa surface d'attaque.
# Purger aussi les caches bytecode générés pendant collectstatic.
RUN find /usr/local/lib/python3.12/site-packages -maxdepth 1 \
        \( -iname 'pip' -o -iname 'pip-*' -o -iname 'setuptools' -o -iname 'setuptools-*' \
           -o -iname 'wheel' -o -iname 'wheel-*' \) -exec rm -rf {} + \
    && find /usr/local/lib/python3.12 /app -depth -type d -name '__pycache__' -exec rm -rf {} + \
    && rm -rf /root/.cache

USER sigfor

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)" || exit 1

CMD ["/app/entrypoint.sh"]
