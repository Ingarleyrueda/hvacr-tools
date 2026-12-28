import os
from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import square_sandbox


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def sandbox(request):
    named = os.getenv("FDLV_AI_PILOT_USERNAME", "").strip()
    allowed = request.user.is_superuser or (request.user.is_staff and named and request.user.get_username() == named)
    if not request.user.is_active or not allowed:
        raise PermissionDenied
    test = request.session.get("square_sandbox_test", {})
    checkout = request.session.get("square_sandbox_checkout", {})
    ctx = {"configured": square_sandbox.configured(), "connected": False, "test": test, "checkout": checkout}
    if ctx["configured"]:
        try:
            loc = square_sandbox.location()
            ctx.update(connected=True, location=loc)
            if request.method == "POST":
                if request.POST.get("action") == "checkout" and request.POST.get("confirm") == "on":
                    if checkout.get("order_id"):
                        return redirect("square_sandbox")
                    if checkout.get("location") and checkout["location"] != loc["id"]:
                        raise square_sandbox.SandboxError("La ubicación cambió; conserva la misma para reintentar.")
                    checkout = {"run_key": checkout.get("run_key") or uuid4().hex, "location": loc["id"]}
                    request.session["square_sandbox_checkout"] = checkout
                    request.session.save()
                    checkout.update(square_sandbox.create_test_checkout(loc["id"], checkout["run_key"]))
                    request.session["square_sandbox_checkout"] = checkout
                    return redirect("square_sandbox")
                if request.POST.get("action") != "run" or request.POST.get("confirm") != "on":
                    raise square_sandbox.SandboxError("Confirma que deseas ejecutar la prueba simulada.")
                if test.get("subscription_id"):
                    return redirect("square_sandbox")
                if test.get("location") and test["location"] != loc["id"]:
                    raise square_sandbox.SandboxError("La ubicación cambió; conserva la misma para reintentar.")
                test = {"run_key": test.get("run_key") or uuid4().hex, "location": loc["id"]}
                request.session["square_sandbox_test"] = test
                request.session.save()
                test["subscription_id"] = square_sandbox.create_test_subscription(loc["id"], test["run_key"])
                request.session["square_sandbox_test"] = test
                return redirect("square_sandbox")
            if test.get("subscription_id"):
                ctx["result"] = square_sandbox.inspect_subscription(test["subscription_id"])
        except square_sandbox.SandboxError as exc:
            ctx["error"] = str(exc)
    if request.method == "GET" and ctx["connected"] and checkout.get("order_id"):
        try:
            if not square_sandbox.sandbox_checkout_url(checkout.get("url")):
                raise square_sandbox.SandboxError("Enlace de checkout Sandbox no válido.")
            ctx["checkout_url"] = checkout["url"]
            ctx["checkout_result"] = square_sandbox.inspect_checkout(checkout["order_id"], checkout["location"])
        except square_sandbox.SandboxError as exc:
            ctx["checkout_error"] = str(exc)
    return render(request, "billing/sandbox.html", ctx)
