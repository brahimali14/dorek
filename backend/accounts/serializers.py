from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.permissions import admin_wilaya
from core.utils import age_on
from locations.models import Guichet
from locations.serializers import CommuneSerializer, WilayaSerializer

from .models import MAJORITY_AGE, AgentProfile, Dependent, User


class MeSerializer(serializers.ModelSerializer):
    commune_detail = CommuneSerializer(source="commune", read_only=True)
    age = serializers.IntegerField(read_only=True)
    is_suspended = serializers.BooleanField(read_only=True)
    agent = serializers.SerializerMethodField()
    admin_wilaya = WilayaSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "role", "nin", "birth_date", "age", "phone", "commune",
            "commune_detail", "email_verified", "suspended_until", "is_suspended", "priority_declared", "language", "agent",
            "admin_wilaya",
        ]
        read_only_fields = ["id", "email", "first_name", "last_name", "role", "nin", "birth_date", "email_verified", "suspended_until"]

    def get_agent(self, obj):
        profile = getattr(obj, "agent_profile", None)
        if profile is None:
            return None
        return {"guichet_id": profile.guichet_id, "guichet": profile.guichet.number, "commune": CommuneSerializer(profile.guichet.commune).data}


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    consent = serializers.BooleanField(write_only=True)

    class Meta:
        model = User
        fields = ["email", "password", "first_name", "last_name", "nin", "birth_date", "phone", "commune", "language", "consent"]
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
            "nin": {"required": True, "allow_null": False},
            "birth_date": {"required": True, "allow_null": False},
            "commune": {"required": True, "allow_null": False},
        }

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("consent_required")
        return value

    def validate_birth_date(self, value):
        age = age_on(value)
        if age is None or age < MAJORITY_AGE:
            raise serializers.ValidationError("must_be_adult")
        if age > 120:
            raise serializers.ValidationError("invalid_birth_date")
        return value

    def validate_email(self, value):
        return value.lower()

    def validate(self, data):
        user = User(email=data.get("email"), first_name=data.get("first_name", ""), last_name=data.get("last_name", ""))
        validate_password(data["password"], user)
        return data

    def create(self, data):
        data.pop("consent")
        password = data.pop("password")
        user = User(**data, role=User.Role.CITIZEN, consent_at=timezone.now())
        user.set_password(password)
        user.save()
        return user


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        attrs["email"] = attrs.get("email", "").lower()
        data = super().validate(attrs)
        data["user"] = MeSerializer(self.user).data
        return data


class DependentSerializer(serializers.ModelSerializer):
    age = serializers.IntegerField(read_only=True)
    is_minor = serializers.BooleanField(read_only=True)

    class Meta:
        model = Dependent
        fields = ["id", "nin", "first_name", "last_name", "birth_date", "relation", "age", "is_minor"]

    def validate_birth_date(self, value):
        age = age_on(value)
        if age is None or age >= MAJORITY_AGE or value > timezone.localdate():
            raise serializers.ValidationError("dependent_must_be_minor")
        return value


class AgentAdminSerializer(serializers.ModelSerializer):
    """Création / modification d'un agent par l'administrateur."""

    email = serializers.EmailField(source="user.email")
    first_name = serializers.CharField(source="user.first_name")
    last_name = serializers.CharField(source="user.last_name")
    phone = serializers.CharField(source="user.phone", required=False, allow_blank=True)
    language = serializers.ChoiceField(source="user.language", choices=User.Language.choices, required=False)
    guichet = serializers.PrimaryKeyRelatedField(queryset=Guichet.objects.select_related("commune"))
    guichet_label = serializers.SerializerMethodField()
    last_login = serializers.DateTimeField(source="user.last_login", read_only=True)

    class Meta:
        model = AgentProfile
        fields = ["id", "email", "first_name", "last_name", "phone", "language", "guichet", "guichet_label", "active", "assigned_at", "last_login"]
        read_only_fields = ["assigned_at"]

    def get_guichet_label(self, obj):
        return f"{obj.guichet.commune.name_fr} – {obj.guichet.number}"

    def validate_guichet(self, guichet):
        request = self.context.get("request")
        w = admin_wilaya(request.user) if request else None
        if w and guichet.commune.wilaya_id != w.id:
            raise serializers.ValidationError("outside_admin_wilaya")
        return guichet

    def validate_email(self, value):
        value = value.lower()
        qs = User.objects.filter(email=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise serializers.ValidationError("email_taken")
        return value

    def create(self, data):
        u = data.pop("user")
        user = User(email=u["email"], first_name=u["first_name"], last_name=u["last_name"], phone=u.get("phone", ""),
                    language=u.get("language", "fr"), role=User.Role.AGENT, email_verified=True, commune=data["guichet"].commune)
        user.set_unusable_password()
        user.save()
        return AgentProfile.objects.create(user=user, **data)

    def update(self, instance, data):
        u = data.pop("user", {})
        for field, value in u.items():
            setattr(instance.user, field, value)
        instance.user.is_active = data.get("active", instance.active)
        instance.user.save()
        return super().update(instance, data)


class SuspendedUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "nin", "suspended_until"]
