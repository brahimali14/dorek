from .models import AuditLog


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    return (forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")) or None


def audit(request, action, obj=None, actor=None, **details):
    """Trace une action sensible dans le journal d'audit."""
    user = actor or (request.user if request is not None and request.user.is_authenticated else None)
    return AuditLog.objects.create(
        actor=user,
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        ip_address=client_ip(request),
        details=details,
    )
