from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from .engine import SAFETY_NOTES, build_checklist
from .models import DiagnosisResult, DiagnosisSession

SYMPTOMS = [
    ("no_enfria", "No enfría"),
    ("no_calienta", "No calienta"),
    ("fugas", "Posible fuga"),
    ("ruido", "Ruido"),
    ("vibracion", "Vibración"),
    ("alto_consumo", "Consumo alto"),
    ("humedad", "Humedad / dehumidificación"),
    ("otro", "Otro"),
]

READING_FIELDS = [
    ("suction_temp_f", "Temperatura de succión (°F)"),
    ("discharge_temp_f", "Temperatura de descarga (°F)"),
    ("liquid_temp_f", "Temperatura de líquido (°F)"),
    ("outdoor_temp_f", "Temperatura exterior (°F)"),
    ("indoor_temp_f", "Temperatura interior (°F)"),
    ("delta_t_f", "Diferencia de temperatura (°F)"),
    ("superheat_f", "Superheat (°F)"),
    ("subcool_f", "Subcool (°F)"),
]


@login_required
@require_http_methods(["GET", "POST"])
def new_session(request):
    session = None
    result = None
    errors = []

    if request.method == "POST":
        symptoms = request.POST.getlist("symptoms")
        readings = {}
        for name, _label in READING_FIELDS:
            text = request.POST.get(name, "").strip()
            if text:
                try:
                    readings[name] = float(text.replace(",", "."))
                except ValueError:
                    errors.append(f"{_label}: debe ser un número.")

        if not symptoms:
            errors.append("Elegí al menos un síntoma.")
        if not request.POST.get("equipment_brand", "").strip():
            errors.append("Informá la marca del equipo.")
        if not request.POST.get("equipment_model", "").strip():
            errors.append("Informá el modelo del equipo.")

        if not errors:
            session = DiagnosisSession(
                user=request.user,
                equipment_brand=request.POST.get("equipment_brand", "").strip(),
                equipment_model=request.POST.get("equipment_model", "").strip(),
                refrigerant=request.POST.get("refrigerant", DiagnosisSession.Refrigerant.R410A),
                system_type=request.POST.get("system_type", DiagnosisSession.SystemType.COMERCIAL),
                symptoms=symptoms,
                readings=readings,
                notes=request.POST.get("notes", "").strip(),
            )
            session.save()
            result = DiagnosisResult(session=session, checklist=build_checklist(session), safety_notes=SAFETY_NOTES)
            result.save()
            return render(
                request,
                "diagnosis/result.html",
                {"session": session, "result": result},
            )

    return render(
        request,
        "diagnosis/form.html",
        {
            "symptoms": SYMPTOMS,
            "reading_fields": READING_FIELDS,
            "errors": errors,
            "session": session,
        },
    )
