"""Code unique, jeton QR signé et vérification au guichet."""
import io
import secrets
from datetime import timedelta

import qrcode
from django.core import signing
from django.utils import timezone

from core.exceptions import DomainError
from core.models import PlatformSettings

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0, O, 1, I
SALT = "dorek.ticket"


def generate_code():
    from .models import Appointment

    while True:
        raw = "".join(secrets.choice(ALPHABET) for _ in range(8))
        code = f"RDV-{raw[:4]}-{raw[4:]}"
        if not Appointment.objects.filter(code=code).exists():
            return code


def sign(appointment):
    return signing.dumps({"id": appointment.id, "c": appointment.code}, salt=SALT, compress=True)


def qr_png(appointment):
    img = qrcode.make(sign(appointment), box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def resolve(raw):
    """Retrouve le rendez-vous depuis un jeton QR signé ou un code saisi à la main."""
    from .models import Appointment

    raw = (raw or "").strip()
    if raw.upper().startswith("RDV-"):
        appt = Appointment.objects.filter(code=raw.upper()).select_related("guichet", "procedure").first()
        if appt is None:
            raise DomainError("ticket_not_found", status=404)
        return appt
    try:
        data = signing.loads(raw, salt=SALT)
    except signing.BadSignature:
        raise DomainError("ticket_bad_signature")
    appt = Appointment.objects.filter(pk=data.get("id"), code=data.get("c")).select_related("guichet", "procedure").first()
    if appt is None:
        raise DomainError("ticket_not_found", status=404)
    return appt


def verify(raw, agent_profile, now=None):
    """Contrôles RG-04 et RG-10 : signature, commune, date, statut, fenêtre de check-in."""
    from .models import Appointment

    now = now or timezone.now()
    cfg = PlatformSettings.get()
    appt = resolve(raw)
    if appt.commune_id != agent_profile.guichet.commune_id:
        raise DomainError("ticket_other_commune")
    if appt.date != timezone.localdate(now):
        raise DomainError("ticket_wrong_day", date=str(appt.date))
    if appt.status != Appointment.Status.CONFIRMED:
        raise DomainError("ticket_already_used", status_value=appt.status)
    if appt.guichet_id != agent_profile.guichet_id:
        raise DomainError("ticket_wrong_counter", guichet=appt.guichet.number)
    earliest = appt.starts_at - timedelta(minutes=cfg.checkin_before_minutes)
    latest = appt.starts_at + timedelta(minutes=cfg.checkin_after_minutes)
    if now < earliest:
        raise DomainError("ticket_too_early", opens_at=timezone.localtime(earliest).strftime("%H:%M"))
    if now > latest:
        raise DomainError("ticket_too_late")
    return appt
