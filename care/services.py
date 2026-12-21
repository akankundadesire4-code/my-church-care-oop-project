from abc import ABC, abstractmethod
from datetime import date

from django.db import transaction
from django.db.models import Q

from .models import (
    AuditEvent,
    CareAction,
    CareCase,
    CaseStatusHistory,
    EscalationRecord,
    NotificationLog,
    OrganisationalUnit,
    PersonProfile,
    RoleAssignment,
)


LEADERSHIP_ROLE_BY_LEVEL = {
    "LOCATION": "LOCATION_PASTOR",
    "DISTRICT": "DISTRICT_PASTOR",
    "ZONE": "ZONAL_PASTOR",
    "SECTOR": "SECTOR_SHEPHERD",
    "MC": "MC_SHEPHERD",
    "DISCIPLE": "DISCIPLE_MAKER",
}

ALLOWED_STATUS_TRANSITIONS = {
    "OPEN": {"IN_PROGRESS", "ESCALATED", "CLOSED"},
    "IN_PROGRESS": {"ESCALATED", "CLOSED"},
    "ESCALATED": {"IN_PROGRESS", "CLOSED"},
    "CLOSED": set(),
}


class InvalidCaseTransition(Exception):
    pass


def descendant_unit_ids(unit_ids):
    """Return each supplied unit and all of its descendants."""
    units = list(OrganisationalUnit.objects.values_list("id", "parent_id"))
    children = {}
    for unit_id, parent_id in units:
        children.setdefault(parent_id, []).append(unit_id)

    descendants = set(unit_ids)
    pending = list(unit_ids)
    while pending:
        for child_id in children.get(pending.pop(), []):
            if child_id not in descendants:
                descendants.add(child_id)
                pending.append(child_id)
    return descendants


def visible_unit_ids(user):
    if not user.is_authenticated:
        return set()
    if user.is_superuser:
        return set(OrganisationalUnit.objects.values_list("id", flat=True))
    assigned_unit_ids = RoleAssignment.objects.filter(
        person__user=user, active=True
    ).values_list("unit_id", flat=True)
    return descendant_unit_ids(assigned_unit_ids)


def visible_profiles(user):
    if user.is_superuser:
        return PersonProfile.objects.all()
    unit_ids = visible_unit_ids(user)
    profiles = PersonProfile.objects.filter(unit_id__in=unit_ids)
    profile = PersonProfile.objects.filter(user=user)
    return (profiles | profile).distinct()


def visible_cases_for(user):
    if user.is_superuser:
        return CareCase.objects.all()
    profile = PersonProfile.objects.filter(user=user).first()
    if not profile:
        return CareCase.objects.none()
    unit_ids = visible_unit_ids(user)
    return CareCase.objects.filter(
        Q(person__unit_id__in=unit_ids)
        | Q(owner_id=profile.pk)
    ).distinct()


def can_manage_cases(user):
    return user.is_superuser or RoleAssignment.objects.filter(
        person__user=user, active=True
    ).exists()


class CaseService:
    @transaction.atomic
    def create_case(
        self, *, person, owner, category, summary, notes, due_date, actor,
        assignment_reason="",
    ):
        case = CareCase.objects.create(
            person=person,
            owner=owner,
            category=category,
            summary=summary,
            notes=notes,
            assignment_reason=assignment_reason,
            due_date=due_date,
        )
        CaseStatusHistory.objects.create(
            case=case, from_status=None, to_status=case.status, changed_by=actor,
            note="Case created.",
        )
        AuditEvent.objects.create(
            actor=actor,
            action="CASE_CREATED",
            detail=f"Case {case.pk} created and assigned to {owner}. Reason: {assignment_reason}",
        )
        return case

    @transaction.atomic
    def transition_case(self, *, case, to_status, actor, note=""):
        if to_status not in ALLOWED_STATUS_TRANSITIONS.get(case.status, set()):
            current = case.get_status_display()
            target = dict(CareCase.STATUS_CHOICES).get(to_status, to_status)
            raise InvalidCaseTransition(f"Cannot change case from {current} to {target}.")

        from_status = case.status
        case.status = to_status
        case.save(update_fields=["status", "updated_at"])
        CaseStatusHistory.objects.create(
            case=case,
            from_status=from_status,
            to_status=to_status,
            changed_by=actor,
            note=note,
        )
        AuditEvent.objects.create(
            actor=actor,
            action="CASE_STATUS_CHANGED",
            detail=f"Case {case.pk} changed from {from_status} to {to_status}. {note}".strip(),
        )
        return case

    @transaction.atomic
    def record_action(
        self, *, case, action_type, outcome, notes, next_action_due, actor_profile
    ):
        if case.status == "CLOSED":
            raise InvalidCaseTransition("A closed case cannot receive another action.")

        action = CareAction.objects.create(
            case=case,
            action_type=action_type,
            outcome=outcome,
            notes=notes,
            next_action_due=next_action_due,
            recorded_by=actor_profile,
        )
        if outcome == "CLOSED":
            self.transition_case(
                case=case,
                to_status="CLOSED",
                actor=actor_profile.user,
                note=f"Closed after {action.get_action_type_display().lower()}: {notes}".strip(),
            )
        elif case.status == "OPEN":
            self.transition_case(
                case=case,
                to_status="IN_PROGRESS",
                actor=actor_profile.user,
                note=f"Started after {action.get_action_type_display().lower()}.",
            )
        AuditEvent.objects.create(
            actor=actor_profile.user,
            action="ACTION_RECORDED",
            detail=f"Action {action.pk} recorded for case {case.pk}",
        )
        return action


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, recipient, message):
        pass


class InAppNotification(NotificationChannel):
    def send(self, recipient, message):
        NotificationLog.objects.create(
            recipient=recipient, channel="IN_APP", message=message
        )
        return True


class EmailNotification(NotificationChannel):
    def send(self, recipient, message):
        NotificationLog.objects.create(
            recipient=recipient, channel="EMAIL", message=message
        )
        return True


class EscalationService:
    @transaction.atomic
    def escalate_overdue(self):
        overdue = CareCase.objects.exclude(status__in=["CLOSED", "ESCALATED"]).filter(
            due_date__lt=date.today()
        ).select_related("owner__unit", "person__user")

        created_count = 0
        for case in overdue:
            previous_owner = case.owner
            from_unit = previous_owner.unit
            to_unit = from_unit.parent
            if to_unit is None:
                continue

            next_role = LEADERSHIP_ROLE_BY_LEVEL.get(to_unit.level)
            assignment = None
            if next_role:
                assignment = RoleAssignment.objects.filter(
                    unit=to_unit, role=next_role, active=True
                ).select_related("person__user").order_by("pk").first()
            new_owner = assignment.person if assignment else None

            if new_owner:
                case.owner = new_owner
                case.save(update_fields=["owner", "updated_at"])

            EscalationRecord.objects.create(
                case=case,
                from_unit=from_unit,
                to_unit=to_unit,
                previous_owner=previous_owner,
                new_owner=new_owner,
                reason=f"Overdue since {case.due_date}; responsibility moved up one level.",
            )
            CaseService().transition_case(
                case=case,
                to_status="ESCALATED",
                actor=None,
                note=f"Escalated from {from_unit} to {to_unit}.",
            )
            if new_owner:
                InAppNotification().send(
                    new_owner.user,
                    f"Overdue care case {case.pk} was escalated to you: {case.summary}",
                )
            created_count += 1
        return created_count


class ReportingService:
    def summary(self, cases=None, unit_ids=None):
        cases = CareCase.objects.all() if cases is None else cases
        active_statuses = ["OPEN", "IN_PROGRESS", "ESCALATED"]
        carers = PersonProfile.objects.filter(
            roles__active=True, roles__role="DISCIPLE_MAKER"
        ).distinct()
        if unit_ids is not None:
            carers = carers.filter(unit_id__in=unit_ids)
        unallocated_carers = carers.exclude(
            owned_cases__status__in=active_statuses
        ).distinct().count()
        overdue_actions = CareAction.objects.filter(
            next_action_due__lt=date.today(),
            case__status__in=active_statuses,
            case_id__in=cases.values_list("pk", flat=True),
        ).count()
        return {
            "total": cases.count(),
            "open": cases.filter(status="OPEN").count(),
            "in_progress": cases.filter(status="IN_PROGRESS").count(),
            "escalated": cases.filter(status="ESCALATED").count(),
            "closed": cases.filter(status="CLOSED").count(),
            "overdue": cases.exclude(status="CLOSED").filter(
                due_date__lt=date.today()
            ).count(),
            "unallocated_carers": unallocated_carers,
            "overdue_actions": overdue_actions,
        }
