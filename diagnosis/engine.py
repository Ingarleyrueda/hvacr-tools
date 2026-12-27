SAFETY_NOTES = [
    "Detener el trabajo ante condiciones inseguras y seguir la normativa y el protocolo de tu empresa.",
    "El manejo de refrigerante y la intervención eléctrica requieren personal capacitado y las herramientas adecuadas.",
    "Esta guía es de apoyo técnico y no reemplaza el diagnóstico en campo ni el criterio de un profesional habilitado.",
]


def _readings(session):
    readings = session.readings or {}
    return {key: value for key, value in readings.items() if value not in ("", None)}


def build_checklist(session):
    symptoms = set(session.symptoms or [])
    readings = _readings(session)

    items = [
        "Confirmar el objetivo del servicio y la configuración del termostato (modo, setpoint y fuente de alimentación).",
        "Revisar filtros, rejillas y restricciones de flujo de aire antes de sospechar del refrigerante.",
        "Verificar protecciones, cables y conexiones eléctricas sin exponerse a tensión.",
        "Registrar las lecturas con el equipo en operación y compararlas con las tablas del fabricante.",
    ]

    if "no_enfria" in symptoms:
        items += [
            "Revisar el equipo exterior: ventilador, compresor y protecciones.",
            "Revisar los datos de sobrecalentamiento y subenfriamiento, si fueron tomados por personal autorizado, con las referencias del fabricante.",
            "Comprobar el flujo de aire, limpieza de serpentines y válvula de inversión si aplica.",
        ]

    if "no_calienta" in symptoms:
        items += [
            "Verificar la fuente de calor (gas, electricidad o bomba de calor) y su protección.",
            "Revisar encendido, chispa, presión de gas o válvula de inversión según el tipo.",
            "Comprobar resistencias auxiliares y configuraciones de modo calor.",
        ]

    if "fugas" in symptoms:
        items += [
            "Buscar fugas con detección adecuada y no ventear refrigerante al ambiente.",
            "Asegurar recuperación y recarga por personal certificado.",
            "Registrar la cantidad estimada y el mantenimiento antes de recargar.",
        ]

    if "ruido" in symptoms or "vibracion" in symptoms:
        items += [
            "Revisar soportes, abrazaderos, palas y piezas sueltas.",
            "Aislar el origen del ruido antes de cambiar componentes.",
        ]

    if "alto_consumo" in symptoms:
        items += [
            "Revisar serpentines, filtros, fugas de ductos y configuraciones de control.",
            "Verificar corriente de compresor contra las especificaciones del fabricante.",
        ]

    if "humedad" in symptoms:
        items += [
            "Revisar flujo de aire, serpentina y carga de refrigerante.",
            "Confirmar que el sistema está en modo enfriamiento y con el volumen de aire adecuado.",
        ]

    if readings:
        items.append(
            "Comparar las lecturas registradas con el rango del fabricante; si están fuera de rango, no ajustar a ciegas."
        )
    else:
        items.append("Registrar temperaturas de entrada/salida y superheat/subcool si el equipo lo permite.")

    return {
        "steps": items,
        "next_steps": [
            "Documentar hallazgos, lecturas y acciones realizadas.",
            "Escalar al técnico responsable si el hallazgo exige refacción, gas o trabajo eléctrico especial.",
        ],
    }

