"""SQL implementation of the existing social API storage contract."""
import re

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import FeedBookmark, FeedComment, FeedLike, FeedPost


def _id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-fA-F]{24}', value):
        raise ValueError('Invalid content id.')
    return value.lower()


def _posts():
    return FeedPost.objects.annotate(
        comments_count=Count('comments', distinct=True),
    ).prefetch_related('like_rows', 'bookmark_rows')


def _post_dict(post):
    if post is None:
        return None
    result = {field.attname: getattr(post, field.attname) for field in FeedPost._meta.fields}
    result['likes'] = [row.user_id for row in post.like_rows.all()]
    result['saved_by'] = [row.user_id for row in post.bookmark_rows.all()]
    result['likes_count'] = len(result['likes'])
    result['comments_count'] = post.comments_count
    return result


def _comment_dict(comment):
    if comment is None:
        return None
    return {field.attname: getattr(comment, field.attname) for field in FeedComment._meta.fields}


def _filter(post_type=None, author_id=None, group_id=None, author_ids=None, visible_group_ids=None):
    qs = _posts()
    if post_type:
        qs = qs.filter(post_type=post_type)
    if author_id is not None:
        qs = qs.filter(author_id=int(author_id))
    elif author_ids is not None:
        qs = qs.filter(author_id__in=author_ids)
    if group_id is not None:
        qs = qs.filter(group_id=int(group_id))
    if visible_group_ids is not None:
        qs = qs.filter(Q(group_id__isnull=True) | Q(group_id__in=visible_group_ids))
    return qs


def create_post(author_id, author_username, author_avatar, body, title='', post_type='TEXT',
                image_url='', video_url='', document_url='', group_id=None):
    post = FeedPost.objects.create(
        author_id=author_id, author_username=author_username, author_avatar=author_avatar,
        body=body, title=title, post_type=post_type, image_url=image_url,
        video_url=video_url, document_url=document_url, group_id=group_id or None,
    )
    return get_post(post.pk)


def get_feed(page=1, page_size=20, **filters):
    start = (page - 1) * page_size
    return [_post_dict(post) for post in _filter(**filters)[start:start + page_size]]


def count_posts(**filters):
    return _filter(**filters).count()


def get_post(post_id):
    return _post_dict(_posts().filter(pk=_id(post_id)).first())


def update_post(post_id, author_id, data):
    allowed = {'title', 'body', 'post_type', 'image_url', 'video_url', 'document_url'}
    values = {key: value for key, value in data.items() if key in allowed}
    values['updated_at'] = timezone.now()
    if not FeedPost.objects.filter(pk=_id(post_id), author_id=author_id).update(**values):
        return None
    return get_post(post_id)


@transaction.atomic
def delete_post(post_id, author_id):
    post = FeedPost.objects.select_for_update().filter(pk=_id(post_id), author_id=author_id).first()
    if post is None:
        return False
    post.delete()  # Comments, likes and bookmarks cascade in the same transaction.
    return True


def _locked_post(post_id):
    post = FeedPost.objects.select_for_update().filter(pk=_id(post_id)).first()
    if post is None:
        raise ValueError('Post not found.')
    return post


@transaction.atomic
def toggle_like(post_id, user_id):
    post = _locked_post(post_id)
    row, created = FeedLike.objects.get_or_create(post=post, user_id=user_id)
    if not created:
        row.delete()
    return {'liked': created, 'likes_count': FeedLike.objects.filter(post=post).count()}


@transaction.atomic
def toggle_save(post_id, user_id):
    post = _locked_post(post_id)
    row, created = FeedBookmark.objects.get_or_create(post=post, user_id=user_id)
    if not created:
        row.delete()
    return {'saved': created}


@transaction.atomic
def add_comment(post_id, author_id, author_username, body, parent_id=None):
    post = _locked_post(post_id)
    if parent_id and not FeedComment.objects.filter(pk=_id(parent_id), post=post).exists():
        raise ValueError('Parent comment must belong to this post.')
    return _comment_dict(FeedComment.objects.create(
        post=post, author_id=author_id, author_username=author_username,
        body=body, parent_id=_id(parent_id) if parent_id else None,
    ))


def get_comments(post_id):
    return [_comment_dict(comment) for comment in FeedComment.objects.filter(post_id=_id(post_id))]


def get_comment(comment_id):
    return _comment_dict(FeedComment.objects.filter(pk=_id(comment_id)).first())


@transaction.atomic
def delete_comment(comment_id, author_id, post_id):
    _locked_post(post_id)
    deleted, _ = FeedComment.objects.filter(
        pk=_id(comment_id), author_id=author_id, post_id=_id(post_id),
    ).delete()
    return deleted > 0
