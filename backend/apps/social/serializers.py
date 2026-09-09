"""
Serializers for the social app.
Post and Comment keep plain serializers to preserve the public API contract.
Report still uses ModelSerializer (PostgreSQL).
"""
from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from .models import Report


# ─────────────────────────────────────────────
#  Feed serializers (plain API contract)
# ─────────────────────────────────────────────

POST_TYPES = ["TEXT", "NOTE", "EXPERIENCE", "CURRENT_AFFAIRS"]


class PostCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=180, required=False, allow_blank=True, default="")
    body = serializers.CharField(required=True, max_length=20000)
    post_type = serializers.ChoiceField(choices=POST_TYPES, default="TEXT")
    image_url = serializers.URLField(required=False, allow_blank=True, default="")
    video_url = serializers.URLField(required=False, allow_blank=True, default="")
    document_url = serializers.URLField(required=False, allow_blank=True, default="")
    group_id = serializers.CharField(required=False, allow_null=True, default=None)


class PostSerializer(serializers.Serializer):
    """Read serializer for a feed post dictionary."""
    id = serializers.CharField(read_only=True)
    author_id = serializers.IntegerField(read_only=True)
    author_username = serializers.CharField(read_only=True)
    author_avatar = serializers.CharField(read_only=True)
    title = serializers.CharField(read_only=True)
    body = serializers.CharField(read_only=True)
    post_type = serializers.CharField(read_only=True)
    image_url = serializers.CharField(read_only=True)
    video_url = serializers.CharField(read_only=True)
    document_url = serializers.CharField(read_only=True)
    group_id = serializers.CharField(read_only=True, allow_null=True)
    likes_count = serializers.IntegerField(read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    is_saved = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    def _has_reaction(self, post, field):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return request.user.pk in (post.get(field) or [])

    def get_is_saved(self, post):
        return self._has_reaction(post, 'saved_by')

    def get_is_liked(self, post):
        return self._has_reaction(post, 'likes')


class CommentSerializer(serializers.Serializer):
    """Read serializer for a feed comment dictionary."""
    id = serializers.CharField(read_only=True)
    post_id = serializers.CharField()
    author_id = serializers.IntegerField(read_only=True)
    author_username = serializers.CharField(read_only=True)
    parent_id = serializers.CharField(allow_null=True, required=False)
    body = serializers.CharField(max_length=5000)
    created_at = serializers.DateTimeField(read_only=True)


# ─────────────────────────────────────────────
#  PostgreSQL-backed serializers (ORM)
# ─────────────────────────────────────────────

class ReportSerializer(serializers.ModelSerializer):
    reporter = UserSerializer(read_only=True)

    class Meta:
        model = Report
        fields = ["id", "reporter", "reason", "details", "resolved", "created_at",
                  "post_mongo_id", "comment_mongo_id"]
        read_only_fields = ["id", "reporter", "resolved", "created_at"]
