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
if [ "${DJANGO_SETTINGS_MODULE:-}" = "config.settings.supabase" ] && [ "${SUPABASE_IMPORT_MONGO:-}" = "true" ]; then
    # Adds posts and comments that only exist in the old MongoDB (MONGO_URI). Never
    # overwrites a row; repeating it is harmless. Remove the secret once it has run.
    snapshot="$(mktemp -d)/feed"
    python manage.py export_mongo_feed "$snapshot"
    python manage.py import_mongo_feed "$snapshot" --merge --apply
    python manage.py import_mongo_feed "$snapshot" --merge --verify-only
    rm -rf "$snapshot"
fi
if [ "${SEED_DEMO_DATA:-}" = "true" ]; then
    # Demo users, groups, events and posts, only into a database with no users yet.
    python manage.py seed_data --if-empty --no-login
fi
exec daphne -b 0.0.0.0 -p "${PORT:-8080}" config.asgi:application
