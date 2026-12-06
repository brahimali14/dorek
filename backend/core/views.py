from django.db.models import Q
from rest_framework import mixins, serializers, viewsets
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .audit import audit
from .exceptions import DomainError
from .models import AuditLog, PlatformSettings
from .permissions import IsAdmin, admin_wilaya


class PlatformSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSettings
        exclude = ["id"]


class PlatformSettingsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(PlatformSettingsSerializer(PlatformSettings.get()).data)

    def put(self, request):
        if admin_wilaya(request.user):
            raise DomainError("national_admin_only", status=403)
        s = PlatformSettingsSerializer(PlatformSettings.get(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        obj = s.save()
        audit(request, "settings.update", obj, **{k: v for k, v in s.validated_data.items()})
        return Response(s.data)


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "actor_email", "action", "object_type", "object_id", "ip_address", "details", "created_at"]


class AuditPagination(LimitOffsetPagination):
    default_limit = 50
    max_limit = 200


class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdmin]
    serializer_class = AuditLogSerializer
    pagination_class = AuditPagination

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor")
        w = admin_wilaya(self.request.user)
        if w:  # actions des citoyens, agents et administrateurs de sa wilaya
            qs = qs.filter(Q(actor__commune__wilaya=w) | Q(actor__agent_profile__guichet__commune__wilaya=w) | Q(actor__admin_wilaya=w))
        action = self.request.query_params.get("action")
        if action:
            qs = qs.filter(action__icontains=action)
        actor = self.request.query_params.get("actor")
        if actor:
            qs = qs.filter(actor__email__icontains=actor)
        return qs
