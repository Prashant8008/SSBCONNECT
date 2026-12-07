from datetime import datetime, timezone
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TransactionTestCase

from .models import FeedComment, FeedLike, FeedPost

WHEN = datetime(2026, 10, 20, 17, 9, 6, 606309, tzinfo=timezone.utc)


class CopyToSupabaseTests(TransactionTestCase):
    databases = {'default', 'source'}

    def setUp(self):
        post = FeedPost.objects.using('source').create(
            id='7adc00042f1e9169f73d25f4', author_id=7, author_username='cadet', body='Kept',
            group_id=3, created_at=WHEN, updated_at=WHEN,
        )
        FeedComment.objects.using('source').create(
            id='53c94d6fcc7e3b63ce584c68', post=post, author_id=8, author_username='peer',
            body='Reply', created_at=WHEN,
        )
        FeedLike.objects.using('source').create(post=post, user_id=8)

    def tearDown(self):
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE IF EXISTS supabase_copy_record')

    def copy(self, *args):
        out = StringIO()
        call_command('copy_to_supabase', *args, stdout=out)
        return out.getvalue()

    def test_copies_rows_exactly_and_only_once(self):
        self.assertIn('Copied', self.copy())
        post = FeedPost.objects.get()
        self.assertEqual((post.id, post.author_id, post.group_id, post.created_at),
                         ('7adc00042f1e9169f73d25f4', 7, 3, WHEN))
        self.assertEqual(FeedComment.objects.get().post_id, post.id)
        self.assertEqual(FeedLike.objects.get().user_id, 8)
        FeedPost.objects.using('source').create(author_id=1, author_username='late', body='After copy')
        self.assertIn('skipping', self.copy())
        self.assertEqual(FeedPost.objects.count(), 1)
        self.assertEqual(FeedPost.objects.using('source').count(), 2)

    def test_dry_run_writes_nothing(self):
        self.assertIn('dry run', self.copy('--dry-run'))
        self.assertFalse(FeedPost.objects.exists())
        self.assertIn('Copied', self.copy())

    def test_refuses_to_mix_with_existing_supabase_data_unless_replacing(self):
        FeedPost.objects.create(author_id=99, author_username='stale', body='Old test copy')
        with self.assertRaisesMessage(CommandError, 'Supabase already has app data'):
            self.copy()
        self.assertEqual(list(FeedPost.objects.values_list('body', flat=True)), ['Old test copy'])
        self.copy('--replace')
        self.assertEqual(list(FeedPost.objects.values_list('body', flat=True)), ['Kept'])
