from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from accounts import views as accounts
from appointments import views as appointments
from core import views as core
from locations import views as locations
from notifications import views as notifications
from procedures import views as procedures

router = DefaultRouter()
# citoyen
router.register("dependents", accounts.DependentViewSet, basename="dependent")
router.register("my-documents", procedures.CitizenDocumentViewSet, basename="my-document")
router.register("appointments", appointments.CitizenAppointmentViewSet, basename="appointment")
router.register("waitlist", appointments.WaitlistViewSet, basename="waitlist")
router.register("notifications", notifications.NotificationViewSet, basename="notification")
# agent
router.register("agent/appointments", appointments.AgentAppointmentViewSet, basename="agent-appointment")
router.register("agent/dependents", accounts.AgentDependentViewSet, basename="agent-dependent")
router.register("agent/citizen-documents", procedures.AgentCitizenDocumentViewSet, basename="agent-citizen-document")
# administrateur
router.register("admin/document-types", procedures.DocumentTypeAdminViewSet, basename="admin-document-type")
router.register("admin/procedures", procedures.ProcedureAdminViewSet, basename="admin-procedure")
router.register("admin/rules", procedures.RuleAdminViewSet, basename="admin-rule")
router.register("admin/wilayas", locations.WilayaAdminViewSet, basename="admin-wilaya")
router.register("admin/communes", locations.CommuneAdminViewSet, basename="admin-commune")
router.register("admin/guichets", locations.GuichetAdminViewSet, basename="admin-guichet")
router.register("admin/working-hours", locations.WorkingHoursAdminViewSet, basename="admin-working-hours")
router.register("admin/holidays", locations.HolidayAdminViewSet, basename="admin-holiday")
router.register("admin/agents", accounts.AgentAdminViewSet, basename="admin-agent")
router.register("admin/suspended-users", accounts.SuspendedUserViewSet, basename="admin-suspended")
router.register("admin/audit", core.AuditLogViewSet, basename="admin-audit")

api = [
    # authentification
    path("auth/register/", accounts.RegisterView.as_view()),
    path("auth/verify-email/", accounts.VerifyEmailView.as_view()),
    path("auth/resend-verification/", accounts.ResendVerificationView.as_view()),
    path("auth/login/", accounts.LoginView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("auth/password-reset/", accounts.PasswordResetRequestView.as_view()),
    path("auth/password-reset/confirm/", accounts.PasswordResetConfirmView.as_view()),
    path("auth/me/", accounts.MeView.as_view()),
    path("auth/me/export/", accounts.MyDataExportView.as_view()),
    # public
    path("wilayas/", locations.WilayaListView.as_view()),
    path("communes/", locations.CommuneListView.as_view()),
    path("guide/", procedures.GuideView.as_view()),
    path("display/<int:commune_id>/", appointments.DisplayView.as_view()),
    # citoyen
    path("eligibility/", procedures.EligibilityView.as_view()),
    path("allowed-communes/", procedures.AllowedCommunesView.as_view()),
    path("availability/", appointments.AvailabilityView.as_view()),
    path("availability/days/", appointments.AvailabilityDaysView.as_view()),
    # agent
    path("agent/today/", appointments.AgentTodayView.as_view()),
    path("agent/verify/", appointments.AgentVerifyView.as_view()),
    path("agent/citizen/", accounts.AgentCitizenLookupView.as_view()),
    # administrateur
    path("admin/stats/", appointments.StatsView.as_view()),
    path("admin/settings/", core.PlatformSettingsView.as_view()),
    path("", include(router.urls)),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include(api)),
]
