import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from core.utils import age_on

nin_validator = RegexValidator(r"^\d{18}$", "Le NIN doit contenir exactement 18 chiffres.")

MAJORITY_AGE = 19  # âge de la majorité pour les documents biométriques


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("L'e-mail est obligatoire")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.update(role=User.Role.ADMIN, is_staff=True, is_superuser=True, email_verified=True)
        return self.create_user(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citoyen"
        AGENT = "AGENT", "Agent de guichet"
        ADMIN = "ADMIN", "Administrateur"

    class Language(models.TextChoices):
        AR = "ar", "العربية"
        FR = "fr", "Français"
        EN = "en", "English"

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CITIZEN)
    nin = models.CharField(max_length=18, unique=True, null=True, blank=True, validators=[nin_validator])
    birth_date = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    commune = models.ForeignKey("locations.Commune", null=True, blank=True, on_delete=models.SET_NULL, related_name="residents")
    email_verified = models.BooleanField(default=False)
    email_code_hash = models.CharField(max_length=64, blank=True)
    email_code_expires = models.DateTimeField(null=True, blank=True)
    email_code_attempts = models.PositiveSmallIntegerField(default=0)
    consent_at = models.DateTimeField(null=True, blank=True)
    suspended_until = models.DateTimeField(null=True, blank=True)
    priority_declared = models.BooleanField(
        default=False, help_text="Situation de handicap ou grossesse déclarée (accès aux créneaux prioritaires)"
    )
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.AR)
    anonymized = models.BooleanField(default=False)
    admin_wilaya = models.ForeignKey(
        "locations.Wilaya", null=True, blank=True, on_delete=models.PROTECT, related_name="admins",
        help_text="Administrateur de wilaya : ne gère que cette wilaya. Vide = administrateur national.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return f"{self.get_full_name() or self.email} ({self.role})"

    @property
    def age(self):
        return age_on(self.birth_date)

    @property
    def is_minor(self):
        return self.age is not None and self.age < MAJORITY_AGE

    @property
    def is_suspended(self):
        return bool(self.suspended_until and self.suspended_until > timezone.now())

    def is_priority(self, priority_age):
        return self.priority_declared or (self.age is not None and self.age >= priority_age)

    def no_show_count(self, days):
        from appointments.models import Appointment

        since = timezone.localdate() - timedelta(days=days)
        return self.appointments.filter(status=Appointment.Status.NO_SHOW, date__gte=since).count()

    # ------------------------------------------------ code de vérification de l'e-mail (6 chiffres)
    CODE_MINUTES = 30
    CODE_MAX_ATTEMPTS = 5

    @staticmethod
    def _hash_code(code):
        return hashlib.sha256(code.encode()).hexdigest()

    def new_email_code(self):
        code = f"{secrets.randbelow(10**6):06d}"
        self.email_code_hash = self._hash_code(code)
        self.email_code_expires = timezone.now() + timedelta(minutes=self.CODE_MINUTES)
        self.email_code_attempts = 0
        self.save(update_fields=["email_code_hash", "email_code_expires", "email_code_attempts"])
        return code

    def check_email_code(self, code):
        """Renvoie 'ok', 'invalid', 'expired' ou 'too_many'."""
        if not self.email_code_hash or not self.email_code_expires or self.email_code_expires < timezone.now():
            return "expired"
        if self.email_code_attempts >= self.CODE_MAX_ATTEMPTS:
            return "too_many"
        if not secrets.compare_digest(self.email_code_hash, self._hash_code((code or "").strip())):
            self.email_code_attempts += 1
            self.save(update_fields=["email_code_attempts"])
            return "invalid"
        self.email_verified = True
        self.email_code_hash = ""
        self.email_code_expires = None
        self.save(update_fields=["email_verified", "email_code_hash", "email_code_expires"])
        return "ok"

    def suspend(self, days):
        self.suspended_until = timezone.now() + timedelta(days=days)
        self.save(update_fields=["suspended_until"])

    def lift_suspension(self):
        self.suspended_until = None
        self.save(update_fields=["suspended_until"])

    def anonymize(self):
        """Suppression du compte (loi 18-07) : on efface l'identité, on garde l'historique anonyme."""
        self.first_name = ""
        self.last_name = ""
        self.email = f"supprime-{self.pk}@anonyme.invalid"
        self.nin = None
        self.phone = ""
        self.birth_date = None
        self.is_active = False
        self.anonymized = True
        self.set_unusable_password()
        self.save()
        self.dependents.all().delete()
        self.documents.all().delete()


class Dependent(models.Model):
    """Enfant mineur rattaché au compte de son tuteur légal."""

    guardian = models.ForeignKey(User, on_delete=models.CASCADE, related_name="dependents")
    nin = models.CharField(max_length=18, unique=True, validators=[nin_validator])
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    birth_date = models.DateField()
    relation = models.CharField(max_length=40, blank=True, help_text="père, mère, tuteur…")

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        return age_on(self.birth_date)

    @property
    def is_minor(self):
        return self.age is not None and self.age < MAJORITY_AGE


class AgentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="agent_profile")
    guichet = models.ForeignKey("locations.Guichet", on_delete=models.PROTECT, related_name="agents")
    active = models.BooleanField(default=True)
    assigned_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} → {self.guichet}"

    @property
    def commune(self):
        return self.guichet.commune

    def can_handle(self, procedure):
        return self.guichet.procedures.filter(pk=procedure.pk).exists()
