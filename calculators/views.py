import math

from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .definitions import BY_SLUG, REGISTRY
from .models import CalculationRun


@login_required
def calculator_list(request):
    return render(request, "calculators/list.html", {
        "calculators": REGISTRY,
        "business_tools": [item for item in REGISTRY if item["category"] == "business"],
        "technical_tools": [item for item in REGISTRY if item["category"] == "technical"],
    })


def result_rows(calc, results):
    return [
        {"label": label, "value": results[key], "unit": unit, "places": places, "numeric": places is not None}
        for key, label, unit, places in calc["outputs"] if key in results
    ]


@never_cache
@require_http_methods(["GET", "POST"])
@login_required
def calculator_run(request, slug):
    calc = BY_SLUG.get(slug)
    if calc is None:
        raise Http404
    # An illustrative example populates inputs without generating or saving any result.
    example = request.method == "GET" and request.GET.get("ejemplo") == "1"
    raw = {field["name"]: field.get("example", field.get("initial", field.get("placeholder", "")))
           for field in calc["inputs"]} if example else {}
    errors = []
    results = None

    if request.method == "POST":
        raw = {field["name"]: request.POST.get(field["name"], "") for field in calc["inputs"]}
        values = {}
        for field in calc["inputs"]:
            name, label = field["name"], field["label"]
            value = raw[name].strip()
            if field.get("choices"):
                if value not in field["choices"]:
                    errors.append(f"{label}: opción inválida.")
                else:
                    values[name] = value
                continue
            if not value:
                errors.append(f"{label}: es obligatorio.")
                continue
            try:
                number = float(value.replace(",", "."))
                minimum = float(field.get("min", 0))
                maximum = float(field.get("max", 1_000_000_000))
                if not math.isfinite(number) or not minimum <= number <= maximum:
                    errors.append(f"{label}: ingresa un número entre {minimum:g} y {maximum:g}.")
                    continue
                if field.get("integer") and not number.is_integer():
                    errors.append(f"{label}: ingresa una cantidad entera.")
                    continue
                values[name] = number
            except (ValueError, OverflowError):
                errors.append(f"{label}: debe ser un número.")

        if not errors:
            try:
                results = calc["compute"](values)
                if any(isinstance(v, (int, float)) and not math.isfinite(v) for v in results.values()):
                    raise ArithmeticError("Non-finite result")
            except ValueError as exc:
                errors.append(str(exc))
                results = None
            except (ArithmeticError, OverflowError):
                errors.append("El cálculo no es válido. Revisa los datos ingresados.")
                results = None
            if results is not None:
                CalculationRun.objects.create(
                    user=request.user,
                    calculator_slug=calc["slug"],
                    calculator_name=calc["name"],
                    inputs=values,
                    results=results,
                    assumptions=calc["assumptions"],
                    warnings=calc["warnings"],
                )

    history = CalculationRun.objects.filter(user=request.user, calculator_slug=calc["slug"])[:3]
    return render(request, "calculators/run.html", {
        "calc": calc, "raw": raw, "errors": errors, "results": results,
        "rows": result_rows(calc, results) if results else [],
        "example": example,
        "history": [{"date": item.created_at, "rows": result_rows(calc, item.results)} for item in history],
    })
