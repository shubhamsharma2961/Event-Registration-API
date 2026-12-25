from django.contrib import admin
from .models import (User, Role, Event, TicketType, Registration, Pass, CheckIn)

admin.site.register(User)
admin.site.register(Role)
admin.site.register(TicketType)
admin.site.register(Event)
admin.site.register(Registration)
admin.site.register(Pass)
admin.site.register(CheckIn)