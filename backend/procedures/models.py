from datetime import timedelta

from django.conf import settings
from django.db import models

from core.utils import today


class DocumentType(models.Model):
    class Code(models.TextChoices):
        CNIBE = "CNIBE", "Carte nationale d'identité biométrique"
        PASSPORT = "PASSPORT", "Passeport biométrique"
        DRIVING_LICENSE = "DRIVING_LICENSE", "Permis de conduire biométrique"

    class Scope(models.TextChoices):
        COMMUNE = "COMMUNE", "Commune de résidence"
        WILAYA = "WILAYA", "Toute commune de la wilaya de résidence"

    code = models.CharField(max_length=20, choices=Code.choices, unique=True)
    name_ar = models.CharField(max_length=120)
    name_fr = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    validity_adult_years = models.PositiveSmallIntegerField(default=10)
    validity_minor_years = models.PositiveSmallIntegerField(default=5)
    renewal_window_days = models.PositiveSmallIntegerField(default=90)
    min_age = models.PositiveSmallIntegerField(default=0)
    deposit_scope = models.CharField(max_length=10, choices=Scope.choices, default=Scope.COMMUNE)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]

    def __str__(self):
        return self.name_fr


class Procedure(models.Model):
    class RequestType(models.TextChoices):
        FIRST = "FIRST", "Première demande"
        RENEWAL = "RENEWAL", "Renouvellement"
        PICKUP = "PICKUP", "Retrait du document"

    document_type = models.ForeignKey(DocumentType, on_delete=models.CASCADE, related_name="procedures")
    request_type = models.CharField(max_length=10, choices=RequestType.choices)
    duration_minutes = models.PositiveSmallIntegerField(default=15)
    duration_minutes_enrolled = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Durée réduite si la biométrie est déjà captée"
    )
    fee_info_ar = models.CharField(max_length=200, blank=True)
    fee_info_fr = models.CharField(max_length=200, blank=True)
    fee_info_en = models.CharField(max_length=200, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["document_type__order", "request_type"]
        constraints = [models.UniqueConstraint(fields=["document_type", "request_type"], name="procedure_unique")]

    def __str__(self):
        return f"{self.document_type.code} – {self.get_request_type_display()}"

    def duration_for(self, already_enrolled):
        if already_enrolled and self.duration_minutes_enrolled:
            return self.duration_minutes_enrolled
        return self.duration_minutes


class RequirementRule(models.Model):
    """Pièce exigée pour une procédure, si sa condition est vraie.

    condition (JSON) — toutes les clés doivent être vraies :
      is_minor: bool · has_biometric: bool · reason: "LOSS_THEFT" · reason_in: [..]
    """

    ALLOWED_KEYS = {"is_minor", "has_biometric", "reason", "reason_in"}

    procedure = models.ForeignKey(Procedure, on_delete=models.CASCADE, related_name="rules")
    label_ar = models.CharField(max_length=255)
    label_fr = models.CharField(max_length=255)
    label_en = models.CharField(max_length=255)
    condition = models.JSONField(default=dict, blank=True)
    mandatory = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)
    legal_reference = models.CharField(max_length=255, blank=True)
    last_verified = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["procedure", "order", "id"]

    def __str__(self):
        return f"{self.procedure} : {self.label_fr}"

    def applies(self, ctx):
        for key, expected in (self.condition or {}).items():
            if key == "reason_in":
                if ctx.get("reason") not in expected:
                    return False
            elif ctx.get(key) != expected:
                return False
        return True


class CitizenDocument(models.Model):
    """Document que le citoyen déclare posséder (pour lui-même ou pour un enfant)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    dependent = models.ForeignKey("accounts.Dependent", null=True, blank=True, on_delete=models.CASCADE, related_name="documents")
    document_type = models.ForeignKey(DocumentType, on_delete=models.PROTECT, related_name="citizen_documents")
    number = models.CharField(max_length=40)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField()
    biometric_captured = models.BooleanField(default=True)
    alert_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["expiry_date"]

    def __str__(self):
        return f"{self.document_type.code} {self.number}"

    @property
    def days_to_expiry(self):
        return (self.expiry_date - today()).days

    @property
    def renewal_opens_on(self):
        return self.expiry_date - timedelta(days=self.document_type.renewal_window_days)

    @property
    def state(self):
        if self.days_to_expiry < 0:
            return "EXPIRED"
        if today() >= self.renewal_opens_on:
            return "RENEWABLE"
        return "VALID"
