from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from appointments import slots
from core.audit import audit
from core.exceptions import DomainError
from core.permissions import IsAdmin, IsAgent, IsCitizen, admin_wilaya
from locations.serializers import CommuneSerializer

from . import eligibility
from .models import CitizenDocument, DocumentType, Procedure, RequirementRule
from .serializers import (
    AgentCitizenDocumentSerializer, CitizenDocumentSerializer, DocumentTypeGuideSerializer, DocumentTypeSerializer, EligibilityRequestSerializer,
    ProcedureSerializer, RuleSerializer,
)


class GuideView(APIView):
    """Guide public : documents, procédures et pièces exigées."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(DocumentTypeGuideSerializer(DocumentType.objects.all(), many=True).data)


class CitizenDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    """Le citoyen consulte ses documents. Il ne les saisit pas : ils sont enregistrés par l'agent
    (document présenté au guichet, ou document produit et arrivé à l'APC)."""
    serializer_class = CitizenDocumentSerializer
    permission_classes = [IsCitizen]

    def get_queryset(self):
        return CitizenDocument.objects.filter(user=self.request.user).select_related("document_type", "dependent")


class AgentCitizenDocumentViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """L'agent enregistre un document existant après l'avoir vu (original présenté au guichet)."""
    permission_classes = [IsAgent]
    serializer_class = AgentCitizenDocumentSerializer

    def get_queryset(self):
        from accounts.views import citizens_of_agent_commune

        return CitizenDocument.objects.filter(user__in=citizens_of_agent_commune(self.request.user)).select_related("document_type")

    def get_serializer_context(self):
        from accounts.views import citizens_of_agent_commune

        return {**super().get_serializer_context(), "citizens": citizens_of_agent_commune(self.request.user)}

    def perform_create(self, serializer):
        doc = serializer.save()
        audit(self.request, "citizen_document.create", doc, citizen=doc.user_id, number=doc.number)

    def perform_update(self, serializer):
        doc = serializer.save(alert_sent=False)
        audit(self.request, "citizen_document.update", doc, citizen=doc.user_id, number=doc.number)

    def perform_destroy(self, doc):
        audit(self.request, "citizen_document.delete", doc, citizen=doc.user_id, number=doc.number)
        doc.delete()


class EligibilityView(APIView):
    permission_classes = [IsCitizen]
    throttle_scope = "booking"

    def post(self, request):
        s = EligibilityRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        from appointments.services import _check_account

        _check_account(user)
        decision = eligibility.check(user, s.validated_data["procedure"], s.validated_data.get("dependent"), s.validated_data.get("reason") or None)
        return Response({"eligible": True, "duration": decision.duration, "checklist": decision.checklist(), "context": decision.context})


class AllowedCommunesView(APIView):
    """Communes où le citoyen peut déposer ce dossier, avec le taux d'occupation du lendemain."""

    permission_classes = [IsCitizen]

    def get(self, request):
        proc = get_object_or_404(Procedure.objects.select_related("document_type"), pk=request.query_params.get("procedure") or 0)
        out = []
        for c in eligibility.allowed_communes(request.user, proc.document_type).select_related("wilaya"):
            data = CommuneSerializer(c).data
            day = slots.next_open_day(c)
            data["occupancy"] = slots.occupancy(c, day) if day else None
            data["occupancy_date"] = day
            data["is_residence"] = c.id == request.user.commune_id
            out.append(data)
        out.sort(key=lambda c: (not c["is_residence"], c["occupancy"] if c["occupancy"] is not None else 2))
        return Response(out)


# ------------------------------------------------------------------ administration
class AuditedModelViewSet(viewsets.ModelViewSet):
    """CRUD d'administration tracé dans le journal d'audit.

    Un administrateur de wilaya lit uniquement sa wilaya (``wilaya_field``) et n'écrit que via ``wilaya_actions`` ;
    le reste (référentiel national : documents, procédures, pièces, wilayas, jours fériés) est réservé au national.
    """

    permission_classes = [IsAdmin]
    audit_name = "object"
    wilaya_field = None      # chemin ORM vers la wilaya, ex. "commune__wilaya" ; "id" pour la wilaya elle-même
    wilaya_actions = ()      # actions d'écriture permises à un administrateur de wilaya

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if admin_wilaya(request.user) and request.method not in SAFE_METHODS and self.action not in self.wilaya_actions:
            raise DomainError("national_admin_only", status=403)

    def scoped(self, qs):
        w = admin_wilaya(self.request.user)
        if w is None or self.wilaya_field is None:
            return qs
        return qs.filter(**{self.wilaya_field: w})

    def _save_in_scope(self, serializer):
        with transaction.atomic():
            obj = serializer.save()
            if admin_wilaya(self.request.user) and not self.scoped(type(obj).objects.filter(pk=obj.pk)).exists():
                raise DomainError("outside_admin_wilaya", status=403)  # annule l'enregistrement
        return obj

    def perform_create(self, serializer):
        obj = self._save_in_scope(serializer)
        audit(self.request, f"{self.audit_name}.create", obj)

    def perform_update(self, serializer):
        obj = self._save_in_scope(serializer)
        audit(self.request, f"{self.audit_name}.update", obj)

    def perform_destroy(self, instance):
        audit(self.request, f"{self.audit_name}.delete", instance)
        instance.delete()


class DocumentTypeAdminViewSet(AuditedModelViewSet):
    queryset = DocumentType.objects.all()
    serializer_class = DocumentTypeSerializer
    audit_name = "document_type"


class ProcedureAdminViewSet(AuditedModelViewSet):
    queryset = Procedure.objects.select_related("document_type")
    serializer_class = ProcedureSerializer
    audit_name = "procedure"


class RuleAdminViewSet(AuditedModelViewSet):
    serializer_class = RuleSerializer
    audit_name = "rule"

    def get_queryset(self):
        qs = RequirementRule.objects.select_related("procedure__document_type")
        proc = self.request.query_params.get("procedure")
        return qs.filter(procedure_id=proc) if proc else qs

    def perform_create(self, serializer):
        obj = serializer.save(last_verified=serializer.validated_data.get("last_verified") or timezone.localdate())
        audit(self.request, "rule.create", obj)
