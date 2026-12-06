from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Erreur métier : renvoie un code stable que le frontend traduit (ar, fr, en)."""

    def __init__(self, code, status=400, **params):
        super().__init__(code)
        self.code = code
        self.status = status
        self.params = params


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response({"code": exc.code, "params": exc.params}, status=exc.status)
    return drf_exception_handler(exc, context)
