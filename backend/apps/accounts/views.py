from django.contrib.auth import get_user_model
from django.core import signing
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Q
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.network.models import Follow, FriendRequest
from apps.network.services import get_friend_user_ids
from .models import Profile
from .serializers import ProfileSerializer, RegisterSerializer, UserSerializer
from .verification import verification_token, SALT

User = get_user_model()


def visible_profiles(user):
    qs = Profile.objects.select_related('user')
    if user.is_staff:
        return qs.all()
    visibility = Q(public_profile=True, friends_only=False)
    if user.is_authenticated:
        visibility |= Q(user=user) | Q(friends_only=True, user_id__in=get_friend_user_ids(user))
    return qs.filter(visibility)


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def perform_create(self, serializer):
        user = serializer.save()
        token = verification_token(user)
        verify_url = self.request.build_absolute_uri(f'/api/auth/verify-email/?token={token}')
        send_mail('Verify your SSB Connect email', f'Open this link to verify your email: {verify_url}', settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)


class VerifyEmailView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        token = request.query_params.get('token', '')
        try:
            payload = signing.loads(token, salt=SALT, max_age=60 * 60 * 24)
            user = User.objects.get(pk=payload['user_id'], email=payload['email'])
        except (signing.BadSignature, User.DoesNotExist, KeyError, TypeError, ValueError):
            return Response({'detail': 'Invalid or expired verification token.'}, status=400)
        if not User.objects.filter(pk=user.pk, email=payload['email']).update(is_email_verified=True):
            return Response({'detail': 'Email changed. Request a new verification link.'}, status=400)
        return Response({'detail': 'Email verified.'})


class ResendVerificationView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        token = verification_token(request.user)
        verify_url = request.build_absolute_uri(f'/api/auth/verify-email/?token={token}')
        send_mail('Verify your SSB Connect email', f'Open this link to verify your email: {verify_url}', settings.DEFAULT_FROM_EMAIL, [request.user.email], fail_silently=True)
        return Response({'detail': 'Verification email sent.'})


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.select_related('profile').all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    search_fields = ['username', 'first_name', 'last_name']
    ordering_fields = ['date_joined', 'username']

    @action(detail=False, methods=['get', 'patch'], permission_classes=[permissions.IsAuthenticated])
    def me(self, request):
        if request.method == 'PATCH':
            serializer = self.get_serializer(request.user, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(request.user).data)


class ProfileViewSet(viewsets.ReadOnlyModelViewSet):
    """Public read-only profiles. Updates go through /profiles/me/ only."""
    serializer_class = ProfileSerializer
    filterset_fields = ['city', 'state', 'entry_type', 'preferred_service', 'recommended_status']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'city', 'state', 'ssb_board']
    ordering_fields = ['created_at', 'reporting_date', 'ssb_attempts']

    def get_queryset(self):
        return visible_profiles(self.request.user)

    @action(detail=False, methods=['get', 'patch'], permission_classes=[permissions.IsAuthenticated])
    def me(self, request):
        profile = request.user.profile
        if request.method == 'PATCH':
            serializer = self.get_serializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(profile).data)

    @action(detail=False, methods=['get'], url_path=r'u/(?P<username>[\w.@+-]+)')
    def by_username(self, request, username=None):
        try:
            profile = self.get_queryset().get(user__username=username)
        except Profile.DoesNotExist:
            return Response({'detail': 'Profile not found.'}, status=404)

        return Response(self.get_serializer(profile).data)

    @action(
        detail=False,
        methods=['get'],
        url_path=r'u/(?P<username>[\w.@+-]+)/connection',
        permission_classes=[permissions.IsAuthenticated],
    )
    def connection(self, request, username=None):
        try:
            profile = self.get_queryset().get(user__username=username)
        except Profile.DoesNotExist:
            return Response({'detail': 'Profile not found.'}, status=404)

        other = profile.user
        is_self = other == request.user

        friend_request = (
            FriendRequest.objects
            .filter(Q(from_user=request.user, to_user=other) | Q(from_user=other, to_user=request.user))
            .order_by('-updated_at')
            .first()
        )

        fr_payload = None
        if friend_request:
            direction = 'sent' if friend_request.from_user_id == request.user.id else 'received'
            fr_payload = {
                'id': friend_request.id,
                'status': friend_request.status,
                'direction': direction,
            }

        return Response({
            'is_self': is_self,
            'is_following': Follow.objects.filter(follower=request.user, following=other).exists(),
            'followers_count': Follow.objects.filter(following=other).count(),
            'following_count': Follow.objects.filter(follower=other).count(),
            'is_friend': bool(friend_request and friend_request.status == 'ACCEPTED'),
            'friend_request': fr_payload,
        })

# Create your views here.
