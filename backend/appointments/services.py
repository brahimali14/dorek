"""Services métier des rendez-vous : réservation, annulation, déplacement, liste d'attente, guichet."""
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.audit import audit
from core.exceptions import DomainError
from core.models import PlatformSettings
from core.utils import pick_lang
from notifications import service as notify
from procedures import eligibility
from procedures.models import Procedure

from . import slots, tickets
from .models import Appointment, WaitlistEntry


# ---------------------------------------------------------------- contexte des e-mails
def mail_context(appt, lang):
    checklist = appt.checklist or []
    return {
        "code": appt.code,
        "date": appt.date.strftime("%d/%m/%Y"),
        "time": appt.start_time.strftime("%H:%M"),
        "commune": pick_lang(appt.commune, "name", lang),
        "address": appt.commune.address,
        "guichet": appt.guichet.number,
        "document": pick_lang(appt.procedure.document_type, "name", lang),
        "missing": "\n".join(f"- {item.get('label_' + lang) or item.get('label_fr')}" for item in checklist),
        "link": notify.frontend_link(f"/citizen/appointments/{appt.id}"),
    }


def send_appointment_mail(appt, template, attach_qr=False, **extra):
    user = appt.booked_by
    ctx = mail_context(appt, user.language)
    ctx.update(extra)
    attachments = [(f"{appt.code}.png", tickets.qr_png(appt), "image/png")] if attach_qr else None
    notify.send(user, template, ctx, attachments=attachments)


# ---------------------------------------------------------------- réservation
def _check_account(user):
    if not user.email_verified:
        raise DomainError("email_not_verified", status=403)
    if user.is_suspended:
        raise DomainError("account_suspended", status=403, until=timezone.localtime(user.suspended_until).strftime("%Y-%m-%d"))


def _check_date_and_commune(user, procedure, commune, d):
    first, last = slots.booking_window()
    if d is None or not (first <= d <= last):
        raise DomainError("date_out_of_window", first=str(first), last=str(last))
    if not eligibility.allowed_communes(user, procedure.document_type).filter(pk=commune.pk).exists():
        raise DomainError("commune_not_allowed")


def book(request, user, procedure, commune, d, time_str, dependent=None, reason=None):
    """Le citoyen ne coche rien : la liste des pièces lui est seulement indiquée. L'agent les contrôle au guichet."""
    _check_account(user)
    cfg = PlatformSettings.get()
    try:
        with transaction.atomic():
            decision = eligibility.check(user, procedure, dependent, reason)
            _check_date_and_commune(user, procedure, commune, d)
            available = slots.compute_slots(commune, procedure, d, decision.duration, user.is_priority(cfg.priority_age))
            slot = next((s for s in available if s["time"] == time_str), None)
            if slot is None:
                raise DomainError("slot_unavailable", status=409)
            start = datetime.strptime(time_str, "%H:%M")
            appt = Appointment.objects.create(
                booked_by=user,
                dependent=dependent,
                procedure=procedure,
                renewal_reason=decision.context["reason"] or "",
                commune=commune,
                guichet_id=slots.least_loaded(slot["guichets"], d),
                date=d,
                start_time=start.time(),
                end_time=(start + timedelta(minutes=decision.duration)).time(),
                code=tickets.generate_code(),
                checklist=decision.checklist(),
                priority=user.is_priority(cfg.priority_age),
            )
            WaitlistEntry.objects.filter(
                user=user, dependent=dependent, procedure=procedure, commune=commune,
                status__in=[WaitlistEntry.Status.WAITING, WaitlistEntry.Status.NOTIFIED],
            ).update(status=WaitlistEntry.Status.SERVED)
    except IntegrityError:
        raise DomainError("slot_unavailable", status=409)
    audit(request, "appointment.book", appt, code=appt.code)
    send_appointment_mail(appt, "booking_confirmed", attach_qr=True)
    return appt


def cancel(request, appt):
    cfg = PlatformSettings.get()
    if not appt.can_be_modified(cfg.cancel_min_hours):
        raise DomainError("modification_not_allowed", hours=cfg.cancel_min_hours)
    appt.status = Appointment.Status.CANCELLED
    appt.save(update_fields=["status"])
    audit(request, "appointment.cancel", appt)
    send_appointment_mail(appt, "cancelled")
    offer_freed_slot(appt.procedure, appt.commune, appt.date)
    return appt


def reschedule(request, appt, d, time_str):
    cfg = PlatformSettings.get()
    user = appt.booked_by
    _check_account(user)
    if not appt.can_be_modified(cfg.cancel_min_hours):
        raise DomainError("modification_not_allowed", hours=cfg.cancel_min_hours)
    old_date = appt.date
    try:
        with transaction.atomic():
            decision = eligibility.check(user, appt.procedure, appt.dependent, appt.renewal_reason or None, exclude_appointment=appt)
            _check_date_and_commune(user, appt.procedure, appt.commune, d)
            available = slots.compute_slots(
                appt.commune, appt.procedure, d, decision.duration, user.is_priority(cfg.priority_age), exclude_appointment=appt
            )
            slot = next((s for s in available if s["time"] == time_str), None)
            if slot is None:
                raise DomainError("slot_unavailable", status=409)
            start = datetime.strptime(time_str, "%H:%M")
            appt.date = d
            appt.start_time = start.time()
            appt.end_time = (start + timedelta(minutes=decision.duration)).time()
            appt.guichet_id = appt.guichet_id if appt.guichet_id in slot["guichets"] else slots.least_loaded(slot["guichets"], d)
            appt.reminder_sent = False
            appt.save()
    except IntegrityError:
        raise DomainError("slot_unavailable", status=409)
    audit(request, "appointment.reschedule", appt, old_date=str(old_date))
    send_appointment_mail(appt, "rescheduled", attach_qr=True)
    offer_freed_slot(appt.procedure, appt.commune, old_date)
    return appt


# ---------------------------------------------------------------- liste d'attente
def offer_freed_slot(procedure, commune, d):
    """Propose le créneau libéré au premier inscrit (même procédure, commune et date)."""
    cfg = PlatformSettings.get()
    entry = (
        WaitlistEntry.objects.filter(procedure=procedure, commune=commune, desired_date=d, status=WaitlistEntry.Status.WAITING)
        .order_by("created_at")
        .first()
    )
    if entry is None:
        return None
    entry.status = WaitlistEntry.Status.NOTIFIED
    entry.notified_at = timezone.now()
    entry.expires_at = timezone.now() + timedelta(hours=cfg.waitlist_offer_hours)
    entry.save()
    lang = entry.user.language
    link = f"/citizen/book?procedure={procedure.id}&commune={commune.id}&date={d.isoformat()}"
    if entry.dependent_id:
        link += f"&dependent={entry.dependent_id}"
    if entry.renewal_reason:
        link += f"&reason={entry.renewal_reason}"
    notify.send(entry.user, "waitlist_offer", {
        "date": d.strftime("%d/%m/%Y"),
        "commune": pick_lang(commune, "name", lang),
        "document": pick_lang(procedure.document_type, "name", lang),
        "link": notify.frontend_link(link),
    })
    return entry


def join_waitlist(user, procedure, commune, d, dependent=None, reason=None):
    _check_account(user)
    eligibility.check(user, procedure, dependent, reason)
    _check_date_and_commune(user, procedure, commune, d)
    entry, _ = WaitlistEntry.objects.get_or_create(
        user=user, dependent=dependent, procedure=procedure, commune=commune, desired_date=d,
        status=WaitlistEntry.Status.WAITING, defaults={"renewal_reason": reason or ""},
    )
    return entry


# ---------------------------------------------------------------- guichet
def _ensure_agent_scope(agent, appt):
    """L'agent ne traite (appel, clôture) que les rendez-vous de son guichet."""
    if appt.commune_id != agent.guichet.commune_id:
        raise DomainError("ticket_other_commune", status=403)
    if appt.guichet_id != agent.guichet_id:
        raise DomainError("ticket_wrong_counter", status=403, guichet=appt.guichet.number)


def check_in(request, agent, raw):
    appt = tickets.verify(raw, agent)
    appt.status = Appointment.Status.CHECKED_IN
    appt.checked_in_at = timezone.now()
    appt.served_by = agent
    appt.save(update_fields=["status", "checked_in_at", "served_by"])
    audit(request, "appointment.checkin", appt)
    return appt


def call(request, agent, appt):
    _ensure_agent_scope(agent, appt)
    if appt.status != Appointment.Status.CHECKED_IN:
        raise DomainError("invalid_transition", status_value=appt.status)
    # un seul rendez-vous « en service » à la fois par guichet
    busy = Appointment.objects.filter(guichet=agent.guichet, date=appt.date, status=Appointment.Status.IN_SERVICE)
    if busy.exclude(pk=appt.pk).exists():
        raise DomainError("counter_busy", status=409)
    appt.status = Appointment.Status.IN_SERVICE
    appt.called_at = timezone.now()
    appt.served_by = agent
    appt.save(update_fields=["status", "called_at", "served_by"])
    audit(request, "appointment.call", appt)
    return appt


def _verified_checklist(appt, checked_ids):
    """Copie de la checklist avec, pour chaque pièce, ce que l'agent a constaté au guichet."""
    checked = set(checked_ids or [])
    return [{**item, "verified": item.get("id") in checked} for item in appt.checklist]


def _missing_mandatory(appt, checked_ids):
    checked = set(checked_ids or [])
    return [item for item in appt.checklist if item.get("mandatory", True) and item.get("id") not in checked]


def complete(request, agent, appt, note="", checked_ids=None):
    """Dossier accepté : seulement si l'agent a contrôlé toutes les pièces obligatoires."""
    _ensure_agent_scope(agent, appt)
    if appt.status != Appointment.Status.IN_SERVICE:
        raise DomainError("invalid_transition", status_value=appt.status)
    if _missing_mandatory(appt, checked_ids):
        raise DomainError("mandatory_documents_unchecked")
    appt.status = Appointment.Status.DONE
    appt.closed_at = timezone.now()
    appt.agent_note = note
    appt.checklist = _verified_checklist(appt, checked_ids)
    appt.save(update_fields=["status", "closed_at", "agent_note", "checklist"])
    if appt.procedure.request_type == Procedure.RequestType.PICKUP:
        Appointment.objects.filter(
            booked_by=appt.booked_by, dependent=appt.dependent, procedure__document_type=appt.procedure.document_type,
            status=Appointment.Status.DONE, document_ready=True, picked_up=False,
        ).exclude(pk=appt.pk).update(picked_up=True)
    audit(request, "appointment.complete", appt)
    send_appointment_mail(appt, "done", link=notify.frontend_link(f"/citizen/appointments/{appt.id}"))
    return appt


def incomplete(request, agent, appt, missing_ids, note=""):
    _ensure_agent_scope(agent, appt)
    if appt.status != Appointment.Status.IN_SERVICE:
        raise DomainError("invalid_transition", status_value=appt.status)
    # seule une pièce obligatoire manquante justifie de refuser le dossier
    missing = [item for item in appt.checklist if item.get("id") in set(missing_ids or []) and item.get("mandatory", True)]
    if not missing:
        raise DomainError("missing_documents_required")
    missing_set = {m["id"] for m in missing}
    appt.status = Appointment.Status.INCOMPLETE
    appt.closed_at = timezone.now()
    appt.missing_documents = missing
    appt.agent_note = note
    appt.checklist = _verified_checklist(appt, [i.get("id") for i in appt.checklist if i.get("id") not in missing_set])
    appt.save(update_fields=["status", "closed_at", "missing_documents", "agent_note", "checklist"])
    audit(request, "appointment.incomplete", appt, missing=[m["id"] for m in missing])
    lang = appt.booked_by.language
    send_appointment_mail(
        appt, "incomplete",
        missing="\n".join(f"- {m.get('label_' + lang) or m.get('label_fr')}" for m in missing),
        link=notify.frontend_link("/citizen/book"),
    )
    return appt


def _add_years(d, years):
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 février
        return d.replace(year=d.year + years, day=28)


def record_issued_document(appt, number):
    """Le document produit est enregistré au nom du demandeur : il remplace l'ancien du même type."""
    from procedures.models import CitizenDocument

    dt = appt.procedure.document_type
    applicant = appt.applicant
    issued = timezone.localdate()
    years = dt.validity_minor_years if applicant.is_minor else dt.validity_adult_years
    CitizenDocument.objects.filter(user=appt.booked_by, dependent=appt.dependent, document_type=dt).delete()
    return CitizenDocument.objects.create(
        user=appt.booked_by, dependent=appt.dependent, document_type=dt, number=number,
        issue_date=issued, expiry_date=_add_years(issued, years), biometric_captured=True,
    )


def mark_ready(request, agent, appt, number=""):
    """Le document est arrivé à l'APC : n'importe quel agent de la commune le signale, avec son numéro."""
    if appt.commune_id != agent.guichet.commune_id:
        raise DomainError("ticket_other_commune", status=403)
    if appt.status != Appointment.Status.DONE or appt.document_ready or appt.procedure.request_type == Procedure.RequestType.PICKUP:
        raise DomainError("invalid_transition", status_value=appt.status)
    number = (number or "").strip().upper()
    if not number:
        raise DomainError("document_number_required")
    appt.document_ready = True
    appt.save(update_fields=["document_ready"])
    doc = record_issued_document(appt, number)
    audit(request, "appointment.document_ready", appt, number=number, expiry=str(doc.expiry_date))
    pickup = Procedure.objects.filter(document_type=appt.procedure.document_type, request_type=Procedure.RequestType.PICKUP).first()
    link = f"/citizen/book?procedure={pickup.id}" if pickup else "/citizen/book"
    if appt.dependent_id:
        link += f"&dependent={appt.dependent_id}"
    send_appointment_mail(appt, "document_ready", link=notify.frontend_link(link))
    return appt


# ---------------------------------------------------------------- tâches planifiées
def mark_no_show(appt):
    cfg = PlatformSettings.get()
    appt.status = Appointment.Status.NO_SHOW
    appt.save(update_fields=["status"])
    audit(None, "appointment.no_show", appt)
    user = appt.booked_by
    if user.no_show_count(cfg.no_show_window_days) >= cfg.no_show_limit:
        user.suspend(cfg.suspension_days)
        audit(None, "user.suspend", user)
        notify.send(user, "suspended", {"until": timezone.localtime(user.suspended_until).strftime("%d/%m/%Y")})
    else:
        send_appointment_mail(appt, "no_show_warning")
