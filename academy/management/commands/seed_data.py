from decimal import Decimal
import os

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from academy.models import Lesson, Mundo
from billing.models import Plan
from billing.access import PRO_PLAN_CODE, PRO_PRICE_USD, PRO_MONTHLY_AI_LIMIT


MUNDOS = [
    ("termostato", "Mundo 1 — Termostato", "Mentalidad empresarial, visión y objetivos para pasar de técnico a empresario.", 1),
    ("maquina-cierres", "Mundo 2 — Máquina de Cierres", "Ventas, seguimiento de cotizaciones y manejo de objeciones.", 2),
    ("iman-clientes", "Mundo 3 — Imán de Clientes", "Marketing, posicionamiento y adquisición de clientes.", 3),
    ("sistemas-tecnicos", "Mundo 4 — Sistemas Técnicos", "Estándares técnicos, procedimientos y delegación.", 4),
    ("dinero-rentabilidad", "Mundo 5 — Dinero y Rentabilidad", "Operaciones, costos, precios, indicadores y rentabilidad.", 5),
    ("equipo-delegacion", "Mundo 6 — Equipo y Delegación", "Armar un equipo y delegar sin perder calidad.", 6),
]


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
