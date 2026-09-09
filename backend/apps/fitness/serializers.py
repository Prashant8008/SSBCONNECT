from rest_framework import serializers
import math

from .models import RunSession


class RunSessionSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        start = attrs.get('started_at', getattr(self.instance, 'started_at', None))
        end = attrs.get('ended_at', getattr(self.instance, 'ended_at', None))
        if start and end and end < start:
            raise serializers.ValidationError({'ended_at': 'End must be at or after the start.'})
        return attrs

    def validate_distance_m(self, value):
        if not math.isfinite(value) or value < 0:
            raise serializers.ValidationError('Distance must be a finite non-negative number.')
        return value

    def validate_route_points(self, points):
        if not isinstance(points, list) or len(points) > 50000:
            raise serializers.ValidationError('Provide a list of at most 50000 route points.')
        for point in points:
            if not isinstance(point, dict):
                raise serializers.ValidationError('Each point must contain lat and lng.')
            for key, bound in (('lat', 90), ('lng', 180)):
                value = point.get(key)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > bound:
                    raise serializers.ValidationError(f'Invalid {key} coordinate.')
            for key in ('timestamp', 'accuracy'):
                value = point.get(key)
                if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                    raise serializers.ValidationError(f'Invalid {key}.')
        return points

    class Meta:
        model = RunSession
        fields = [
            'id', 'started_at', 'ended_at', 'distance_m', 'duration_sec',
            'avg_pace', 'route_points', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']
