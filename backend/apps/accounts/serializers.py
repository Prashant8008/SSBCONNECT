from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Profile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='get_full_name', read_only=True)

    def update(self, instance, validated_data):
        if 'email' in validated_data and validated_data['email'] != instance.email:
            validated_data['is_email_verified'] = False
        return super().update(instance, validated_data)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name', 'is_email_verified']
        read_only_fields = ['id', 'is_email_verified']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        viewer = getattr(request, 'user', None) if request else None
        if not viewer or not viewer.is_authenticated:
            data.pop('email', None)
        elif viewer.pk != instance.pk and not viewer.is_staff:
            data.pop('email', None)
        return data


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs):
        user = User(**{key: value for key, value in attrs.items() if key != 'password'})
        validate_password(attrs['password'], user=user)
        return attrs

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'password']

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request and request.user.is_authenticated and request.user.pk == instance.user_id:
            return data
        public_fields = {
            'id', 'user', 'profile_picture', 'cover_photo', 'bio', 'country', 'state',
            'city', 'school', 'college', 'degree', 'graduation_year', 'entry_type',
            'preferred_service', 'ssb_attempts', 'recommended_status', 'ssb_board',
            'created_at', 'updated_at',
        }
        return {key: value for key, value in data.items() if key in public_fields}

    class Meta:
        model = Profile
        fields = '__all__'
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']
