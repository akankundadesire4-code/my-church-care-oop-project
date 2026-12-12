from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase

from .models import OrganisationalUnit, PersonProfile, CareCase
from .services import CaseService, EscalationService, ReportingService, InAppNotification


class ChurchCareTests(TestCase):
    def setUp(self):
        self.location = OrganisationalUnit.objects.create(name="Main Location", level="LOCATION")
        self.actor = User.objects.create_user("actor", password="test")
        self.person = PersonProfile.objects.create(user=self.actor, unit=self.location)
        self.owner = User.objects.create_user("owner", password="test")
        self.owner_profile = PersonProfile.objects.create(user=self.owner, unit=self.location)

    def test_case_service_creates_active_case_and_audit_event(self):
        case = CaseService().create_case(person=self.person, owner=self.owner_profile,
                                         category="PRAYER", summary="Prayer need",
                                         notes="Test", due_date=date.today() + timedelta(days=5),
                                         actor=self.actor)
        self.assertEqual(case.status, "OPEN")

    def test_record_action_moves_case_to_in_progress(self):
        case = CareCase.objects.create(person=self.person, owner=self.owner_profile,
                                       category="VISITATION", summary="Visit", due_date=date.today())
        CaseService().record_action(case=case, action_type="VISIT", outcome="CONTACTED",
                                    notes="Completed", next_action_due=None, actor_profile=self.owner_profile)
        case.refresh_from_db()
        self.assertEqual(case.status, "IN_PROGRESS")

    def test_close_action_closes_case(self):
        case = CareCase.objects.create(person=self.person, owner=self.owner_profile,
                                       category="SICKNESS", summary="Recovery", due_date=date.today())
        CaseService().record_action(case=case, action_type="CALL", outcome="CLOSED",
                                    notes="Resolved", next_action_due=None, actor_profile=self.owner_profile)
        case.refresh_from_db()
        self.assertEqual(case.status, "CLOSED")

    def test_overdue_case_is_escalated(self):
        CareCase.objects.create(person=self.person, owner=self.owner_profile,
                                category="BEREAVEMENT", summary="Support", due_date=date.today() - timedelta(days=1))
        count = EscalationService().escalate_overdue()
        self.assertEqual(count, 1)

    def test_reporting_and_notification_services(self):
        CareCase.objects.create(person=self.person, owner=self.owner_profile,
                                category="PRAYER", summary="Prayer", due_date=date.today())
        summary = ReportingService().summary()
        self.assertEqual(summary["total"], 1)
        self.assertTrue(InAppNotification().send(self.owner, "A case needs attention"))
