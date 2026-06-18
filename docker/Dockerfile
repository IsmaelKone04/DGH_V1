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
    libgdk-pixbuf2.0-dev \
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
    libgdk-pixbuf2.0-0 \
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

# Collecter les fichiers statiques
RUN python manage.py collectstatic --noinput --settings=config.settings.prod \
    || echo "collectstatic ignoré (secrets manquants en build time)"

USER sigfor

EXPOSE 8000

# Gunicorn : 3 workers, timeout 120 s (imports Excel peuvent être longs)
CMD ["gunicorn", "config.wsgi:application", \
     "--workers", "3", \
     "--bind", "0.0.0.0:8000", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
