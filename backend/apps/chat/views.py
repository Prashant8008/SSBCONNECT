from django.db.models import Max, prefetch_related_objects
from django.db import transaction
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer
from .services import clear_messages_for_user, messages_for_user, visible_messages, broadcast_message


class ConversationViewSet(viewsets.ModelViewSet):
    serializer_class = ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]
    search_fields = ['title', 'participants__username']

    def get_queryset(self):
        return (
            Conversation.objects
            .filter(participants=self.request.user)
            .annotate(last_msg_at=Max('messages__created_at'))
            .order_by('-last_msg_at', '-created_at')
            .prefetch_related('participants')
        )

    def destroy(self, request, *args, **kwargs):
        """Clear message history for the current user; chat stays in the list."""
        conv = self.get_object()
        clear_messages_for_user(request.user, conv)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def perform_create(self, serializer):
        conversation = serializer.save(created_by=self.request.user)
        conversation.participants.add(self.request.user)

    def update(self, request, *args, **kwargs):
        if 'participant_ids' in request.data:
            return Response(
                {'detail': 'Cannot modify participants via this endpoint.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        if 'participant_ids' in request.data:
            return Response(
                {'detail': 'Cannot modify participants via this endpoint.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().partial_update(request, *args, **kwargs)

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def messages(self, request, pk=None):
        """GET /api/conversations/<id>/messages/ — fetch visible messages and mark as read."""
        conv = self.get_object()
        msgs = messages_for_user(request.user, conv).select_related('sender').prefetch_related('read_by').order_by('-id')
        before = request.query_params.get('before')
        if before:
            try:
                before = int(before)
                if before < 1:
                    raise ValueError
            except ValueError:
                raise ValidationError({'before': 'A positive message ID is required.'})
            msgs = msgs.filter(id__lt=before)
        page = list(msgs[:101])
        has_more = len(page) > 100
        msgs = list(reversed(page[:100]))
        Message.read_by.through.objects.bulk_create([
            Message.read_by.through(message_id=m.pk, user_id=request.user.pk)
            for m in msgs if m.sender_id != request.user.pk
        ], ignore_conflicts=True)
        for msg in msgs:
            msg._prefetched_objects_cache.pop('read_by', None)
        prefetch_related_objects(msgs, 'read_by')
        serializer = MessageSerializer(msgs, many=True, context={'request': request})
        return Response(serializer.data, headers={'X-Has-More': str(has_more).lower()})

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def with_user(self, request):
        """GET /api/conversations/with_user/?user_id=<id> — find or create a 1:1 conversation."""
        user_id = request.query_params.get('user_id')
        if not user_id:
            return Response({'detail': 'user_id required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            from django.contrib.auth import get_user_model
            other = get_user_model().objects.get(pk=user_id)
        except Exception:
            return Response({'detail': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

        conv = (
            Conversation.objects
            .filter(participants=request.user, is_group_chat=False)
            .filter(participants=other)
            .first()
        )
        if not conv:
            conv = Conversation.objects.create(
                title=f'{request.user.username} & {other.username}',
                is_group_chat=False,
                created_by=request.user,
            )
            conv.participants.add(request.user, other)

        serializer = self.get_serializer(conv, context={'request': request})
        return Response(serializer.data)


class MessageViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['conversation', 'sender']
    search_fields = ['body']

    def get_queryset(self):
        return (
            visible_messages(self.request.user)
            .select_related('conversation', 'sender')
        )

    def perform_create(self, serializer):
        conversation = serializer.validated_data['conversation']
        if not conversation.participants.filter(pk=self.request.user.pk).exists():
            raise PermissionDenied('You are not a participant in this conversation.')
        message = serializer.save(sender=self.request.user)
        message.read_by.add(self.request.user)
        transaction.on_commit(lambda: broadcast_message(message))

    def perform_update(self, serializer):
        if serializer.instance.sender_id != self.request.user.id:
            raise PermissionDenied('You can only edit your own messages.')
        serializer.save()

    def perform_destroy(self, instance):
        if instance.sender_id != self.request.user.id and not self.request.user.is_staff:
            raise PermissionDenied('You can only delete your own messages.')
        instance.delete()
