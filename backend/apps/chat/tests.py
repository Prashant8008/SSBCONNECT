from unittest.mock import AsyncMock, patch
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from channels.testing import WebsocketCommunicator
from .models import Conversation, Message
from .consumers import ChatConsumer


class ChatReliabilityTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='sender', email='sender@example.com')
        self.other = User.objects.create_user(username='recipient', email='recipient@example.com')
        self.conversation = Conversation.objects.create(created_by=self.user)
        self.conversation.participants.add(self.user, self.other)
        self.client.force_authenticate(self.user)

    def test_rest_creation_broadcasts_after_commit(self):
        with patch('apps.chat.views.broadcast_message') as broadcast, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/messages/', {'conversation': self.conversation.pk, 'body': 'Hello'})
            self.assertEqual(response.status_code, 201)
            broadcast.assert_not_called()
        broadcast.assert_called_once()
        self.assertEqual(broadcast.call_args.args[0].pk, response.data['id'])

    def test_cleared_history_hidden_from_both_read_endpoints(self):
        message = Message.objects.create(conversation=self.conversation, sender=self.other, body='Old')
        self.client.delete(f'/api/conversations/{self.conversation.pk}/')
        self.assertEqual(self.client.get(f'/api/messages/{message.pk}/').status_code, 404)
        self.assertEqual(self.client.get('/api/messages/').data['results'], [])
        self.assertEqual(self.client.get(f'/api/conversations/{self.conversation.pk}/messages/').data, [])
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f'/api/messages/{message.pk}/').status_code, 200)

    def test_history_is_bounded_and_older_messages_can_be_loaded(self):
        Message.objects.bulk_create([Message(conversation=self.conversation, sender=self.other, body=str(i)) for i in range(105)])
        url = f'/api/conversations/{self.conversation.pk}/messages/'
        recent = self.client.get(url)
        self.assertEqual(len(recent.data), 100)
        self.assertEqual(recent.headers['X-Has-More'], 'true')
        older = self.client.get(url, {'before': recent.data[0]['id']})
        self.assertEqual(len(older.data), 5)
        self.assertEqual(older.headers['X-Has-More'], 'false')
        self.assertFalse({m['id'] for m in older.data} & {m['id'] for m in recent.data})

    def test_message_cannot_be_moved_to_another_conversation(self):
        message = Message.objects.create(conversation=self.conversation, sender=self.user, body='Secret')
        other = Conversation.objects.create(created_by=self.user)
        other.participants.add(self.user)
        response = self.client.patch(f'/api/messages/{message.pk}/', {'conversation': other.pk})
        self.assertEqual(response.status_code, 400)

    async def test_malformed_socket_payload_closes_cleanly(self):
        socket = WebsocketCommunicator(ChatConsumer.as_asgi(), '/ws/chat/1/')
        socket.scope['user'] = self.user
        socket.scope['url_route'] = {'kwargs': {'conversation_id': '1'}}
        with patch('apps.chat.consumers._user_in_conversation', new=AsyncMock(return_value=True)):
            connected, _ = await socket.connect()
            self.assertTrue(connected)
            await socket.send_to(text_data='{broken')
            result = await socket.receive_output()
            self.assertEqual(result['type'], 'websocket.close')
            self.assertEqual(result['code'], 1007)
            await socket.disconnect()
