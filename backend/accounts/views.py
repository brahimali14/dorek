import json

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.views import TokenObtainPairView

from core.audit import audit
from core.exceptions import DomainError
from core.permissions import IsAdmin, IsAgent, IsCitizen, admin_wilaya
from notifications import service as notify

from .models import AgentProfile, Dependent, User
from .serializers import (
    AgentAdminSerializer, DependentSerializer, LoginSerializer, MeSerializer, RegisterSerializer, SuspendedUserSerializer,
)

VERIFY_SALT = "dorek.verify-email"


def send_verification(user):
    token = signing.dumps({"uid": user.pk, "email": user.email}, salt=VERIFY_SALT)
    code = user.new_email_code()
    notify.send(user, "verify_email", {
        "code": code, "link": notify.frontend_link(f"/verify-email?token={token}"),
    }, in_app=False)


def password_link(user, path="/reset-password"):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return notify.frontend_link(f"{path}?uid={uid}&token={default_token_generator.make_token(user)}")


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer
    throttle_scope = "auth"

    def perform_create(self, serializer):
        user = serializer.save()
        audit(self.request, "user.register", user, actor=user)
        send_verification(user)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        if request.data.get("code") is not None:  # vérification par code à 6 chiffres
            user = User.objects.filter(email=(request.data.get("email") or "").lower(), is_active=True).first()
            if user is None:
                raise DomainError("code_invalid")
            if user.email_verified:
                return Response({"verified": True})
            result = user.check_email_code(str(request.data.get("code")))
            if result != "ok":
                raise DomainError({"invalid": "code_invalid", "expired": "code_expired", "too_many": "code_too_many"}[result])
            return Response({"verified": True})
        try:
            data = signing.loads(request.data.get("token", ""), salt=VERIFY_SALT, max_age=24 * 3600)
        except signing.SignatureExpired:
            raise DomainError("link_expired")
        except signing.BadSignature:
            raise DomainError("link_invalid")
        user = User.objects.filter(pk=data["uid"], email=data["email"]).first()
        if user is None:
            raise DomainError("link_invalid")
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified"])
        return Response({"verified": True})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        user = User.objects.filter(email=(request.data.get("email") or "").lower(), email_verified=False, is_active=True).first()
        if user:
            send_verification(user)
        return Response({"sent": True})  # même réponse dans tous les cas : pas de fuite d'information


class LoginView(TokenObtainPairView):
    """Un compte non vérifié ne reçoit pas de jeton : le code est demandé une seule fois, avant la première connexion."""
    serializer_class = LoginSerializer
    throttle_scope = "auth"

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0])
        user = serializer.user
        if not user.email_verified:
            if not user.email_code_expires or user.email_code_expires < timezone.now():
                send_verification(user)  # pas de nouveau code tant que le précédent est encore valable
            raise DomainError("email_not_verified", status=403)
        return Response(serializer.validated_data)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        user = User.objects.filter(email=(request.data.get("email") or "").lower(), is_active=True).first()
        if user:
            notify.send(user, "password_reset", {"link": password_link(user)}, in_app=False)
        return Response({"sent": True})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        try:
            uid = force_str(urlsafe_base64_decode(request.data.get("uid", "")))
            user = User.objects.get(pk=uid, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            raise DomainError("link_invalid")
        if not default_token_generator.check_token(user, request.data.get("token", "")):
            raise DomainError("link_invalid")
        password = request.data.get("password", "")
        try:
            validate_password(password, user)
        except DjangoValidationError as exc:
            return Response({"password": list(exc.messages)}, status=400)
        user.set_password(password)
        user.email_verified = True  # le lien prouve l'accès à la boîte e-mail
        user.save()
        audit(request, "user.password_reset", user, actor=user)
        return Response({"reset": True})


class MeView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user

    def perform_destroy(self, user):
        """Suppression du compte (loi 18-07) : anonymisation et annulation des rendez-vous futurs."""
        from appointments.models import Appointment

        with transaction.atomic():
            Appointment.objects.filter(booked_by=user, status=Appointment.Status.CONFIRMED).update(status=Appointment.Status.CANCELLED)
            audit(self.request, "user.delete", user)
            user.anonymize()


class MyDataExportView(APIView):
    """Export des données personnelles du citoyen (JSON)."""

    def get(self, request):
        from appointments.models import Appointment
        from procedures.models import CitizenDocument

        u = request.user
        data = {
            "profile": MeSerializer(u).data,
            "dependents": DependentSerializer(u.dependents.all(), many=True).data,
            "documents": list(CitizenDocument.objects.filter(user=u).values("document_type__code", "number", "issue_date", "expiry_date")),
            "appointments": list(Appointment.objects.filter(booked_by=u).values("code", "date", "start_time", "status", "procedure__document_type__code", "procedure__request_type")),
            "exported_at": timezone.now().isoformat(),
        }
        resp = HttpResponse(json.dumps(data, default=str, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="mes-donnees-dorek.json"'
        return resp


class DependentViewSet(viewsets.ReadOnlyModelViewSet):
    """Le citoyen consulte ses enfants. Il ne les ajoute pas lui-même : l'agent de guichet le fait,
    après avoir contrôlé le livret de famille."""
    serializer_class = DependentSerializer
    permission_classes = [IsCitizen]

    def get_queryset(self):
        return self.request.user.dependents.all()


def citizen_card(user):
    from procedures.models import CitizenDocument
    from procedures.serializers import CitizenDocumentSerializer

    docs = CitizenDocument.objects.filter(user=user).select_related("document_type", "dependent")
    return {
        "id": user.pk, "first_name": user.first_name, "last_name": user.last_name, "nin": user.nin,
        "birth_date": user.birth_date, "dependents": DependentSerializer(user.dependents.order_by("birth_date"), many=True).data,
        "documents": CitizenDocumentSerializer(docs, many=True).data,
    }


def citizens_of_agent_commune(agent):
    """L'agent ne voit que les citoyens de sa commune."""
    return User.objects.filter(role=User.Role.CITIZEN, is_active=True, commune=agent.agent_profile.commune)


class AgentCitizenLookupView(APIView):
    """L'agent retrouve le parent par son NIN pour gérer ses enfants."""
    permission_classes = [IsAgent]

    def get(self, request):
        nin = (request.query_params.get("nin") or "").strip()
        user = citizens_of_agent_commune(request.user).filter(nin=nin).first() if nin else None
        if user is None:
            raise DomainError("citizen_not_found", status=404)
        return Response(citizen_card(user))


class AgentDependentViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Ajout, correction et retrait d'un enfant par l'agent, tracés dans le journal d'audit."""
    permission_classes = [IsAgent]
    serializer_class = DependentSerializer

    def get_queryset(self):
        return Dependent.objects.select_related("guardian").filter(guardian__in=citizens_of_agent_commune(self.request.user))

    def perform_create(self, serializer):
        guardian = citizens_of_agent_commune(self.request.user).filter(pk=self.request.data.get("guardian")).first()
        if guardian is None:
            raise DomainError("citizen_not_found", status=404)
        child = serializer.save(guardian=guardian)
        audit(self.request, "dependent.create", child, guardian=guardian.pk)

    def perform_update(self, serializer):
        child = serializer.save()
        audit(self.request, "dependent.update", child, guardian=child.guardian_id)

    def perform_destroy(self, child):
        audit(self.request, "dependent.delete", child, guardian=child.guardian_id, nin=child.nin)
        child.delete()


class AgentAdminViewSet(viewsets.ModelViewSet):
    """Un administrateur de wilaya ne voit et n'affecte que les agents des guichets de sa wilaya."""

    permission_classes = [IsAdmin]
    serializer_class = AgentAdminSerializer

    def get_queryset(self):
        qs = AgentProfile.objects.select_related("user", "guichet__commune").order_by("guichet__commune__name_fr", "guichet__number")
        w = admin_wilaya(self.request.user)
        return qs.filter(guichet__commune__wilaya=w) if w else qs

    def perform_create(self, serializer):
        profile = serializer.save()
        audit(self.request, "agent.create", profile.user)
        g = profile.guichet
        notify.send(profile.user, "agent_activation", {
            "commune": g.commune.name_fr, "guichet": g.number, "link": password_link(profile.user),
        }, in_app=False)

    def perform_update(self, serializer):
        profile = serializer.save()
        audit(self.request, "agent.update", profile.user, active=profile.active)

    def perform_destroy(self, profile):
        """Désactivation plutôt que suppression : l'historique des actions reste attribuable."""
        profile.active = False
        profile.save(update_fields=["active"])
        profile.user.is_active = False
        profile.user.save(update_fields=["is_active"])
        audit(self.request, "agent.deactivate", profile.user)


class SuspendedUserViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdmin]
    serializer_class = SuspendedUserSerializer

    def get_queryset(self):
        qs = User.objects.filter(suspended_until__gt=timezone.now()).order_by("suspended_until")
        w = admin_wilaya(self.request.user)
        return qs.filter(commune__wilaya=w) if w else qs

    @action(detail=True, methods=["post"])
    def lift(self, request, pk=None):
        user = self.get_object()
        user.lift_suspension()
        audit(request, "user.lift_suspension", user)
        return Response(status=status.HTTP_204_NO_CONTENT)
