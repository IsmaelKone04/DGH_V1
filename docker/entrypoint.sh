#!/bin/sh
set -e
python manage.py migrate --noinput
exec gunicorn config.wsgi:application \
    --workers 3 \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
