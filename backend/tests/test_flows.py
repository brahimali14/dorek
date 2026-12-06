"""Parcours complets, de bout en bout, tels qu'un citoyen, un agent et un administrateur les vivent."""
from datetime import timedelta

from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from appointments import jobs
from appointments.models import Appointment, WaitlistEntry
from procedures.models import CitizenDocument

from .test_acceptance import Base, next_open_day


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


class FlowBase(Base):
    def setUp(self):
        super().setUp()
        self.citizen = User.objects.get(email="demo2@dorek.dz")
        self.client = client_for(self.citizen)
        self.agent_user = User.objects.get(email="agent1@dorek.dz")
        self.agent = self.agent_user.agent_profile
        self.agent_client = client_for(self.agent_user)

    def book_ok(self, proc, **extra):
        d = next_open_day(self.alger)
        r = self.book(proc, d, self.first_slot(proc, d, **{k: v for k, v in extra.items() if k == "reason"}), **extra)
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def bring_to_counter(self, appt_id, minutes=5):
        """Le jour J est arrivé : le rendez-vous a lieu dans quelques minutes au guichet de l'agent."""
        start = timezone.localtime() + timedelta(minutes=minutes)
        a = Appointment.objects.get(pk=appt_id)
        a.date = start.date()
        a.start_time = start.time().replace(microsecond=0, second=31)
        a.end_time = (start + timedelta(minutes=20)).time().replace(microsecond=0)
        a.guichet = self.agent.guichet
        a.save()
        return a

    def serve(self, appt, checked=None):
        """Arrivée, appel, contrôle des pièces par l'agent et clôture."""
        r = self.agent_client.post("/api/agent/verify/", {"value": appt.code}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        r = self.agent_client.post(f"/api/agent/appointments/{appt.id}/call/")
        self.assertEqual(r.data["status"], "IN_SERVICE", r.data)
        ids = [c["id"] for c in appt.checklist] if checked is None else checked
        return self.agent_client.post(f"/api/agent/appointments/{appt.id}/complete/", {"checked": ids}, format="json")

    def eligibility(self, proc, **extra):
        return self.client.post("/api/eligibility/", {"procedure": proc.id, **extra}, format="json")


class FirstRequestToPickupTests(FlowBase):
    def test_full_life_of_a_document(self):
        first = self.proc("CNIBE", "FIRST")

        # 1. Le citoyen voit la liste des pièces à apporter : il ne coche rien
        r = self.eligibility(first)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["checklist"])
        self.assertTrue(all("mandatory" in c for c in r.data["checklist"]))
        appt = self.book_ok(first)
        self.assertEqual(appt["status"], "CONFIRMED")
        self.assertIn(appt["code"], mail.outbox[-1].subject + mail.outbox[-1].body)

        # 2. Pas de second rendez-vous pour le même document
        d = next_open_day(self.alger)
        r = self.book(first, d, "10:00")
        self.assertEqual(r.data["code"], "active_appointment_exists")

        # 3. Au guichet : l'agent contrôle les pièces ; sans les obligatoires, il ne peut pas clôturer
        a = self.bring_to_counter(appt["id"])
        r = self.serve(a, checked=[])
        self.assertEqual(r.data["code"], "mandatory_documents_unchecked")
        r = self.agent_client.post(f"/api/agent/appointments/{a.id}/complete/", {"checked": [c["id"] for c in a.checklist]}, format="json")
        self.assertEqual(r.data["status"], "DONE", r.data)
        a.refresh_from_db()
        self.assertTrue(all(c["verified"] for c in a.checklist))

        # 4. Dossier en cours de traitement : aucune nouvelle demande pour ce document
        self.assertEqual(self.eligibility(first).data["code"], "request_in_progress")
        renewal = self.proc("CNIBE", "RENEWAL")
        self.assertEqual(self.eligibility(renewal, reason="LOSS_THEFT").data["code"], "request_in_progress")
        self.assertEqual(self.eligibility(self.proc("CNIBE", "PICKUP")).data["code"], "document_not_ready")

        # 5. Le document arrive à l'APC : un autre agent de la commune le signale, avec son numéro
        r = self.agent_client.post(f"/api/agent/appointments/{a.id}/ready/", {}, format="json")
        self.assertEqual(r.data["code"], "document_number_required")
        other_counter = client_for(User.objects.get(email="agent2@dorek.dz"))
        r = other_counter.get("/api/agent/appointments/ready-candidates/")
        self.assertIn(a.id, [x["id"] for x in r.data])
        tiaret = client_for(User.objects.get(email="agent.tiaret@dorek.dz"))
        self.assertIn(tiaret.post(f"/api/agent/appointments/{a.id}/ready/", {"number": "X"}, format="json").status_code, (403, 404))
        r = other_counter.post(f"/api/agent/appointments/{a.id}/ready/", {"number": "cn-2026-0042"}, format="json")
        self.assertTrue(r.data["document_ready"], r.data)
        self.assertEqual(r.status_code, 200)
        doc = CitizenDocument.objects.get(user=self.citizen, dependent=None, document_type__code="CNIBE")
        self.assertEqual(doc.number, "CN-2026-0042")
        self.assertEqual(doc.issue_date, timezone.localdate())
        self.assertEqual(doc.expiry_date.year, timezone.localdate().year + 10)
        self.assertEqual(other_counter.post(f"/api/agent/appointments/{a.id}/ready/", {"number": "Y"}, format="json").data["code"],
                         "invalid_transition")

        # 6. Le citoyen voit son document mais ne peut ni l'ajouter ni le modifier
        r = self.client.get("/api/my-documents/")
        self.assertEqual([x["number"] for x in r.data], ["CN-2026-0042"])
        self.assertEqual(self.client.post("/api/my-documents/", {}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/my-documents/{doc.id}/").status_code, 405)

        # 7. Retrait du document
        pickup = self.proc("CNIBE", "PICKUP")
        self.assertEqual(self.eligibility(pickup).status_code, 200)
        p = self.book_ok(pickup)
        p_obj = self.bring_to_counter(p["id"], minutes=6)
        self.assertEqual(self.serve(p_obj).data["status"], "DONE")
        a.refresh_from_db()
        self.assertTrue(a.picked_up)

        # 8. Le document existe désormais : pas de première demande, renouvellement selon les règles
        self.assertEqual(self.eligibility(first).data["code"], "document_already_declared")
        self.assertEqual(self.eligibility(renewal, reason="EXPIRATION").data["code"], "outside_renewal_window")
        r = self.eligibility(renewal, reason="LOSS_THEFT")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.eligibility(pickup).data["code"], "document_not_ready")


class RenewalTests(FlowBase):
    def test_renewal_without_registered_document_is_checked_at_the_counter(self):
        renewal = self.proc("CNIBE", "RENEWAL")
        r = self.eligibility(renewal, reason="EXPIRATION")
        self.assertEqual(r.status_code, 200, r.data)
        labels = " ".join(c["label_fr"].lower() for c in r.data["checklist"])
        self.assertIn("ancienne", labels)  # l'agent contrôlera l'ancien document
        self.assertEqual(self.eligibility(renewal).data["code"], "reason_required")

    def test_agent_registers_an_existing_document_then_window_applies(self):
        expiry = (timezone.localdate() + timedelta(days=800)).isoformat()
        cnibe = self.proc("CNIBE", "FIRST").document_type_id
        payload = {"user": self.citizen.id, "document_type": cnibe, "number": "ab-123", "expiry_date": expiry, "biometric_captured": True}
        r = self.agent_client.post("/api/agent/citizen-documents/", payload, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["number"], "AB-123")
        self.assertEqual(self.agent_client.post("/api/agent/citizen-documents/", payload, format="json").status_code, 400)
        # un agent d'une autre commune ne peut rien enregistrer pour ce citoyen
        tiaret = client_for(User.objects.get(email="agent.tiaret@dorek.dz"))
        self.assertEqual(tiaret.post("/api/agent/citizen-documents/", {**payload, "number": "Z"}, format="json").status_code, 400)
        # dates incohérentes refusées
        bad = {**payload, "document_type": self.proc("PASSPORT", "FIRST").document_type_id,
               "issue_date": expiry, "expiry_date": timezone.localdate().isoformat()}
        self.assertEqual(self.agent_client.post("/api/agent/citizen-documents/", bad, format="json").status_code, 400)
        # le citoyen le voit, et le système applique la fenêtre de renouvellement
        self.assertEqual(len(self.client.get("/api/my-documents/").data), 1)
        r = self.eligibility(self.proc("CNIBE", "RENEWAL"), reason="EXPIRATION")
        self.assertEqual(r.data["code"], "outside_renewal_window")
        # la fiche citoyen de l'agent montre le document
        r = self.agent_client.get("/api/agent/citizen/", {"nin": self.citizen.nin})
        self.assertEqual([d["number"] for d in r.data["documents"]], ["AB-123"])


class CounterTests(FlowBase):
    def test_incomplete_needs_a_missing_mandatory_document(self):
        appt = self.book_ok(self.proc("CNIBE", "FIRST"))
        a = self.bring_to_counter(appt["id"])
        a.checklist = a.checklist + [{"id": 9999, "label_fr": "Photo en plus", "label_ar": "x", "label_en": "x", "mandatory": False}]
        a.save()
        self.agent_client.post("/api/agent/verify/", {"value": a.code}, format="json")
        self.agent_client.post(f"/api/agent/appointments/{a.id}/call/")
        # une pièce facultative manquante ne bloque ni n'empêche la clôture
        r = self.agent_client.post(f"/api/agent/appointments/{a.id}/incomplete/", {"missing": [9999]}, format="json")
        self.assertEqual(r.data["code"], "missing_documents_required")
        mandatory = [c["id"] for c in a.checklist if c["mandatory"]]
        r = self.agent_client.post(f"/api/agent/appointments/{a.id}/incomplete/", {"missing": mandatory[:1]}, format="json")
        self.assertEqual(r.data["status"], "INCOMPLETE", r.data)
        self.assertEqual([m["id"] for m in r.data["missing_documents"]], mandatory[:1])
        # le citoyen peut reprendre rendez-vous
        self.assertEqual(self.eligibility(self.proc("CNIBE", "FIRST")).status_code, 200)

    def test_optional_document_does_not_block_completion(self):
        appt = self.book_ok(self.proc("CNIBE", "FIRST"))
        a = self.bring_to_counter(appt["id"])
        a.checklist = a.checklist + [{"id": 9999, "label_fr": "Photo en plus", "label_ar": "x", "label_en": "x", "mandatory": False}]
        a.save()
        r = self.serve(a, checked=[c["id"] for c in a.checklist if c["mandatory"]])
        self.assertEqual(r.data["status"], "DONE", r.data)

    def test_counter_rules(self):
        appt = self.book_ok(self.proc("CNIBE", "FIRST"))
        # trop tôt (rendez-vous dans 2 h), puis bon moment
        a = self.bring_to_counter(appt["id"], minutes=120)
        self.assertEqual(self.agent_client.post("/api/agent/verify/", {"value": a.code}, format="json").data["code"], "ticket_too_early")
        a = self.bring_to_counter(appt["id"])
        # mauvais guichet
        g2 = client_for(User.objects.get(email="agent2@dorek.dz"))
        self.assertEqual(g2.post("/api/agent/verify/", {"value": a.code}, format="json").data["code"], "ticket_wrong_counter")
        # pas de clôture avant l'appel, pas de double check-in
        self.assertEqual(self.agent_client.post("/api/agent/verify/", {"value": a.code}, format="json").status_code, 200)
        self.assertEqual(self.agent_client.post(f"/api/agent/appointments/{a.id}/complete/", {"checked": []}, format="json").data["code"],
                         "invalid_transition")
        self.assertEqual(self.agent_client.post("/api/agent/verify/", {"value": a.code}, format="json").data["code"], "ticket_already_used")
        # le citoyen ne peut plus annuler une fois arrivé
        self.assertEqual(self.client.post(f"/api/appointments/{a.id}/cancel/").data["code"], "modification_not_allowed")


class CitizenSelfServiceTests(FlowBase):
    def test_reschedule_cancel_and_waitlist(self):
        proc = self.proc("CNIBE", "FIRST")
        appt = self.book_ok(proc)
        d = next_open_day(self.alger)
        # nouveau créneau le même jour
        r = self.client.get(f"/api/appointments/{appt['id']}/reschedule-slots/", {"date": d.isoformat()})
        new_time = next(s["time"] for s in r.data["slots"] if s["time"] != appt["start_time"][:5])
        r = self.client.post(f"/api/appointments/{appt['id']}/reschedule/", {"date": d.isoformat(), "time": new_time}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["start_time"][:5], new_time)
        # date hors fenêtre refusée
        far = (timezone.localdate() + timedelta(days=400)).isoformat()
        self.assertEqual(self.client.get(f"/api/appointments/{appt['id']}/reschedule-slots/", {"date": far}).data["code"], "date_out_of_window")
        # un autre citoyen attend une place ce jour-là ; l'annulation la lui propose
        other = User.objects.get(email="demo3@dorek.dz")
        r = client_for(other).post("/api/waitlist/", {"procedure": proc.id, "commune": self.alger.id, "desired_date": d.isoformat()}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post(f"/api/appointments/{appt['id']}/cancel/")
        self.assertEqual(r.data["status"], "CANCELLED")
        self.assertEqual(WaitlistEntry.objects.get(user=other).status, "NOTIFIED")
        self.assertEqual(self.client.post(f"/api/appointments/{appt['id']}/cancel/").data["code"], "modification_not_allowed")

    def test_rating_only_after_service(self):
        appt = self.book_ok(self.proc("CNIBE", "FIRST"))
        self.assertEqual(self.client.post(f"/api/appointments/{appt['id']}/rate/", {"rating": 5}, format="json").data["code"], "rating_not_allowed")
        a = self.bring_to_counter(appt["id"])
        self.serve(a)
        self.assertEqual(self.client.post(f"/api/appointments/{appt['id']}/rate/", {"rating": 9}, format="json").data["code"], "rating_invalid")
        self.assertEqual(self.client.post(f"/api/appointments/{appt['id']}/rate/", {"rating": 4}, format="json").data["rating"], 4)


class JobsTests(FlowBase):
    def test_reminder_no_show_and_suspension(self):
        Appointment.objects.filter(code__startswith="RDV-DEMO").delete()  # rendez-vous de démonstration du jour
        proc = self.proc("CNIBE", "FIRST")
        appt = self.book_ok(proc)
        a = self.bring_to_counter(appt["id"], minutes=60)
        self.assertEqual(jobs.send_reminders(), 1)
        self.assertEqual(jobs.send_reminders(), 0)  # un seul rappel
        # personne ne vient : absence après la fenêtre de check-in
        a.start_time = (timezone.localtime() - timedelta(minutes=30)).time().replace(microsecond=0)
        a.date = timezone.localdate()
        a.save()
        self.assertEqual(jobs.mark_no_shows(), 1)
        a.refresh_from_db()
        self.assertEqual(a.status, "NO_SHOW")
        self.assertFalse(User.objects.get(pk=self.citizen.pk).is_suspended)
        # seconde absence : suspension
        appt2 = self.book_ok(proc)
        Appointment.objects.filter(pk=appt2["id"]).update(date=timezone.localdate() - timedelta(days=1))
        jobs.mark_no_shows()
        self.assertTrue(User.objects.get(pk=self.citizen.pk).is_suspended)
        self.citizen.refresh_from_db()  # force_authenticate garde l'instance ; en vrai le JWT recharge l'utilisateur
        d = next_open_day(self.alger)
        r = self.book(proc, d, "10:00")
        self.assertEqual((r.status_code, r.data["code"]), (403, "account_suspended"))


class PermissionTests(FlowBase):
    def test_each_role_stays_in_its_space(self):
        admin = client_for(User.objects.get(email="admin@dorek.dz"))
        self.assertEqual(self.client.get("/api/agent/today/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 403)
        self.assertEqual(self.agent_client.get("/api/admin/stats/").status_code, 403)
        self.assertEqual(self.agent_client.get("/api/appointments/").status_code, 403)
        self.assertEqual(admin.get("/api/admin/stats/").status_code, 200)
        self.assertEqual(admin.get("/api/agent/today/").status_code, 403)
        self.assertEqual(APIClient().get(f"/api/display/{self.alger.id}/").status_code, 200)
        self.assertEqual(APIClient().get("/api/appointments/").status_code, 401)
        # un citoyen ne voit pas le rendez-vous d'un autre
        appt = self.book_ok(self.proc("CNIBE", "FIRST"))
        other = client_for(User.objects.get(email="demo3@dorek.dz"))
        self.assertEqual(other.get(f"/api/appointments/{appt['id']}/").status_code, 404)
        self.assertEqual(other.post(f"/api/appointments/{appt['id']}/cancel/").status_code, 404)

    def test_wilaya_admin_only_manages_his_wilaya(self):
        from locations.models import Commune, Guichet

        tiaret_admin = User.objects.get(email="admin.tiaret@dorek.dz")
        c = client_for(tiaret_admin)
        tiaret = Commune.objects.get(code="1401")
        me = c.get("/api/auth/me/").data
        self.assertEqual(me["admin_wilaya"]["id"], tiaret.wilaya_id)
        # lecture limitée à la wilaya
        communes = c.get("/api/admin/communes/").data
        self.assertTrue(communes and all(x["wilaya"] == tiaret.wilaya_id for x in communes))
        self.assertTrue(all(g["commune"] == tiaret.id for g in c.get("/api/admin/guichets/").data))
        self.assertEqual([a["email"] for a in c.get("/api/admin/agents/").data], ["agent.tiaret@dorek.dz"])
        self.assertEqual(len(c.get("/api/admin/wilayas/").data), 1)
        # les rendez-vous d'Alger ne comptent pas dans ses statistiques
        self.book_ok(self.proc("CNIBE", "FIRST"))
        self.assertEqual(c.get("/api/admin/stats/").data["total"], 0)
        # il gère les guichets et les agents de Tiaret…
        r = c.post("/api/admin/guichets/", {"commune": tiaret.id, "number": 9, "procedures": [], "active": True}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        r = c.post("/api/admin/agents/", {"email": "agent2.tiaret@dorek.dz", "first_name": "B", "last_name": "T",
                                          "guichet": r.data["id"], "language": "ar", "active": True}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        # …mais rien ailleurs
        r = c.post("/api/admin/guichets/", {"commune": self.alger.id, "number": 9, "procedures": [], "active": True}, format="json")
        self.assertEqual((r.status_code, r.data["code"]), (403, "outside_admin_wilaya"))
        self.assertFalse(Guichet.objects.filter(commune=self.alger, number=9).exists())
        r = c.post("/api/admin/agents/", {"email": "x@dorek.dz", "first_name": "X", "last_name": "Y",
                                          "guichet": self.agent.guichet_id, "language": "ar", "active": True}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(c.delete(f"/api/admin/agents/{self.agent.id}/").status_code, 404)
        r = c.patch(f"/api/admin/communes/{tiaret.id}/", {"wilaya": self.alger.wilaya_id}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Commune.objects.get(pk=tiaret.pk).wilaya_id, tiaret.wilaya_id)
        # le référentiel national lui est fermé en écriture
        proc = self.proc("CNIBE", "FIRST")
        self.assertEqual(c.get("/api/admin/procedures/").status_code, 200)
        self.assertEqual(c.patch(f"/api/admin/procedures/{proc.id}/", {"duration_minutes": 1}, format="json").data["code"], "national_admin_only")
        self.assertEqual(c.put("/api/admin/settings/", {"cancel_min_hours": 1}, format="json").status_code, 403)
        self.assertEqual(c.delete(f"/api/admin/communes/{tiaret.id}/").status_code, 403)
