"""Group visibility shared by feed queries and direct content access."""
from django.db.models import Q
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.groups.models import StudyGroup
from . import storage as mm


def visible_group_ids(user):
    query = Q(is_private=False)
    if user.is_authenticated:
        query |= Q(memberships__user=user)
    return list(StudyGroup.objects.filter(query).values_list('pk', flat=True).distinct())


def require_group_access(user, group_id, *, publishing=False):
    if group_id is None or group_id == '':
        return None
    try:
        group = StudyGroup.objects.get(pk=int(group_id))
    except (TypeError, ValueError, OverflowError, StudyGroup.DoesNotExist):
        raise NotFound('Group not found.')
    member = user.is_authenticated and group.memberships.filter(user=user).exists()
    if group.is_private and not member:
        raise NotFound('Group not found.')
    if publishing and not member:
        raise PermissionDenied('Join the group before publishing content.')
    return str(group.pk)


def visible_post(user, post_id, *, publishing=False):
    post = mm.get_post(post_id)
    if not post:
        raise NotFound('Post not found.')
    require_group_access(user, post.get('group_id'), publishing=publishing)
    return post
