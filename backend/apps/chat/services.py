from django.utils import timezone
from django.db.models import Exists, OuterRef
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
import logging

from .models import ClearedConversation, Conversation, Message


def visible_messages(user):
    cleared = ClearedConversation.objects.filter(
        user=user, conversation_id=OuterRef('conversation_id'), cleared_at__gte=OuterRef('created_at'),
    )
    return Message.objects.filter(conversation__participants=user).exclude(Exists(cleared))


def broadcast_message(message):
    try:
        async_to_sync(get_channel_layer().group_send)(f'chat_{message.conversation_id}', {
            'type': 'chat.message', 'message_id': message.pk, 'conversation_id': message.conversation_id,
        })
    except Exception:
        # Persistence has succeeded; reconnect/history fetch recovers a missed event.
        logging.getLogger(__name__).exception('Chat notification delivery failed for message %s', message.pk)


def get_cleared_at(user, conversation_id: int):
    row = ClearedConversation.objects.filter(
        user=user, conversation_id=conversation_id
    ).values_list('cleared_at', flat=True).first()
    return row


def messages_for_user(user, conversation: Conversation):
    """Messages visible to user (after their last clear, if any)."""
    qs = Message.objects.filter(conversation=conversation)
    cleared_at = get_cleared_at(user, conversation.id)
    if cleared_at:
        qs = qs.filter(created_at__gt=cleared_at)
    return qs


def clear_messages_for_user(user, conversation: Conversation):
    """Hide all current messages for this user; conversation stays in their list."""
    ClearedConversation.objects.update_or_create(
        user=user,
        conversation=conversation,
        defaults={'cleared_at': timezone.now()},
    )
