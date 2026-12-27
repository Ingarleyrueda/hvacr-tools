from django.db import migrations

# Update the promises only. Preserve existing names, order, URLs and IDs.
WORLDS = [
    ("termostato", "Deja de pensar como técnico autoempleado: toma el control de tu tiempo, tus metas y las decisiones de tu empresa."),
    ("maquina-cierres", "Convierte cotizaciones en ventas rentables, maneja objeciones y aprende a cerrar sin competir solo por precio."),
    ("iman-clientes", "Construye una estrategia para atraer a tus clientes ideales de forma constante, sin depender exclusivamente de los referidos."),
    ("sistemas-tecnicos", "Crea procesos y sistemas para que tu empresa opere con calidad sin depender de tu presencia en cada servicio."),
    ("dinero-rentabilidad", "Conoce tus utilidades reales, fija precios rentables y controla tu flujo de caja para crecer con claridad financiera."),
    ("equipo-delegacion", "Construye un equipo con roles claros, aprende a contratar y delegar sin perder el control ni la calidad."),
]


def align_worlds(apps, schema_editor):
    Mundo = apps.get_model("academy", "Mundo")
    for slug, description in WORLDS:
        Mundo.objects.using(schema_editor.connection.alias).filter(slug=slug).update(
            description=description
        )


class Migration(migrations.Migration):
    dependencies = [("academy", "0003_mentoringrequest_assignment_and_more")]
    operations = [migrations.RunPython(align_worlds, migrations.RunPython.noop)]
