from django.utils import timezone
from rest_framework import serializers

from accounts.models import Dependent

from .models import CitizenDocument, DocumentType, Procedure, RequirementRule


class RuleSerializer(serializers.ModelSerializer):
    procedure_label = serializers.CharField(source="procedure.__str__", read_only=True)

    class Meta:
        model = RequirementRule
        fields = ["id", "procedure", "procedure_label", "label_ar", "label_fr", "label_en", "condition", "mandatory", "order",
                  "legal_reference", "last_verified"]

    def validate_condition(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("condition_must_be_object")
        unknown = set(value) - RequirementRule.ALLOWED_KEYS
        if unknown:
            raise serializers.ValidationError(f"unknown_condition_keys: {', '.join(sorted(unknown))}")
        return value


class ProcedureSerializer(serializers.ModelSerializer):
    document_type_code = serializers.CharField(source="document_type.code", read_only=True)

    class Meta:
        model = Procedure
        fields = ["id", "document_type", "document_type_code", "request_type", "duration_minutes", "duration_minutes_enrolled",
                  "fee_info_ar", "fee_info_fr", "fee_info_en", "active"]


class ProcedureGuideSerializer(ProcedureSerializer):
    rules = RuleSerializer(many=True, read_only=True)

    class Meta(ProcedureSerializer.Meta):
        fields = ProcedureSerializer.Meta.fields + ["rules"]


class DocumentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentType
        fields = ["id", "code", "name_ar", "name_fr", "name_en", "validity_adult_years", "validity_minor_years",
                  "renewal_window_days", "min_age", "deposit_scope", "order"]


class DocumentTypeGuideSerializer(DocumentTypeSerializer):
    procedures = serializers.SerializerMethodField()

    class Meta(DocumentTypeSerializer.Meta):
        fields = DocumentTypeSerializer.Meta.fields + ["procedures"]

    def get_procedures(self, obj):
        order = {"FIRST": 0, "RENEWAL": 1, "PICKUP": 2}
        procs = sorted(obj.procedures.filter(active=True), key=lambda p: order.get(p.request_type, 9))
        return ProcedureGuideSerializer(procs, many=True).data


class CitizenDocumentSerializer(serializers.ModelSerializer):
    document_type_detail = DocumentTypeSerializer(source="document_type", read_only=True)
    state = serializers.CharField(read_only=True)
    days_to_expiry = serializers.IntegerField(read_only=True)
    renewal_opens_on = serializers.DateField(read_only=True)

    class Meta:
        model = CitizenDocument
        fields = ["id", "dependent", "document_type", "document_type_detail", "number", "issue_date", "expiry_date",
                  "biometric_captured", "state", "days_to_expiry", "renewal_opens_on"]


class AgentCitizenDocumentSerializer(CitizenDocumentSerializer):
    """Saisie par l'agent : le titulaire est un citoyen de sa commune (ou un de ses enfants)."""

    class Meta(CitizenDocumentSerializer.Meta):
        fields = ["user"] + CitizenDocumentSerializer.Meta.fields

    def validate_user(self, value):
        if not self.context["citizens"].filter(pk=value.pk).exists():
            raise serializers.ValidationError("citizen_not_found")
        return value

    def validate_number(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("required")
        return value

    def validate(self, data):
        user = data.get("user") or getattr(self.instance, "user", None)
        dependent = data.get("dependent", getattr(self.instance, "dependent", None))
        if dependent is not None and dependent.guardian_id != user.id:
            raise serializers.ValidationError({"dependent": "not_your_dependent"})
        issue = data.get("issue_date", getattr(self.instance, "issue_date", None))
        expiry = data.get("expiry_date", getattr(self.instance, "expiry_date", None))
        if issue and expiry and issue >= expiry:
            raise serializers.ValidationError({"expiry_date": "expiry_before_issue"})
        if issue and issue > timezone.localdate():
            raise serializers.ValidationError({"issue_date": "issue_in_future"})
        # un seul document de chaque type par titulaire : on corrige l'existant au lieu d'en ajouter un second
        dt = data.get("document_type", getattr(self.instance, "document_type", None))
        same = CitizenDocument.objects.filter(user=user, dependent=dependent, document_type=dt)
        if self.instance is not None:
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError({"document_type": "document_already_registered"})
        return data


class EligibilityRequestSerializer(serializers.Serializer):
    procedure = serializers.PrimaryKeyRelatedField(queryset=Procedure.objects.select_related("document_type"))
    dependent = serializers.PrimaryKeyRelatedField(queryset=Dependent.objects.all(), required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, allow_null=True)
