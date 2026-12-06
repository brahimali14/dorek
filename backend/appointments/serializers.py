from rest_framework import serializers

from accounts.models import Dependent
from core.models import PlatformSettings
from locations.models import Commune
from locations.serializers import CommuneSerializer
from procedures.models import Procedure

from . import tickets
from .models import Appointment, RenewalReason, WaitlistEntry


def procedure_detail(p):
    dt = p.document_type
    return {"id": p.id, "request_type": p.request_type,
            "document_type": {"id": dt.id, "code": dt.code, "name_ar": dt.name_ar, "name_fr": dt.name_fr, "name_en": dt.name_en}}


class AppointmentSerializer(serializers.ModelSerializer):
    procedure_detail = serializers.SerializerMethodField()
    commune_detail = CommuneSerializer(source="commune", read_only=True)
    guichet_number = serializers.IntegerField(source="guichet.number", read_only=True)
    dependent_detail = serializers.SerializerMethodField()
    can_modify = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = ["id", "code", "status", "date", "start_time", "end_time", "procedure", "procedure_detail", "renewal_reason",
                  "commune", "commune_detail", "guichet_number", "dependent", "dependent_detail", "checklist", "missing_documents",
                  "priority", "rating", "document_ready", "picked_up", "can_modify", "created_at"]

    def get_procedure_detail(self, obj):
        return procedure_detail(obj.procedure)

    def get_dependent_detail(self, obj):
        d = obj.dependent
        return {"id": d.id, "first_name": d.first_name, "last_name": d.last_name} if d else None

    def get_can_modify(self, obj):
        return obj.can_be_modified(PlatformSettings.get().cancel_min_hours)


class AppointmentDetailSerializer(AppointmentSerializer):
    qr_token = serializers.SerializerMethodField()
    queue_position = serializers.SerializerMethodField()

    class Meta(AppointmentSerializer.Meta):
        fields = AppointmentSerializer.Meta.fields + ["qr_token", "queue_position"]

    def get_qr_token(self, obj):
        return tickets.sign(obj) if obj.is_active else None

    def get_queue_position(self, obj):
        return obj.queue_position()


class AgentAppointmentSerializer(AppointmentSerializer):
    applicant = serializers.SerializerMethodField()
    guardian = serializers.SerializerMethodField()

    class Meta(AppointmentSerializer.Meta):
        fields = AppointmentSerializer.Meta.fields + ["applicant", "guardian", "checked_in_at", "called_at", "closed_at", "agent_note"]

    def get_applicant(self, obj):
        a = obj.applicant
        return {"first_name": a.first_name, "last_name": a.last_name, "nin": a.nin, "birth_date": a.birth_date,
                "age": a.age, "is_minor": a.is_minor, "phone": getattr(a, "phone", "")}

    def get_guardian(self, obj):
        if not obj.dependent_id:
            return None
        g = obj.booked_by
        return {"first_name": g.first_name, "last_name": g.last_name, "nin": g.nin, "phone": g.phone,
                "relation": obj.dependent.relation}


class BookingSerializer(serializers.Serializer):
    procedure = serializers.PrimaryKeyRelatedField(queryset=Procedure.objects.select_related("document_type"))
    commune = serializers.PrimaryKeyRelatedField(queryset=Commune.objects.all())
    date = serializers.DateField()
    time = serializers.RegexField(r"^\d{2}:\d{2}$")
    dependent = serializers.PrimaryKeyRelatedField(queryset=Dependent.objects.all(), required=False, allow_null=True)
    reason = serializers.ChoiceField(choices=RenewalReason.choices, required=False, allow_blank=True, allow_null=True)


class RescheduleSerializer(serializers.Serializer):
    date = serializers.DateField()
    time = serializers.RegexField(r"^\d{2}:\d{2}$")


class WaitlistSerializer(serializers.ModelSerializer):
    procedure_detail = serializers.SerializerMethodField()
    commune_detail = CommuneSerializer(source="commune", read_only=True)

    class Meta:
        model = WaitlistEntry
        fields = ["id", "procedure", "procedure_detail", "commune", "commune_detail", "dependent", "renewal_reason",
                  "desired_date", "status", "created_at", "notified_at", "expires_at"]
        read_only_fields = ["status", "created_at", "notified_at", "expires_at"]

    def get_procedure_detail(self, obj):
        return procedure_detail(obj.procedure)
