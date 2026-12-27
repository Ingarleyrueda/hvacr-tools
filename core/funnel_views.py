"""Onboarding and mentor prospect management for Ignición."""
import re

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import OuterRef, Subquery, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from academy.booking import booking_url
from billing.programs import current_program

from .mentorship import can_mentor
from .models import BusinessAssessment, BusinessWorksheet, ProspectProfile
from .business_guides import BY_SLUG as WORKSHEET_WORLDS

class ProspectForm(forms.ModelForm):
    class Meta:
        model = ProspectProfile
        fields = ("role", "revenue", "team", "challenge", "goal", "whatsapp", "contact_opt_in")
        widgets = {"goal": forms.Textarea(attrs={"rows": 3, "placeholder": "Ej. Delegar instalaciones y mejorar mi utilidad"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("role", "revenue", "team", "challenge", "goal"):
            self.fields[name].required = True
        self.fields["whatsapp"].widget.attrs.update({"type": "tel", "autocomplete": "tel", "placeholder": "+1 555 000 0000"})
        self.fields["contact_opt_in"].help_text = "Opcional. Puedes retirar este permiso editando tu perfil."

    def clean(self):
        data = super().clean()
        phone = data.get("whatsapp", "").strip()
        if not data.get("contact_opt_in"):
            # Do not retain contact details once permission is withdrawn.
            data["whatsapp"] = ""
        elif not re.fullmatch(r"\+[0-9][0-9 ()-]{6,24}", phone) or not 7 <= len(re.sub(r"[^0-9]", "", phone)) <= 15:
            self.add_error("whatsapp", "Ingresa un número válido con código de país (por ejemplo, +1).")
        return data


@require_GET
def start(request):
    if request.user.is_authenticated:
        return redirect("lead_profile")
    return render(request, "core/funnel_start.html")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    lead = ProspectProfile.objects.filter(user=request.user).first()
    if request.method == "POST":
        if request.POST.get("action") == "skip":
            ProspectProfile.objects.get_or_create(user=request.user)
            return redirect("funnel_tools")
        form = ProspectForm(request.POST, instance=lead)
        if form.is_valid():
            now = timezone.now()
            with transaction.atomic():
                target, _ = ProspectProfile.objects.get_or_create(user=request.user)
                records = ProspectProfile.objects.filter(pk=target.pk)
                # Update answers only, so concurrent mentor changes are not overwritten.
                records.update(**form.cleaned_data, updated_at=now)
                records.filter(completed_at__isnull=True).update(completed_at=now)
                records.filter(stage=ProspectProfile.Stage.NEW).update(stage=ProspectProfile.Stage.PROFILE)
            messages.success(request, "Tu perfil está guardado. Ya puedes explorar las herramientas.")
            return redirect("funnel_tools")
    else:
        form = ProspectForm(instance=lead)
    return render(request, "core/funnel_profile.html", {"form": form, "lead": lead})


@never_cache
@login_required
@require_GET
def tools(request):
    lead = ProspectProfile.objects.filter(user=request.user).first()
    assessment = BusinessAssessment.objects.filter(user=request.user).first()
    recommendations = {
        "technical": ("Documenta un proceso repetible", "business_worksheet", "Transforma tu experiencia técnica en estándares de trabajo para tu equipo.", "operaciones"),
        "finance": ("Cotiza con Ganancia", "quote", "Empieza con los costos reales y el margen de un servicio."),
        "sales": ("Planifica tu meta de ventas", "calculators:run", "Convierte tu meta de facturación en ventas y cotizaciones a realizar.", "meta-ventas"),
        "marketing": ("Planifica tu meta de ventas", "calculators:run", "Define cuántas cotizaciones necesitas generar al mes.", "meta-ventas"),
        "operations": ("Recupera tiempo fuera de la VAN", "calculators:run", "Explora cuántas horas podrías recuperar mediante delegación.", "recupera-tiempo"),
        "team": ("Recupera tiempo fuera de la VAN", "calculators:run", "Empieza por detectar tareas repetibles que puedes delegar.", "recupera-tiempo"),
    }
    recommendation = recommendations.get(lead.challenge if lead else "", (
        "Termómetro Empresarial", "assessment", "Identifica qué áreas de tu empresa requieren atención y elige un compromiso concreto.",
    ))
    worksheets = BusinessWorksheet.objects.filter(user=request.user, world__in=WORKSHEET_WORLDS)
    return render(request, "core/funnel_tools.html", {
        "worksheets_prepared": worksheets.count(), "worksheets_completed": worksheets.filter(completed=True).count(),
        "worksheets_total": len(WORKSHEET_WORLDS),
        "lead": lead, "assessment": assessment, "recommendation": recommendation,
        "booking_url": booking_url(), "program": current_program(request.user),
    })


@never_cache
@login_required
@require_GET
def prospects(request):
    if not can_mentor(request.user):
        raise PermissionDenied
    leads = ProspectProfile.objects.select_related("user").annotate(
        latest_assessment_id=Subquery(
            BusinessAssessment.objects.filter(user_id=OuterRef("user_id"))
            .order_by("-created_at", "-pk").values("pk")[:1]
        )
    )
    filters = {"stage": ProspectProfile.Stage.choices, "role": ProspectProfile.Role.choices,
               "revenue": ProspectProfile.Revenue.choices, "challenge": ProspectProfile.Challenge.choices}
    query = request.GET.get("q", "").strip()[:150]
    if query:
        leads = leads.filter(Q(user__username__icontains=query) | Q(user__first_name__icontains=query) |
                             Q(user__last_name__icontains=query))
    selected = {}
    for field, choices in filters.items():
        value = request.GET.get(field, "")
        if value in dict(choices):
            selected[field] = value
            leads = leads.filter(**{field: value})
    page = Paginator(leads, 25).get_page(request.GET.get("page"))
    assessments = BusinessAssessment.objects.in_bulk([row.latest_assessment_id for row in page if row.latest_assessment_id])
    for row in page:
        row.latest_assessment = assessments.get(row.latest_assessment_id)
    counts = ProspectProfile.objects.all()
    filter_data = [(field, choices, selected.get(field, "")) for field, choices in filters.items()]
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "core/funnel_prospects.html", {
        "page": page, "filter_data": filter_data, "query": query, "params": params.urlencode(),
        "stages": ProspectProfile.Stage.choices, "total": counts.count(),
        "completed": counts.filter(completed_at__isnull=False).count(),
        "confirmed": counts.filter(stage=ProspectProfile.Stage.CONFIRMED).count(),
        "attended": counts.filter(stage=ProspectProfile.Stage.ATTENDED).count(),
    })


@login_required
@require_POST
def change_stage(request, pk):
    if not can_mentor(request.user):
        raise PermissionDenied
    lead = get_object_or_404(ProspectProfile, pk=pk)
    value = request.POST.get("stage")
    if value not in ProspectProfile.Stage.values:
        messages.error(request, "Estado inválido.")
    elif value == ProspectProfile.Stage.PROFILE and not lead.completed_at:
        messages.error(request, "El prospecto aún no ha completado su perfil.")
    else:
        ProspectProfile.objects.filter(pk=pk).update(stage=value, updated_at=timezone.now())
        messages.success(request, "Estado actualizado manualmente.")
    return redirect("mentor_prospects")



