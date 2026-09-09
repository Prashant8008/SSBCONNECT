"""
Social API views backed by the configured social storage adapter.
Report stays in PostgreSQL for admin/moderation tools.
"""
from pymongo.errors import PyMongoError
from django.db import DatabaseError
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.network.services import get_feed_author_ids, get_friend_user_ids
from config.permissions import IsOwnerOrReadOnly
from .models import Report
from .serializers import (
    CommentSerializer, PostSerializer, ReportSerializer, PostCreateSerializer
)
from . import storage as mm
from .access import require_group_access, visible_group_ids, visible_post


# ─────────────────────────────────────────────
#  Posts
# ─────────────────────────────────────────────

class SocialViewSet(viewsets.ViewSet):
    """Translate storage outages at the HTTP boundary, never into success data."""

    def handle_exception(self, exc):
        if isinstance(exc, (PyMongoError, DatabaseError)):
            detail = (
                'Content is temporarily unavailable. Please try again.'
                if self.request.method in permissions.SAFE_METHODS else
                'The service could not confirm this request. Check for your changes before retrying.'
            )
            return Response(
                {'detail': detail,
                 'code': 'storage_unavailable'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if isinstance(exc, ValueError):
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return super().handle_exception(exc)


class PostViewSet(SocialViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def list(self, request):
        """GET /api/posts/  — paginated feed (?feed=friends for connected aspirants)"""
        page = int(request.query_params.get("page", 1))
        if page < 1 or page > 10000:
            raise ValidationError({'page': 'Page must be between 1 and 10000.'})
        post_type = request.query_params.get("post_type")
        author_id = request.query_params.get("author")
        group_id = request.query_params.get("group")
        if group_id is not None:
            group_id = require_group_access(request.user, group_id)
        allowed_groups = visible_group_ids(request.user)
        feed_mode = (request.query_params.get("feed") or "all").lower()

        author_ids = None
        parsed_author_id = int(author_id) if author_id else None
        feed_meta = None

        if feed_mode == "friends":
            if not request.user.is_authenticated:
                return Response(
                    {"detail": "Log in to view your friends feed."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not parsed_author_id:
                author_ids = get_feed_author_ids(request.user)
                friend_ids = get_friend_user_ids(request.user)
                feed_meta = {
                    "mode": "friends",
                    "connected_count": len(friend_ids),
                    "author_count": len(author_ids),
                }

        try:
            posts = mm.get_feed(
                page=page,
                post_type=post_type,
                author_id=parsed_author_id,
                group_id=group_id,
                author_ids=author_ids,
                visible_group_ids=allowed_groups,
            )
            total = mm.count_posts(
                post_type=post_type,
                author_id=parsed_author_id,
                group_id=group_id,
                author_ids=author_ids,
                visible_group_ids=allowed_groups,
            )
        except (PyMongoError, DatabaseError) as exc:
            return self.handle_exception(exc)

        payload = {"count": total, "results": PostSerializer(posts, many=True, context={'request': request}).data}
        if feed_meta is not None:
            payload["feed"] = feed_meta
        return Response(payload)

    def create(self, request):
        """POST /api/posts/"""
        serializer = PostCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        d['group_id'] = require_group_access(request.user, d.get('group_id'), publishing=True)

        user = request.user
        avatar = ""
        if hasattr(user, "profile") and user.profile.profile_picture:
            avatar = request.build_absolute_uri(user.profile.profile_picture.url)

        post = mm.create_post(
            author_id=user.id,
            author_username=user.username,
            author_avatar=avatar,
            body=d["body"],
            title=d.get("title", ""),
            post_type=d.get("post_type", "TEXT"),
            image_url=d.get("image_url", ""),
            video_url=d.get("video_url", ""),
            document_url=d.get("document_url", ""),
            group_id=d.get("group_id"),
        )
        return Response(PostSerializer(post, context={'request': request}).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        """GET /api/posts/<id>/"""
        post = visible_post(request.user, pk)
        if not post:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(PostSerializer(post, context={'request': request}).data)

    def update(self, request, pk=None):
        """PUT/PATCH /api/posts/<id>/"""
        visible_post(request.user, pk, publishing=True)
        serializer = PostCreateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if 'group_id' in request.data:
            raise ValidationError({'group_id': 'A post cannot change groups.'})
        post = mm.update_post(pk, request.user.id, serializer.validated_data)
        if not post:
            return Response({"detail": "Not found or not authorized."}, status=status.HTTP_403_FORBIDDEN)
        return Response(PostSerializer(post, context={'request': request}).data)

    def partial_update(self, request, pk=None):
        return self.update(request, pk)

    def destroy(self, request, pk=None):
        """DELETE /api/posts/<id>/"""
        visible_post(request.user, pk)
        deleted = mm.delete_post(pk, request.user.id)
        if not deleted:
            return Response({"detail": "Not found or not authorized."}, status=status.HTTP_403_FORBIDDEN)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def like(self, request, pk=None):
        """POST /api/posts/<id>/like/"""
        visible_post(request.user, pk)
        try:
            result = mm.toggle_like(pk, request.user.id)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_404_NOT_FOUND)
        return Response(result)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def save(self, request, pk=None):
        """POST /api/posts/<id>/save/"""
        visible_post(request.user, pk)
        try:
            result = mm.toggle_save(pk, request.user.id)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_404_NOT_FOUND)
        return Response(result)

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        """GET /api/posts/<id>/comments/"""
        visible_post(request.user, pk)
        return Response(mm.get_comments(pk))


# ─────────────────────────────────────────────
#  Comments
# ─────────────────────────────────────────────

class CommentViewSet(SocialViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def create(self, request):
        """POST /api/comments/"""
        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post_id = serializer.validated_data['post_id']
        body = serializer.validated_data['body']
        parent_id = serializer.validated_data.get('parent_id')
        if not post_id or not body:
            return Response({"detail": "post_id and body are required."}, status=status.HTTP_400_BAD_REQUEST)
        visible_post(request.user, post_id, publishing=True)
        if parent_id:
            parent = mm.get_comment(parent_id)
            if not parent or parent.get('post_id') != post_id:
                raise ValidationError({'parent_id': 'Parent comment must belong to this post.'})

        try:
            comment = mm.add_comment(
                post_id=post_id,
                author_id=request.user.id,
                author_username=request.user.username,
                body=body,
                parent_id=parent_id,
            )
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_404_NOT_FOUND)
        return Response(comment, status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        """DELETE /api/comments/<id>/"""
        comment = mm.get_comment(pk)
        if not comment:
            raise NotFound('Comment not found.')
        post_id = comment['post_id']
        visible_post(request.user, post_id)
        deleted = mm.delete_comment(pk, request.user.id, post_id)
        if not deleted:
            return Response({"detail": "Not found or not authorized."}, status=status.HTTP_403_FORBIDDEN)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ─────────────────────────────────────────────
#  Reports  (PostgreSQL — kept for admin tools)
# ─────────────────────────────────────────────

class ReportViewSet(viewsets.ModelViewSet):
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["reason", "resolved"]

    def get_queryset(self):
        qs = Report.objects.select_related("reporter")
        if self.request.user.is_staff:
            return qs
        return qs.filter(reporter=self.request.user)

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)
