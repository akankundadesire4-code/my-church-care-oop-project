from django.core.management.base import BaseCommand

from care.services import EscalationService


class Command(BaseCommand):
    help = "Escalates overdue open care cases to the next unit level."

    def handle(self, *args, **options):
        count = EscalationService().escalate_overdue()
        self.stdout.write(self.style.SUCCESS(f"Escalated {count} overdue case(s)."))
