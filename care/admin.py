from django.contrib import admin

from .models import (
    AuditEvent,
    CareAction,
    CareCase,
    CaseStatusHistory,
    EscalationRecord,
    FollowUp,
    NotificationLog,
    OrganisationalUnit,
    PersonProfile,
    RoleAssignment,
)


@admin.register(OrganisationalUnit)
class OrganisationalUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "level", "parent")
    list_filter = ("level",)
    search_fields = ("name",)


@admin.register(PersonProfile)
class PersonProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "unit", "phone")
    list_filter = ("unit__level",)
    search_fields = ("user__username", "user__first_name", "user__last_name")


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("person", "role", "unit", "active")
    list_filter = ("role", "active", "unit__level")
    search_fields = ("person__user__username", "person__user__first_name",
                     "person__user__last_name", "unit__name")


@admin.register(CareCase)
class CareCaseAdmin(admin.ModelAdmin):
    list_display = ("summary", "person", "owner", "status", "category", "due_date")
    list_filter = ("status", "category", "due_date")
    search_fields = ("summary", "person__user__username", "owner__user__username")


@admin.register(CareAction)
class CareActionAdmin(admin.ModelAdmin):
    list_display = ("case", "action_type", "outcome", "recorded_by", "next_action_due")
    list_filter = ("action_type", "outcome")
    search_fields = ("case__summary", "recorded_by__user__username")


admin.site.register(CaseStatusHistory)
admin.site.register(EscalationRecord)
admin.site.register(FollowUp)
admin.site.register(AuditEvent)
admin.site.register(NotificationLog)
