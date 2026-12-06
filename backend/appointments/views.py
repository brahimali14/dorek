from datetime import datetime, timedelta

from django.db.models import Avg, Count, F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Dependent
from core.exceptions import DomainError
from core.models import PlatformSettings
from core.permissions import IsAdmin, IsAgent, IsCitizen, admin_wilaya
from locations.models import Commune
from procedures import eligibility
from procedures.models import Procedure

from . import services, slots, tickets
from .models import Appointment, WaitlistEntry
from .serializers import (
    AgentAppointmentSerializer, AppointmentDetailSerializer, AppointmentSerializer, BookingSerializer, RescheduleSerializer,
    WaitlistSerializer,
)


def _booking_params(request):
    q = request.query_params
    procedure = get_object_or_404(Procedure.objects.select_related("document_type"), pk=q.get("procedure") or 0)
    dependent = get_object_or_404(Dependent, pk=q["dependent"], guardian=request.user) if q.get("dependent") else None
    return procedure, dependent, q.get("reason") or None


def _commune_for(request, procedure):
    commune = get_object_or_404(Commune, pk=request.query_params.get("commune") or 0)
    if not eligibility.allowed_communes(request.user, procedure.document_type).filter(pk=commune.pk).exists():
        raise DomainError("commune_not_allowed")
    return commune


# ------------------------------------------------------------------ citoyen
class AvailabilityView(APIView):
    permission_classes = [IsCitizen]

    def get(self, request):
        procedure, dependent, reason = _booking_params(request)
        decision = eligibility.check(request.user, procedure, dependent, reason)
        commune = _commune_for(request, procedure)
        d = slots.parse_date(request.query_params.get("date"))
        first, last = slots.booking_window()
        if d is None or not (first <= d <= last):
            raise DomainError("date_out_of_window", first=str(first), last=str(last))
        cfg = PlatformSettings.get()
        result = slots.compute_slots(commune, procedure, d, decision.duration, request.user.is_priority(cfg.priority_age))
        return Response({"date": d, "duration": decision.duration, "slots": [{"time": s["time"], "free": s["free"]} for s in result]})


class AvailabilityDaysView(APIView):
    permission_classes = [IsCitizen]

    def get(self, request):
        procedure, dependent, reason = _booking_params(request)
        decision = eligibility.check(request.user, procedure, dependent, reason)
        commune = _commune_for(request, procedure)
        cfg = PlatformSettings.get()
        return Response(slots.days_overview(commune, procedure, decision.duration, request.user.is_priority(cfg.priority_age)))


class CitizenAppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsCitizen]

    def get_queryset(self):
        qs = Appointment.objects.filter(booked_by=self.request.user).select_related(
            "procedure__document_type", "commune__wilaya", "guichet", "dependent"
        )
        scope = self.request.query_params.get("scope")
        if scope == "upcoming":
            qs = qs.filter(status__in=Appointment.ACTIVE)
        elif scope == "past":
            qs = qs.exclude(status__in=Appointment.ACTIVE).order_by("-date", "-start_time")
        return qs

    def get_serializer_class(self):
        return AppointmentDetailSerializer if self.action == "retrieve" else AppointmentSerializer

    def get_throttles(self):
        self.throttle_scope = "booking" if self.action in ("create", "reschedule") else None
        return super().get_throttles() if self.throttle_scope else []

    def create(self, request):
        s = BookingSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        dep = v.get("dependent")
        if dep is not None and dep.guardian_id != request.user.id:
            raise DomainError("not_your_dependent", status=403)
        appt = services.book(request, request.user, v["procedure"], v["commune"], v["date"], v["time"], dep, v.get("reason") or None)
        return Response(AppointmentDetailSerializer(appt).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appt = services.cancel(request, self.get_object())
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        s = RescheduleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        appt = services.reschedule(request, self.get_object(), s.validated_data["date"], s.validated_data["time"])
        return Response(AppointmentDetailSerializer(appt).data)

    @action(detail=True, methods=["get"], url_path="reschedule-slots")
    def reschedule_slots(self, request, pk=None):
        appt = self.get_object()
        d = slots.parse_date(request.query_params.get("date"))
        first, last = slots.booking_window()
        if d is None or not (first <= d <= last):
            raise DomainError("date_out_of_window", first=str(first), last=str(last))
        decision = eligibility.check(request.user, appt.procedure, appt.dependent, appt.renewal_reason or None, exclude_appointment=appt)
        cfg = PlatformSettings.get()
        result = slots.compute_slots(appt.commune, appt.procedure, d, decision.duration,
                                     request.user.is_priority(cfg.priority_age), exclude_appointment=appt)
        return Response({"date": d, "slots": [{"time": s["time"], "free": s["free"]} for s in result]})

    @action(detail=True, methods=["post"])
    def rate(self, request, pk=None):
        appt = self.get_object()
        try:
            rating = int(request.data.get("rating"))
        except (TypeError, ValueError):
            rating = 0
        if appt.status != Appointment.Status.DONE:
            raise DomainError("rating_not_allowed")
        if not 1 <= rating <= 5:
            raise DomainError("rating_invalid")
        appt.rating = rating
        appt.save(update_fields=["rating"])
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=["get"])
    def queue(self, request, pk=None):
        appt = self.get_object()
        pos = appt.queue_position()
        return Response({"status": appt.status, "position": pos,
                         "estimated_minutes": None if pos is None else pos * appt.procedure.duration_minutes})

    @action(detail=True, methods=["get"])
    def qr(self, request, pk=None):
        appt = self.get_object()
        return HttpResponse(tickets.qr_png(appt), content_type="image/png")

    @action(detail=True, methods=["get"])
    def ics(self, request, pk=None):
        a = self.get_object()
        fmt = "%Y%m%dT%H%M%S"
        start = timezone.localtime(a.starts_at)
        end = start + timedelta(minutes=(datetime.combine(a.date, a.end_time) - datetime.combine(a.date, a.start_time)).seconds // 60)
        body = "\r\n".join([
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Dorek//RDV//FR", "BEGIN:VEVENT",
            f"UID:{a.code}@dorek", f"DTSTAMP:{timezone.now().strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;TZID=Africa/Algiers:{start.strftime(fmt)}", f"DTEND;TZID=Africa/Algiers:{end.strftime(fmt)}",
            f"SUMMARY:Dorek {a.code} – {a.procedure.document_type.name_fr}",
            f"LOCATION:{a.commune.name_fr} – guichet {a.guichet.number}, {a.commune.address}",
            "END:VEVENT", "END:VCALENDAR", "",
        ])
        resp = HttpResponse(body, content_type="text/calendar; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{a.code}.ics"'
        return resp


class WaitlistViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsCitizen]
    serializer_class = WaitlistSerializer

    def get_queryset(self):
        return WaitlistEntry.objects.filter(user=self.request.user).select_related("procedure__document_type", "commune__wilaya")

    def create(self, request):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        dep = v.get("dependent")
        if dep is not None and dep.guardian_id != request.user.id:
            raise DomainError("not_your_dependent", status=403)
        entry = services.join_waitlist(request.user, v["procedure"], v["commune"], v["desired_date"], dep, v.get("renewal_reason") or None)
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, entry):
        entry.status = WaitlistEntry.Status.WITHDRAWN
        entry.save(update_fields=["status"])


# ------------------------------------------------------------------ agent
class AgentTodayView(APIView):
    permission_classes = [IsAgent]

    def get(self, request):
        agent = request.user.agent_profile
        qs = Appointment.objects.filter(guichet=agent.guichet, date=timezone.localdate()).select_related(
            "procedure__document_type", "commune__wilaya", "guichet", "dependent", "booked_by"
        )
        counts = {k: 0 for k in Appointment.Status.values}
        for a in qs:
            counts[a.status] += 1
        return Response({"guichet": agent.guichet.number, "commune": agent.guichet.commune.name_fr,
                         "counts": counts, "appointments": AgentAppointmentSerializer(qs, many=True).data})


class AgentVerifyView(APIView):
    permission_classes = [IsAgent]
    throttle_scope = "verify"

    def post(self, request):
        appt = services.check_in(request, request.user.agent_profile, request.data.get("value", ""))
        return Response(AgentAppointmentSerializer(appt).data)


class AgentAppointmentViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAgent]
    serializer_class = AgentAppointmentSerializer

    def get_queryset(self):
        agent = self.request.user.agent_profile
        return Appointment.objects.filter(commune=agent.guichet.commune).select_related(
            "procedure__document_type", "commune__wilaya", "guichet", "dependent", "booked_by"
        )

    @action(detail=False, methods=["get"], url_path="ready-candidates")
    def ready_candidates(self, request):
        # dossiers déposés dans la commune (tous guichets) dont le document n'est pas encore arrivé
        qs = self.get_queryset().filter(status=Appointment.Status.DONE, document_ready=False).exclude(
            procedure__request_type=Procedure.RequestType.PICKUP
        ).order_by("-closed_at")[:100]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def call(self, request, pk=None):
        return Response(self.get_serializer(services.call(request, request.user.agent_profile, self.get_object())).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        appt = services.complete(request, request.user.agent_profile, self.get_object(), request.data.get("note", ""),
                                 request.data.get("checked", []))
        return Response(self.get_serializer(appt).data)

    @action(detail=True, methods=["post"])
    def incomplete(self, request, pk=None):
        appt = services.incomplete(request, request.user.agent_profile, self.get_object(),
                                   request.data.get("missing", []), request.data.get("note", ""))
        return Response(self.get_serializer(appt).data)

    @action(detail=True, methods=["post"])
    def ready(self, request, pk=None):
        appt = services.mark_ready(request, request.user.agent_profile, self.get_object(), request.data.get("number", ""))
        return Response(self.get_serializer(appt).data)


# ------------------------------------------------------------------ écran de salle (public)
class DisplayView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, commune_id):
        commune = get_object_or_404(Commune, pk=commune_id)
        today = timezone.localdate()
        qs = Appointment.objects.filter(commune=commune, date=today).select_related("guichet")
        serving = [
            {"guichet": a.guichet.number, "code": a.code, "called_at": a.called_at}
            for a in qs.filter(status=Appointment.Status.IN_SERVICE).order_by("-called_at")
        ]
        waiting = qs.filter(status=Appointment.Status.CHECKED_IN).count()
        return Response({"commune": {"id": commune.id, "name_ar": commune.name_ar, "name_fr": commune.name_fr, "name_en": commune.name_en},
                         "serving": serving, "waiting": waiting, "now": timezone.localtime()})


# ------------------------------------------------------------------ administration : statistiques
class StatsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        today = timezone.localdate()
        q = request.query_params
        start = slots.parse_date(q.get("from")) or today - timedelta(days=30)
        end = slots.parse_date(q.get("to")) or today + timedelta(days=30)
        qs = Appointment.objects.filter(date__range=(start, end))
        waitlist = WaitlistEntry.objects.filter(status=WaitlistEntry.Status.WAITING)
        w = admin_wilaya(request.user)
        if w:  # administrateur de wilaya : uniquement ses communes
            qs = qs.filter(commune__wilaya=w)
            waitlist = waitlist.filter(commune__wilaya=w)
        if q.get("commune"):
            qs = qs.filter(commune_id=q["commune"])

        by_status = dict(qs.values_list("status").annotate(n=Count("id")))
        past = qs.filter(date__lte=today)
        closed = past.filter(status__in=[Appointment.Status.DONE, Appointment.Status.INCOMPLETE, Appointment.Status.NO_SHOW]).count()
        no_show = by_status.get(Appointment.Status.NO_SHOW, 0)
        waits = qs.filter(called_at__isnull=False, checked_in_at__isnull=False).annotate(w=F("called_at") - F("checked_in_at"))
        services_ = qs.filter(called_at__isnull=False, closed_at__isnull=False).annotate(s=F("closed_at") - F("called_at"))
        avg_wait = waits.aggregate(v=Avg("w"))["v"]
        avg_service = services_.aggregate(v=Avg("s"))["v"]

        per_day = list(qs.values("date").annotate(
            total=Count("id"),
            done=Count("id", filter=Q(status=Appointment.Status.DONE)),
            no_show=Count("id", filter=Q(status=Appointment.Status.NO_SHOW)),
        ).order_by("date"))
        per_procedure = list(qs.values("procedure__document_type__code", "procedure__request_type").annotate(total=Count("id")).order_by("-total"))
        per_commune = list(qs.values("commune__id", "commune__name_fr", "commune__name_ar", "commune__name_en").annotate(total=Count("id")).order_by("-total")[:10])

        return Response({
            "from": start, "to": end,
            "total": qs.count(),
            "by_status": by_status,
            "no_show_rate": round(no_show / closed, 3) if closed else None,
            "avg_wait_minutes": round(avg_wait.total_seconds() / 60, 1) if avg_wait else None,
            "avg_service_minutes": round(avg_service.total_seconds() / 60, 1) if avg_service else None,
            "avg_rating": qs.filter(rating__isnull=False).aggregate(v=Avg("rating"))["v"],
            "ratings_count": qs.filter(rating__isnull=False).count(),
            "per_day": per_day,
            "per_procedure": per_procedure,
            "per_commune": per_commune,
            "waitlist_waiting": waitlist.count(),
        })
