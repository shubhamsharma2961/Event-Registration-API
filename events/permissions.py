from rest_framework.permissions import BasePermission

class RoleNames:
    ADMIN = "ADMIN"
    ORGANIZER = "ORGANIZER"
    ATTENDEE = "ATTENDEE"

def user_has_any_role(user, *role_names: str) -> bool:
    if not user or not user.is_authenticated:
        return False

    if user.is_superuser:
        return RoleNames.ADMIN in role_names

    role = user.role

    return (
        role is not None
        and role.is_active
        and role.name in role_names
    )

class HasRole(BasePermission):
    required_roles: tuple[str, ...] = ()

    @classmethod
    def for_roles(cls, *roles: str):
        return type(
            f"HasRole_{'_'.join(roles)}",
            (cls,),
            {"required_roles": roles},
        )

    def has_permission(self, request, view) -> bool:
        return user_has_any_role(
            request.user,
            *self.required_roles
        )

class IsAdmin(BasePermission):
    def has_permission(self, request, view) -> bool:
        return user_has_any_role(
            request.user,
            RoleNames.ADMIN
        )

class IsOrganizer(BasePermission):
    def has_permission(self, request, view) -> bool:
        return user_has_any_role(
            request.user,
            RoleNames.ORGANIZER
        )

class IsAttendee(BasePermission):
    def has_permission(self, request, view) -> bool:
        return user_has_any_role(
            request.user,
            RoleNames.ATTENDEE
        )

class IsEventOwnerOrAdmin(BasePermission):
    def has_permission(self, request, view) -> bool:
        return user_has_any_role(
            request.user,
            RoleNames.ADMIN,
            RoleNames.ORGANIZER
        )

    def has_object_permission(self, request, view, obj) -> bool:
        if user_has_any_role(request.user, RoleNames.ADMIN):
            return True

        return obj.organizer_id == request.user.id
