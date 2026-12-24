"""Original 90-day roadmap for FUERA DE LA VAN."""
from .models import AREAS, MentorshipTask

AREA_TASKS = {
    "mindset": ("Definir tu rol como empresario", "Escribe tres responsabilidades que debes dejar de ejecutar personalmente y reserva una hora de planeación semanal."),
    "technical": ("Documentar un servicio técnico repetible", "Crea un checklist de calidad para un servicio frecuente y define cómo verificarlo antes de cerrar el trabajo."),
    "sales": ("Crear un sistema de seguimiento de cotizaciones", "Registra las oportunidades abiertas, fecha de seguimiento y resultado de cada una."),
    "marketing": ("Establecer un canal de adquisición", "Elige un cliente ideal, un canal de contacto y mide las oportunidades nuevas durante la semana."),
    "operations": ("Calcular costos y margen por servicio", "Usa Cotiza con Ganancia, revisa tres servicios reales e identifica oportunidades de mejorar el margen."),
    "team": ("Delegar una actividad repetible", "Define responsable, instrucciones y criterio de calidad de una tarea que hoy depende de ti."),
}


def create_roadmap(plan):
    keys = [key for key, _, _ in AREAS]
    if plan.baseline:
        keys.sort(key=lambda key: getattr(plan.baseline, key))
    items = [
        (1, "Establecer tu punto de partida", "Completa el Termómetro Empresarial, registra tus indicadores iniciales y define qué resultado quieres lograr."),
        (2, *AREA_TASKS[keys[0]]),
        (3, *AREA_TASKS[keys[1]]),
        (4, "Revisión de 30 días", "Actualiza el Termómetro y los indicadores; identifica un avance y un obstáculo para discutir con tu mentor."),
        (5, *AREA_TASKS[keys[2]]),
        (6, *AREA_TASKS[keys[3]]),
        (7, *AREA_TASKS[keys[4]]),
        (8, *AREA_TASKS[keys[5]]),
        (9, "Revisión de 60 días", "Revisa facturación, utilidad, horas en campo y delegación; reajusta un compromiso."),
        (10, "Construir un proceso de atención al cliente", "Documenta desde la primera llamada hasta el cierre y el seguimiento del servicio."),
        (11, "Reducir la dependencia del dueño", "Prueba una tarea delegada y documenta el resultado, la calidad y el tiempo recuperado."),
        (12, "Revisar tu sistema empresarial", "Identifica qué proceso está funcionando, qué debe corregirse y quién será responsable."),
        (13, "Revisión de 90 días", "Repite el diagnóstico, compara resultados con el inicio y define las tres prioridades del siguiente trimestre."),
    ]
    MentorshipTask.objects.bulk_create([
        MentorshipTask(plan=plan, week=week, title=title, description=description, source=MentorshipTask.Source.ROADMAP)
        for week, title, description in items
    ])
    if plan.baseline and plan.baseline.commitment:
        MentorshipTask.objects.create(plan=plan, week=1, title="Cumplir el compromiso del diagnóstico", description=plan.baseline.commitment, source=MentorshipTask.Source.ROADMAP)


def metric_comparison(user):
    from .models import MonthlyBusinessMetrics
    history = MonthlyBusinessMetrics.objects.filter(user=user)
    latest, first = history.first(), history.last()
    rows = []
    if latest and first and latest.pk != first.pk:
        for label, field, unit in (
            ("Facturación", "revenue", "USD"), ("Utilidad estimada", "net_profit", "USD"),
            ("Horas semanales en campo", "field_hours", "h"), ("Delegación", "delegation_rate", "pp"),
            ("Ticket promedio estimado", "average_ticket", "USD"),
        ):
            a, b = getattr(first, field), getattr(latest, field)
            if a is not None and b is not None:
                rows.append(dict(label=label, first=a, latest=b, delta=b-a, unit=unit))
    return dict(first_metric=first, latest_metric=latest, comparison=rows)


def can_mentor(user):
    return user.is_authenticated and user.is_active and (
        user.is_superuser or (user.is_staff and user.has_perm("core.view_mentorshipplan") and user.has_perm("core.change_mentorshipplan"))
    )
