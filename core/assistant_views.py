import os

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_http_methods, require_POST

from billing.access import has_pro_access, PRO_MONTHLY_AI_LIMIT, PRO_DAILY_AI_LIMIT
from .assistant import TOOLS, ai_available, guided_response, provider_response, reserve_usage, commercial_ai_limits, AssistantLimit, AssistantUnavailable
from .models import AssistantRun, BusinessAssessment


def pilot_ai_allowed(user):
    """Fail closed: only the explicitly named active administrator can use paid IA."""
    username = os.getenv("FDLV_AI_PILOT_USERNAME", "").strip()
    return bool(
        username and user.is_authenticated and user.is_active and user.is_staff
        and user.get_username() == username and has_pro_access(user)
    )


def paid_ai_allowed(user):
    # Keep the named administrator's private trial separate from paid access.
    return bool(commercial_ai_limits() and not user.is_staff and has_pro_access(user))


def student_test_allowed(user):
    """Temporary non-billing test; never grants a subscription or staff privileges."""
    if not user.is_authenticated or not user.is_active or user.is_staff or user.is_superuser:
        return False
    user_id = os.getenv("FDLV_AI_STUDENT_TEST_USER_ID", "").strip()
    if not user_id or user_id != str(user.pk):
        return False
    try:
        until = parse_datetime(os.getenv("FDLV_AI_STUDENT_TEST_UNTIL", ""))
    except (TypeError, ValueError):
        return False
    return bool(until and timezone.is_aware(until) and timezone.now() < until
                and not has_pro_access(user))


def ai_allowed(user):
    return pilot_ai_allowed(user) or paid_ai_allowed(user) or student_test_allowed(user)


class AssistantForm(forms.Form):
    topic = forms.ChoiceField(label="Selecciona el tema")
    query = forms.CharField(max_length=1800, widget=forms.Textarea(attrs={"rows": 5}))
    mode = forms.ChoiceField(label="Tipo de respuesta", choices=[("guided", "Guía interactiva gratuita")], widget=forms.RadioSelect)
    consent = forms.BooleanField(label="Acepto enviar esta consulta y el contexto seleccionado a OpenAI para generar la respuesta.", required=False)
    context = forms.BooleanField(label="Incluir las áreas prioritarias de mi último Termómetro, sin nombres ni datos financieros.", required=False)

    def __init__(self, *args, tool, available, **kwargs):
        super().__init__(*args, **kwargs)
        info = TOOLS[tool]
        self.fields["topic"].choices = [(key, value[0]) for key, value in info["topics"].items()]
        self.fields["query"].label = info["label"]
        self.fields["query"].widget.attrs["placeholder"] = info["placeholder"]
        if available:
            self.fields["mode"].choices += [("ai", "Respuesta con IA conectada")]
        if tool != "coach":
            del self.fields["context"]
        if not available:
            del self.fields["consent"]

    def clean(self):
        data = super().clean()
        if data.get("mode") == "ai" and not data.get("consent"):
            self.add_error("consent", "Confirma antes de enviar contenido a la IA externa.")
        return data


@login_required
def assistant_home(request):
    pro_access = has_pro_access(request.user)
    return render(request, "core/assistant_home.html", {"tools": TOOLS.items(), "available": ai_available() and ai_allowed(request.user), "pro_access": pro_access, "student_test": student_test_allowed(request.user)})


@login_required
@require_http_methods(["GET", "POST"])
def assistant_tool(request, tool):
    if tool not in TOOLS:
        raise Http404
    info = TOOLS[tool]
    pro_access = has_pro_access(request.user)
    available = ai_available() and ai_allowed(request.user)
    selected = request.GET.get("topic")
    initial = {"topic": selected if selected in info["topics"] else next(iter(info["topics"])), "mode": "guided"}
    form = AssistantForm(request.POST if request.method == "POST" else None, tool=tool, available=available, initial=initial)
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        mode, topic, query = values["mode"], values["topic"], values["query"]
        context = ""
        if values.get("context") and tool == "coach":
            assessment = BusinessAssessment.objects.filter(user=request.user).first()
            if assessment:
                context = "Áreas prioritarias registradas: " + ", ".join(f"{label} ({score}/10)" for score, label in assessment.priorities)
        try:
            if mode == "ai":
                if not ai_available() or not ai_allowed(request.user):
                    raise AssistantUnavailable("La IA no está disponible para tu cuenta.")
                reserve_usage(request.user.pk, commercial=paid_ai_allowed(request.user),
                              student_test=student_test_allowed(request.user))
                result = provider_response(tool, topic, query, context)
            else:
                if AssistantRun.objects.filter(user=request.user, mode="guided", created_at__date=timezone.localdate()).count() >= 30:
                    raise AssistantLimit("Alcanzaste el máximo diario de guías locales.")
                result = guided_response(tool, topic, query, context)
            item = AssistantRun.objects.create(user=request.user, tool=tool, topic=topic, query=query, mode=mode, result=result)
            return redirect("assistant_result", run_id=item.pk)
        except (AssistantLimit, AssistantUnavailable) as exc:
            form.add_error(None, str(exc))
    return render(request, "core/assistant_tool.html", {"tool": tool, "info": info, "topics": info["topics"].items(), "form": form, "available": available, "pro_access": pro_access, "pilot_ai": pilot_ai_allowed(request.user), "student_test": student_test_allowed(request.user), "monthly_limit": PRO_MONTHLY_AI_LIMIT, "daily_limit": PRO_DAILY_AI_LIMIT,
        "history": AssistantRun.objects.filter(user=request.user, tool=tool)[:10]})


@login_required
def assistant_result(request, run_id):
    item = get_object_or_404(AssistantRun, pk=run_id, user=request.user)
    if item.tool not in TOOLS:
        raise Http404
    info = TOOLS[item.tool]
    return render(request, "core/assistant_result.html", {"item": item, "info": info, "topic_label": info["topics"].get(item.topic, (item.topic, ""))[0]})


@login_required
@require_POST
def assistant_delete(request, run_id):
    item = get_object_or_404(AssistantRun, pk=run_id, user=request.user)
    tool = item.tool
    item.delete()
    messages.success(request, "Consulta eliminada de tu historial.")
    return redirect("assistant_tool", tool=tool)
