"""Strict normalization and non-destructive import of archived Mongo documents."""
import re
from datetime import datetime, timezone

from django.core.management.base import CommandError

from .models import FeedBookmark, FeedComment, FeedLike, FeedPost
from .sql_storage import _id


def integer(value):
    if isinstance(value, bool) or not re.fullmatch(r'-?\d+', str(value)):
        raise CommandError('Expected an integer user/group ID in the source archive.')
    value = int(value)
    if not -(2**63) <= value < 2**63:
        raise CommandError('Source user/group ID exceeds SQL bigint range.')
    return value


def date(value):
    if not isinstance(value, datetime):
        raise CommandError('Source timestamps must be BSON dates.')
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def text(doc, name, default=''):
    value = doc.get(name, default)
    if not isinstance(value, str):
        raise CommandError(f'Source field {name} must be text.')
    return value


def ids(doc, field):
    value = doc.get(field, [])
    if not isinstance(value, list):
        raise CommandError(f'Source {field} must be an array.')
    return {integer(item) for item in value}


def post_values(doc):
    result = {name: text(doc, name) for name in (
        'author_username', 'author_avatar', 'title', 'body', 'image_url', 'video_url', 'document_url',
    )}
    result.update(
        id=_id(str(doc['_id'])), author_id=integer(doc['author_id']),
        group_id=None if doc.get('group_id') in (None, '') else integer(doc['group_id']),
        post_type=text(doc, 'post_type', 'TEXT'), created_at=date(doc['created_at']),
        updated_at=date(doc.get('updated_at', doc['created_at'])),
    )
    if len(result['post_type']) > 30:
        raise CommandError('Source post_type exceeds SQL field length.')
    return result


def comment_values(doc):
    return dict(
        id=_id(str(doc['_id'])), post_id=_id(str(doc['post_id'])),
        author_id=integer(doc['author_id']), author_username=text(doc, 'author_username'),
        body=text(doc, 'body'), created_at=date(doc['created_at']),
        parent_id=_id(str(doc['parent_id'])) if doc.get('parent_id') else None,
    )


def ensure_row(model, values, verify_only):
    row = model.objects.filter(pk=values['id']).first()
    if row is None:
        if verify_only:
            raise CommandError(f'Missing {model.__name__} {values["id"]}.')
        return model.objects.create(**values), True
    if any(getattr(row, key) != value for key, value in values.items()):
        raise CommandError(f'Conflicting {model.__name__} {values["id"]}; nothing will be overwritten.')
    return row, False


def import_post(doc, verify_only=False):
    post, created = ensure_row(FeedPost, post_values(doc), verify_only)
    for model, field in ((FeedLike, 'likes'), (FeedBookmark, 'saved_by')):
        expected = ids(doc, field)
        if created:
            model.objects.bulk_create([model(post=post, user_id=uid) for uid in sorted(expected)])
        actual = set(model.objects.filter(post=post).values_list('user_id', flat=True))
        if actual != expected:
            raise CommandError(f'Conflicting {field} for post {post.pk}; nothing will be overwritten.')


def import_comment(doc, verify_only=False):
    values = comment_values(doc)
    if not FeedPost.objects.filter(pk=values['post_id']).exists():
        raise CommandError(f'Orphan comment {values["id"]}: post is missing. Repair the source first.')
    ensure_row(FeedComment, values, verify_only)
