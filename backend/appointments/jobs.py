"""Tâches planifiées : rappels, absences, offres de liste d'attente expirées, alertes d'expiration."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from core.models import PlatformSettings
from core.utils import pick_lang
from notifications import service as notify
from procedures.models import CitizenDocument, Procedure

from . import services
from .models import Appointment, WaitlistEntry


def send_reminders():
    cfg = PlatformSettings.get()
    now = timezone.now()
    horizon = now + timedelta(hours=cfg.reminder_hours)
    sent = 0
    qs = Appointment.objects.filter(
        status=Appointment.Status.CONFIRMED, reminder_sent=False,
        date__gte=timezone.localdate(now), date__lte=timezone.localdate(horizon),
    ).select_related("booked_by", "commune", "guichet", "procedure__document_type")
    for appt in qs:
        if now <= appt.starts_at <= horizon:
            services.send_appointment_mail(appt, "reminder")
            appt.reminder_sent = True
            appt.save(update_fields=["reminder_sent"])
            sent += 1
    return sent


def mark_no_shows():
    cfg = PlatformSettings.get()
    limit = timezone.localtime() - timedelta(minutes=cfg.checkin_after_minutes)
    qs = Appointment.objects.filter(status=Appointment.Status.CONFIRMED).filter(
        Q(date__lt=limit.date()) | Q(date=limit.date(), start_time__lt=limit.time())
    )
    count = 0
    for appt in qs.select_related("booked_by", "commune", "guichet", "procedure__document_type"):
        services.mark_no_show(appt)
        count += 1
    return count


def expire_waitlist_offers():
    now = timezone.now()
    count = 0
    for entry in WaitlistEntry.objects.filter(status=WaitlistEntry.Status.NOTIFIED, expires_at__lt=now):
        entry.status = WaitlistEntry.Status.EXPIRED
        entry.save(update_fields=["status"])
        count += 1
        if entry.desired_date > timezone.localdate():
            services.offer_freed_slot(entry.procedure, entry.commune, entry.desired_date)
    return count


def alert_expirations():
    cfg = PlatformSettings.get()
    today = timezone.localdate()
    qs = CitizenDocument.objects.filter(
        alert_sent=False, expiry_date__gte=today, expiry_date__lte=today + timedelta(days=cfg.expiry_alert_days)
    ).select_related("user", "document_type")
    count = 0
    for doc in qs:
        user = doc.user
        if not user.is_active:
            continue
        renewal = Procedure.objects.filter(document_type=doc.document_type, request_type=Procedure.RequestType.RENEWAL).first()
        link = f"/citizen/book?procedure={renewal.id}&reason=EXPIRATION" if renewal else "/citizen/book"
        if doc.dependent_id:
            link += f"&dependent={doc.dependent_id}"
        notify.send(user, "expiry_alert", {
            "document": pick_lang(doc.document_type, "name", user.language),
            "days": doc.days_to_expiry,
            "link": notify.frontend_link(link),
        })
        doc.alert_sent = True
        doc.save(update_fields=["alert_sent"])
        count += 1
    return count


def run_all():
    return {
        "reminders": send_reminders(),
        "no_shows": mark_no_shows(),
        "waitlist_expired": expire_waitlist_offers(),
        "expiry_alerts": alert_expirations(),
    }
