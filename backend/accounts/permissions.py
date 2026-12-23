"""Role-based DRF permissions."""
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Allow access only to users with the admin/agent role."""

    message = "Admin agent privileges are required to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin_role)


class IsUserRole(BasePermission):
    """Allow access only to standard customer users."""

    message = "Customer user role is required to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == "user")
