from django.conf import settings
from django.db import models


class PlatformSettings(models.Model):
    """Paramètres de fonctionnement modifiables par l'administrateur (une seule ligne)."""

    booking_min_days = models.PositiveSmallIntegerField(default=1, help_text="Réservation à partir de J+n")
    booking_max_days = models.PositiveSmallIntegerField(default=30, help_text="Réservation jusqu'à J+n")
    cancel_min_hours = models.PositiveSmallIntegerField(default=2)
    checkin_before_minutes = models.PositiveSmallIntegerField(default=30)
    checkin_after_minutes = models.PositiveSmallIntegerField(default=15)
    no_show_limit = models.PositiveSmallIntegerField(default=2)
    no_show_window_days = models.PositiveSmallIntegerField(default=60)
    suspension_days = models.PositiveSmallIntegerField(default=7)
    waitlist_offer_hours = models.PositiveSmallIntegerField(default=2)
    priority_every = models.PositiveSmallIntegerField(
        default=10, help_text="1 créneau sur n est réservé aux publics prioritaires (0 = aucun)"
    )
    priority_age = models.PositiveSmallIntegerField(default=65)
    reminder_hours = models.PositiveSmallIntegerField(default=24)
    expiry_alert_days = models.PositiveSmallIntegerField(default=90)

    class Meta:
        verbose_name = "paramètres de la plateforme"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60)
    object_type = models.CharField(max_length=60, blank=True)
    object_id = models.CharField(max_length=40, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.object_type}#{self.object_id}"
