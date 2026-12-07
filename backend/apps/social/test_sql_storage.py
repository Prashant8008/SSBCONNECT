import hashlib
import json
import tempfile
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from bson import ObjectId, json_util
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.groups.models import GroupMember, StudyGroup
from . import storage
from .models import FeedBookmark, FeedComment, FeedLike, FeedPost


class SQLFeedTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username='sql-owner', email='sql-owner@example.com'
        )
        self.other = get_user_model().objects.create_user(
            username='sql-other', email='sql-other@example.com'
        )
        self.client.force_authenticate(self.owner)

    def create_post(self, **data):
        response = self.client.post('/api/posts/', {'body': 'Preserved content', **data})
        self.assertEqual(response.status_code, 201, response.data)
        return response.data['id']

    def test_complete_social_journey_uses_sql(self):
        pk = self.create_post()
        self.assertEqual(len(pk), 24)
        self.assertTrue(FeedPost.objects.filter(pk=pk).exists())
        self.assertEqual(self.client.post(f'/api/posts/{pk}/like/').data,
                         {'liked': True, 'likes_count': 1})
        self.assertEqual(self.client.post(f'/api/posts/{pk}/save/').data, {'saved': True})
        response = self.client.post('/api/comments/', {'post_id': pk, 'body': 'Reply'})
        self.assertEqual(response.status_code, 201)
        comment_id = response.data['id']
        detail = self.client.get(f'/api/posts/{pk}/').data
        self.assertEqual(detail['comments_count'], 1)
        self.assertTrue(detail['is_saved'])
        self.assertTrue(detail['is_liked'])
        self.assertNotIn('saved_by', detail)
        self.assertNotIn('likes', detail)
        self.assertEqual(self.client.patch(f'/api/posts/{pk}/', {'body': 'Updated'}).status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertFalse(self.client.get(f'/api/posts/{pk}/').data['is_saved'])
        self.assertEqual(self.client.patch(f'/api/posts/{pk}/', {'body': 'Stolen'}).status_code, 403)
        self.assertEqual(self.client.delete(f'/api/comments/{comment_id}/').status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete(f'/api/comments/{comment_id}/').status_code, 204)
        self.assertEqual(self.client.get(f'/api/posts/{pk}/').data['comments_count'], 0)
        self.assertEqual(self.client.delete(f'/api/posts/{pk}/').status_code, 204)
        self.assertFalse(FeedPost.objects.exists())
        self.assertFalse(FeedLike.objects.exists())
        self.assertFalse(FeedBookmark.objects.exists())

    def test_private_group_access_and_deleted_group_visibility(self):
        group = StudyGroup.objects.create(name='Private SQL', slug='private-sql', created_by=self.owner, is_private=True)
        GroupMember.objects.create(group=group, user=self.owner, role='OWNER')
        pk = self.create_post(group_id=str(group.pk))
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/posts/').data['count'], 0)
        for suffix in ('', 'comments/'):
            self.assertEqual(self.client.get(f'/api/posts/{pk}/{suffix}').status_code, 404)
        for suffix in ('like/', 'save/'):
            self.assertEqual(self.client.post(f'/api/posts/{pk}/{suffix}').status_code, 404)
        self.assertEqual(self.client.post('/api/comments/', {'post_id': pk, 'body': 'Intruder'}).status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get('/api/posts/').data['count'], 1)
        group.delete()
        self.assertEqual(self.client.get('/api/posts/').data['count'], 0)
        self.assertEqual(self.client.get(f'/api/posts/{pk}/').status_code, 404)

    def test_reply_cannot_point_to_another_post(self):
        first = self.create_post()
        second = self.create_post()
        comment = storage.add_comment(first, self.owner.pk, self.owner.username, 'Parent')
        response = self.client.post('/api/comments/', {
            'post_id': second, 'body': 'Invalid reply', 'parent_id': comment['id'],
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FeedComment.objects.count(), 1)
        with self.assertRaises(ValueError):
            storage.add_comment(second, self.owner.pk, self.owner.username, 'Invalid', comment['id'])

    def test_failed_comment_write_and_transaction_rollback_leave_counts_correct(self):
        pk = self.create_post()
        with patch('apps.social.sql_storage.FeedComment.objects.create', side_effect=OperationalError('private host')):
            response = self.client.post('/api/comments/', {'post_id': pk, 'body': 'Keep draft'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private host', str(response.data))
        self.assertEqual(storage.get_post(pk)['comments_count'], 0)
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                storage.add_comment(pk, self.owner.pk, self.owner.username, 'Rollback')
                raise RuntimeError('fault after insert')
        self.assertEqual(storage.get_post(pk)['comments_count'], 0)

    def test_toggle_uniqueness_pagination_and_invalid_ids(self):
        pk = self.create_post()
        for expected in (True, False, True):
            self.assertEqual(storage.toggle_like(pk, self.owner.pk)['liked'], expected)
            self.assertEqual(storage.toggle_save(pk, self.owner.pk)['saved'], expected)
        self.assertEqual(FeedLike.objects.count(), 1)
        self.assertEqual(FeedBookmark.objects.count(), 1)
        self.create_post()
        first = storage.get_feed(page_size=1)
        second = storage.get_feed(page=2, page_size=1)
        self.assertNotEqual(first[0]['id'], second[0]['id'])
        self.assertEqual(storage.count_posts(author_ids=[]), 0)
        self.assertEqual(self.client.get('/api/posts/not-an-id/').status_code, 400)
        self.assertEqual(self.client.get('/api/posts/?page=0').status_code, 400)

    def test_post_delete_rolls_back_cascade_on_failure(self):
        pk = self.create_post()
        storage.add_comment(pk, self.owner.pk, self.owner.username, 'Keep')
        storage.toggle_like(pk, self.owner.pk)
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                storage.delete_post(pk, self.owner.pk)
                raise RuntimeError('fault before commit')
        self.assertEqual(storage.get_post(pk)['comments_count'], 1)
        self.assertEqual(storage.get_post(pk)['likes_count'], 1)
        storage.delete_post(pk, self.owner.pk)
        self.assertFalse(FeedComment.objects.exists())


class FeedImportTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.post_id, self.comment_id = ObjectId(), ObjectId()
        self.when = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        self.posts = [{'_id': self.post_id, 'author_id': '12', 'author_username': 'legacy',
                       'body': 'Keep this text', 'group_id': '3', 'created_at': self.when,
                       'likes': [12, '12', 13], 'saved_by': [13], 'comments_count': 999}]
        self.comments = [{'_id': self.comment_id, 'post_id': str(self.post_id), 'author_id': 13,
                          'author_username': 'friend', 'body': 'Original reply', 'created_at': self.when}]

    def snapshot(self):
        manifest = {'version': 1, 'collections': {}}
        for name, docs in (('posts', self.posts), ('comments', self.comments)):
            data = ''.join(json_util.dumps(doc) + '\n' for doc in docs).encode()
            (self.path / f'{name}.jsonl').write_bytes(data)
            manifest['collections'][name] = {'count': len(docs), 'sha256': hashlib.sha256(data).hexdigest()}
        (self.path / 'manifest.json').write_text(json.dumps(manifest))

    def run_import(self, *args):
        output = StringIO()
        call_command('import_mongo_feed', str(self.path), *args, stdout=output)
        return output.getvalue()

    def test_dry_run_apply_repeat_and_verify_preserve_content(self):
        self.snapshot()
        self.assertIn('rolled back', self.run_import())
        self.assertFalse(FeedPost.objects.exists())
        self.run_import('--apply')
        self.run_import('--apply')
        self.assertIn('Verified', self.run_import('--verify-only'))
        post = FeedPost.objects.get()
        self.assertEqual(post.pk, str(self.post_id))
        self.assertEqual(post.created_at, self.when)
        self.assertEqual(post.author_id, 12)
        self.assertEqual(post.group_id, 3)
        self.assertEqual(FeedLike.objects.count(), 2)
        self.assertEqual(FeedComment.objects.get().pk, str(self.comment_id))
        self.assertEqual(storage.get_post(post.pk)['comments_count'], 1)

    def test_checksum_mismatch_prevents_import(self):
        self.snapshot()
        with (self.path / 'posts.jsonl').open('ab') as output:
            output.write(b'\n')
        with self.assertRaisesMessage(CommandError, 'checksum'):
            self.run_import('--apply')
        self.assertFalse(FeedPost.objects.exists())

    def test_orphan_rolls_back_entire_import(self):
        self.comments[0]['post_id'] = str(ObjectId())
        self.snapshot()
        with self.assertRaisesMessage(CommandError, 'Orphan'):
            self.run_import('--apply')
        self.assertFalse(FeedPost.objects.exists())
        self.assertFalse(FeedLike.objects.exists())

    def test_conflict_never_overwrites_target(self):
        self.snapshot()
        self.run_import('--apply')
        FeedPost.objects.update(body='Newer target content')
        with self.assertRaisesMessage(CommandError, 'Conflicting'):
            self.run_import('--apply')
        self.assertEqual(FeedPost.objects.get().body, 'Newer target content')

    def test_extra_target_data_and_missing_rows_fail_verification(self):
        self.snapshot()
        with self.assertRaisesMessage(CommandError, 'Missing'):
            self.run_import('--verify-only')
        self.run_import('--apply')
        FeedPost.objects.create(author_id=99, author_username='new', body='Extra')
        with self.assertRaisesMessage(CommandError, 'extra posts'):
            self.run_import('--verify-only')

    def test_merge_imports_alongside_posts_made_after_the_move(self):
        FeedPost.objects.create(author_id=99, author_username='new', body='Made on Supabase')
        self.snapshot()
        with self.assertRaisesMessage(CommandError, 'extra posts'):
            self.run_import('--apply')
        self.run_import('--merge', '--apply')
        self.run_import('--merge', '--apply')  # repeat is harmless
        self.assertIn('Verified', self.run_import('--merge', '--verify-only'))
        self.assertEqual(FeedPost.objects.count(), 2)
        self.assertEqual(FeedComment.objects.count(), 1)

    def test_duplicate_source_ids_roll_back(self):
        self.posts.append(dict(self.posts[0]))
        self.snapshot()
        with self.assertRaisesMessage(CommandError, 'Duplicate'):
            self.run_import('--apply')
        self.assertFalse(FeedPost.objects.exists())

    def test_export_is_read_only_and_refuses_overwriting_backup(self):
        class Collection:
            def __init__(self, docs):
                self.docs = docs

            def find(self, query):
                return self

            def sort(self, *args):
                return iter(self.docs)

        target = self.path / 'export'
        with patch('apps.social.management.commands.export_mongo_feed.get_db', return_value={
            'posts': Collection(self.posts), 'comments': Collection(self.comments),
        }):
            call_command('export_mongo_feed', str(target), stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command('export_mongo_feed', str(target))
        call_command('import_mongo_feed', str(target), '--apply', stdout=StringIO())
        self.assertEqual(FeedPost.objects.count(), 1)
