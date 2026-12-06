from django.db.models import Q
from rest_framework import generics
from rest_framework.permissions import AllowAny

from core.permissions import admin_wilaya
from procedures.views import AuditedModelViewSet

from .models import Commune, Guichet, Holiday, Wilaya, WorkingHours
from .serializers import CommuneSerializer, GuichetSerializer, HolidaySerializer, WilayaSerializer, WorkingHoursSerializer


class WilayaListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = WilayaSerializer
    queryset = Wilaya.objects.all()
    pagination_class = None


class CommuneListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CommuneSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Commune.objects.select_related("wilaya")
        wilaya = self.request.query_params.get("wilaya")
        return qs.filter(wilaya_id=wilaya) if wilaya else qs


# Portée d'un administrateur de wilaya : lecture de sa wilaya ; il gère guichets et horaires,
# et met à jour les coordonnées de ses communes. Le découpage territorial et les jours fériés restent nationaux.
class WilayaAdminViewSet(AuditedModelViewSet):
    serializer_class = WilayaSerializer
    audit_name = "wilaya"
    wilaya_field = "id"

    def get_queryset(self):
        w = admin_wilaya(self.request.user)
        return Wilaya.objects.filter(pk=w.pk) if w else Wilaya.objects.all()


class CommuneAdminViewSet(AuditedModelViewSet):
    serializer_class = CommuneSerializer
    audit_name = "commune"
    wilaya_field = "wilaya"
    wilaya_actions = ("update", "partial_update")

    def get_queryset(self):
        return self.scoped(Commune.objects.select_related("wilaya"))


class GuichetAdminViewSet(AuditedModelViewSet):
    serializer_class = GuichetSerializer
    audit_name = "guichet"
    wilaya_field = "commune__wilaya"
    wilaya_actions = ("create", "update", "partial_update", "destroy")

    def get_queryset(self):
        qs = self.scoped(Guichet.objects.select_related("commune").prefetch_related("procedures"))
        commune = self.request.query_params.get("commune")
        return qs.filter(commune_id=commune) if commune else qs


class WorkingHoursAdminViewSet(AuditedModelViewSet):
    serializer_class = WorkingHoursSerializer
    audit_name = "working_hours"
    wilaya_field = "commune__wilaya"
    wilaya_actions = ("create", "update", "partial_update", "destroy")

    def get_queryset(self):
        qs = self.scoped(WorkingHours.objects.select_related("commune"))
        commune = self.request.query_params.get("commune")
        return qs.filter(commune_id=commune) if commune else qs


class HolidayAdminViewSet(AuditedModelViewSet):
    serializer_class = HolidaySerializer
    audit_name = "holiday"

    def get_queryset(self):
        w = admin_wilaya(self.request.user)
        qs = Holiday.objects.all()
        return qs.filter(Q(commune__isnull=True) | Q(commune__wilaya=w)) if w else qs
