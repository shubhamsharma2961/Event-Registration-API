import uuid
from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser

class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='%(class)s_created_by')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='%(class)s_updated_by')
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True

class Role(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name
    
class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, null=True, blank=True, related_name='users')

    def __str__(self):
        return self.username

class Event(BaseModel):
    class EventStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PUBLISHED = 'PUBLISHED', 'Published'
        CANCELLED = 'CANCELLED', 'Cancelled'
        COMPLETED = 'COMPLETED', 'Completed'

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    registration_deadline = models.DateTimeField()
    venue = models.CharField(max_length=255)
    capacity = models.PositiveIntegerField()
    organizer =models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='organized_events')
    status = models.CharField(max_length=20, choices=EventStatus.choices, default=EventStatus.DRAFT)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(capacity__gt=0), name='event_capacity_positive'),
            models.CheckConstraint(condition=models.Q(end_datetime__gt=models.F('start_datetime')), name='event_end_after_start'),
            models.CheckConstraint(condition=models.Q(registration_deadline__lte=models.F('start_datetime')), name='event_deadline_before_start'),
        ]


    def __str__(self):
        return f"{self.name} - {self.venue}"

class TicketType(BaseModel):
    class PassType(models.TextChoices):
        VIP = 'VIP', 'VIP'
        REGULAR = 'REGULAR', 'Regular'
        STUDENT = 'STUDENT', 'Student'

    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='ticket_types')
    pass_type = models.CharField(max_length=20, choices=PassType.choices)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['event', 'pass_type'], name='unique_event_pass_type'),
            models.CheckConstraint(condition=models.Q(price__gt=0), name='ticket_price_positive')
        ]

    def __str__(self):
        return f"{self.event} - {self.pass_type} - {self.price}"

class Registration(BaseModel):
    class RegistrationStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    attendee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='registrations')
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='registrations')
    status = models.CharField(max_length=20, choices=RegistrationStatus.choices, default=RegistrationStatus.PENDING)
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT, related_name='registrations')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['attendee', 'event'], name='unique_attendee_event')
        ]

    def __str__(self):
        return f"{self.attendee} - {self.event} - {self.status}"

class Pass(BaseModel):
    registration =models.OneToOneField(Registration, on_delete=models.PROTECT, related_name= "event_pass")
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gt=0), name='pass_price_positive')
        ]

    def __str__(self):
        return f"{self.registration.attendee} - {self.registration.ticket_type.pass_type} - {self.price}"

class CheckIn(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(Registration, on_delete=models.PROTECT, related_name="check_in")
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="checkins_performed")
    checked_in_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.registration.attendee} - {self.checked_in_at}"