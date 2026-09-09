from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase


class RunValidationTests(APITestCase):
    def test_route_and_metric_validation(self):
        user = get_user_model().objects.create_user(username='runner', email='runner@example.com')
        self.client.force_authenticate(user)
        payload = {'started_at': '2026-09-08T10:00:00Z', 'ended_at': '2026-09-08T10:01:00Z', 'distance_m': 100, 'duration_sec': 60, 'route_points': [{'lat': 12, 'lng': 77, 'accuracy': 4, 'timestamp': 1}]}
        self.assertEqual(self.client.post('/api/fitness-runs/', payload, format='json').status_code, 201)
        for update in ({'distance_m': -1}, {'ended_at': '2026-09-08T09:00:00Z'}, {'route_points': [{'lat': 91, 'lng': 1}]}, {'route_points': 'invalid'}, {'route_points': [{'lat': True, 'lng': 1}]}):
            with self.subTest(update=update):
                self.assertEqual(self.client.post('/api/fitness-runs/', {**payload, **update}, format='json').status_code, 400)
