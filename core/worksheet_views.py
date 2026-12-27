from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .business_guides import BY_SLUG, RECOMMENDED, WORLDS
from .models import BusinessWorksheet, ProspectProfile


class WorksheetForm(forms.Form):
    action = forms.CharField(label="Mi próxima acción concreta", max_length=300)
    due_on = forms.DateField(label="Fecha objetivo", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    evidence = forms.CharField(label="¿Cómo sabré que la completé?", max_length=500,
                               widget=forms.Textarea(attrs={"rows": 2}))
    completed = forms.BooleanField(label="Ya ejecuté esta acción", required=False)

    def __init__(self, *args, guide, **kwargs):
        super().__init__(*args, **kwargs)
        for item in guide["fields"]:
            attrs = {"placeholder": item["example"]}
            widget = forms.Textarea(attrs={**attrs, "rows": 3}) if item["multiline"] else forms.TextInput(attrs=attrs)
            self.fields[item["key"]] = forms.CharField(label=item["label"], help_text=item["help"],
                                                        max_length=700, widget=widget)
        self.fields["action"].widget.attrs["placeholder"] = guide["example_action"]
        self.fields["evidence"].widget.attrs["placeholder"] = guide["example_evidence"]


@never_cache
@login_required
@require_GET
def worksheet_list(request):
    saved = {row.world: row for row in BusinessWorksheet.objects.filter(user=request.user, world__in=BY_SLUG)}
    lead = ProspectProfile.objects.filter(user=request.user).first()
    recommended = RECOMMENDED.get(lead.challenge if lead else "", "termostato")
    ordered = [{"guide": item, "record": saved.get(item["slug"]),
                "recommended": item["slug"] == recommended} for item in WORLDS]
    return render(request, "core/worksheet_list.html", {
        "worlds": ordered, "prepared": len(saved), "completed": sum(item.completed for item in saved.values()),
        "total": len(WORLDS), "today": timezone.localdate(),
    })


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def worksheet(request, slug):
    guide = BY_SLUG.get(slug)
    if guide is None:
        raise Http404
    item = BusinessWorksheet.objects.filter(user=request.user, world=slug).first()
    initial = {}
    if item:
        initial = {**item.answers, "action": item.action, "due_on": item.due_on,
                   "evidence": item.evidence, "completed": item.completed}
    form = WorksheetForm(request.POST if request.method == "POST" else None, guide=guide, initial=initial)
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        BusinessWorksheet.objects.update_or_create(user=request.user, world=slug, defaults={
            "answers": {field["key"]: values[field["key"]] for field in guide["fields"]},
            "action": values["action"], "due_on": values["due_on"], "evidence": values["evidence"],
            "completed": values["completed"],
        })
        messages.success(request, "Tu guía y tu próximo compromiso están guardados.")
        return redirect("business_worksheet", slug=slug)
    summary = [{"label": field["label"], "answer": item.answers.get(field["key"], "")}
               for field in guide["fields"]] if item else []
    return render(request, "core/worksheet.html", {
        "guide": guide, "form": form, "record": item,
        "questions": [form[field["key"]] for field in guide["fields"]],
        "summary": summary, "today": timezone.localdate(),
    })


@login_required
@require_POST
def worksheet_delete(request, slug):
    if slug not in BY_SLUG:
        raise Http404
    item = get_object_or_404(BusinessWorksheet, user=request.user, world=slug)
    if request.POST.get("confirm") == "yes":
        item.delete()
        messages.success(request, "Guía eliminada de tu cuenta.")
        return redirect("business_worksheets")
    return redirect("business_worksheet", slug=slug)
