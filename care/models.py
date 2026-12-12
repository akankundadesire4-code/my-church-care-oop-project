from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base class: shared audit fields for every domain entity."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OrganisationalUnit(TimeStampedModel):
    LEVEL_CHOICES = [
        ("LOCATION", "Location"), ("DISTRICT", "District"), ("ZONE", "Zone"),
        ("SECTOR", "Sector"), ("MC", "MC"), ("DISCIPLE", "Disciple Group"),
    ]
    name = models.CharField(max_length=150)
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")

    class Meta:
        unique_together = ("name", "level")

    def __str__(self):
        return f"{self.name} ({self.get_level_display()})"


class PersonProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=30, blank=True)
    unit = models.ForeignKey(OrganisationalUnit, on_delete=models.PROTECT, related_name="people")

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class RoleAssignment(TimeStampedModel):
    ROLE_CHOICES = [
        ("LOCATION_PASTOR", "Location Pastor"), ("DISTRICT_PASTOR", "District Pastor"),
        ("ZONAL_PASTOR", "Zonal Pastor"), ("SECTOR_SHEPHERD", "Sector Shepherd"),
        ("MC_SHEPHERD", "MC Shepherd"), ("DISCIPLE_MAKER", "Disciple Maker"),
        ("LEAD_PASTORAL_CARE", "Lead Pastoral Care Pastor"),
    ]
    person = models.ForeignKey(PersonProfile, on_delete=models.CASCADE, related_name="roles")
    role = models.CharField(max_length=30, choices=ROLE_CHOICES)
    unit = models.ForeignKey(OrganisationalUnit, on_delete=models.PROTECT, related_name="role_assignments")
    active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("person", "role", "unit")

    def __str__(self):
        return f"{self.person}: {self.get_role_display()}"


class CareCase(TimeStampedModel):
    CATEGORY_CHOICES = [("SICKNESS", "Sickness"), ("BEREAVEMENT", "Bereavement"),
                        ("PRAYER", "Prayer"), ("VISITATION", "Visitation")]
    STATUS_CHOICES = [("OPEN", "Open"), ("IN_PROGRESS", "In progress"),
                      ("ESCALATED", "Escalated"), ("CLOSED", "Closed")]
    person = models.ForeignKey(PersonProfile, on_delete=models.PROTECT, related_name="care_cases")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    owner = models.ForeignKey(PersonProfile, on_delete=models.PROTECT, related_name="owned_cases")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN")
    summary = models.CharField(max_length=200)
    notes = models.TextField(blank=True)
    due_date = models.DateField()

    def __str__(self):
        return f"{self.summary} - {self.get_status_display()}"


class CareAction(TimeStampedModel):
    ACTION_CHOICES = [("CALL", "Call"), ("VISIT", "Visit"), ("PRAYER", "Prayer"),
                      ("REFERRAL", "Referral"), ("FOLLOW_UP", "Follow-up")]
    OUTCOME_CHOICES = [("CONTACTED", "Contacted"), ("NO_ANSWER", "No answer"),
                       ("NEEDS_SUPPORT", "Needs support"), ("CLOSED", "Resolved")]
    case = models.ForeignKey(CareCase, on_delete=models.CASCADE, related_name="actions")
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    outcome = models.CharField(max_length=20, choices=OUTCOME_CHOICES)
    notes = models.TextField(blank=True)
    next_action_due = models.DateField(null=True, blank=True)
    recorded_by = models.ForeignKey(PersonProfile, on_delete=models.PROTECT)


class FollowUp(TimeStampedModel):
    case = models.ForeignKey(CareCase, on_delete=models.CASCADE, related_name="followups")
    scheduled_for = models.DateField()
    completed = models.BooleanField(default=False)


class AuditEvent(TimeStampedModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    detail = models.TextField()


class NotificationLog(TimeStampedModel):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    channel = models.CharField(max_length=20)
    message = models.CharField(max_length=300)
