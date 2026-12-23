from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from .definitions import BY_SLUG, REGISTRY
from .models import CalculationRun


@login_required
def calculator_list(request):
    return render(request, "calculators/list.html", {"calculators": REGISTRY})


@require_http_methods(["GET", "POST"])
@login_required
def calculator_run(request, slug):
    calc = BY_SLUG.get(slug)
    if calc is None:
        raise Http404

    raw = {}
    errors = []
    results = None

    if request.method == "POST":
        raw = {field["name"]: request.POST.get(field["name"], "") for field in calc["inputs"]}
        values = {}
        for field in calc["inputs"]:
            name = field["name"]
            text = raw.get(name, "").strip()
            if field.get("choices"):
                if text not in field["choices"]:
                    errors.append(f"{field['label']}: opción inválida.")
                else:
                    values[name] = text
                continue
            if text == "":
                errors.append(f"{field['label']}: es obligatorio.")
                continue
            try:
                values[name] = float(text.replace(",", "."))
                if values[name] < float(field.get("min", 0)):
                    errors.append(f"{field['label']}: no puede ser negativo.")
            except ValueError:
                errors.append(f"{field['label']}: debe ser un número.")

        if not errors:
            try:
                results = calc["compute"](values)
                CalculationRun.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    calculator_slug=calc["slug"],
                    calculator_name=calc["name"],
                    inputs=values,
                    results=results,
                    assumptions=calc["assumptions"],
                    warnings=calc["warnings"],
                )
            except Exception as exc:
                errors.append(f"No se pudo calcular: {exc}")

    return render(
        request,
        "calculators/run.html",
        {
            "calc": calc,
            "raw": raw,
            "errors": errors,
            "results": results,
        },
    )
