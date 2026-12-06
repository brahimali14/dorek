from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from accounts.models import AgentProfile, Dependent, User
from appointments.models import Appointment, WaitlistEntry
from locations.models import Commune, Guichet, Holiday, Wilaya, WorkingHours
from notifications.models import EmailLog, Notification
from procedures.models import CitizenDocument, DocumentType, Procedure, RequirementRule

from .models import AuditLog, PlatformSettings


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["email"]
    list_display = ["email", "first_name", "last_name", "role", "email_verified", "suspended_until", "is_active"]
    list_filter = ["role", "email_verified", "is_active"]
    search_fields = ["email", "first_name", "last_name", "nin"]
    fieldsets = (
        (None, {"fields": ("email", "password", "role")}),
        ("Identité", {"fields": ("first_name", "last_name", "nin", "birth_date", "phone", "commune", "language")}),
        ("État", {"fields": ("email_verified", "consent_at", "suspended_until", "priority_declared", "anonymized", "is_active", "is_staff", "is_superuser")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "role")}),)


class RuleInline(admin.TabularInline):
    model = RequirementRule
    extra = 0


@admin.register(Procedure)
class ProcedureAdmin(admin.ModelAdmin):
    list_display = ["__str__", "duration_minutes", "duration_minutes_enrolled", "active"]
    inlines = [RuleInline]


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ["code", "date", "start_time", "commune", "guichet", "procedure", "status"]
    list_filter = ["status", "date", "commune"]
    search_fields = ["code", "booked_by__email"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "object_type", "object_id", "ip_address"]
    list_filter = ["action"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (AgentProfile, Dependent, WaitlistEntry, Commune, Guichet, Holiday, Wilaya, WorkingHours, EmailLog, Notification,
              CitizenDocument, DocumentType, RequirementRule, PlatformSettings):
    admin.site.register(model)
