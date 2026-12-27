"""Original free worksheets aligned with FUERA DE LA VAN's six business worlds."""


def field(key, label, help_text, example, multiline=False):
    return {"key": key, "label": label, "help": help_text, "example": example, "multiline": multiline}


WORLDS = [
    {
        "slug": "termostato", "world": "Mundo Termostato", "title": "Diseña una semana con intención",
        "description": "Cambia de reaccionar a los servicios a dirigir tu propia semana.",
        "challenge": ("mindset",),
        "fields": [
            field("result", "Resultado que quieres conseguir esta semana", "Elige un resultado concreto, no una lista de actividades.", "Reservar tiempo para revisar el negocio."),
            field("obstacle", "¿Qué te está quitando tiempo?", "Identifica el hábito o la urgencia que te mantiene en modo técnico.", "Contestar cada llamada mientras instalo."),
            field("stop", "Actividad que vas a reducir o dejar de hacer", "Escoge algo que sea razonable delegar, agrupar o posponer.", "Responder asuntos no urgentes a cualquier hora."),
            field("block", "Bloque de tiempo que vas a proteger", "Indica día, duración y propósito.", "Lunes 8–9 a. m.: revisar cotizaciones y prioridades."),
        ],
        "example_action": "Bloquear una hora en el calendario para planificación empresarial.",
        "example_evidence": "Bloque registrado y lista de tres prioridades preparada.",
        "tool": ("assessment", "", "Termómetro Empresarial"),
    },
    {
        "slug": "maquina-cierres", "world": "Mundo Máquina de Cierres", "title": "Organiza el seguimiento de una cotización",
        "description": "Deja de enviar cotizaciones y esperar: define una conversación y un siguiente contacto.",
        "challenge": ("sales",),
        "fields": [
            field("service", "Tipo de servicio o cotización", "Describe el trabajo sin datos personales de tu cliente.", "Reemplazo de RTU para un comercio."),
            field("need", "Necesidad real que debe resolver", "Escribe el resultado que el cliente valora, sin prometer algo que no puedas cumplir.", "Recuperar climatización confiable."),
            field("objection", "Objeción o pregunta que debes resolver", "Identifica qué falta aclarar sobre alcance, garantía, precio o decisión.", "El cliente está comparando alcance con otra propuesta."),
            field("followup", "Mensaje de seguimiento que vas a enviar o practicar", "Invita a conversar y aclarar dudas, sin presión ni ofertas inventadas.", "¿Pudiste revisar la propuesta? Podemos revisar el alcance y tus preguntas.", True),
        ],
        "example_action": "Reservar un espacio para revisar y dar seguimiento a las cotizaciones abiertas.",
        "example_evidence": "Cotizaciones actualizadas y siguiente contacto acordado en mi registro.",
        "tool": ("calculators:run", "meta-ventas", "Planifica tu meta de ventas"),
    },
    {
        "slug": "marketing", "world": "Mundo Marketing", "title": "Planifica una pieza de contenido útil",
        "description": "Define a quién quieres llegar, qué problema abordar y cómo medir la respuesta.",
        "challenge": ("marketing",),
        "fields": [
            field("audience", "Tipo de cliente que quieres atraer", "Piensa en un segmento, no en personas identificables.", "Restaurantes que dependen de refrigeración comercial."),
            field("problem", "Problema que tu cliente reconoce", "Un problema real que puedas explicar sin exagerar.", "Pérdida de producto por fallas de refrigeración."),
            field("message", "Idea principal o gancho", "Escribe una frase original que introduzca el tema y aporte contexto útil.", "¿Tu cámara falla justo en las horas de mayor actividad?"),
            field("format", "Formato, llamada a la acción y métrica", "Elige formato, acción del público y dato que medirás.", "Video corto; invitar a consultar; medir conversaciones recibidas.", True),
        ],
        "example_action": "Grabar y revisar un video educativo de 30 segundos.",
        "example_evidence": "Video publicado y conversaciones registradas durante la semana.",
        "tool": ("calculators:run", "meta-ventas", "Calcula tus oportunidades de venta"),
    },
    {
        "slug": "operaciones", "world": "Mundo Operaciones", "title": "Documenta un proceso repetible",
        "description": "Convierte una actividad que depende de ti en un estándar de trabajo.",
        "challenge": ("operations", "technical"),
        "fields": [
            field("process", "Proceso que quieres estandarizar", "Empieza con un proceso acotado, administrativo o de coordinación.", "Recepción y asignación de solicitudes de servicio."),
            field("trigger", "Inicio, entradas y responsable", "Identifica cuándo comienza, qué información necesita y qué rol lo ejecuta.", "Nueva solicitud; tipo de servicio y disponibilidad; coordinador."),
            field("steps", "Pasos básicos del proceso", "Describe la secuencia en tu negocio. No incluyas instrucciones peligrosas ni datos personales.", "Registrar solicitud; confirmar disponibilidad; asignar; documentar cierre.", True),
            field("quality", "Criterio de calidad y escalamiento", "¿Qué evidencia demuestra que terminó bien y cuándo hay que escalar?", "Orden completa antes de asignar; consultas especiales al responsable.", True),
        ],
        "example_action": "Probar el proceso con una solicitud real y corregir un paso.",
        "example_evidence": "Checklist revisado y resultado de la prueba documentado.",
        "tool": ("calculators:run", "recupera-tiempo", "Simula el tiempo que puedes recuperar"),
    },
    {
        "slug": "finanzas", "world": "Mundo Finanzas", "title": "Revisa la rentabilidad de un servicio",
        "description": "Especifica qué costos y margen debes verificar antes de volver a cotizar.",
        "challenge": ("finance",),
        "fields": [
            field("service", "Servicio que vas a revisar", "Elige un servicio representativo; no añadas datos del cliente.", "Mantenimiento de refrigeración comercial."),
            field("costs", "Costos que debes confirmar", "Enumera materiales, horas, costo por hora y otros gastos; evita duplicarlos.", "Mano de obra, tiempo de traslado, consumibles.", True),
            field("gap", "Dato que todavía no conoces con certeza", "Distingue un costo real de una estimación.", "Horas realmente facturables al mes."),
            field("review", "Decisión que revisarás con el cálculo", "Indica qué quieres comprobar, sin asumir que el cálculo garantiza rentabilidad.", "Si el precio cubre los costos incluidos y el margen objetivo."),
        ],
        "example_action": "Calcular el costo por hora y revisar el precio de un servicio.",
        "example_evidence": "Cotización revisada con costos verificados y margen documentado.",
        "tool": ("quote", "", "Cotiza con Ganancia"),
    },
    {
        "slug": "equipo", "world": "Mundo Equipo", "title": "Prepara una tarea para delegar",
        "description": "Define el responsable, los límites y cómo comprobarás la calidad sin hacerlo todo tú.",
        "challenge": ("team",),
        "fields": [
            field("task", "Tarea que quieres dejar de ejecutar personalmente", "Elige una actividad repetible que pueda realizar una persona capacitada.", "Confirmar disponibilidad y seguimiento de agenda."),
            field("role", "Rol responsable y recursos necesarios", "Define un rol, no una persona identificable.", "Coordinación; acceso a agenda e instructivo."),
            field("training", "Entrenamiento y supervisión", "Describe cómo enseñarás el proceso y revisarás los primeros resultados.", "Demostrar una vez; practicar con supervisión; revisar resultados.", True),
            field("limits", "Criterios de calidad y decisiones que debe escalar", "Limita el alcance y reserva tareas técnicas reguladas al personal autorizado.", "Registrar confirmación; escalar cambios de precio al responsable.", True),
        ],
        "example_action": "Hacer una prueba supervisada de la tarea.",
        "example_evidence": "Tarea realizada según el checklist y revisión de calidad registrada.",
        "tool": ("calculators:run", "recupera-tiempo", "Simula el tiempo que puedes recuperar"),
    },
]

BY_SLUG = {world["slug"]: world for world in WORLDS}
RECOMMENDED = {challenge: world["slug"] for world in WORLDS for challenge in world["challenge"]}
