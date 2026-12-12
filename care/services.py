from abc import ABC, abstractmethod
from datetime import date

from django.db import transaction

from .models import AuditEvent, CareAction, CareCase, NotificationLog


class CaseService:
    @transaction.atomic
    def create_case(self, *, person, owner, category, summary, notes, due_date, actor):
        case = CareCase.objects.create(person=person, owner=owner, category=category,
                                       summary=summary, notes=notes, due_date=due_date)
        AuditEvent.objects.create(actor=actor, action="CASE_CREATED",
                                  detail=f"Case {case.pk} created and assigned to {owner}")
        return case

    @transaction.atomic
    def record_action(self, *, case, action_type, outcome, notes, next_action_due, actor_profile):
        action = CareAction.objects.create(case=case, action_type=action_type,
                                           outcome=outcome, notes=notes,
                                           next_action_due=next_action_due,
                                           recorded_by=actor_profile)
        if outcome == "CLOSED":
            case.status = "CLOSED"
            case.save(update_fields=["status", "updated_at"])
        elif case.status == "OPEN":
            case.status = "IN_PROGRESS"
            case.save(update_fields=["status", "updated_at"])
        AuditEvent.objects.create(actor=actor_profile.user, action="ACTION_RECORDED",
                                  detail=f"Action {action.pk} recorded for case {case.pk}")
        return action


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, recipient, message):
        pass


class InAppNotification(NotificationChannel):
    def send(self, recipient, message):
        NotificationLog.objects.create(recipient=recipient, channel="IN_APP", message=message)
        return True


class EmailNotification(NotificationChannel):
    def send(self, recipient, message):
        # Django email can be connected later; this implementation records the channel.
        NotificationLog.objects.create(recipient=recipient, channel="EMAIL", message=message)
        return True


class EscalationService:
    def escalate_overdue(self):
        overdue = CareCase.objects.exclude(status="CLOSED").filter(due_date__lt=date.today())
        for case in overdue:
            if case.status != "ESCALATED":
                case.status = "ESCALATED"
                case.save(update_fields=["status", "updated_at"])
        return overdue.count()


class ReportingService:
    def summary(self):
        cases = CareCase.objects.all()
        return {
            "total": cases.count(),
            "open": cases.filter(status="OPEN").count(),
            "in_progress": cases.filter(status="IN_PROGRESS").count(),
            "escalated": cases.filter(status="ESCALATED").count(),
            "closed": cases.filter(status="CLOSED").count(),
            "overdue": cases.exclude(status="CLOSED").filter(due_date__lt=date.today()).count(),
        }
