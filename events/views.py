from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .models import User, Event
from .serializers import UserSerializer, UserCreateSerializer, EventSerializer 
from .permissions import IsAdmin, user_has_any_role 

class UserViewSet(ModelViewSet):
    queryset = User.objects.select_related("role").all()

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def get_permissions(self):
        if self.action == "create":
            permission_classes = [AllowAny]
        elif self.action == "me":
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsAuthenticated, IsAdmin]
        return [permissions() for permissions in permission_classes]

    def get_queryset(self):
        user = self.request.user
        if user_has_any_role(user, "ADMIN"):
            return User.objects.select_related("role").all()
        return User.objects.none()

    @action(detail=False, methods=["get"], url_path="me")
    def me(self,request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(
            {"detail": "User account deactivated successfully."}, status=200
    )


class EventViewSet(ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = EventSerializer
    queryset = Event.objects.select_related("organizer", "organizer__role").all()

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        if user_has_any_role(user, "ADMIN"):
            return queryset
        if user_has_any_role(user, "ORGANIZER"):
            return queryset.filter(organizer=user, is_active=True)
        if user_has_any_role(user, "ATTENDEE"):
            return queryset.filter(status=Event.EventStatus.PUBLISHED, is_active=True)
        return Event.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if not user_has_any_role(user, "ADMIN", "ORGANIZER"):
            raise PermissionDenied("Only admins and organizers can create events.")

        serializer.save(organizer=user, created_by=user, updated_by=user)

    def perform_update(self, serializer):
        user = self.request.user
        event = serializer.instance
        if user_has_any_role(user, "ADMIN"):
            serializer.save(updated_by=user)
        elif user_has_any_role(user, "ORGANIZER"):
            if event.organizer != user:
                raise PermissionDenied("You can only update your own events.")
            serializer.save(updated_by=user)
        else:
            raise PermissionDenied("Only admins and organizers can update events.")

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        user = request.user
        if user_has_any_role(user, "ADMIN"):
            pass
        elif user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only archive your own events.")
        else:
            raise PermissionDenied("Only admins and organizers can archive events.")

        event.is_active = False
        event.updated_by = user
        event.save(update_fields=["is_active", "updated_by", "updated_at"])
        return Response({"detail": "Event archived successfully."}, status=200)
