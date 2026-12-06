"""Données de démonstration : les 69 wilayas avec leur chef-lieu (3 communes pour Alger, Oran,
Constantine et Blida), guichets, horaires, jours fériés,
les 3 documents biométriques avec leurs règles de pièces, et des comptes de test.

Les règles marquées « à confirmer » viennent de sources secondaires : à valider auprès du
ministère de l'Intérieur avant toute mise en service.
"""
from datetime import date, datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import AgentProfile, Dependent, User
from appointments import tickets
from appointments.models import Appointment
from core.models import PlatformSettings
from locations.data import WILAYAS as ALL_WILAYAS
from locations.defaults import ensure_defaults
from locations.models import Commune, Guichet, Holiday, Wilaya, WorkingHours
from procedures.models import CitizenDocument, DocumentType, Procedure, RequirementRule

TO_CONFIRM = "À confirmer (source secondaire)"

WILAYAS = [
    ("16", "الجزائر", "Alger", "Algiers", [
        ("الجزائر الوسطى", "Alger-Centre", "Algiers Centre", "2 boulevard Zighout Youcef, Alger-Centre"),
        ("باب الوادي", "Bab El Oued", "Bab El Oued", "Place des Trois Horloges, Bab El Oued"),
        ("حسين داي", "Hussein Dey", "Hussein Dey", "Rue Tripoli, Hussein Dey"),
    ]),
    ("31", "وهران", "Oran", "Oran", [
        ("وهران", "Oran", "Oran", "Place du 1er Novembre, Oran"),
        ("بئر الجير", "Bir El Djir", "Bir El Djir", "Centre-ville, Bir El Djir"),
        ("السانية", "Es Senia", "Es Senia", "Centre-ville, Es Senia"),
    ]),
    ("25", "قسنطينة", "Constantine", "Constantine", [
        ("قسنطينة", "Constantine", "Constantine", "Place du 1er Novembre, Constantine"),
        ("الخروب", "El Khroub", "El Khroub", "Centre-ville, El Khroub"),
        ("حامة بوزيان", "Hamma Bouziane", "Hamma Bouziane", "Centre-ville, Hamma Bouziane"),
    ]),
    ("09", "البليدة", "Blida", "Blida", [
        ("البليدة", "Blida", "Blida", "Place du 1er Novembre, Blida"),
        ("بوفاريك", "Boufarik", "Boufarik", "Centre-ville, Boufarik"),
        ("أولاد يعيش", "Ouled Yaïch", "Ouled Yaich", "Centre-ville, Ouled Yaïch"),
    ]),
]

DOC_TYPES = [
    # code, ar, fr, en, validité adulte, mineur, fenêtre, âge min, portée, ordre
    ("CNIBE", "بطاقة التعريف الوطنية البيومترية", "Carte nationale d'identité biométrique", "Biometric national ID card", 10, 5, 90, 0, "WILAYA", 1),
    ("PASSPORT", "جواز السفر البيومتري", "Passeport biométrique", "Biometric passport", 10, 5, 90, 0, "WILAYA", 2),
    ("DRIVING_LICENSE", "رخصة السياقة البيومترية", "Permis de conduire biométrique", "Biometric driving licence", 10, 10, 90, 18, "COMMUNE", 3),
]

# libellés : (ar, fr, en)
L = {
    "form": ("استمارة الطلب مملوءة وموقعة", "Formulaire de demande rempli et signé", "Completed and signed application form"),
    "birth12s": ("مستخرج عقد الميلاد رقم 12 خ", "Extrait d'acte de naissance n° 12S", "Birth certificate extract no. 12S"),
    "nationality": ("شهادة الجنسية", "Certificat de nationalité", "Certificate of nationality"),
    "residence": ("شهادة الإقامة", "Certificat de résidence", "Certificate of residence"),
    "blood": ("شهادة فصيلة الدم", "Certificat de groupe sanguin", "Blood group certificate"),
    "parental": ("ترخيص أبوي (الولي الشرعي)", "Autorisation parentale (tuteur légal)", "Parental authorisation (legal guardian)"),
    "guardian": ("حضور الولي الشرعي مع بطاقة هويته", "Présence du tuteur légal avec sa pièce d'identité", "Legal guardian present with their ID"),
    "old_cnibe": ("بطاقة التعريف القديمة", "Ancienne carte d'identité", "Previous ID card"),
    "old_passport": ("جواز السفر القديم", "Ancien passeport", "Previous passport"),
    "old_license": ("رخصة السياقة القديمة", "Ancien permis de conduire", "Previous driving licence"),
    "loss": ("تصريح بالضياع أو السرقة (الشرطة أو الدرك)", "Déclaration de perte ou de vol (police ou gendarmerie)", "Loss or theft report (police or gendarmerie)"),
    "civil": ("وثيقة تثبت تغيير الحالة المدنية", "Justificatif du changement d'état civil", "Proof of the change of civil status"),
    "stamp": ("طابع جبائي", "Timbre fiscal", "Tax stamp"),
    "exam": ("شهادة النجاح في امتحان السياقة", "Attestation de réussite à l'examen de conduite", "Driving test pass certificate"),
    "medical": ("شهادة طبية للأهلية", "Certificat médical d'aptitude", "Medical fitness certificate"),
    "receipt": ("وصل إيداع الملف", "Récépissé de dépôt du dossier", "File submission receipt"),
    "id_holder": ("وثيقة هوية صاحب الطلب أو الولي", "Pièce d'identité du demandeur ou du tuteur", "ID of the applicant or guardian"),
}
MINOR = {"is_minor": True}
OLD = {"reason_in": ["EXPIRATION", "CIVIL_STATUS", "DAMAGED", "MINOR_19"]}

RULES = {
    ("CNIBE", "FIRST"): [("form", {}, ""), ("birth12s", {}, TO_CONFIRM), ("nationality", {}, ""), ("residence", {}, ""),
                         ("blood", {}, TO_CONFIRM), ("parental", MINOR, ""), ("guardian", MINOR, "")],
    ("CNIBE", "RENEWAL"): [("form", {}, ""), ("old_cnibe", OLD, ""), ("loss", {"reason": "LOSS_THEFT"}, ""),
                           ("civil", {"reason": "CIVIL_STATUS"}, ""), ("residence", {}, ""), ("parental", MINOR, ""), ("guardian", MINOR, "")],
    ("CNIBE", "PICKUP"): [("receipt", {}, ""), ("id_holder", {}, ""), ("guardian", MINOR, "")],
    ("PASSPORT", "FIRST"): [("form", {}, ""), ("birth12s", {}, TO_CONFIRM), ("nationality", {"has_biometric": False}, ""),
                            ("residence", {}, ""), ("blood", {}, TO_CONFIRM), ("stamp", {}, TO_CONFIRM),
                            ("parental", MINOR, ""), ("guardian", MINOR, "")],
    ("PASSPORT", "RENEWAL"): [("form", {}, ""), ("old_passport", OLD, ""), ("loss", {"reason": "LOSS_THEFT"}, ""),
                              ("civil", {"reason": "CIVIL_STATUS"}, ""), ("residence", {}, ""), ("stamp", {}, TO_CONFIRM),
                              ("parental", MINOR, ""), ("guardian", MINOR, "")],
    ("PASSPORT", "PICKUP"): [("receipt", {}, ""), ("id_holder", {}, ""), ("guardian", MINOR, "")],
    ("DRIVING_LICENSE", "FIRST"): [("form", {}, ""), ("exam", {}, TO_CONFIRM), ("medical", {}, TO_CONFIRM),
                                   ("blood", {}, TO_CONFIRM), ("residence", {}, ""), ("stamp", {}, TO_CONFIRM)],
    ("DRIVING_LICENSE", "RENEWAL"): [("form", {}, ""), ("old_license", OLD, ""), ("loss", {"reason": "LOSS_THEFT"}, ""),
                                     ("medical", {}, TO_CONFIRM), ("residence", {}, ""), ("stamp", {}, TO_CONFIRM)],
    ("DRIVING_LICENSE", "PICKUP"): [("receipt", {}, ""), ("id_holder", {}, "")],
}

DURATIONS = {"FIRST": (20, 10), "RENEWAL": (15, 8), "PICKUP": (5, None)}
FEE = (
    "مبلغ الطابع الجبائي يؤكد لدى البلدية",
    "Montant du timbre fiscal à confirmer auprès de l'APC",
    "Tax stamp amount to be confirmed with the municipality",
)

HOLIDAYS = [
    (date(2026, 1, 1), "رأس السنة الميلادية", "Nouvel an", "New Year's Day", True),
    (date(2026, 1, 12), "يناير – رأس السنة الأمازيغية", "Yennayer – Nouvel an amazigh", "Yennayer – Amazigh New Year", True),
    (date(2026, 5, 1), "عيد العمال", "Fête du travail", "Labour Day", True),
    (date(2026, 7, 5), "عيد الاستقلال", "Fête de l'indépendance", "Independence Day", True),
    (date(2026, 11, 1), "عيد الثورة", "Anniversaire de la Révolution", "Revolution Day", True),
    (date(2027, 3, 10), "عيد الفطر (تاريخ تقريبي)", "Aïd el-Fitr (date indicative)", "Eid al-Fitr (approximate date)", False),
    (date(2027, 5, 17), "عيد الأضحى (تاريخ تقريبي)", "Aïd el-Adha (date indicative)", "Eid al-Adha (approximate date)", False),
]

DEMO_PASSWORDS = {"ADMIN": "Admin12345!", "AGENT": "Agent12345!", "CITIZEN": "Citoyen12345!"}


def create_tiaret_agent():
    """Agent de démonstration de Tiaret (commune chef-lieu 1401, guichet 1)."""
    if User.objects.filter(email="agent.tiaret@dorek.dz").exists():
        return
    tiaret = Commune.objects.get(code="1401")
    u = User.objects.create_user("agent.tiaret@dorek.dz", DEMO_PASSWORDS["AGENT"], role=User.Role.AGENT, first_name="Agent",
                                 last_name="Tiaret", email_verified=True, language="ar", commune=tiaret)
    AgentProfile.objects.create(user=u, guichet=Guichet.objects.get(commune=tiaret, number=1))


def create_tiaret_admin():
    """Administrateur de la wilaya de Tiaret : ne voit et ne gère que les communes de Tiaret."""
    if User.objects.filter(email="admin.tiaret@dorek.dz").exists():
        return
    tiaret = Commune.objects.select_related("wilaya").get(code="1401")
    User.objects.create_user("admin.tiaret@dorek.dz", DEMO_PASSWORDS["ADMIN"], role=User.Role.ADMIN, first_name="Admin",
                             last_name="Tiaret", email_verified=True, language="ar", commune=tiaret, admin_wilaya=tiaret.wilaya)


class Command(BaseCommand):
    help = "Remplit la base avec des données de démonstration (comptes de test : voir README)."

    def add_arguments(self, parser):
        parser.add_argument("--today-only", action="store_true", help="Recrée seulement les rendez-vous de démonstration du jour")

    @transaction.atomic
    def handle(self, *args, **opts):
        if not opts["today_only"]:
            PlatformSettings.get()
            self.locations()
            self.documents()
            self.guichets_and_hours()
            self.users()
        self.today_appointments()
        self.stdout.write(self.style.SUCCESS("Données de démonstration prêtes."))

    # ------------------------------------------------------------------
    def locations(self):
        """Les 69 wilayas, chacune avec sa commune chef-lieu ; 3 communes détaillées pour les 4 wilayas de démo."""
        demo = {code: communes for code, _ar, _fr, _en, communes in WILAYAS}
        by_code = {}
        for code, ar, fr, en, _parent in ALL_WILAYAS:
            by_code[code], _ = Wilaya.objects.update_or_create(code=code, defaults={"name_ar": ar, "name_fr": fr, "name_en": en})
        for code, ar, fr, en, parent in ALL_WILAYAS:
            w = by_code[code]
            if parent:
                w.parent = by_code[parent]
                w.save(update_fields=["parent"])
            communes = demo.get(code) or [(ar, fr, en, f"Siège de l'APC de {fr}")]
            for i, (c_ar, c_fr, c_en, address) in enumerate(communes, start=1):
                Commune.objects.update_or_create(
                    code=f"{code}{i:02d}",
                    defaults={"wilaya": w, "name_ar": c_ar, "name_fr": c_fr, "name_en": c_en, "address": address},
                )
        for d, ar, fr, en, recurring in HOLIDAYS:
            Holiday.objects.update_or_create(date=d, commune=None, defaults={"label_ar": ar, "label_fr": fr, "label_en": en, "recurring": recurring})

    def documents(self):
        for code, ar, fr, en, va, vm, win, min_age, scope, order in DOC_TYPES:
            # get_or_create : relancer la commande ne doit jamais écraser ce que l'administrateur a modifié
            dt, _ = DocumentType.objects.get_or_create(code=code, defaults={
                "name_ar": ar, "name_fr": fr, "name_en": en, "validity_adult_years": va, "validity_minor_years": vm,
                "renewal_window_days": win, "min_age": min_age, "deposit_scope": scope, "order": order,
            })
            for rt, (dur, dur_enrolled) in DURATIONS.items():
                proc, _ = Procedure.objects.get_or_create(document_type=dt, request_type=rt, defaults={
                    "duration_minutes": dur, "duration_minutes_enrolled": dur_enrolled,
                    "fee_info_ar": FEE[0] if rt != "PICKUP" else "", "fee_info_fr": FEE[1] if rt != "PICKUP" else "",
                    "fee_info_en": FEE[2] if rt != "PICKUP" else "",
                })
                if proc.rules.exists():
                    continue
                for order_i, (key, cond, ref) in enumerate(RULES[(code, rt)], start=1):
                    ar_l, fr_l, en_l = L[key]
                    RequirementRule.objects.create(
                        procedure=proc, label_ar=ar_l, label_fr=fr_l, label_en=en_l, condition=cond,
                        order=order_i, legal_reference=ref, last_verified=timezone.localdate() if not ref else None,
                    )

    def guichets_and_hours(self):
        for commune in Commune.objects.all():
            ensure_defaults(commune)

    def users(self):
        alger = Commune.objects.get(code="1601")
        oran = Commune.objects.get(code="3101")
        if not User.objects.filter(email="admin@dorek.dz").exists():
            User.objects.create_superuser("admin@dorek.dz", DEMO_PASSWORDS["ADMIN"], first_name="Amina", last_name="Admin", language="fr")
        for n in (1, 2, 3):
            email = f"agent{n}@dorek.dz"
            if not User.objects.filter(email=email).exists():
                u = User.objects.create_user(email, DEMO_PASSWORDS["AGENT"], role=User.Role.AGENT, first_name=f"Agent{n}",
                                             last_name="Alger-Centre", email_verified=True, language="fr", commune=alger)
                AgentProfile.objects.create(user=u, guichet=Guichet.objects.get(commune=alger, number=n))
        create_tiaret_agent()
        create_tiaret_admin()
        now = timezone.now()
        if not User.objects.filter(email="citoyen@dorek.dz").exists():
            c = User.objects.create_user(
                "citoyen@dorek.dz", DEMO_PASSWORDS["CITIZEN"], first_name="Karim", last_name="Benali", nin="109900512000000001",
                birth_date=date(1990, 5, 12), phone="0550000001", commune=alger, email_verified=True, consent_at=now, language="fr",
            )
            CitizenDocument.objects.create(user=c, document_type=DocumentType.objects.get(code="CNIBE"), number="CN-123456",
                                           issue_date=timezone.localdate() - timedelta(days=3600),
                                           expiry_date=timezone.localdate() + timedelta(days=60))
            Dependent.objects.create(guardian=c, nin="201500803000000002", first_name="Yasmine", last_name="Benali",
                                     birth_date=date(2015, 8, 3), relation="père")
        if not User.objects.filter(email="citoyen2@dorek.dz").exists():
            User.objects.create_user(
                "citoyen2@dorek.dz", DEMO_PASSWORDS["CITIZEN"], first_name="Lina", last_name="Haddad", nin="109951120000000003",
                birth_date=date(1995, 11, 20), phone="0550000002", commune=oran, email_verified=True, consent_at=now, language="ar",
            )
        for n in range(1, 5):
            email = f"demo{n}@dorek.dz"
            if not User.objects.filter(email=email).exists():
                User.objects.create_user(email, DEMO_PASSWORDS["CITIZEN"], first_name=f"Demo{n}", last_name="Citoyen",
                                         nin=f"10980101000000010{n}", birth_date=date(1980, 1, n), commune=alger,
                                         email_verified=True, consent_at=now, language="ar")

    def today_appointments(self):
        """Rendez-vous du jour à Alger-Centre, guichet 1, pour tester le scan à n'importe quelle heure."""
        alger = Commune.objects.get(code="1601")
        g1 = Guichet.objects.get(commune=alger, number=1)
        today = timezone.localdate()
        Appointment.objects.filter(code__startswith="RDV-DEMO").delete()
        base = timezone.localtime().replace(second=0, microsecond=0)
        base = base - timedelta(minutes=base.minute % 5)
        proc = Procedure.objects.get(document_type__code="PASSPORT", request_type="FIRST")
        for n, offset in enumerate((5, 20, 35, 50), start=1):
            start = base + timedelta(minutes=offset)
            if start.date() != today:
                continue
            user = User.objects.get(email=f"demo{n}@dorek.dz")
            Appointment.objects.filter(booked_by=user, status__in=Appointment.ACTIVE).delete()
            Appointment.objects.create(
                booked_by=user, procedure=proc, commune=alger, guichet=g1, date=today,
                start_time=start.time(), end_time=(start + timedelta(minutes=proc.duration_minutes)).time(),
                code=f"RDV-DEMO-{n:04d}", checklist=[
                    {"id": r.id, "label_ar": r.label_ar, "label_fr": r.label_fr, "label_en": r.label_en, "mandatory": r.mandatory}
                    for r in proc.rules.all() if r.applies({"is_minor": False, "has_biometric": False, "reason": None})
                ],
            )
        self.stdout.write(f"Rendez-vous du jour : RDV-DEMO-0001 à 0004 (Alger-Centre, guichet 1), à partir de {base:%H:%M}.")
