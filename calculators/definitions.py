from decimal import Decimal, ROUND_HALF_UP

from .business import BUSINESS_TOOLS


def _decimal(value):
    return Decimal(str(value))


def _round(value, places=1):
    quant = Decimal("1").scaleb(-places)
    return float(_decimal(value).quantize(quant, rounding=ROUND_HALF_UP))


def calc_cfm(values):
    btu_h = float(values["btu_h"])
    delta_t = float(values["delta_t_f"])
    return {"cfm": _round(btu_h / (1.08 * delta_t), 1)}


def calc_tons(values):
    btu_h = float(values["btu_h"])
    return {"tons": _round(btu_h / 12000, 2), "btu_h": int(btu_h)}


def calc_screening_load(values):
    area = float(values["area_sqft"])
    ceiling = float(values["ceiling_ft"])
    occupants = int(float(values["occupants"]))
    base = area * 25
    people = occupants * 400
    total = base + people
    return {
        "btu_h": int(total),
        "tons": _round(total / 12000, 2),
        "area_btu": int(base),
        "occupants_btu": int(people),
    }


def calc_refrigerant_guidance(values):
    return {
        "message": "La carga de refrigerante no se calcula con una fórmula genérica.",
        "initial_charge": "Usa la carga inicial del datasheet del equipo.",
        "line_set": "Ajusta por longitud de línea y altitud solo con la tabla del fabricante.",
        "verification": "Verifica con subcool/superheat según el fabricante y el tipo de dispositivo.",
    }


def calc_superheat_subcool(values):
    superheat = _decimal(values["suction_temp"]) - _decimal(values["dew_temp"])
    subcool = _decimal(values["bubble_temp"]) - _decimal(values["liquid_temp"])
    return {"superheat": _round(superheat, 1), "subcool": _round(subcool, 1)}


REGISTRY = [
    {
        "slug": "superheat-subcooling",
        "name": "Superheat y Subcooling",
        "short": "Calcula diferencias de temperatura con datos de saturación de la tabla P/T del refrigerante.",
        "inputs": [
            {"name": "suction_temp", "label": "Temperatura medida de línea de succión (°F)", "min": -150, "max": 350, "step": "0.1", "placeholder": "55", "help": "Dato tomado por personal autorizado, en el punto correspondiente a la presión utilizada."},
            {"name": "dew_temp", "label": "Temperatura de saturación de vapor · dew (°F)", "min": -150, "max": 350, "step": "0.1", "placeholder": "40", "help": "Obtén el valor de la tabla P/T correcta para el refrigerante y la presión documentada; usa dew para mezclas con glide."},
            {"name": "bubble_temp", "label": "Temperatura de saturación de líquido · bubble (°F)", "min": -150, "max": 350, "step": "0.1", "placeholder": "100", "help": "De la tabla P/T correcta para el refrigerante y la presión documentada; usa bubble para mezclas con glide."},
            {"name": "liquid_temp", "label": "Temperatura medida de línea de líquido (°F)", "min": -150, "max": 350, "step": "0.1", "placeholder": "90", "help": "Dato tomado por personal autorizado en el punto correspondiente a la presión que se usó."},
        ],
        "assumptions": ["Superheat = temperatura de succión menos saturación de vapor. Subcooling = saturación de líquido menos temperatura de líquido.", "Las cuatro temperaturas deben estar en °F y corresponder a datos comparables del equipo; la herramienta no convierte presiones ni incorpora tablas P/T."],
        "warnings": ["Ejemplo educativo 55/40 y 100/90: no son valores objetivo universales. Verifica cualquier resultado, en especial diferencias negativas, y compara con las especificaciones del equipo.", "No permite determinar carga, ajustar una válvula ni diagnosticar una falla. No aplica al lado de alta de un ciclo transcrítico sin condensación.", "La toma de presiones e intervención en refrigeración requieren personal autorizado y, cuando corresponda, certificación EPA."],
        "references": [("Copeland · Refrigerantes con glide, dew y bubble", "https://e360blog.copeland.com/refrigeration-basics-understanding-refrigerants-with-glide/"), ("EPA · Certificación de técnicos", "https://www.epa.gov/section608/section-608-technician-certification-requirements")],
        "next_step": "Registra las condiciones y las mediciones verificadas en la guía específica del equipo; consulta el manual antes de concluir.",
        "next_route": "diagnosis:guide_list", "next_label": "Abrir guías técnicas",
        "compute": calc_superheat_subcool,
    },
    {
        "slug": "cfm-requerido",
        "name": "Caudal de aire requerido",
        "short": "Pasá de carga (BTU/h) y diferencia de temperatura a CFM.",
        "inputs": [
            {"name": "btu_h", "label": "Carga a atender (BTU/h)", "min": 0, "step": "1", "placeholder": "12000"},
            {"name": "delta_t_f", "label": "Diferencia de temperatura entrada/salida (°F)", "min": 1, "step": "0.1", "placeholder": "20"},
        ],
        "assumptions": [
            "Fórmula práctica: CFM = BTU/h ÷ (1.08 × ΔT).",
            "El factor 1.08 asume aire a nivel del mar; a gran altitud cambia.",
        ],
        "warnings": [
            "Sirve para estimar flujo, no para validar la selección del equipo.",
            "Verifica con el diseño de ventilación y las tablas del fabricante.",
        ],
        "compute": calc_cfm,
    },
    {
        "slug": "toneladas-desde-btu",
        "name": "Toneladas desde BTU/h",
        "short": "Convierte una carga en toneladas de refrigeración.",
        "inputs": [
            {"name": "btu_h", "label": "Carga (BTU/h)", "min": 0, "step": "1", "placeholder": "36000"},
        ],
        "assumptions": ["1 tonelada de refrigeración = 12.000 BTU/h."],
        "warnings": ["La tonelada no sustituye el cálculo de carga ni la selección del equipo."],
        "compute": calc_tons,
    },
    {
        "slug": "carga-estimada-area",
        "name": "Estimación exploratoria de carga por área",
        "short": "Estimación orientativa por superficie y ocupantes. No es un cálculo de diseño.",
        "inputs": [
            {"name": "area_sqft", "label": "Superficie (ft²)", "min": 0, "step": "1", "placeholder": "500"},
            {"name": "ceiling_ft", "label": "Altura del techo (ft)", "min": 0, "step": "0.5", "placeholder": "9"},
            {"name": "occupants", "label": "Cantidad de personas", "min": 0, "step": "1", "integer": True, "placeholder": "2"},
        ],
        "assumptions": [
            "Estimación de cribado: 25 BTU/h por ft² y 400 BTU/h por persona.",
            "La altura se registra como contexto pero no interviene en esta fórmula simplificada. No considera aislamiento, orientación, equipo interno ni clima.",
        ],
        "warnings": [
            "No sustituye Manual J/S/D ni un cálculo de ingeniería.",
            "No usar para comprar, instalar o operar equipos.",
        ],
        "compute": calc_screening_load,
    },
    {
        "slug": "carga-refrigerante",
        "name": "Guía de carga de refrigerante",
        "short": "Checklist y recordatorios para la carga con datasheet.",
        "inputs": [
            {"name": "refrigerant", "label": "Refrigerante", "choices": ["R-410A", "R-32", "R-22", "R-134a", "Otro"], "initial": "R-410A"},
            {"name": "line_set_ft", "label": "Longitud de línea (ft)", "min": 0, "step": "1", "placeholder": "25"},
            {"name": "equipment_tons", "label": "Capacidad del equipo (toneladas)", "min": 0, "step": "0.5", "placeholder": "2"},
        ],
        "assumptions": [
            "Esta herramienta no calcula carga; solo organiza el procedimiento.",
        ],
        "warnings": [
            "Manipular refrigerante requiere personal capacitado y cumplir la normativa aplicable.",
            "No abrir el sistema ni agregar carga sin diagnóstico y instrumentación adecuados.",
        ],
        "compute": calc_refrigerant_guidance,
    },
]

TECHNICAL_OUTPUTS = {
    "superheat-subcooling": [("superheat", "Superheat", "°F", 1), ("subcool", "Subcooling", "°F", 1)],
    "cfm-requerido": [("cfm", "Caudal de aire estimado", "CFM", 1)],
    "toneladas-desde-btu": [("tons", "Capacidad equivalente", "TR", 2), ("btu_h", "Carga", "BTU/h", 0)],
    "carga-estimada-area": [("btu_h", "Carga exploratoria total", "BTU/h", 0), ("tons", "Equivalencia orientativa", "TR", 2), ("area_btu", "Componente por área", "BTU/h", 0), ("occupants_btu", "Componente por ocupantes", "BTU/h", 0)],
    "carga-refrigerante": [("message", "Importante", "", None), ("initial_charge", "Carga inicial", "", None), ("line_set", "Longitud de línea", "", None), ("verification", "Verificación", "", None)],
}
for item in REGISTRY:
    item["category"] = "technical"
    item["outputs"] = TECHNICAL_OUTPUTS[item["slug"]]
REGISTRY = BUSINESS_TOOLS + REGISTRY
BY_SLUG = {item["slug"]: item for item in REGISTRY}


