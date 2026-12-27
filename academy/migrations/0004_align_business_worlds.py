from django.db import migrations

# Snapshot the six approved catalogue positions without changing existing URLs or IDs.
WORLDS = [
    ("termostato", "Mundo 1 — Termostato", "Deja de pensar como técnico autoempleado: toma el control de tu tiempo, tus metas y las decisiones de tu empresa.", 1),
    ("maquina-cierres", "Mundo 2 — Máquina de Cierres", "Convierte cotizaciones en ventas rentables, maneja objeciones y aprende a cerrar sin competir solo por precio.", 2),
    ("iman-clientes", "Mundo 3 — Marketing", "Construye una estrategia para atraer a tus clientes ideales de forma constante, sin depender exclusivamente de los referidos.", 3),
    ("sistemas-tecnicos", "Mundo 4 — Operaciones", "Crea procesos y sistemas para que tu empresa opere con calidad sin depender de tu presencia en cada servicio.", 4),
    ("dinero-rentabilidad", "Mundo 5 — Finanzas", "Conoce tus utilidades reales, fija precios rentables y controla tu flujo de caja para crecer con claridad financiera.", 5),
    ("equipo-delegacion", "Mundo 6 — Equipo", "Construye un equipo con roles claros, aprende a contratar y delegar sin perder el control ni la calidad.", 6),
]


def align_worlds(apps, schema_editor):
    Mundo = apps.get_model("academy", "Mundo")
    for slug, name, description, order in WORLDS:
        Mundo.objects.using(schema_editor.connection.alias).filter(slug=slug).update(
            name=name, description=description, order=order
        )


class Migration(migrations.Migration):
    dependencies = [("academy", "0003_mentoringrequest_assignment_and_more")]
    operations = [migrations.RunPython(align_worlds, migrations.RunPython.noop)]
