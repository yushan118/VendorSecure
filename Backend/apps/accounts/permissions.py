from rest_framework.permissions import BasePermission


def role_required(*roles):
    """Build a permission class that allows only the listed roles (NFR1: every route enforces a role check)."""

    class _RoleRequired(BasePermission):
        message = "You do not have permission to perform this action."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    _RoleRequired.__name__ = "RoleRequired_" + "_".join(roles)
    return _RoleRequired
