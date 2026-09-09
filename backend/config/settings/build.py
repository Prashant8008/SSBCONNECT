"""Static collection only: no production credentials or network services required."""
import sys
from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F401,F403

if len(sys.argv) < 2 or sys.argv[1] != 'collectstatic':
    raise ImproperlyConfigured('Build settings may only be used for collectstatic.')
SECRET_KEY = 'build-only-never-use-at-runtime'
MONGO_INITIALIZE_INDEXES = False
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
