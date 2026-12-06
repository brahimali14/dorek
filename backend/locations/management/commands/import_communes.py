"""Importe des communes depuis un fichier CSV (UTF-8) ou JSON.

Colonnes / clés attendues : wilaya_code, code, name_ar, name_fr, name_en (facultatif, = name_fr), address (facultatif).
Exemple CSV :
    wilaya_code,code,name_ar,name_fr,name_en
    16,1604,بئر مراد رايس,Birmandreis,Bir Mourad Rais

Usage : python manage.py import_communes communes.csv [--with-defaults] [--dry-run]
"""
import csv
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from locations.defaults import ensure_defaults
from locations.models import Commune, Wilaya


class Command(BaseCommand):
    help = "Importe des communes depuis un fichier CSV ou JSON (mise à jour si le code existe déjà)."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--with-defaults", action="store_true", help="Créer 3 guichets et les horaires par défaut")
        parser.add_argument("--dry-run", action="store_true", help="Vérifier le fichier sans rien enregistrer")

    def handle(self, path, with_defaults=False, dry_run=False, **opts):
        file = Path(path)
        if not file.exists():
            raise CommandError(f"Fichier introuvable : {file}")
        if file.suffix.lower() == ".json":
            rows = json.loads(file.read_text(encoding="utf-8"))
        else:
            with file.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))

        wilayas = {w.code: w for w in Wilaya.objects.all()}
        errors, created, updated = [], 0, 0
        with transaction.atomic():
            for n, row in enumerate(rows, start=2):
                code_w = str(row.get("wilaya_code", "")).strip().zfill(2)
                code = str(row.get("code", "")).strip()
                name_ar, name_fr = (row.get("name_ar") or "").strip(), (row.get("name_fr") or "").strip()
                if code_w not in wilayas:
                    errors.append(f"ligne {n} : wilaya {code_w!r} inconnue")
                    continue
                if not (code and name_ar and name_fr):
                    errors.append(f"ligne {n} : code, name_ar et name_fr sont obligatoires")
                    continue
                commune, is_new = Commune.objects.update_or_create(code=code, defaults={
                    "wilaya": wilayas[code_w], "name_ar": name_ar, "name_fr": name_fr,
                    "name_en": (row.get("name_en") or name_fr).strip(), "address": (row.get("address") or "").strip(),
                })
                created += is_new
                updated += not is_new
                if with_defaults:
                    ensure_defaults(commune)
            if dry_run or errors:
                transaction.set_rollback(True)

        for e in errors[:50]:
            self.stderr.write(e)
        if errors:
            raise CommandError(f"{len(errors)} erreur(s) : rien n'a été enregistré.")
        verb = "seraient" if dry_run else "ont été"
        self.stdout.write(self.style.SUCCESS(f"{created} commune(s) {verb} créée(s), {updated} mise(s) à jour."))
