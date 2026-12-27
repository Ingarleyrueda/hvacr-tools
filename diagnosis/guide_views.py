from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .guides import BY_SLUG, SAFETY_LINKS, STATUS, summarize
from .models import TechnicalGuideRun


class GuideForm(forms.ModelForm):
    class Meta:
        model = TechnicalGuideRun
        fields = ("equipment", "safety", "observations")
        widgets = {"observations": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, guide, **kwargs):
        super().__init__(*args, **kwargs)
        for i, (label, detail) in enumerate(guide["steps"]):
            self.fields[f"check_{i}"] = forms.ChoiceField(
                label=label, help_text=detail, choices=STATUS, initial=self.instance.checks.get(str(i), "pending"),
                widget=forms.Select(attrs={"data-guide-check": "1"}))

    def save(self, commit=True):
        item = super().save(commit=False)
        item.checks = {name.removeprefix("check_"): value for name, value in self.cleaned_data.items() if name.startswith("check_")}
        if commit:
            item.save()
        return item


@never_cache
@login_required
@require_GET
def guide_list(request):
    runs = TechnicalGuideRun.objects.filter(user=request.user, guide_slug__in=BY_SLUG)
    history = [{"run": run, "title": BY_SLUG[run.guide_slug]["title"]} for run in runs if run.guide_slug in BY_SLUG]
    if not history:
        return redirect("funnel_tools")
    return render(request, "diagnosis/guide_list.html", {"history": history})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def guide_run(request, slug, pk=None):
    guide = BY_SLUG.get(slug)
    if guide is None:
        raise Http404
    # Retire new technical guides without deleting saved student records.
    if pk is None:
        return redirect("funnel_tools")
    run = get_object_or_404(TechnicalGuideRun, pk=pk, user=request.user, guide_slug=slug)
    form = GuideForm(request.POST if request.method == "POST" else None, instance=run, guide=guide)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, "Registro técnico guardado.")
        return redirect("diagnosis:guide_edit", slug=slug, pk=item.pk)
    return render(request, "diagnosis/guide_run.html", {
        "guide": guide, "form": form, "run": run, "summary": summarize(guide, run.checks, run.safety),
        "step_fields": [form[f"check_{i}"] for i in range(len(guide["steps"]))],
        "safety_links": SAFETY_LINKS,
    })


@login_required
@require_POST
def guide_delete(request, slug, pk):
    item = get_object_or_404(TechnicalGuideRun, user=request.user, pk=pk, guide_slug=slug)
    if request.POST.get("confirm") != "yes":
        return redirect("diagnosis:guide_edit", slug=slug, pk=pk)
    item.delete()
    messages.success(request, "Registro eliminado.")
    return redirect("diagnosis:guide_list")
