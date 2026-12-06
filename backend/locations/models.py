from django.db import models


class Named(models.Model):
    name_ar = models.CharField(max_length=120)
    name_fr = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name_fr


class Wilaya(Named):
    code = models.CharField(max_length=3, unique=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children",
        help_text="Wilaya mère (wilayas créées en 2019 et 2026)",
    )

    class Meta:
        ordering = ["code"]


class Commune(Named):
    wilaya = models.ForeignKey(Wilaya, on_delete=models.CASCADE, related_name="communes")
    code = models.CharField(max_length=10, unique=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["wilaya__code", "name_fr"]


class Guichet(models.Model):
    commune = models.ForeignKey(Commune, on_delete=models.CASCADE, related_name="guichets")
    number = models.PositiveSmallIntegerField()
    label = models.CharField(max_length=80, blank=True)
    procedures = models.ManyToManyField("procedures.Procedure", related_name="guichets", blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["commune", "number"]
        constraints = [models.UniqueConstraint(fields=["commune", "number"], name="guichet_unique_number")]

    def __str__(self):
        return f"{self.commune} – guichet {self.number}"


class WorkingHours(models.Model):
    """Plage d'ouverture. weekday : 0 = dimanche … 6 = samedi. Une période renseignée = horaire spécial (Ramadan)."""

    WEEKDAYS = [(0, "Dimanche"), (1, "Lundi"), (2, "Mardi"), (3, "Mercredi"), (4, "Jeudi"), (5, "Vendredi"), (6, "Samedi")]

    commune = models.ForeignKey(Commune, on_delete=models.CASCADE, related_name="working_hours")
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    start = models.TimeField()
    end = models.TimeField()
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    period_label = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["commune", "weekday", "start"]

    def __str__(self):
        return f"{self.commune} {self.get_weekday_display()} {self.start:%H:%M}-{self.end:%H:%M}"

    @staticmethod
    def weekday_of(d):
        return (d.weekday() + 1) % 7  # Python : lundi = 0 → notre convention : dimanche = 0


class Holiday(models.Model):
    """Jour férié. commune vide = férié national. recurring = même jour chaque année (calendrier grégorien)."""

    date = models.DateField()
    label_ar = models.CharField(max_length=120)
    label_fr = models.CharField(max_length=120)
    label_en = models.CharField(max_length=120)
    commune = models.ForeignKey(Commune, null=True, blank=True, on_delete=models.CASCADE, related_name="holidays")
    recurring = models.BooleanField(default=False)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.label_fr}"

    @classmethod
    def is_holiday(cls, commune, d):
        qs = cls.objects.filter(models.Q(commune__isnull=True) | models.Q(commune=commune))
        return qs.filter(models.Q(date=d) | models.Q(recurring=True, date__month=d.month, date__day=d.day)).exists()
