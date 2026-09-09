import io
from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase
from .services import _image_to_data_url, _validate_story, InvalidAIResponse


class AIValidationTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='candidate', email='candidate@example.com')
        self.client.force_authenticate(user)

    def test_input_limits_reject_before_provider_call(self):
        with patch('apps.ai.views.client') as provider:
            for payload in ({'items': [{}] * 61}, {'items': ['invalid']}, {'items': [{'prompt': 'x' * 5001}]}):
                self.assertEqual(self.client.post('/api/ai/wat-evaluator/', payload, format='json').status_code, 400)
            provider.chat.completions.create.assert_not_called()

    def test_invalid_image_is_rejected_and_real_image_mime_is_detected(self):
        with self.assertRaises(ValueError):
            _image_to_data_url(SimpleUploadedFile('fake.png', b'not image', content_type='image/png'))
        image = io.BytesIO()
        Image.new('RGB', (2, 2)).save(image, format='PNG')
        url = _image_to_data_url(SimpleUploadedFile('photo.jpg', image.getvalue(), content_type='image/jpeg'))
        self.assertTrue(url.startswith('data:image/png;base64,'))

    def test_incomplete_or_out_of_range_evaluation_is_rejected(self):
        with self.assertRaises(InvalidAIResponse):
            _validate_story({'feedback': 'Missing fields'})
        result = {'theme': 'theme', 'characters': 'characters', 'feedback': 'feedback', 'revised_story': 'story', 'olq_scores': {'effective_intelligence': 101, 'expression': 50, 'social_adaptability': 50, 'initiative': 50}}
        with self.assertRaises(InvalidAIResponse):
            _validate_story(result)

    def test_provider_errors_do_not_expose_internal_detail(self):
        provider = MagicMock()
        provider.chat.completions.create.side_effect = RuntimeError('sensitive internal host')
        with patch('apps.ai.views.client', provider), self.assertLogs('apps.ai.views', level='ERROR'):
            response = self.client.post('/api/ai/ppdt-evaluator/', {'story': 'A thoughtful response'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('sensitive', str(response.data))
