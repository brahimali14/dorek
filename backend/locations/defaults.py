"""Guichets et horaires par défaut d'une commune (modifiables ensuite dans l'administration)."""
from datetime import date, time

from .models import Guichet, WorkingHours

# guichet n° → documents traités
GUICHET_PLAN = {1: ["CNIBE", "PASSPORT"], 2: ["PASSPORT", "DRIVING_LICENSE"], 3: ["CNIBE", "PASSPORT", "DRIVING_LICENSE"]}


def ensure_defaults(commune):
    from procedures.models import Procedure

    procs = {}
    for p in Procedure.objects.select_related("document_type"):
        procs.setdefault(p.document_type.code, []).append(p)
    for number, codes in GUICHET_PLAN.items():
        g, created = Guichet.objects.get_or_create(commune=commune, number=number, defaults={"label": f"Guichet {number}"})
        if created:
            g.procedures.set([p for c in codes for p in procs.get(c, [])])
    if not commune.working_hours.exists():
        rows = []
        for wd in range(0, 5):  # dimanche → jeudi
            rows += [
                WorkingHours(commune=commune, weekday=wd, start=time(8, 30), end=time(12, 0)),
                WorkingHours(commune=commune, weekday=wd, start=time(13, 0), end=time(16, 30)),
                WorkingHours(commune=commune, weekday=wd, start=time(9, 0), end=time(14, 30), period_start=date(2027, 2, 8),
                             period_end=date(2027, 3, 9), period_label="Ramadan 2027 (dates indicatives)"),
            ]
        WorkingHours.objects.bulk_create(rows)
