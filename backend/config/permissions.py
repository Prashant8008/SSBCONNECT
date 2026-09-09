from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        owner = getattr(obj, 'user', None) or getattr(obj, 'author', None) or getattr(obj, 'created_by', None) or getattr(obj, 'host', None)
        return owner == request.user or request.user.is_staff
