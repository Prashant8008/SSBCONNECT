"""Explicit target settings: configuring a URL alone never switches the source DB."""
import os

from decouple import config
from django.core.exceptions import ImproperlyConfigured

# Set DATABASE_URL before importing production settings. Only this explicit
# settings module opts into the new database, preserving source export commands.
_target = config('SUPABASE_DATABASE_URL', default='')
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
SOCIAL_STORAGE_BACKEND = 'sql'
