from datetime import datetime, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class RenewalReason(models.TextChoices):
    EXPIRATION = "EXPIRATION", "Expiration"
    CIVIL_STATUS = "CIVIL_STATUS", "Changement d'état civil"
    LOSS_THEFT = "LOSS_THEFT", "Perte ou vol"
    DAMAGED = "DAMAGED", "Détérioration"
    MINOR_19 = "MINOR_19", "Mineur atteignant 19 ans"


class Appointment(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmé"
        CHECKED_IN = "CHECKED_IN", "Arrivé"
        IN_SERVICE = "IN_SERVICE", "En service"
        DONE = "DONE", "Terminé"
        INCOMPLETE = "INCOMPLETE", "Dossier incomplet"
        NO_SHOW = "NO_SHOW", "Absent"
        CANCELLED = "CANCELLED", "Annulé"

    ACTIVE = (Status.CONFIRMED, Status.CHECKED_IN, Status.IN_SERVICE)

    booked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointments")
    dependent = models.ForeignKey("accounts.Dependent", null=True, blank=True, on_delete=models.SET_NULL, related_name="appointments")
    procedure = models.ForeignKey("procedures.Procedure", on_delete=models.PROTECT, related_name="appointments")
    renewal_reason = models.CharField(max_length=20, choices=RenewalReason.choices, blank=True)
    commune = models.ForeignKey("locations.Commune", on_delete=models.PROTECT, related_name="appointments")
    guichet = models.ForeignKey("locations.Guichet", on_delete=models.PROTECT, related_name="appointments")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    code = models.CharField(max_length=16, unique=True)
    checklist = models.JSONField(default=list, blank=True, help_text="Instantané de la checklist confirmée")
    missing_documents = models.JSONField(default=list, blank=True)
    priority = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    reminder_sent = models.BooleanField(default=False)
    document_ready = models.BooleanField(default=False)
    picked_up = models.BooleanField(default=False)
    served_by = models.ForeignKey("accounts.AgentProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="served")
    agent_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    called_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["guichet", "date", "start_time"],
                condition=models.Q(status__in=["CONFIRMED", "CHECKED_IN", "IN_SERVICE"]),
                name="appointment_unique_active_slot",
            )
        ]
        indexes = [models.Index(fields=["date", "status"])]

    def __str__(self):
        return f"{self.code} {self.date} {self.start_time:%H:%M}"

    @property
    def applicant(self):
        return self.dependent or self.booked_by

    @property
    def starts_at(self):
        return timezone.make_aware(datetime.combine(self.date, self.start_time))

    @property
    def is_active(self):
        return self.status in self.ACTIVE

    def can_be_modified(self, cancel_min_hours):
        return self.status == self.Status.CONFIRMED and self.starts_at - timezone.now() >= timedelta(hours=cancel_min_hours)

    def queue_position(self):
        """Nombre de personnes devant le citoyen au même guichet (jour J)."""
        if self.status not in (self.Status.CONFIRMED, self.Status.CHECKED_IN):
            return None
        same_day = Appointment.objects.filter(guichet=self.guichet, date=self.date)
        ahead = same_day.filter(status=self.Status.CHECKED_IN, start_time__lt=self.start_time).count()
        in_service = same_day.filter(status=self.Status.IN_SERVICE).count()
        return ahead + in_service


class WaitlistEntry(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "En attente"
        NOTIFIED = "NOTIFIED", "Notifié"
        SERVED = "SERVED", "Servi"
        EXPIRED = "EXPIRED", "Expiré"
        WITHDRAWN = "WITHDRAWN", "Retiré"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="waitlist_entries")
    dependent = models.ForeignKey("accounts.Dependent", null=True, blank=True, on_delete=models.CASCADE)
    procedure = models.ForeignKey("procedures.Procedure", on_delete=models.CASCADE)
    renewal_reason = models.CharField(max_length=20, choices=RenewalReason.choices, blank=True)
    commune = models.ForeignKey("locations.Commune", on_delete=models.CASCADE)
    desired_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    created_at = models.DateTimeField(auto_now_add=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Attente {self.procedure} {self.commune} {self.desired_date} ({self.status})"
