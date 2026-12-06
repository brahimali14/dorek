import logging
from collections import defaultdict

from django.conf import settings
from django.core.mail import EmailMessage

from .models import EmailLog, Notification
from .templates_text import TEMPLATES

logger = logging.getLogger("dorek")


def render(template, lang, context):
    lang = lang if lang in ("ar", "fr", "en") else "fr"
    subject, body = TEMPLATES[template][lang]
    ctx = defaultdict(str, context)
    return subject.format_map(ctx), body.format_map(ctx)


def frontend_link(path):
    return settings.FRONTEND_URL.rstrip("/") + path


def send(user, template, context=None, attachments=None, to=None, in_app=True):
    """Envoie un e-mail dans la langue de l'utilisateur, crée la notification interne et trace l'envoi."""
    context = dict(context or {})
    context.setdefault("name", user.get_full_name() or user.email)
    subject, body = render(template, user.language, context)
    recipient = to or user.email

    if in_app:
        Notification.objects.create(user=user, type=template, title=subject, message=body)

    status, error = EmailLog.Status.SENT, ""
    try:
        msg = EmailMessage(subject=subject, body=body, to=[recipient])
        for name, content, mimetype in attachments or []:
            msg.attach(name, content, mimetype)
        msg.send(fail_silently=False)
    except Exception as exc:  # l'échec d'un e-mail ne doit jamais bloquer l'action métier
        status, error = EmailLog.Status.FAILED, str(exc)
        logger.warning("Échec d'envoi de l'e-mail %s à %s : %s", template, recipient, exc)
    EmailLog.objects.create(user=user, to=recipient, template=template, status=status, error=error)
    return status == EmailLog.Status.SENT
