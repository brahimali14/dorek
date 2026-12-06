import time

from django.core.management.base import BaseCommand

from appointments import jobs


class Command(BaseCommand):
    help = "Exécute les tâches planifiées (rappels, absences, liste d'attente, alertes). --loop pour tourner en continu."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Répéter indéfiniment")
        parser.add_argument("--interval", type=int, default=600, help="Secondes entre deux passages (défaut 600 = 10 min)")

    def handle(self, *args, **opts):
        while True:
            result = jobs.run_all()
            self.stdout.write(self.style.SUCCESS(f"Tâches exécutées : {result}"))
            if not opts["loop"]:
                break
            time.sleep(opts["interval"])
