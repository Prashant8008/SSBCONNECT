from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from apps.network.models import FriendRequest


class ProfilePrivacyTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner', email='owner@example.com')
        self.friend = User.objects.create_user(username='friend', email='friend@example.com')
        self.stranger = User.objects.create_user(username='stranger', email='stranger@example.com')
        self.profile = self.owner.profile
        self.profile.public_profile = False
        self.profile.friends_only = True
        self.profile.latitude = '12.123456'
        self.profile.longitude = '77.123456'
        self.profile.save()
        self.connection = FriendRequest.objects.create(from_user=self.friend, to_user=self.owner, status='ACCEPTED')

    def test_all_profile_read_routes_enforce_friends_only(self):
        for viewer, expected in ((None, 404), (self.stranger, 404), (self.friend, 200), (self.owner, 200)):
            self.client.force_authenticate(viewer)
            for url in (f'/api/profiles/{self.profile.pk}/', '/api/profiles/u/owner/'):
                self.assertEqual(self.client.get(url).status_code, expected)
            listing = self.client.get('/api/profiles/').data['results']
            self.assertEqual(any(p['id'] == self.profile.pk for p in listing), expected == 200)
            if viewer:
                self.assertEqual(self.client.get('/api/profiles/u/owner/connection/').status_code, expected)

    def test_pending_or_removed_connection_does_not_grant_access(self):
        self.client.force_authenticate(self.friend)
        for status in ('PENDING', 'DECLINED'):
            self.connection.status = status
            self.connection.save()
            self.assertEqual(self.client.get('/api/profiles/u/owner/').status_code, 404)

    def test_friends_only_takes_precedence_over_public_flag(self):
        self.profile.public_profile = True
        self.profile.save()
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get('/api/profiles/u/owner/').status_code, 404)


class AccountSecurityTests(APITestCase):
    setUp = ProfilePrivacyTests.setUp

    def test_changed_email_needs_new_verification(self):
        from .verification import verification_token
        user = get_user_model().objects.create_user(username='verified', email='old@example.com', is_email_verified=True)
        old_token = verification_token(user)
        self.client.force_authenticate(user)
        response = self.client.patch('/api/users/me/', {'email': 'new@example.com'})
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)
        self.assertEqual(self.client.get('/api/auth/verify-email/', {'token': old_token}).status_code, 400)
        self.assertEqual(self.client.get('/api/auth/verify-email/', {'token': verification_token(user)}).status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)

    def test_registration_applies_common_password_validator(self):
        response = self.client.post('/api/auth/register/', {'username': 'candidate', 'email': 'candidate@example.com', 'password': 'password123'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username='candidate').exists())

    def test_private_preferences_and_coordinates_are_owner_only(self):
        self.client.force_authenticate(self.friend)
        data = self.client.get('/api/profiles/u/owner/').data
        for field in ('latitude', 'longitude', 'friends_only', 'public_profile', 'email_notifications', 'push_notifications'):
            self.assertNotIn(field, data)
        self.client.force_authenticate(self.owner)
        data = self.client.get('/api/profiles/me/').data
        self.assertEqual(data['latitude'], '12.123456')
        self.assertTrue(data['friends_only'])

    def test_fully_private_profile_is_not_visible_to_friends(self):
        self.profile.friends_only = False
        self.profile.save()
        self.client.force_authenticate(self.friend)
        self.assertEqual(self.client.get('/api/profiles/u/owner/').status_code, 404)
