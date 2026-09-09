"""Social data stored through Django in PostgreSQL (Supabase in production)."""
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


def content_id():
    # Preserve the existing 24-character API/report IDs, including imported IDs.
    return secrets.token_hex(12)


class FeedPost(models.Model):
    id = models.CharField(primary_key=True, max_length=24, default=content_id, editable=False)
    # Historical Mongo documents may reference deleted accounts/groups. Keep IDs
    # and author snapshots; the shared access policy still checks group existence.
    author_id = models.BigIntegerField(db_index=True)
    author_username = models.TextField()
    author_avatar = models.TextField(blank=True)
    group_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    title = models.TextField(blank=True)
    body = models.TextField()
    post_type = models.CharField(max_length=30, default='TEXT', db_index=True)
    image_url = models.TextField(blank=True)
    video_url = models.TextField(blank=True)
    document_url = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['group_id', '-created_at']),
                   models.Index(fields=['author_id', '-created_at'])]


class FeedComment(models.Model):
    id = models.CharField(primary_key=True, max_length=24, default=content_id, editable=False)
    post = models.ForeignKey(FeedPost, on_delete=models.CASCADE, related_name='comments')
    author_id = models.BigIntegerField(db_index=True)
    author_username = models.TextField()
    body = models.TextField()
    # Retain reply IDs after a parent is deleted, matching the existing API.
    parent_id = models.CharField(max_length=24, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['created_at', 'id']
        indexes = [models.Index(fields=['post', 'created_at'])]


class FeedLike(models.Model):
    post = models.ForeignKey(FeedPost, on_delete=models.CASCADE, related_name='like_rows')
    user_id = models.BigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['post', 'user_id'], name='feed_like_unique')]


class FeedBookmark(models.Model):
    post = models.ForeignKey(FeedPost, on_delete=models.CASCADE, related_name='bookmark_rows')
    user_id = models.BigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['post', 'user_id'], name='feed_bookmark_unique')]


class Report(models.Model):
    REASONS = [
        ("SPAM", "Spam"),
        ("ABUSE", "Abuse"),
        ("MISLEADING", "Misleading"),
        ("OTHER", "Other"),
    ]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports"
    )
    # Store MongoDB ObjectId strings instead of FK to Post/Comment
    post_mongo_id = models.CharField(max_length=24, blank=True, db_index=True)
    comment_mongo_id = models.CharField(max_length=24, blank=True, db_index=True)
    reason = models.CharField(max_length=30, choices=REASONS)
    details = models.TextField(blank=True)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Report by {self.reporter.username} — {self.reason}"
