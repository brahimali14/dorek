from rest_framework import serializers

from .models import Commune, Guichet, Holiday, Wilaya, WorkingHours


class WilayaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wilaya
        fields = ["id", "code", "name_ar", "name_fr", "name_en", "parent"]


class CommuneSerializer(serializers.ModelSerializer):
    wilaya_detail = WilayaSerializer(source="wilaya", read_only=True)

    class Meta:
        model = Commune
        fields = ["id", "code", "name_ar", "name_fr", "name_en", "address", "phone", "wilaya", "wilaya_detail"]


class GuichetSerializer(serializers.ModelSerializer):
    commune_name = serializers.CharField(source="commune.name_fr", read_only=True)

    class Meta:
        model = Guichet
        fields = ["id", "commune", "commune_name", "number", "label", "procedures", "active"]


class WorkingHoursSerializer(serializers.ModelSerializer):
    commune_name = serializers.CharField(source="commune.name_fr", read_only=True)

    class Meta:
        model = WorkingHours
        fields = ["id", "commune", "commune_name", "weekday", "start", "end", "period_start", "period_end", "period_label"]

    def validate(self, data):
        start, end = data.get("start", getattr(self.instance, "start", None)), data.get("end", getattr(self.instance, "end", None))
        if start and end and start >= end:
            raise serializers.ValidationError({"end": "L'heure de fin doit suivre l'heure de début."})
        ps, pe = data.get("period_start"), data.get("period_end")
        if bool(ps) != bool(pe):
            raise serializers.ValidationError({"period_end": "Renseignez le début et la fin de la période, ou aucun des deux."})
        return data


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "date", "label_ar", "label_fr", "label_en", "commune", "recurring"]
