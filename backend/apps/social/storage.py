"""SQL by default; explicit legacy Mongo mode supports a controlled cutover."""
from importlib import import_module

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _call(name, *args, **kwargs):
    backend = settings.SOCIAL_STORAGE_BACKEND
    if backend not in {'sql', 'mongo'}:
        raise ImproperlyConfigured('SOCIAL_STORAGE_BACKEND must be sql or mongo.')
    module = import_module('.sql_storage' if backend == 'sql' else '.mongo_models', __package__)
    return getattr(module, name)(*args, **kwargs)


def create_post(*args, **kwargs):
    return _call('create_post', *args, **kwargs)


def get_feed(*args, **kwargs):
    return _call('get_feed', *args, **kwargs)


def count_posts(*args, **kwargs):
    return _call('count_posts', *args, **kwargs)


def get_post(*args, **kwargs):
    return _call('get_post', *args, **kwargs)


def update_post(*args, **kwargs):
    return _call('update_post', *args, **kwargs)


def delete_post(*args, **kwargs):
    return _call('delete_post', *args, **kwargs)


def toggle_like(*args, **kwargs):
    return _call('toggle_like', *args, **kwargs)


def toggle_save(*args, **kwargs):
    return _call('toggle_save', *args, **kwargs)


def add_comment(*args, **kwargs):
    return _call('add_comment', *args, **kwargs)


def get_comments(*args, **kwargs):
    return _call('get_comments', *args, **kwargs)


def get_comment(*args, **kwargs):
    return _call('get_comment', *args, **kwargs)


def delete_comment(*args, **kwargs):
    return _call('delete_comment', *args, **kwargs)
