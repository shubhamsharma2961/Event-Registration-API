from rest_framework import serializers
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
        read_only_fields = ['id', 'organizer', 'status','created_at', 'updated_at']

class TicketTypeSerializer(serializers.ModelSerializer):
    event = serializers.PrimaryKeyRelatedField(read_only=True)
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
        read_only_fields = ['id', 'event', 'created_at', 'updated_at']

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
