#!/bin/sh
# Production start (Render / Railway / docker run): migrate, load the 5 programs, demo account, serve.
set -e
python manage.py migrate --noinput
python manage.py load_programs
if [ "${SEED_DEMO:-true}" = "true" ]; then
  python manage.py seed_demo
fi
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --timeout 60
