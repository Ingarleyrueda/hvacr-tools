"""Original educational inspection guides. Observations are not diagnoses."""
SAFETY_LINKS = [
    ("OSHA · Control de energías peligrosas", "https://www.osha.gov/control-hazardous-energy"),
    ("EPA · Certificación de técnicos Section 608", "https://www.epa.gov/section608/section-608-technician-certification-requirements"),
]
STATUS = [
    ("pending", "Pendiente"),
    ("observed", "Sin anomalía observada"),
    ("issue", "Hallazgo / anomalía"),
    ("na", "No aplica"),
]

GUIDES = [
    {
        "slug": "walk-in-cooler", "title": "Walk-in Cooler", "category": "Refrigeración comercial",
        "description": "Organiza la inspección cuando una cámara refrigerada no sostiene su temperatura.",
        "focus": "Antes de pensar en refrigerante, reúne datos del control, circulación de aire y carga térmica.",
        "steps": [
            ("Demanda y temperatura", "Anota temperatura indicada, temperatura registrada por instrumento autorizado y setpoint. Registra cuándo empezó el problema."),
            ("Puertas y carga", "Observa el cierre, empaques, aperturas frecuentes y si hay producto nuevo o bloqueo del paso de aire."),
            ("Evaporador", "Desde una posición segura, documenta si hay hielo visible, restricción de aire o ruidos anormales. No retires protecciones."),
            ("Condensadora", "Registra condiciones externas visibles, ventilación y obstrucciones; no accedas a partes energizadas."),
            ("Control y alarmas", "Lee códigos o historial visibles y compáralos con el manual exacto del controlador."),
            ("Datos pendientes", "Identifica qué lecturas, manual o intervención debe aportar un técnico con la formación y certificación necesarias."),
        ],
        "handoff": "Si la temperatura compromete el producto, comunica el hallazgo al responsable y sigue el protocolo de seguridad alimentaria del establecimiento.",
    },
    {
        "slug": "walk-in-freezer", "title": "Walk-in Freezer", "category": "Refrigeración comercial",
        "description": "Documenta patrones de hielo, temperatura, deshielo y recuperación.",
        "focus": "Distingue el problema durante refrigeración, deshielo o recuperación sin alterar la programación.",
        "steps": [
            ("Temperatura y cronología", "Registra setpoint, temperatura indicada y hora aproximada de las variaciones."),
            ("Estado de puertas", "Observa sellos, cierre y acumulación de escarcha alrededor de las puertas."),
            ("Patrón de hielo", "Documenta hielo visible y restricciones de aire sin desprender hielo ni retirar cubiertas."),
            ("Deshielo", "Anota cuándo indica el controlador que inicia y termina el deshielo, si esa información está disponible."),
            ("Ventilación y drenaje", "Registra anomalías visibles de flujo de aire, acumulación de hielo o drenaje, sin desmontar ni intervenir."),
            ("Recuperación y alarmas", "Registra el comportamiento posterior al ciclo y los códigos visibles. Consulta las especificaciones del modelo."),
        ],
        "handoff": "No cambies horarios, duración o terminación de deshielo sin consultar el manual y al técnico responsable. Protege el producto conforme al protocolo del negocio.",
    },
    {
        "slug": "furnace", "title": "Furnace", "category": "Calefacción",
        "description": "Documenta falta de calefacción, interrupciones y códigos de error.",
        "focus": "Prioriza condiciones de seguridad, demanda de calor y observaciones del controlador; no fuerces secuencias de encendido.",
        "steps": [
            ("Seguridad de combustión", "Anota si existe olor a gas, alarma de CO, humo o daño visible. Ante estas señales no continúes la inspección."),
            ("Demanda de calor", "Registra modo, setpoint, temperatura ambiente y cuándo falla el equipo."),
            ("Historial del usuario", "Pregunta si se detiene, no inicia o funciona de forma intermitente. Anota cambios recientes."),
            ("Indicadores y códigos", "Registra el código visible sin borrar errores ni reiniciar repetidamente el equipo."),
            ("Flujo de aire exterior al equipo", "Observa retornos, registros y obstrucciones accesibles sin retirar tapas."),
            ("Manual y escalamiento", "Localiza la documentación exacta de la unidad y lista las pruebas reservadas al personal autorizado."),
        ],
        "handoff": "Ante olor a gas o alarma de CO, evacúa y contacta a emergencias desde un lugar seguro; no regreses hasta tener autorización.",
        "references": [("CPSC · Monóxido de carbono", "https://www.cpsc.gov/safety-education/safety-guides/carbon-monoxide/carbon-monoxide-fact-sheet"), ("Indiana OUCC · Seguridad de gas", "https://www.in.gov/oucc/natural-gas/tips-and-publications/energy-safety-tips")],
    },
    {
        "slug": "aire-acondicionado", "title": "Aire acondicionado", "category": "Climatización",
        "description": "Registra fallas de enfriamiento y problemas de circulación de aire.",
        "focus": "Separa las observaciones de aire, demanda, condensación y circuito frigorífico antes de formular una hipótesis.",
        "steps": [
            ("Demanda del termostato", "Anota modo, temperatura ambiente y setpoint."),
            ("Distribución de aire", "Observa si las zonas y registros accesibles presentan diferencias, obstrucciones o falta de flujo."),
            ("Condición exterior", "Registra suciedad u obstáculos visibles alrededor de la unidad, sin retirar rejillas."),
            ("Hielo o condensado", "Documenta hielo, agua o humedad visible y su ubicación sin intervenir."),
            ("Lecturas documentadas", "Si ya dispones de mediciones tomadas por personal autorizado, registra temperatura de aire y datos del manual."),
            ("Conclusión pendiente", "Resume el síntoma, hallazgos y lecturas que faltan antes de autorizar una intervención."),
        ],
        "handoff": "Una diferencia de temperatura o un patrón de hielo no demuestra por sí solo falta de refrigerante. No ajustes carga basándote solo en esta guía.",
    },
    {
        "slug": "rtu", "title": "RTU · Rooftop Unit", "category": "Climatización comercial",
        "description": "Organiza las observaciones del sistema de climatización comercial.",
        "focus": "Considera control por zonas, historial de alarmas y condiciones del lugar sin asumir que tienes acceso seguro al techo.",
        "steps": [
            ("Acceso y autorización", "Determina si el acceso a la cubierta está autorizado y cuenta con los controles de caídas y del sitio. Si no, no subas."),
            ("Zonas afectadas", "Anota qué áreas, horarios y modos de operación presentan problemas."),
            ("Control y alarmas", "Registra códigos, horarios o alertas visibles del controlador o sistema de gestión."),
            ("Ventilación", "Documenta las obstrucciones de aire que se observen desde lugares seguros."),
            ("Estado visible", "Anota ruidos, vibraciones, agua, hielo o daños reportados sin intervenir componentes."),
            ("Datos del equipo", "Registra datos de placa y manual disponibles; distingue observaciones de mediciones aún pendientes."),
        ],
        "handoff": "Las pruebas eléctricas, de refrigeración, combustión y cualquier trabajo en altura deben seguir los procedimientos del sitio por personal autorizado.",
    },
    {
        "slug": "ice-machine", "title": "Ice Machine", "category": "Refrigeración comercial",
        "description": "Documenta producción baja, ciclos interrumpidos y problemas visibles de suministro.",
        "focus": "Registra el comportamiento del ciclo y las condiciones de agua, ambiente y mantenimiento.",
        "steps": [
            ("Síntoma y momento", "Registra si el problema es falta de producción, baja producción o interrupción, y cuándo sucede."),
            ("Ciclo indicado", "Anota si el panel indica congelación, cosecha, limpieza, alarma o espera; no fuerces el ciclo."),
            ("Suministro de agua", "Registra problemas visibles o reportados de suministro y filtración, sin desmontar líneas."),
            ("Condición de ventilación", "Observa obstrucciones externas y temperatura del ambiente disponible."),
            ("Calidad e higiene", "Registra observaciones de hielo, suciedad visible y mantenimiento reciente sin manipular el producto."),
            ("Manual y códigos", "Anota marca, modelo, código de error y datos pendientes para consultar el manual específico."),
        ],
        "handoff": "Ante sospecha de contaminación, avisa al encargado y aplica el protocolo sanitario del negocio. No mezcles químicos ni fuerces ciclos de limpieza o cosecha.",
        "references": [("Manitowoc · Ejemplo de manual de diagnóstico (según modelo)", "https://www.manitowocice.com/asset/?id=ohybui&prefLang=en&regions=us#page=67")],
    },
]
BY_SLUG = {guide["slug"]: guide for guide in GUIDES}


def summarize(guide, checks, safety):
    statuses = [checks.get(str(i), "pending") for i in range(len(guide["steps"]))]
    reviewed = sum(s != "pending" for s in statuses)
    return {
        "reviewed": reviewed, "total": len(statuses),
        "issues": sum(s == "issue" for s in statuses),
        "pending": sum(s == "pending" for s in statuses),
        "stop": safety == "yes", "unknown_safety": safety == "unknown",
        "percent": round(reviewed * 100 / len(statuses)),
    }
