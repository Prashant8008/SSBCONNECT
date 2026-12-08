"""Explicit target settings: configuring a URL alone never switches the source DB."""
import os

from decouple import config
from django.core.exceptions import ImproperlyConfigured

# Set DATABASE_URL before importing production settings. Only this explicit
# settings module opts into the new database, preserving source export commands.
_target = config('SUPABASE_DATABASE_URL', default='')
# The pre-Supabase database stays readable as the `source` alias for the one-time
# copy (manage.py copy_to_supabase). The app itself only uses `default`.
_source = config('SUPABASE_COPY_SOURCE_URL', default='') or config('DATABASE_URL', default='')
if not _target:
    raise ImproperlyConfigured('Set SUPABASE_DATABASE_URL to the Supabase PostgreSQL connection string.')
os.environ['DATABASE_URL'] = _target

from .production import *  # noqa: E402,F401,F403

if DATABASES['default']['ENGINE'] != 'django.db.backends.postgresql':
    raise ImproperlyConfigured('Supabase requires a PostgreSQL database connection string.')
DATABASES['default']['CONN_MAX_AGE'] = 0
DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
DATABASES['default'].setdefault('OPTIONS', {})['connect_timeout'] = 10
# Keep Django auth, profiles and private feed data out of the public Data API.
# Create this schema once before running migrate (see SUPABASE_MIGRATION.md).
DATABASES['default']['OPTIONS']['options'] = '-c search_path=ssb_connect'
DATABASES['default']['OPTIONS']['prepare_threshold'] = None

if _source and _source != _target:
    import dj_database_url

    DATABASES['source'] = dj_database_url.parse(
        _source, conn_max_age=0, ssl_require=env_bool('DATABASE_SSL_REQUIRE', default=True),
    )
    # An older Supabase project keeps the tables in ssb_connect; a plain Postgres in public.
    DATABASES['source'].setdefault('OPTIONS', {}).update(
        options='-c search_path=ssb_connect,public', prepare_threshold=None,
    )
