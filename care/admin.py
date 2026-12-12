from django.contrib import admin

from .models import (AuditEvent, CareAction, CareCase, FollowUp, NotificationLog,
                     OrganisationalUnit, PersonProfile, RoleAssignment)

admin.site.register(OrganisationalUnit)
admin.site.register(PersonProfile)
admin.site.register(RoleAssignment)
admin.site.register(CareCase)
admin.site.register(CareAction)
admin.site.register(FollowUp)
admin.site.register(AuditEvent)
admin.site.register(NotificationLog)
