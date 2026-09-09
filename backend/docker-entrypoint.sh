#!/bin/sh
set -e

if [ "${DJANGO_SETTINGS_MODULE:-}" = "config.settings.supabase" ]; then
    python manage.py prepare_supabase_schema
fi
python manage.py migrate --noinput
python manage.py ensure_feed_indexes
exec daphne -b 0.0.0.0 -p "${PORT:-8080}" config.asgi:application
