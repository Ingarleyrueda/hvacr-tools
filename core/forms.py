from django import forms
from django.utils import timezone

from .models import AREAS, BusinessAssessment, BusinessQuote, MonthlyBusinessMetrics


class AssessmentForm(forms.ModelForm):
    class Meta:
        model = BusinessAssessment
        exclude = ["user", "created_at"]
        widgets = {"commitment": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key, label, question in AREAS:
            self.fields[key] = forms.IntegerField(
                label=label, help_text=question, min_value=0, max_value=10,
                initial=5, widget=forms.NumberInput(attrs={"type": "range", "min": 0, "max": 10, "step": 1, "class": "score-slider"})
            )


class QuoteForm(forms.ModelForm):
    class Meta:
        model = BusinessQuote
        exclude = ["user", "created_at"]

    def clean(self):
        cleaned = super().clean()
        if all(name in cleaned for name in ("materials", "hours", "hourly_cost", "other_costs")):
            if cleaned["materials"] + cleaned["hours"] * cleaned["hourly_cost"] + cleaned["other_costs"] <= 0:
                raise forms.ValidationError("Ingresa al menos un costo positivo.")
        return cleaned


class MetricsForm(forms.ModelForm):
    month = forms.DateField(input_formats=["%Y-%m", "%Y-%m-%d"], widget=forms.DateInput(format="%Y-%m", attrs={"type": "month"}))

    class Meta:
        model = MonthlyBusinessMetrics
        exclude = ["user"]

    def clean_month(self):
        month = self.cleaned_data["month"].replace(day=1)
        if month > timezone.localdate().replace(day=1):
            raise forms.ValidationError("El mes no puede estar en el futuro.")
        return month

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("jobs_delegated", 0) > cleaned.get("jobs_total", 0):
            self.add_error("jobs_delegated", "No puede superar los servicios realizados.")
        return cleaned


from .models import MentorshipPlan, MentorshipTask, MentorFeedback


class MentorshipPlanForm(forms.ModelForm):
    class Meta:
        model = MentorshipPlan
        fields = ["goal"]
        widgets = {"goal": forms.Textarea(attrs={"rows": 3, "placeholder": "Ej. Recuperar 10 horas semanales y mejorar el margen."})}


class MentorshipTaskForm(forms.ModelForm):
    class Meta:
        model = MentorshipTask
        fields = ["title", "description", "week"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class MentorFeedbackForm(forms.ModelForm):
    class Meta:
        model = MentorFeedback
        fields = ["message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}
