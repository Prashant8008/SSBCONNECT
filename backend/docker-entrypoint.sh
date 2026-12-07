#!/bin/sh
set -e

if [ "${DJANGO_SETTINGS_MODULE:-}" = "config.settings.supabase" ]; then
    python manage.py prepare_supabase_schema
fi
python manage.py migrate --noinput
if [ "${DJANGO_SETTINGS_MODULE:-}" = "config.settings.supabase" ] && [ "${SUPABASE_COPY_FROM_DATABASE_URL:-}" = "true" ]; then
    # One-time copy of the old DATABASE_URL data into Supabase. Skips itself once done;
    # stops the start (old version keeps serving) if Supabase already holds other data.
    if [ "${SUPABASE_COPY_REPLACE:-}" = "true" ]; then
        python manage.py copy_to_supabase --replace
    else
        python manage.py copy_to_supabase
    fi
fi
exec daphne -b 0.0.0.0 -p "${PORT:-8080}" config.asgi:application
