from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from care.models import OrganisationalUnit, PersonProfile, RoleAssignment, CareCase


class Command(BaseCommand):
    help = "Creates synthetic users and church care data"

    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(username="admin", defaults={"is_staff": True, "is_superuser": True})
        admin.set_password("ChurchCare2026!")
        admin.is_staff = True
        admin.is_superuser = True
        admin.first_name = "Desire"
        admin.last_name = "Akankunda"
        admin.save()

        location, _ = OrganisationalUnit.objects.get_or_create(name="Uganda Christian University Church", level="LOCATION")
        district, _ = OrganisationalUnit.objects.get_or_create(name="Central District", level="DISTRICT", defaults={"parent": location})
        if district.parent_id is None:
            district.parent = location
            district.save()
        zone, _ = OrganisationalUnit.objects.get_or_create(name="Central Zone", level="ZONE", defaults={"parent": district})
        if zone.parent_id is None:
            zone.parent = district
            zone.save()
        sector, _ = OrganisationalUnit.objects.get_or_create(name="Sector 1", level="SECTOR", defaults={"parent": zone})
        if sector.parent_id is None:
            sector.parent = zone
            sector.save()
        mc, _ = OrganisationalUnit.objects.get_or_create(name="MC Hope", level="MC", defaults={"parent": sector})
        if mc.parent_id is None:
            mc.parent = sector
            mc.save()

        admin_profile, _ = PersonProfile.objects.get_or_create(user=admin, defaults={"unit": location})
        if admin_profile.unit_id is None:
            admin_profile.unit = location
            admin_profile.save()
        RoleAssignment.objects.get_or_create(person=admin_profile, role="LOCATION_PASTOR", unit=location)
        RoleAssignment.objects.get_or_create(person=admin_profile, role="LEAD_PASTORAL_CARE", unit=location)

        carers = []
        for index, name in enumerate([("Grace", "Namutebi"), ("John", "Kato"), ("Sarah", "Auma")], start=1):
            user, _ = User.objects.get_or_create(username=f"caregiver{index}", defaults={"first_name": name[0], "last_name": name[1]})
            user.set_password("Care2026!")
            user.save()
            profile, _ = PersonProfile.objects.get_or_create(user=user, defaults={"unit": mc, "phone": f"+256700000{index}"})
            RoleAssignment.objects.get_or_create(person=profile, role="DISCIPLE_MAKER", unit=mc)
            carers.append(profile)

        people = []
        for index, name in enumerate([("Peter", "Mwesigwa"), ("Mary", "Nakato"), ("David", "Okello"), ("Ruth", "Namuli")], start=1):
            user, _ = User.objects.get_or_create(username=f"member{index}", defaults={"first_name": name[0], "last_name": name[1]})
            profile, _ = PersonProfile.objects.get_or_create(user=user, defaults={"unit": mc, "phone": f"+256701000{index}"})
            people.append(profile)

        category_names = ["SICKNESS", "BEREAVEMENT", "PRAYER", "VISITATION"]
        summaries = ["Hospital check-in", "Bereavement support", "Prayer for family", "New member welcome visit"]
        for index, person in enumerate(people):
            CareCase.objects.get_or_create(person=person, owner=carers[index % len(carers)],
                                           defaults={"category": category_names[index], "summary": summaries[index],
                                                     "notes": "Synthetic demonstration record.",
                                                     "due_date": date.today() + timedelta(days=(-3 if index == 0 else 7 + index)),
                                                     "status": "ESCALATED" if index == 0 else "OPEN"})

        self.stdout.write(self.style.SUCCESS("Synthetic data seeded. Login: admin / ChurchCare2026!"))
