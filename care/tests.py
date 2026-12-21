from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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
from .services import (
    CaseService,
    EscalationService,
    InvalidCaseTransition,
    ReportingService,
)


class ChurchCareTests(TestCase):
    def setUp(self):
        self.location = OrganisationalUnit.objects.create(
            name="Main Location", level="LOCATION"
        )
        self.actor = User.objects.create_user("actor", password="test")
        self.person = PersonProfile.objects.create(
            user=self.actor, unit=self.location
        )
        self.owner = User.objects.create_user("owner", password="test")
        self.owner_profile = PersonProfile.objects.create(
            user=self.owner, unit=self.location
        )

    def make_case(self, **overrides):
        values = {
            "person": self.person,
            "owner": self.owner_profile,
            "category": "PRAYER",
            "summary": "Prayer need",
            "due_date": date.today(),
        }
        values.update(overrides)
        return CareCase.objects.create(**values)

    def test_case_service_creates_case_assignment_reason_and_initial_history(self):
        case = CaseService().create_case(
            person=self.person,
            owner=self.owner_profile,
            category="PRAYER",
            summary="Prayer need",
            notes="Test",
            assignment_reason="Member requested a confidential follow-up.",
            due_date=date.today() + timedelta(days=5),
            actor=self.actor,
        )
        self.assertEqual(case.status, "OPEN")
        self.assertEqual(case.assignment_reason, "Member requested a confidential follow-up.")
        history = case.status_history.get()
        self.assertIsNone(history.from_status)
        self.assertEqual(history.to_status, "OPEN")
        self.assertEqual(history.changed_by, self.actor)
        self.assertTrue(AuditEvent.objects.filter(action="CASE_CREATED").exists())

    def test_record_action_moves_case_to_in_progress_and_audits_actor(self):
        case = self.make_case()
        CaseService().record_action(
            case=case, action_type="VISIT", outcome="CONTACTED",
            notes="Completed", next_action_due=None, actor_profile=self.owner_profile,
        )
        case.refresh_from_db()
        self.assertEqual(case.status, "IN_PROGRESS")
        event = case.status_history.get(to_status="IN_PROGRESS")
        self.assertEqual(event.changed_by, self.owner)

    def test_close_action_closes_case(self):
        case = self.make_case(category="SICKNESS", summary="Recovery")
        CaseService().record_action(
            case=case, action_type="CALL", outcome="CLOSED",
            notes="Resolved", next_action_due=None, actor_profile=self.owner_profile,
        )
        case.refresh_from_db()
        self.assertEqual(case.status, "CLOSED")

    def test_closed_case_cannot_be_reopened(self):
        case = self.make_case(status="CLOSED")
        history_count = CaseStatusHistory.objects.filter(case=case).count()
        with self.assertRaises(InvalidCaseTransition):
            CaseService().transition_case(
                case=case, to_status="IN_PROGRESS", actor=self.actor
            )
        case.refresh_from_db()
        self.assertEqual(case.status, "CLOSED")
        self.assertEqual(CaseStatusHistory.objects.filter(case=case).count(), history_count)

    def test_overdue_case_escalates_to_parent_unit_role_and_logs_notification(self):
        disciple_group = OrganisationalUnit.objects.create(
            name="Disciple Group", level="DISCIPLE", parent=self.location
        )
        self.owner_profile.unit = disciple_group
        self.owner_profile.save(update_fields=["unit", "updated_at"])
        RoleAssignment.objects.create(
            person=self.person, role="LOCATION_PASTOR", unit=self.location
        )
        case = self.make_case(
            owner=self.owner_profile, due_date=date.today() - timedelta(days=1)
        )

        count = EscalationService().escalate_overdue()

        self.assertEqual(count, 1)
        case.refresh_from_db()
        self.assertEqual(case.status, "ESCALATED")
        self.assertEqual(case.owner, self.person)
        record = EscalationRecord.objects.get(case=case)
        self.assertEqual(record.from_unit, disciple_group)
        self.assertEqual(record.to_unit, self.location)
        self.assertEqual(record.new_owner, self.person)
        self.assertTrue(NotificationLog.objects.filter(recipient=self.actor).exists())
        self.assertTrue(case.status_history.filter(to_status="ESCALATED").exists())

    def test_reporting_counts_cases_and_overdue_actions(self):
        case = self.make_case()
        CareAction.objects.create(
            case=case, action_type="CALL", outcome="NEEDS_SUPPORT",
            next_action_due=date.today() - timedelta(days=1),
            recorded_by=self.owner_profile,
        )
        carer_user = User.objects.create_user("unallocated-carer", password="test")
        carer_profile = PersonProfile.objects.create(
            user=carer_user, unit=self.location
        )
        RoleAssignment.objects.create(
            person=carer_profile, role="DISCIPLE_MAKER", unit=self.location
        )
        summary = ReportingService().summary()
        self.assertEqual(summary["total"], 1)
        self.assertEqual(summary["overdue_actions"], 1)
        self.assertEqual(summary["unallocated_carers"], 1)

    def test_dashboard_and_direct_case_url_are_limited_to_assigned_unit(self):
        group_one = OrganisationalUnit.objects.create(
            name="Group One", level="DISCIPLE", parent=self.location
        )
        group_two = OrganisationalUnit.objects.create(
            name="Group Two", level="DISCIPLE", parent=self.location
        )
        self.person.unit = group_one
        self.person.save(update_fields=["unit", "updated_at"])
        self.owner_profile.unit = group_one
        self.owner_profile.save(update_fields=["unit", "updated_at"])

        other_user = User.objects.create_user("other-member", password="test")
        other_person = PersonProfile.objects.create(user=other_user, unit=group_two)
        other_owner = User.objects.create_user("other-owner", password="test")
        other_owner_profile = PersonProfile.objects.create(
            user=other_owner, unit=group_two
        )
        own_case = self.make_case(summary="Visible case")
        other_case = self.make_case(
            person=other_person, owner=other_owner_profile, summary="Hidden case"
        )
        RoleAssignment.objects.create(
            person=self.owner_profile, role="DISCIPLE_MAKER", unit=group_one
        )

        self.client.login(username="owner", password="test")
        dashboard = self.client.get(reverse("care:dashboard"))
        self.assertContains(dashboard, "Visible case")
        self.assertNotContains(dashboard, "Hidden case")
        self.assertEqual(
            self.client.get(reverse("care:case_detail", args=[own_case.pk])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("care:case_detail", args=[other_case.pk])).status_code,
            403,
        )

    def test_case_form_requires_assignment_reason(self):
        RoleAssignment.objects.create(
            person=self.owner_profile, role="DISCIPLE_MAKER", unit=self.location
        )
        self.client.login(username="owner", password="test")
        response = self.client.post(reverse("care:case_create"), {})
        self.assertEqual(response.status_code, 200)
        self.assertIn("assignment_reason", response.context["form"].errors)

    def test_closed_case_invalid_transition_is_shown_on_detail_page(self):
        case = self.make_case(status="CLOSED")
        self.client.login(username="owner", password="test")

        response = self.client.post(
            reverse("care:case_detail", args=[case.pk]),
            {"form_type": "status", "status": "IN_PROGRESS", "note": "Reopen"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Cannot change case from Closed to In progress.",
            response.context["status_form"].errors["status"],
        )

    def test_report_filters_cases_by_selected_unit_and_date_range(self):
        group_one = OrganisationalUnit.objects.create(
            name="Report Group One", level="DISCIPLE", parent=self.location
        )
        group_two = OrganisationalUnit.objects.create(
            name="Report Group Two", level="DISCIPLE", parent=self.location
        )
        person_one_user = User.objects.create_user("report-one", password="test")
        person_one = PersonProfile.objects.create(user=person_one_user, unit=group_one)
        person_two_user = User.objects.create_user("report-two", password="test")
        person_two = PersonProfile.objects.create(user=person_two_user, unit=group_two)
        self.make_case(person=person_one, summary="In scope report case")
        self.make_case(person=person_two, summary="Out of scope report case")
        RoleAssignment.objects.create(
            person=self.owner_profile, role="LOCATION_PASTOR", unit=self.location
        )
        self.client.login(username="owner", password="test")
        today = timezone.localdate().isoformat()

        response = self.client.get(
            reverse("care:report"),
            {"unit": group_one.pk, "start_date": today, "end_date": today},
        )

        self.assertContains(response, "In scope report case")
        self.assertNotContains(response, "Out of scope report case")

    def test_seed_demo_creates_dummy_hierarchy_dual_roles_and_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)

        levels = set(
            OrganisationalUnit.objects.filter(
                name__startswith="Demo"
            ).values_list("level", flat=True)
        )
        self.assertEqual(
            levels,
            {"LOCATION", "DISTRICT", "ZONE", "SECTOR", "MC", "DISCIPLE"},
        )
        dual_role_profile = PersonProfile.objects.get(user__username="districtzonal")
        self.assertEqual(
            dual_role_profile.roles.filter(
                role__in=["DISTRICT_PASTOR", "ZONAL_PASTOR"], active=True
            ).count(),
            2,
        )
        self.assertEqual(
            CareCase.objects.filter(person__user__username__startswith="member").count(),
            4,
        )
        self.assertEqual(EscalationRecord.objects.count(), 1)
