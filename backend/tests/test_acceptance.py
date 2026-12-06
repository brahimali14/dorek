"""Critères d'acceptation du cahier des charges (section 10.3)."""
from datetime import date, datetime, timedelta

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AgentProfile, Dependent, User
from appointments import jobs, slots, tickets
from appointments.models import Appointment
from core.models import AuditLog
from locations.models import Commune, Guichet, Holiday
from procedures.models import CitizenDocument, DocumentType, Procedure


def next_open_day(commune):
    first, last = slots.booking_window()
    d = first
    while d <= last:
        if slots.opening_ranges(commune, d):
            return d
        d += timedelta(days=1)
    raise AssertionError("aucun jour ouvert")


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        self.alger = Commune.objects.get(code="1601")
        self.citizen = User.objects.get(email="citoyen@dorek.dz")
        self.client = APIClient()
        self.client.force_authenticate(self.citizen)

    def proc(self, code, rt):
        return Procedure.objects.get(document_type__code=code, request_type=rt)

    def first_slot(self, proc, d, **params):
        r = self.client.get("/api/availability/", {"procedure": proc.id, "commune": self.alger.id, "date": d.isoformat(), **params})
        self.assertEqual(r.status_code, 200, r.data)
        return r.data["slots"][0]["time"]

    def book(self, proc, d, time, **extra):
        payload = {"procedure": proc.id, "commune": self.alger.id, "date": d.isoformat(), "time": time}
        payload.update(extra)
        return self.client.post("/api/appointments/", payload, format="json")


class BookingTests(Base):
    def test_last_slot_cannot_be_booked_twice(self):
        proc = self.proc("PASSPORT", "FIRST")
        # un seul guichet traite le passeport : le créneau n'a qu'une place
        Guichet.objects.filter(commune=self.alger).exclude(number=1).update(active=False)
        d = next_open_day(self.alger)
        t = self.first_slot(proc, d)
        self.assertEqual(self.book(proc, d, t).status_code, 201)
        other = User.objects.get(email="demo1@dorek.dz")
        other.appointments.all().delete()
        c2 = APIClient()
        c2.force_authenticate(other)
        r = c2.post("/api/appointments/", {"procedure": proc.id, "commune": self.alger.id, "date": d.isoformat(),
                                           "time": t}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data["code"], "slot_unavailable")

    def test_booking_sends_confirmation_with_qr(self):
        proc = self.proc("PASSPORT", "FIRST")
        d = next_open_day(self.alger)
        r = self.book(proc, d, self.first_slot(proc, d))
        self.assertEqual(r.status_code, 201)
        self.assertRegex(r.data["code"], r"^RDV-[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].attachments[0][2], "image/png")

    def test_unverified_email_cannot_book(self):
        self.citizen.email_verified = False
        self.citizen.save()
        proc = self.proc("PASSPORT", "FIRST")
        d = next_open_day(self.alger)
        r = self.book(proc, d, "09:00")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.data["code"], "email_not_verified")

    def test_one_active_appointment_per_document(self):
        proc = self.proc("PASSPORT", "FIRST")
        d = next_open_day(self.alger)
        self.assertEqual(self.book(proc, d, self.first_slot(proc, d)).status_code, 201)
        r = self.client.post("/api/eligibility/", {"procedure": proc.id}, format="json")
        self.assertEqual(r.data["code"], "active_appointment_exists")

    def test_holiday_has_no_slot(self):
        proc = self.proc("PASSPORT", "FIRST")
        d = next_open_day(self.alger)
        Holiday.objects.create(date=d, label_ar="ع", label_fr="Férié", label_en="Holiday")
        r = self.client.get("/api/availability/", {"procedure": proc.id, "commune": self.alger.id, "date": d.isoformat()})
        self.assertEqual(r.data["slots"], [])


class EligibilityTests(Base):
    def test_cnibe_renewal_outside_window_is_refused(self):
        doc = CitizenDocument.objects.get(user=self.citizen, document_type__code="CNIBE")
        doc.expiry_date = timezone.localdate() + timedelta(days=240)  # 8 mois
        doc.save()
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("CNIBE", "RENEWAL").id, "reason": "EXPIRATION"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["code"], "outside_renewal_window")
        self.assertEqual(r.data["params"]["open_date"], str(doc.expiry_date - timedelta(days=90)))

    def test_loss_allows_renewal_any_time(self):
        doc = CitizenDocument.objects.get(user=self.citizen, document_type__code="CNIBE")
        doc.expiry_date = timezone.localdate() + timedelta(days=240)
        doc.save()
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("CNIBE", "RENEWAL").id, "reason": "LOSS_THEFT"}, format="json")
        self.assertEqual(r.status_code, 200)
        labels = [c["label_fr"] for c in r.data["checklist"]]
        self.assertIn("Déclaration de perte ou de vol (police ou gendarmerie)", labels)
        self.assertNotIn("Ancienne carte d'identité", labels)

    def test_passport_first_without_nationality_certificate_when_cnibe_declared(self):
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("PASSPORT", "FIRST").id}, format="json")
        labels = [c["label_fr"] for c in r.data["checklist"]]
        self.assertNotIn("Certificat de nationalité", labels)
        CitizenDocument.objects.filter(user=self.citizen).delete()
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("PASSPORT", "FIRST").id}, format="json")
        self.assertIn("Certificat de nationalité", [c["label_fr"] for c in r.data["checklist"]])

    def test_child_of_12_needs_parental_authorisation(self):
        child = Dependent.objects.get(guardian=self.citizen)
        child.birth_date = timezone.localdate().replace(year=timezone.localdate().year - 12) - timedelta(days=1)
        child.save()
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("PASSPORT", "FIRST").id, "dependent": child.id}, format="json")
        labels = [c["label_fr"] for c in r.data["checklist"]]
        self.assertIn("Autorisation parentale (tuteur légal)", labels)
        self.assertIn("Présence du tuteur légal avec sa pièce d'identité", labels)

    def test_driving_license_minimum_age(self):
        child = Dependent.objects.get(guardian=self.citizen)
        r = self.client.post("/api/eligibility/", {"procedure": self.proc("DRIVING_LICENSE", "FIRST").id, "dependent": child.id}, format="json")
        self.assertEqual(r.data["code"], "below_min_age")


class CounterTests(Base):
    def setUp(self):
        super().setUp()
        self.agent_user = User.objects.get(email="agent1@dorek.dz")
        self.agent = self.agent_user.agent_profile
        self.agent_client = APIClient()
        self.agent_client.force_authenticate(self.agent_user)

    def test_only_agent_adds_children(self):
        child = {"first_name": "Yasmine", "last_name": "Test", "nin": "100000000000000777",
                 "birth_date": (timezone.localdate() - timedelta(days=365 * 6)).isoformat(), "relation": "père"}
        # le citoyen ne peut plus ajouter, modifier ni supprimer un enfant : il les consulte seulement
        self.assertEqual(self.client.post("/api/dependents/", child, format="json").status_code, 405)
        own = Dependent.objects.filter(guardian=self.citizen).first()
        self.assertEqual(self.client.delete(f"/api/dependents/{own.id}/").status_code, 405)
        self.assertEqual(self.client.get("/api/dependents/").status_code, 200)
        # un citoyen n'a pas accès aux outils de l'agent
        self.assertEqual(self.client.get("/api/agent/citizen/", {"nin": self.citizen.nin}).status_code, 403)
        # l'agent retrouve le parent par son NIN et ajoute l'enfant
        r = self.agent_client.get("/api/agent/citizen/", {"nin": self.citizen.nin})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["id"], self.citizen.id)
        r = self.agent_client.post("/api/agent/dependents/", {**child, "guardian": self.citizen.id}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Dependent.objects.filter(guardian=self.citizen, nin=child["nin"]).exists())
        self.assertTrue(AuditLog.objects.filter(action="dependent.create", actor=self.agent_user).exists())
        r = self.agent_client.get("/api/agent/citizen/", {"nin": "999999999999999999"})
        self.assertEqual((r.status_code, r.data["code"]), (404, "citizen_not_found"))
        # un citoyen d'une autre commune (Oran) reste invisible pour un agent d'Alger-Centre
        oran = User.objects.get(email="citoyen2@dorek.dz")
        r = self.agent_client.get("/api/agent/citizen/", {"nin": oran.nin})
        self.assertEqual(r.status_code, 404)
        r = self.agent_client.post("/api/agent/dependents/", {**child, "nin": "100000000000000778", "guardian": oran.id}, format="json")
        self.assertEqual(r.status_code, 404)

    def today_appt(self, minutes_from_now=5, **extra):
        start = timezone.localtime() + timedelta(minutes=minutes_from_now)
        proc = self.proc("PASSPORT", "FIRST")
        defaults = dict(booked_by=User.objects.get(email="demo2@dorek.dz"), procedure=proc, commune=self.alger,
                        guichet=self.agent.guichet, date=start.date(), start_time=start.time().replace(microsecond=0),
                        end_time=(start + timedelta(minutes=20)).time().replace(microsecond=0), code=tickets.generate_code(),
                        checklist=[{"id": 1, "label_fr": "x", "label_ar": "x", "label_en": "x", "mandatory": True}])
        defaults.update(extra)
        Appointment.objects.filter(booked_by=defaults["booked_by"]).delete()
        return Appointment.objects.create(**defaults)

    def verify(self, value):
        return self.agent_client.post("/api/agent/verify/", {"value": value}, format="json")

    def test_qr_checkin_then_reuse_is_rejected(self):
        appt = self.today_appt()
        token = tickets.sign(appt)
        self.assertEqual(self.verify(token).status_code, 200)
        r = self.verify(token)
        self.assertEqual(r.data["code"], "ticket_already_used")

    def test_tampered_qr_is_rejected(self):
        appt = self.today_appt()
        r = self.verify(tickets.sign(appt)[:-3] + "abc")
        self.assertEqual(r.data["code"], "ticket_bad_signature")

    def test_qr_from_other_commune_is_rejected(self):
        oran = Commune.objects.get(code="3101")
        appt = self.today_appt(commune=oran, guichet=Guichet.objects.get(commune=oran, number=1))
        r = self.verify(tickets.sign(appt))
        self.assertEqual(r.data["code"], "ticket_other_commune")

    def test_full_counter_flow_incomplete(self):
        appt = self.today_appt()
        self.verify(appt.code)
        self.assertEqual(self.agent_client.post(f"/api/agent/appointments/{appt.id}/call/").status_code, 200)
        r = self.agent_client.post(f"/api/agent/appointments/{appt.id}/incomplete/", {"missing": [1]}, format="json")
        self.assertEqual(r.data["status"], "INCOMPLETE")
        self.assertEqual(r.data["missing_documents"][0]["id"], 1)

    def test_no_show_then_suspension(self):
        user = User.objects.get(email="demo2@dorek.dz")
        self.today_appt(minutes_from_now=-20)
        jobs.mark_no_shows()
        user.refresh_from_db()
        self.assertEqual(user.appointments.first().status, "NO_SHOW")
        self.assertFalse(user.is_suspended)
        # deuxième absence dans les 60 jours
        old = timezone.localtime() - timedelta(days=3)
        Appointment.objects.create(booked_by=user, procedure=self.proc("CNIBE", "FIRST"), commune=self.alger,
                                   guichet=self.agent.guichet, date=old.date(), start_time=old.time().replace(microsecond=0),
                                   end_time=(old + timedelta(minutes=20)).time().replace(microsecond=0), code=tickets.generate_code())
        jobs.mark_no_shows()
        user.refresh_from_db()
        self.assertTrue(user.is_suspended)


class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_register_requires_consent_and_adult(self):
        c = APIClient()
        commune = Commune.objects.first()
        base = {"email": "new@x.dz", "password": "Tres-Solide-2026", "first_name": "A", "last_name": "B",
                "nin": "123456789012345678", "birth_date": "1990-01-01", "commune": commune.id, "language": "ar"}
        r = c.post("/api/auth/register/", {**base, "consent": False}, format="json")
        self.assertIn("consent", r.data)
        r = c.post("/api/auth/register/", {**base, "consent": True, "birth_date": "2015-01-01"}, format="json")
        self.assertIn("birth_date", r.data)
        r = c.post("/api/auth/register/", {**base, "consent": True}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIn("verify-email?token=", mail.outbox[-1].body)

    def test_email_code_verification(self):
        c = APIClient()
        commune = Commune.objects.first()
        c.post("/api/auth/register/", {"email": "code@x.dz", "password": "Tres-Solide-2026", "first_name": "A", "last_name": "B",
                                       "nin": "123456789012345679", "birth_date": "1990-01-01", "commune": commune.id,
                                       "language": "fr", "consent": True}, format="json")
        import re
        code = re.search(r">>>  (\d{6})  <<<", mail.outbox[-1].body).group(1)
        wrong = "000000" if code != "000000" else "111111"
        r = c.post("/api/auth/verify-email/", {"email": "code@x.dz", "code": wrong}, format="json")
        self.assertEqual(r.data["code"], "code_invalid")
        # avant vérification : pas de jeton, et pas de nouveau code tant que le premier est valable
        sent = len(mail.outbox)
        r = c.post("/api/auth/login/", {"email": "code@x.dz", "password": "Tres-Solide-2026"}, format="json")
        self.assertEqual((r.status_code, r.data["code"]), (403, "email_not_verified"))
        self.assertNotIn("access", r.data)
        self.assertEqual(len(mail.outbox), sent)
        r = c.post("/api/auth/verify-email/", {"email": "CODE@x.dz", "code": code}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.get(email="code@x.dz").email_verified)
        # une fois vérifié, plus jamais de code : connexion directe
        r = c.post("/api/auth/login/", {"email": "code@x.dz", "password": "Tres-Solide-2026"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)

    def test_email_code_attempts_are_limited(self):
        user = User.objects.get(email="demo3@dorek.dz")
        code = user.new_email_code()
        for _ in range(User.CODE_MAX_ATTEMPTS):
            self.assertEqual(user.check_email_code("abcdef"), "invalid")
        self.assertEqual(user.check_email_code(code), "too_many")

    def test_login_returns_role(self):
        c = APIClient()
        r = c.post("/api/auth/login/", {"email": "agent1@dorek.dz", "password": "Agent12345!"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["user"]["role"], "AGENT")
        self.assertEqual(r.data["user"]["agent"]["guichet"], 1)
