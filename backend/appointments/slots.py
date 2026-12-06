"""Calcul des créneaux libres. Les créneaux ne sont pas stockés : ils sont calculés à chaque demande."""
from datetime import date as date_cls
from datetime import datetime, time, timedelta

from django.utils import timezone

from core.models import PlatformSettings
from locations.models import Guichet, Holiday, WorkingHours

from .models import Appointment


def _minutes(t):
    return t.hour * 60 + t.minute


def _time(m):
    return time(m // 60, m % 60)


def opening_ranges(commune, d):
    """Plages d'ouverture du jour : [] si jour férié ou fermé. Un horaire spécial remplace l'horaire normal."""
    if Holiday.is_holiday(commune, d):
        return []
    wd = WorkingHours.weekday_of(d)
    rows = WorkingHours.objects.filter(commune=commune, weekday=wd)
    special = rows.filter(period_start__lte=d, period_end__gte=d)
    chosen = special if special.exists() else rows.filter(period_start__isnull=True)
    return [(_minutes(r.start), _minutes(r.end)) for r in chosen]


def booking_window():
    cfg = PlatformSettings.get()
    today = timezone.localdate()
    return today + timedelta(days=cfg.booking_min_days), today + timedelta(days=cfg.booking_max_days)


def compute_slots(commune, procedure, d, duration, priority_ok=False, exclude_appointment=None):
    """Renvoie [{time: 'HH:MM', free: n, guichets: [ids]}] pour un jour donné."""
    cfg = PlatformSettings.get()
    ranges = opening_ranges(commune, d)
    if not ranges:
        return []
    guichets = list(Guichet.objects.filter(commune=commune, active=True, procedures=procedure))
    if not guichets:
        return []

    busy = {g.id: [] for g in guichets}
    appts = Appointment.objects.filter(guichet__in=guichets, date=d, status__in=Appointment.ACTIVE)
    if exclude_appointment is not None:
        appts = appts.exclude(pk=exclude_appointment.pk)
    for a in appts:
        busy[a.guichet_id].append((_minutes(a.start_time), _minutes(a.end_time)))

    now = timezone.localtime()
    every = cfg.priority_every
    result = {}
    for g in guichets:
        index = 0
        for start, end in ranges:
            t = start
            while t + duration <= end:
                slot_end = t + duration
                is_priority = every > 1 and index % every == every - 1
                index += 1
                starts = timezone.make_aware(datetime.combine(d, _time(t)))
                free = starts > now and not any(t < b_end and slot_end > b_start for b_start, b_end in busy[g.id])
                if free and (not is_priority or priority_ok):
                    entry = result.setdefault(t, {"time": _time(t).strftime("%H:%M"), "free": 0, "guichets": []})
                    entry["free"] += 1
                    entry["guichets"].append(g.id)
                t = slot_end
    return [result[k] for k in sorted(result)]


def days_overview(commune, procedure, duration, priority_ok=False):
    """Nombre de créneaux libres pour chaque jour de la fenêtre de réservation (calendrier)."""
    first, last = booking_window()
    out = []
    d = first
    while d <= last:
        slots = compute_slots(commune, procedure, d, duration, priority_ok)
        out.append({"date": d.isoformat(), "free": sum(s["free"] for s in slots), "open": bool(opening_ranges(commune, d))})
        d += timedelta(days=1)
    return out


def next_open_day(commune):
    first, last = booking_window()
    d = first
    while d <= last:
        if opening_ranges(commune, d):
            return d
        d += timedelta(days=1)
    return None


def least_loaded(guichet_ids, d):
    counts = {gid: 0 for gid in guichet_ids}
    for a in Appointment.objects.filter(guichet_id__in=guichet_ids, date=d).exclude(status=Appointment.Status.CANCELLED):
        counts[a.guichet_id] += 1
    return min(guichet_ids, key=lambda gid: (counts[gid], gid))


def occupancy(commune, d):
    """Taux d'occupation approximatif d'une commune pour un jour (0 à 1), pour l'indicateur d'affluence."""
    ranges = opening_ranges(commune, d)
    total_minutes = sum(e - s for s, e in ranges) * Guichet.objects.filter(commune=commune, active=True).count()
    if not total_minutes:
        return None
    used = sum(
        _minutes(a.end_time) - _minutes(a.start_time)
        for a in Appointment.objects.filter(commune=commune, date=d, status__in=Appointment.ACTIVE)
    )
    return round(min(used / total_minutes, 1), 2)


def parse_date(value):
    try:
        return date_cls.fromisoformat(value)
    except (TypeError, ValueError):
        return None
