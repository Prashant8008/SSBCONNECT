from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from apps.events.models import Event
from apps.social.models import FeedPost


class SeedDemoDataTests(TestCase):
    def seed(self):
        out = StringIO()
        call_command('seed_data', '--if-empty', '--no-login', '--users', '6', stdout=out)
        return out.getvalue()

    def test_fills_an_empty_site_once_with_users_who_cannot_log_in(self):
        self.seed()
        users = get_user_model().objects.all()
        self.assertEqual(users.count(), 6)
        self.assertFalse(any(u.has_usable_password() for u in users))
        self.assertTrue(FeedPost.objects.exists())
        self.assertTrue(Event.objects.exists())
        posts = FeedPost.objects.count()
        self.assertIn('not adding', self.seed())
        self.assertEqual(get_user_model().objects.count(), 6)
        self.assertEqual(FeedPost.objects.count(), posts)

    def test_real_signups_do_not_block_demo_data(self):
        User = get_user_model()
        User.objects.create_user(username='real', email='real@example.com', password='x')
        self.seed()
        self.assertEqual(User.objects.filter(email__endswith='@ssbseed.test').count(), 6)
        self.assertTrue(FeedPost.objects.exists())
        real = User.objects.get(username='real')
        self.assertTrue(real.has_usable_password())
