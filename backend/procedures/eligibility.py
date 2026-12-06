"""Moteur de règles : décide si un demandeur peut réserver une procédure et calcule sa checklist.

Aucune règle réglementaire n'est écrite ici en dur : les valeurs (âge minimal, fenêtre de
renouvellement, pièces exigées et leurs conditions) sont lues en base et modifiables par l'administrateur.
"""
from dataclasses import dataclass, field

from core.exceptions import DomainError
from core.utils import today
from locations.models import Commune

from .models import CitizenDocument, DocumentType, Procedure

REASONS = ("EXPIRATION", "CIVIL_STATUS", "LOSS_THEFT", "DAMAGED", "MINOR_19")
MAJORITY_AGE = 19


@dataclass
class Decision:
    procedure: Procedure
    context: dict
    rules: list = field(default_factory=list)
    duration: int = 15

    def checklist(self):
        return [
            {"id": r.id, "label_ar": r.label_ar, "label_fr": r.label_fr, "label_en": r.label_en, "mandatory": r.mandatory}
            for r in self.rules
        ]


def applicant_documents(user, dependent, document_type=None):
    qs = CitizenDocument.objects.filter(user=user, dependent=dependent)
    if document_type is not None:
        qs = qs.filter(document_type=document_type)
    return qs


def build_context(user, dependent, procedure, reason):
    applicant = dependent or user
    age = applicant.age
    return {
        "age": age,
        "is_minor": age is not None and age < MAJORITY_AGE,
        "has_biometric": applicant_documents(user, dependent).filter(biometric_captured=True).exists(),
        "reason": reason or None,
        "request_type": procedure.request_type,
    }


def allowed_communes(user, document_type):
    if not user.commune_id:
        return Commune.objects.none()
    if document_type.deposit_scope == DocumentType.Scope.WILAYA:
        return Commune.objects.filter(wilaya_id=user.commune.wilaya_id)
    return Commune.objects.filter(pk=user.commune_id)


def check(user, procedure, dependent=None, reason=None, exclude_appointment=None):
    """Lève DomainError avec un code stable si le demandeur n'est pas éligible, sinon renvoie une Decision."""
    from appointments.models import Appointment

    if not procedure.active:
        raise DomainError("procedure_inactive")
    if dependent is not None and dependent.guardian_id != user.id:
        raise DomainError("not_your_dependent", status=403)
    if dependent is not None and not dependent.is_minor:
        raise DomainError("dependent_not_minor")
    if user.commune_id is None:
        raise DomainError("residence_missing")

    dt = procedure.document_type
    applicant = dependent or user
    age = applicant.age
    if age is None:
        raise DomainError("birth_date_missing")
    if age < dt.min_age:
        raise DomainError("below_min_age", min_age=dt.min_age)

    active = Appointment.objects.filter(
        booked_by=user, dependent=dependent, procedure__document_type=dt, status__in=Appointment.ACTIVE
    )
    if exclude_appointment is not None:
        active = active.exclude(pk=exclude_appointment.pk)
    existing_appt = active.first()
    if existing_appt:
        raise DomainError("active_appointment_exists", appointment_code=existing_appt.code, date=str(existing_appt.date))

    # Documents enregistrés par l'administration (agent), jamais déclarés par le citoyen lui-même.
    docs = applicant_documents(user, dependent, dt).order_by("-expiry_date")
    current = docs.first()
    rt = procedure.request_type

    if rt != Procedure.RequestType.PICKUP:
        # Un dossier déjà déposé et pas encore retiré est en cours de traitement : pas de seconde demande.
        pending = Appointment.objects.filter(
            booked_by=user, dependent=dependent, procedure__document_type=dt, status=Appointment.Status.DONE, picked_up=False,
        ).exclude(procedure__request_type=Procedure.RequestType.PICKUP).first()
        if pending is not None:
            raise DomainError("request_in_progress", appointment_code=pending.code)

    if rt == Procedure.RequestType.FIRST:
        reason = None
        if current is not None:
            raise DomainError("document_already_declared")
    elif rt == Procedure.RequestType.RENEWAL:
        if reason not in REASONS:
            raise DomainError("reason_required")
        if reason == "MINOR_19":
            if dt.code != DocumentType.Code.CNIBE or age < MAJORITY_AGE:
                raise DomainError("minor_19_not_applicable")
        # Document connu du système : la fenêtre de renouvellement s'applique. Sinon, l'agent contrôle
        # l'ancien document au guichet (il figure dans la liste des pièces).
        if current is not None and reason == "EXPIRATION" and today() < current.renewal_opens_on:
            raise DomainError("outside_renewal_window", open_date=str(current.renewal_opens_on), expiry_date=str(current.expiry_date))
    elif rt == Procedure.RequestType.PICKUP:
        reason = None
        ready = Appointment.objects.filter(
            booked_by=user, dependent=dependent, procedure__document_type=dt,
            status=Appointment.Status.DONE, document_ready=True, picked_up=False,
        ).exists()
        if not ready:
            raise DomainError("document_not_ready")

    ctx = build_context(user, dependent, procedure, reason)
    rules = [r for r in procedure.rules.all() if r.applies(ctx)]
    # Biométrie déjà captée (CNIBE ou passeport biométrique) : pas de nouvelle capture, créneau plus court.
    duration = procedure.duration_for(ctx["has_biometric"])
    return Decision(procedure=procedure, context=ctx, rules=rules, duration=duration)
