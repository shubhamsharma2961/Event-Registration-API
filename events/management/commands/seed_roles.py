from django.core.management.base import BaseCommand
from events.models import Role

class Command(BaseCommand):
    help = "Create the initial application roles."

    def handle(self, *args, **options):
        roles = [
            {
                "name": "ADMIN",
                "description": "Can manage the entire application."
            },
            {
                "name": "ORGANIZER",
                "description": "Can create and manage events, registrations, and event passes."
            },
            {
                "name": "ATTENDEE",
                "description": "Can browse events and register for events."
            }
        ]

        for role_data in roles:
            role, created = Role.objects.get_or_create(
                name=role_data["name"],
                defaults={
                    "description": role_data["description"]
                }
            )

            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created role: {role.name}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"Role already exists: {role.name}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS("Role seeding completed.")
        )