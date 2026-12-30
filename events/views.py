from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import User, Event, TicketType, Registration, Pass
from .serializers import UserSerializer, UserCreateSerializer, EventSerializer, TicketTypeSerializer, RegistrationSerializer, PassSerializer
from .permissions import IsAdmin, user_has_any_role 
from django.db import transaction
from django.utils import timezone
from rest_framework import status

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
        return Response({"detail": "User account deactivated successfully."})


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
            return Response({"detail": "Only draft events can be published."},status=status.HTTP_400_BAD_REQUEST0)

        event.status = Event.EventStatus.PUBLISHED
        event.updated_by = user
        event.save(update_fields=["status", "updated_by", "updated_at"])
        return Response({"detail": "Event published successfully."},status=status.HTTP_200_OK)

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
            return Response({"detail": "This event cannot be cancelled."}, status=status.HTTP_400_BAD_REQUEST)

        event.status = Event.EventStatus.CANCELLED
        event.updated_by = user
        event.save(update_fields=["status", "updated_by", "updated_at"])
        return Response({"detail": "Event cancelled successfully."}, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        event = self.get_object()
        user = request.user
        if user_has_any_role(user, "ORGANIZER"):
            if event.organizer_id != user.id:
                raise PermissionDenied("You can only archive your own events.")
        elif not user_has_any_role(user, "ADMIN"):
            raise PermissionDenied("Only admins and organizers can archive events.")

        event.is_active = False
        event.updated_by = user
        event.save(update_fields=["is_active", "updated_by", "updated_at"])
        return Response({"detail": "Event archived successfully."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="registrations")
    def register(self, request, pk=None):
        user = request.user
        event = self.get_object()

        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event.pk)
            if not user_has_any_role(user, "ATTENDEE"):
                raise PermissionDenied("Only attendees can register for events.")
            if not event.is_active:
                raise PermissionDenied("This event is inactive.")
            if event.status != Event.EventStatus.PUBLISHED:
                raise PermissionDenied("Registrations are only available for published events.")
            if event.registration_deadline <= timezone.now():
                raise PermissionDenied("The registration deadline has passed.")
            
            existing_registration = Registration.objects.filter(attendee=user, event=event).first()
            if (existing_registration and existing_registration.status == Registration.RegistrationStatus.CONFIRMED):
                raise PermissionDenied("You are already registered for this event.")

            serializer = RegistrationSerializer(
                data=request.data,
                context={**self.get_serializer_context(), "event": event}
            )
            serializer.is_valid(raise_exception=True)
            ticket_type = serializer.validated_data["ticket_type"]

            confirmed_count = Registration.objects.filter(
                event=event, 
                status=Registration.RegistrationStatus.CONFIRMED, 
                is_active=True).count()
            
            if confirmed_count >= event.capacity:
                raise PermissionDenied("This event has reached its registration capacity.")
            if existing_registration:
                existing_registration.ticket_type = ticket_type
                existing_registration.status = Registration.RegistrationStatus.CONFIRMED
                existing_registration.is_active = True
                existing_registration.updated_by = user

                existing_registration.save()
                registration = existing_registration
                response_status= status.HTTP_200_OK

            else:
                registration = serializer.save(
                    attendee=user,
                    event=event,
                    status=Registration.RegistrationStatus.CONFIRMED,
                    created_by=user,
                    updated_by=user
                )
                response_status = status.HTTP_201_CREATED

            event_pass, created = Pass.objects.get_or_create(
                registration=registration,
                defaults={
                    "price": ticket_type.price,
                    "created_by": user,
                    "updated_by": user
                }
            )

            if not created:
                event_pass.price = ticket_type.price
                event_pass.is_active = True
                event_pass.updated_by = user
                event_pass.save()

            response = Response(RegistrationSerializer(registration).data, status=response_status)
            response.api_message = ("Registration confirmed successfully.")
            return response

    @action(detail=True, methods=["post"], url_path="registrations/(?P<registration_id>[^/.]+)/cancel")
    def cancel_registration(self, request, pk=None, registration_id=None):
        user = request.user
        event = self.get_object()

        with transaction.atomic():
            registration = Registration.objects.select_for_update().filter(id=registration_id, event=event).first()
            if not registration:
                raise NotFound("Registration not found for this event.")
            if user_has_any_role(user, "ATTENDEE"):
                if registration.attendee_id != user.id:
                    raise PermissionDenied("You can only cancel your own registrations.")
            elif user_has_any_role(user, "ORGANIZER"):
                if event.organizer_id != user.id:
                    raise PermissionDenied("You can only cancel registrations for your own events.")
            elif not user_has_any_role(user, "ADMIN"):
                raise PermissionDenied("You do not have permission to cancel this registration.")
            
            if registration.status != Registration.RegistrationStatus.CONFIRMED:
                raise ValidationError("Only confirmed registrations can be cancelled.")
            if event.status == Event.EventStatus.COMPLETED:
                raise ValidationError("Registrations cannot be cancelled for completed events.")

            registration.status = Registration.RegistrationStatus.CANCELLED
            registration.updated_by = user
            registration.save()

            event_pass = getattr(registration, "event_pass", None)
            if event_pass and event_pass.is_active:
                event_pass.is_active = False
                event_pass.updated_by = user
                event_pass.save()

        response = Response(RegistrationSerializer(registration).data, status=status.HTTP_200_OK)
        response.api_message = "Registration cancelled successfully."
        return response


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

        return Response({"detail": "Ticket type deactivated successfully."},status=status.HTTP_200_OK)

class PassViewSet(ReadOnlyModelViewSet):
    serializer_class = PassSerializer
    permission_classes = [IsAuthenticated]
    queryset = Pass.objects.select_related("registration", "registration__attendee", "registration__event", "registration__ticket_type").all()

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        if user_has_any_role(user, "ADMIN"):
            return queryset
        if user_has_any_role(user, "ORGANIZER"):
            return queryset.filter(registration__event__organizer=user)
        if user_has_any_role(user, "ATTENDEE"):
            return queryset.filter(registration__attendee=user)
        
        return Pass.objects.none()

