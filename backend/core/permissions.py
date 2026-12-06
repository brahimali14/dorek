from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    role = None

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == self.role)


class IsCitizen(HasRole):
    role = "CITIZEN"


class IsAgent(HasRole):
    role = "AGENT"

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        profile = getattr(request.user, "agent_profile", None)
        return bool(profile and profile.active)


class IsAdmin(HasRole):
    """Administrateur national ou de wilaya (la portée est appliquée par chaque vue)."""
    role = "ADMIN"


class IsNationalAdmin(IsAdmin):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.admin_wilaya_id is None


def admin_wilaya(user):
    """Wilaya gérée par un administrateur de wilaya ; None pour l'administrateur national."""
    return user.admin_wilaya if getattr(user, "role", None) == "ADMIN" and user.admin_wilaya_id else None
