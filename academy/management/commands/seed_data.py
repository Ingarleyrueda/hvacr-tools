from decimal import Decimal
import os

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from academy.models import Lesson, Mundo
from academy.booking import WORLDS
from billing.models import Plan
from billing.access import PRO_PLAN_CODE, PRO_PRICE_USD, PRO_MONTHLY_AI_LIMIT


# Keep the seed consistent with the public mentorship promises.
MUNDOS = [(slug, name, description, order)
          for order, (slug, (name, description, _)) in enumerate(WORLDS.items(), 1)]


class Command(BaseCommand):
    help = "Semillas iniciales: 6 mundos, planes y una lección de bienvenida por mundo."

    def handle(self, *args, **options):
        for slug, name, description, order in MUNDOS:
            mundo, created = Mundo.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": description, "order": order},
            )
            if created:
                Lesson.objects.create(
                    mundo=mundo,
                    title="Bienvenida",
                    order=1,
                    content="Contenido pendiente de cargar.",
                )

        Plan.objects.update_or_create(
            code=PRO_PLAN_CODE,
            defaults={
                "name": "Membresía Pro",
                "interval": Plan.Interval.MONTHLY,
                "price_usd": Decimal(PRO_PRICE_USD),
                "credits": PRO_MONTHLY_AI_LIMIT,
                "description": "Herramientas empresariales y consultas de IA sujetas a límites de uso.",
                "active": True,
            },
        )

        self.stdout.write(self.style.SUCCESS("Datos iniciales creados."))
        if os.getenv("MENTOR_BOOTSTRAP_EMAIL") or os.getenv("MENTOR_BOOTSTRAP_PASSWORD"):
            try:
                call_command("provision_mentor")
            except CommandError as exc:
                # An optional provisioning failure must not take the website offline.
                self.stderr.write(self.style.WARNING(f"Mentor provisioning skipped: {exc}"))
