from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from .models import Event, RSVP


class EventSerializer(serializers.ModelSerializer):
    host = UserSerializer(read_only=True)
    rsvp_count = serializers.IntegerField(source='rsvps.count', read_only=True)

    def validate(self, attrs):
        start = attrs.get('starts_at', getattr(self.instance, 'starts_at', None))
        end = attrs.get('ends_at', getattr(self.instance, 'ends_at', None))
        if start and end and end < start:
            raise serializers.ValidationError({'ends_at': 'End must be at or after the start.'})
        return attrs

    class Meta:
        model = Event
        fields = '__all__'
        read_only_fields = ['id', 'host', 'created_at']


class RSVPSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    event = EventSerializer(read_only=True)

    class Meta:
        model = RSVP
        fields = '__all__'
        read_only_fields = ['id', 'user', 'created_at']


class RSVPStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RSVP.STATUS, default='GOING')
