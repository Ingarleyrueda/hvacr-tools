"""Educational business estimates for FUERA DE LA VAN; no external AI calls."""
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP


def _d(values, key):
    return Decimal(str(values[key]))


def _money(value):
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _ceil(value):
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def cost_per_hour(values):
    total = _d(values, "payroll") + _d(values, "overhead")
    hours = _d(values, "billable_hours")
    if total <= 0 or hours <= 0:
        raise ValueError("Ingresa costos positivos y horas facturables mayores que cero.")
    cost = (total / hours).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
    return {"total": _money(total), "cost_per_hour": float(cost)}


def break_even(values):
    fixed = _d(values, "fixed")
    ticket = _d(values, "ticket")
    variable = _d(values, "variable")
    target = _d(values, "target_profit")
    contribution = ticket - variable
    if contribution <= 0:
        raise ValueError("El ticket promedio debe superar el costo variable por servicio.")
    services = _ceil(fixed / contribution)
    target_services = _ceil((fixed + target) / contribution)
    return {"contribution": _money(contribution), "services": services,
            "revenue": _money(services * ticket), "target_services": target_services,
            "target_revenue": _money(target_services * ticket)}


def sales_goal(values):
    goal = _d(values, "goal")
    ticket = _d(values, "ticket")
    rate = _d(values, "close_rate") / 100
    if goal <= 0 or ticket <= 0 or not 0 < rate <= 1:
        raise ValueError("La meta, ticket y tasa de cierre deben ser positivos; la tasa no puede superar el 100%.")
    jobs = _ceil(goal / ticket)
    quotes = _ceil(Decimal(jobs) / rate)
    return {"jobs": jobs, "quotes": quotes, "projected_revenue": _money(jobs * ticket)}


def recover_time(values):
    current = _d(values, "current_hours")
    delegable = _d(values, "delegable_hours")
    supervision = _d(values, "supervision_hours")
    if delegable > current or supervision > delegable:
        raise ValueError("Las horas delegables no pueden superar las actuales, ni la supervisión superar las horas delegables.")
    recovered = delegable - supervision
    remaining = current - recovered
    return {"recovered_week": _money(recovered), "remaining": _money(remaining),
            "recovered_four_weeks": _money(recovered * 4)}


def _field(name, label, example, help_text, minimum=0, maximum=100_000_000, step="0.01"):
    return {"name": name, "label": label, "placeholder": str(example), "example": str(example),
            "help": help_text, "min": minimum, "max": maximum, "step": step}


BUSINESS_TOOLS = [
    {
        "slug": "costo-hora-real", "name": "Costo real por hora",
        "short": "Conoce cuánto te cuesta una hora que tu empresa puede facturar.",
        "category": "business", "world": "Finanzas",
        "inputs": [
            _field("payroll", "Costo mensual del personal (USD)", 8000, "Sueldos, cargas y compensación del dueño por trabajo operativo. No incluyas utilidad objetivo."),
            _field("overhead", "Gastos indirectos mensuales (USD)", 4000, "Renta, vehículos, seguro, administración y otros gastos no asignados directamente a cada servicio."),
            _field("billable_hours", "Horas de mano de obra facturables al mes", 160, "Suma las horas de todo el equipo que efectivamente puedes cobrar; excluye administración, tiempos muertos y traslados no facturados.", 0.01, 100000),
        ],
        "outputs": [
            ("cost_per_hour", "Costo mínimo por hora facturable", "USD/h", 2),
            ("total", "Costos mensuales incluidos", "USD", 2),
        ],
        "assumptions": ["Costo por hora = personal + gastos indirectos, dividido entre horas facturables. Se redondea hacia arriba al centavo."],
        "warnings": ["Es un costo estimado, no tu precio de venta. Agrega materiales y costos directos por proyecto por separado; evita duplicar gastos."],
        "next_step": "Usa tu costo por hora en Cotiza con Ganancia. Después agrega materiales, otros costos y el margen deseado.",
        "next_route": "quote", "next_label": "Abrir Cotiza con Ganancia",
        "compute": cost_per_hour,
    },
    {
        "slug": "punto-equilibrio", "name": "Punto de equilibrio",
        "short": "Calcula cuántos servicios necesitas para cubrir tus costos y alcanzar tu meta de utilidad.",
        "category": "business", "world": "Finanzas",
        "inputs": [
            _field("fixed", "Costos fijos mensuales (USD)", 6000, "Gastos que debes cubrir aunque no hagas servicios. Incluye compensación fija del dueño si corresponde."),
            _field("ticket", "Ticket promedio por servicio (USD)", 450, "Ingresos por un servicio promedio, sin impuestos de venta.", 0.01),
            _field("variable", "Costo variable por servicio (USD)", 200, "Materiales, mano de obra variable, comisiones y otros costos directos que no incluiste en fijos."),
            _field("target_profit", "Utilidad operativa mensual objetivo (USD)", 4000, "Utilidad deseada después de esos costos, antes de impuestos. Puedes ingresar 0."),
        ],
        "outputs": [
            ("services", "Servicios mínimos al mes", "servicios", 0),
            ("revenue", "Facturación mínima al mes", "USD", 2),
            ("contribution", "Contribución por servicio", "USD", 2),
            ("target_services", "Servicios para tu meta de utilidad", "servicios", 0),
            ("target_revenue", "Facturación para tu meta", "USD", 2),
        ],
        "assumptions": ["Contribución = ticket menos costo variable. Servicios mínimos = costos fijos divididos por contribución, redondeando hacia arriba.", "Supone que el ticket y el costo variable promedio se mantienen constantes."],
        "warnings": ["No es un pronóstico ni un estado de resultados. No confundas facturación con dinero disponible o utilidad neta."],
        "next_step": "Compara los servicios mínimos con tu capacidad real. Si no alcanzas, revisa precios, costos y demanda.",
        "next_route": "quote", "next_label": "Revisar un precio de venta",
        "compute": break_even,
    },
    {
        "slug": "meta-ventas", "name": "Planifica tu meta de ventas",
        "short": "Convierte una meta mensual de facturación en cotizaciones y servicios a cerrar.",
        "category": "business", "world": "Ventas",
        "inputs": [
            _field("goal", "Meta mensual de facturación (USD)", 20000, "La facturación que aspiras a alcanzar con tus servicios.", 0.01),
            _field("ticket", "Ticket promedio por venta (USD)", 1000, "Valor promedio de los servicios que efectivamente vendes.", 0.01),
            _field("close_rate", "Tasa de cierre de cotizaciones (%)", 30, "De cada 100 cotizaciones, cuántas se convierten en ventas. Si no tienes historial, ensaya un supuesto.", 0.01, 100),
        ],
        "outputs": [
            ("jobs", "Ventas necesarias al mes", "ventas", 0),
            ("quotes", "Cotizaciones necesarias al mes", "cotizaciones", 0),
            ("projected_revenue", "Facturación al completar esas ventas", "USD", 2),
        ],
        "assumptions": ["Ventas necesarias = meta ÷ ticket. Cotizaciones necesarias = ventas ÷ tasa de cierre. Se redondean ambas cantidades hacia arriba."],
        "warnings": ["No garantiza ventas. La tasa histórica puede cambiar por temporada, calidad de oportunidades, mercado y tipo de servicio."],
        "next_step": "Organiza un seguimiento de cada cotización: fecha de envío, siguiente contacto y resultado. Mide tu tasa real durante un mes.",
        "next_route": "assistant_home", "next_label": "Practicar con las guías de ventas",
        "compute": sales_goal,
    },
    {
        "slug": "recupera-tiempo", "name": "Recupera tiempo fuera de la VAN",
        "short": "Simula cuántas horas podrías recuperar si delegas tareas y conservas tiempo para supervisar.",
        "category": "business", "world": "Operaciones y equipo",
        "inputs": [
            _field("current_hours", "Horas semanales que trabajas hoy", 60, "Incluye campo, cotizaciones, compras, administración y seguimiento.", 0, 168, "0.25"),
            _field("delegable_hours", "Horas semanales de tareas delegables", 16, "Tiempo que hoy consumes en tareas que otra persona capacitada podría ejecutar.", 0, 168, "0.25"),
            _field("supervision_hours", "Horas de supervisión necesarias", 4, "Tiempo que seguirías dedicando a formación, control de calidad y coordinación.", 0, 168, "0.25"),
        ],
        "outputs": [
            ("recovered_week", "Tiempo potencial recuperado por semana", "h", 2),
            ("remaining", "Horas de trabajo semanales restantes", "h", 2),
            ("recovered_four_weeks", "Tiempo potencial recuperado en 4 semanas", "h", 2),
        ],
        "assumptions": ["Tiempo recuperado = horas delegadas menos horas de supervisión. Las cuatro semanas son un escenario ilustrativo."],
        "warnings": ["Es una simulación, no una garantía. No delegues actividades que requieran certificación o autorización a personas que no las tengan."],
        "next_step": "Elige una tarea repetible y documenta quién la hará, cómo comprobarás su calidad y cuándo revisarás el resultado.",
        "next_route": "assessment", "next_label": "Evaluar mi empresa",
        "compute": recover_time,
    },
]
