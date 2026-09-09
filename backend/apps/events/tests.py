from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase
from .models import Event


class EventOwnershipTests(APITestCase):
    def test_invalid_rsvp_and_event_dates_are_rejected(self):
        from datetime import timedelta
        host = get_user_model().objects.create_user(username='host', email='host@example.com')
        self.client.force_authenticate(host)
        start = timezone.now()
        event = Event.objects.create(host=host, title='Practice', event_type='GD', starts_at=start)
        self.assertEqual(self.client.post(f'/api/events/{event.pk}/rsvp/', {'status': 'INVALID'}).status_code, 400)
        self.assertEqual(self.client.post(f'/api/events/{event.pk}/rsvp/', {'status': 'GOING'}).status_code, 200)
        self.assertEqual(self.client.post('/api/rsvps/', {'event': event.pk}).status_code, 405)
        self.assertEqual(self.client.patch(f'/api/events/{event.pk}/', {'ends_at': (start - timedelta(hours=1)).isoformat()}).status_code, 400)

    def test_only_host_can_edit_and_delete_event(self):
        User = get_user_model()
        host = User.objects.create_user(username='host', email='host@example.com')
        other = User.objects.create_user(username='other', email='other@example.com')
        event = Event.objects.create(host=host, title='Practice', event_type='GD', starts_at=timezone.now())
        url = f'/api/events/{event.pk}/'
        self.client.force_authenticate(other)
        self.assertEqual(self.client.patch(url, {'title': 'Changed'}).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_authenticate(host)
        self.assertEqual(self.client.patch(url, {'title': 'Changed'}).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)
