from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from care.models import (
    CareAction,
    CareCase,
    CaseStatusHistory,
    OrganisationalUnit,
    PersonProfile,
    RoleAssignment,
)
from care.services import CaseService, EscalationService


class Command(BaseCommand):
    help = "Creates synthetic users and church care data"

    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(username="admin", defaults={"is_staff": True, "is_superuser": True})
        admin.set_password("ChurchCare2026!")
        admin.is_staff = True
        admin.is_superuser = True
        admin.first_name = "Demo"
        admin.last_name = "Administrator"
        admin.save()

        location, _ = OrganisationalUnit.objects.get_or_create(name="Demo Church Location", level="LOCATION")
        district, _ = OrganisationalUnit.objects.get_or_create(name="Demo District", level="DISTRICT", defaults={"parent": location})
        if district.parent_id is None:
            district.parent = location
            district.save()
        zone, _ = OrganisationalUnit.objects.get_or_create(name="Demo Zone", level="ZONE", defaults={"parent": district})
        if zone.parent_id is None:
            zone.parent = district
            zone.save()
        sector, _ = OrganisationalUnit.objects.get_or_create(name="Demo Sector", level="SECTOR", defaults={"parent": zone})
        if sector.parent_id is None:
            sector.parent = zone
            sector.save()
        mc, _ = OrganisationalUnit.objects.get_or_create(name="Demo MC", level="MC", defaults={"parent": sector})
        if mc.parent_id is None:
            mc.parent = sector
            mc.save()
        disciple_group, _ = OrganisationalUnit.objects.get_or_create(
            name="Demo Disciple Group 1", level="DISCIPLE", defaults={"parent": mc}
        )
        if disciple_group.parent_id is None:
            disciple_group.parent = mc
            disciple_group.save()
        disciple_group_two, _ = OrganisationalUnit.objects.get_or_create(
            name="Demo Disciple Group 2", level="DISCIPLE", defaults={"parent": mc}
        )
        if disciple_group_two.parent_id is None:
            disciple_group_two.parent = mc
            disciple_group_two.save()

        admin_profile, _ = PersonProfile.objects.get_or_create(user=admin, defaults={"unit": location})
        if admin_profile.unit_id != location.pk:
            admin_profile.unit = location
            admin_profile.save(update_fields=["unit", "updated_at"])
        RoleAssignment.objects.get_or_create(person=admin_profile, role="LOCATION_PASTOR", unit=location)
        RoleAssignment.objects.get_or_create(person=admin_profile, role="LEAD_PASTORAL_CARE", unit=location)

        district_zonal_user, _ = User.objects.get_or_create(
            username="districtzonal", defaults={"first_name": "Demo", "last_name": "Leader"}
        )
        district_zonal_user.first_name = "Demo"
        district_zonal_user.last_name = "District and Zonal Pastor"
        district_zonal_user.set_password("Care2026!")
        district_zonal_user.save()
        district_zonal_profile, _ = PersonProfile.objects.get_or_create(
            user=district_zonal_user, defaults={"unit": district}
        )
        RoleAssignment.objects.get_or_create(
            person=district_zonal_profile, role="DISTRICT_PASTOR", unit=district
        )
        RoleAssignment.objects.get_or_create(
            person=district_zonal_profile, role="ZONAL_PASTOR", unit=zone
        )

        sector_leader, _ = User.objects.get_or_create(
            username="sectorlead", defaults={"first_name": "Demo", "last_name": "Shepherd"}
        )
        sector_leader.first_name = "Demo"
        sector_leader.last_name = "Sector Shepherd"
        sector_leader.set_password("Care2026!")
        sector_leader.save()
        sector_profile, _ = PersonProfile.objects.get_or_create(
            user=sector_leader, defaults={"unit": sector}
        )
        RoleAssignment.objects.get_or_create(
            person=sector_profile, role="SECTOR_SHEPHERD", unit=sector
        )

        carers = []
        for index in range(1, 4):
            assigned_group = disciple_group if index == 1 else disciple_group_two
            user, _ = User.objects.get_or_create(
                username=f"caregiver{index}",
                defaults={"first_name": "Demo", "last_name": f"Caregiver {index}"},
            )
            user.first_name = "Demo"
            user.last_name = f"Caregiver {index}"
            user.set_password("Care2026!")
            user.save()
            profile, _ = PersonProfile.objects.get_or_create(
                user=user,
                defaults={"unit": assigned_group, "phone": f"+256700000{index}"},
            )
            if profile.unit_id != assigned_group.pk:
                profile.unit = assigned_group
                profile.save(update_fields=["unit", "updated_at"])
            RoleAssignment.objects.get_or_create(
                person=profile, role="DISCIPLE_MAKER", unit=assigned_group
            )
            if index == 2:
                RoleAssignment.objects.get_or_create(
                    person=profile, role="MC_SHEPHERD", unit=mc
                )
            carers.append(profile)

        people = []
        for index in range(1, 5):
            assigned_group = disciple_group if index <= 2 else disciple_group_two
            user, _ = User.objects.get_or_create(
                username=f"member{index}",
                defaults={"first_name": "Demo", "last_name": f"Member {index}"},
            )
            user.first_name = "Demo"
            user.last_name = f"Member {index}"
            user.save(update_fields=["first_name", "last_name"])
            profile, _ = PersonProfile.objects.get_or_create(user=user, defaults={"unit": assigned_group, "phone": f"+256701000{index}"})
            if profile.unit_id != assigned_group.pk:
                profile.unit = assigned_group
                profile.save(update_fields=["unit", "updated_at"])
            people.append(profile)

        category_names = ["SICKNESS", "BEREAVEMENT", "PRAYER", "VISITATION"]
        summaries = ["Hospital check-in", "Bereavement support", "Prayer for family", "New member welcome visit"]
        for index, person in enumerate(people):
            case, _ = CareCase.objects.get_or_create(
                person=person,
                summary=summaries[index],
                defaults={
                    "owner": carers[index % len(carers)],
                    "category": category_names[index],
                    "notes": "Synthetic demonstration record.",
                    "assignment_reason": "Assigned to the disciple care team for a synthetic demo follow-up.",
                    "due_date": date.today() + timedelta(days=(-3 if index == 0 else 7 + index)),
                    "status": "OPEN",
                },
            )
            if not case.assignment_reason:
                case.assignment_reason = "Assigned to the disciple care team for a synthetic demo follow-up."
                case.save(update_fields=["assignment_reason", "updated_at"])
            if not case.status_history.exists():
                CaseStatusHistory.objects.create(
                    case=case, from_status=None, to_status=case.status,
                    changed_by=admin, note="Synthetic demo case created.",
                )
            if index == 0 and not case.escalations.exists():
                if case.status == "ESCALATED":
                    case.status = "OPEN"
                    case.owner = carers[0]
                    case.save(update_fields=["status", "owner", "updated_at"])
                    CaseStatusHistory.objects.filter(case=case).delete()
                    CaseStatusHistory.objects.create(
                        case=case, from_status=None, to_status="OPEN",
                        changed_by=admin, note="Synthetic demo case prepared for escalation.",
                    )
                if not case.actions.exists():
                    CareAction.objects.create(
                        case=case,
                        action_type="VISIT",
                        outcome="NEEDS_SUPPORT",
                        notes="Dummy visit outcome: member requested another check-in.",
                        next_action_due=date.today() - timedelta(days=1),
                        recorded_by=carers[0],
                    )
                    CaseService().transition_case(
                        case=case, to_status="IN_PROGRESS", actor=carers[0].user,
                        note="Synthetic visit recorded.",
                    )

        EscalationService().escalate_overdue()
        self.stdout.write(self.style.SUCCESS("Synthetic data seeded. Login: admin / ChurchCare2026!"))
