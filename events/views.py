from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .models import User, Event, TicketType
from .serializers import UserSerializer, UserCreateSerializer, EventSerializer, TicketTypeSerializer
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
            {"detail": "User account deactivated successfully."}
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

    @action(detail=True, methods=["post"], url_path="publish")
    def publish(self, request, pk=None):
        event = self.get_object()
        user = request.user
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only publish your own events.")
        elif not user_has_any_role(user, "ADMIN"):
            raise PermissionDenied("Only admins and organizers can publish events.")
        if event.status != Event.EventStatus.DRAFT:
            return Response({"detail": "Only draft events can be published."},status=400)

        event.status = Event.EventStatus.PUBLISHED
        event.updated_by = user
        event.save(update_fields=["status", "updated_by", "updated_at"])
        return Response({"detail": "Event published successfully."},status=200)

    def perform_update(self, serializer):
        user = self.request.user
        event = serializer.instance
        if event.status in [Event.EventStatus.CANCELLED, Event.EventStatus.COMPLETED]:
            raise PermissionDenied("Cancelled or Completed events cannot be updated.")
        if user_has_any_role(user, "ADMIN"):
            serializer.save(updated_by=user)
        elif user_has_any_role(user, "ORGANIZER"):
            if event.organizer != user:
                raise PermissionDenied("You can only update your own events.")
            serializer.save(updated_by=user)
        else:
            raise PermissionDenied("Only admins and organizers can update events.")

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        event = self.get_object()
        user = request.user
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only cancel your own events.")
        elif not user_has_any_role(user, "ADMIN"):
            raise PermissionDenied("Only admins and organizers can cancel events.")
        if event.status not in [Event.EventStatus.DRAFT, Event.EventStatus.PUBLISHED]:
            return Response({"detail": "This event cannot be cancelled."}, status=400)

        event.status = Event.EventStatus.CANCELLED
        event.updated_by = user
        event.save(update_fields=["status", "updated_by", "updated_at"])
        return Response({"detail": "Event cancelled successfully."}, status=200)

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        user = request.user
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only archive your own events.")
        elif not user_has_any_role("ADMIN"):
            raise PermissionDenied("Only admins and organizers can archive events.")

        event.is_active = False
        event.updated_by = user
        event.save(update_fields=["is_active", "updated_by", "updated_at"])
        return Response({"detail": "Event archived successfully."}, status=200)


class TicketTypeViewSet(ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = TicketTypeSerializer
    queryset = TicketType.objects.select_related("event", "event__organizer").all()

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        if user_has_any_role(user, "ADMIN"):
            return queryset
        if user_has_any_role(user, "ORGANIZER"):
            return queryset.filter(event__organizer=user, is_active=True)
        if user_has_any_role(user, "ATTENDEE"):
            return queryset.filter(event__status=Event.EventStatus.PUBLISHED, event__is_active=True, is_active=True)
        return TicketType.objects.none()

    def perform_create(self, serializer):   
        user = self.request.user
        event = serializer.validated_data["event"]
        if not user_has_any_role(user, "ADMIN", "ORGANIZER"):
            raise PermissionDenied("Only admins and organizers can create ticket types.")
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only create ticket types for your own events.")
        if not event.is_active:
            raise PermissionDenied("Cannot create ticket types for an inactive event.")
        if event.status not in [Event.EventStatus.DRAFT, Event.EventStatus.PUBLISHED]:
            raise PermissionDenied("Cannot create ticket types for this event.")

        serializer.save(created_by=user, updated_by=user)

    def perform_update(self, serializer):
        user = self.request.user
        event = serializer.instance.event
        if not user_has_any_role(user, "ADMIN", "ORGANIZER"):
            raise PermissionDenied("Only admins and organizers can update ticket types.")
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only update ticket types for your own events.")
        if not event.is_active:
            raise PermissionDenied("Cannot update ticket types for an inactive event.")
        if event.status not in [Event.EventStatus.DRAFT, Event.EventStatus.PUBLISHED]:
            raise PermissionDenied("Cannot update ticket types for this event.")

        serializer.save(updated_by=user)

    def destroy(self, request, *args, **kwargs):
        ticket_type = self.get_object()
        user = request.user
        if user_has_any_role(user, "ORGANIZER"):
            if ticket_type.event.organizer_id != user.id:
                raise PermissionDenied("You can only deactivate ticket types for your own events.")
        elif not user_has_any_role(user, "ADMIN"):
            raise PermissionDenied("Only admins and organizers can deactivate ticket types.")

        ticket_type.is_active = False
        ticket_type.updated_by = user
        ticket_type.save(update_fields=["is_active", "updated_by", "updated_at"])

        return Response({"detail": "Ticket type deactivated successfully."},status=200)