from rest_framework import serializers
from django.utils import timezone
from .models import Event, TicketType, User, Role, Registration, Pass, CheckIn

class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = [
            'id',
            'name',
            'description',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

class UserSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
            'is_active',
            'date_joined',
        ]
        read_only_fields = fields 

class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        attendee_role = Role.objects.get(name="ATTENDEE", is_active=True)
        user = User.objects.create_user(role=attendee_role, **validated_data)
        return user

class EventSerializer(serializers.ModelSerializer):
    organizer = UserSerializer(read_only=True)
    class Meta:
        model = Event
        fields = [
            'id',
            'name',
            'description',
            'start_datetime',
            'end_datetime',
            'registration_deadline',
            'venue',
            'capacity',
            'organizer',
            'status',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'organizer', 'status', 'is_active', 'created_at', 'updated_at']

    def validate_capacity(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Event capacity must be greater than zero."
            )
        return value

    def validate(self, attrs):
        start_datetime = attrs.get(
            'start_datetime',
            getattr(self.instance, 'start_datetime', None)
        )

        end_datetime = attrs.get(
            'end_datetime',
            getattr(self.instance, 'end_datetime', None)
        )

        registration_deadline = attrs.get(
            'registration_deadline',
            getattr(self.instance, 'registration_deadline', None)
        )

        if start_datetime and end_datetime:
            if end_datetime <= start_datetime:
                raise serializers.ValidationError({
                    'end_datetime': 'Event end time must be after start time.'
                })

        if start_datetime and registration_deadline:
            if registration_deadline > start_datetime:
                raise serializers.ValidationError({
                    'registration_deadline':
                        'Registration deadline cannot be after event start.'
                })

        deadline_is_being_set = (
            self.instance is None
            or 'registration_deadline' in attrs
        )

        if deadline_is_being_set and registration_deadline:
            if registration_deadline <= timezone.now():
                raise serializers.ValidationError({
                    'registration_deadline':
                        'Registration deadline must be in the future.'
                })
        return attrs
    
class TicketTypeSerializer(serializers.ModelSerializer):
    event = serializers.PrimaryKeyRelatedField(queryset = Event.objects.all())
    class Meta:
        model = TicketType
        fields = [
            'id',
            'event',
            'pass_type',
            'price',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'is_active', 'created_at', 'updated_at']

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Ticket price must be greater than zero."
            )
        return value

    def validate(self, attrs):
        if self.instance and self.instance.registrations.exists():
            restricted_fields = ['price', 'pass_type']

            for field in restricted_fields:
                if field in attrs:
                    if attrs[field] != getattr(self.instance, field):
                        raise serializers.ValidationError({
                            field: (
                                f"Cannot change {field} because registrations "
                                "already exist for this ticket type."
                            )
                        })
        return attrs

class RegistrationSerializer(serializers.ModelSerializer):
    attendee = UserSerializer(read_only=True)
    event = serializers.PrimaryKeyRelatedField(read_only=True)
    ticket_type = serializers.PrimaryKeyRelatedField(queryset=TicketType.objects.filter(is_active=True))

    class Meta:
        model = Registration
        fields = [
            "id",
            "attendee",
            "event",
            "ticket_type",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "attendee", "event", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        event = self.context.get('event')
        ticket_type = attrs.get('ticket_type')

        if event and ticket_type:
            if ticket_type.event_id != event.id:
                raise serializers.ValidationError({
                    'ticket_type':
                        'Selected ticket type does not belong to this event.'
                })
        return attrs

class PassSerializer(serializers.ModelSerializer):
    registration = RegistrationSerializer(read_only=True)

    class Meta:
        model = Pass
        fields = [
            "id",
            "registration",
            "price",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "registration", "price", "is_active", "created_at", "updated_at"]

class CheckInSerializer(serializers.ModelSerializer):
    registration = RegistrationSerializer(read_only=True)
    checked_in_by = UserSerializer(read_only=True)

    class Meta:
        model = CheckIn 
        fields = [
            "id",
            "registration",
            "checked_in_by",
            "checked_in_at",
        ]
        read_only_fields = fields
