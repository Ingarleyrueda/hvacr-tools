from calendar import monthrange
from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from .models import ProgramAssignment


def current_program(user):
    if not user.is_authenticated or not user.is_active:
        return None
    program = ProgramAssignment.objects.filter(user=user, ended_at__isnull=True).first()
    return program if program and program.effective else None


def six_month_end(start):
    month_index = start.month - 1 + 6
    year, month = start.year + month_index // 12, month_index % 12 + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


class ProgramAssignmentForm(forms.Form):
    tier = forms.ChoiceField(label="Programa contratado", choices=ProgramAssignment.Tier.choices)
    starts_on = forms.DateField(label="Inicio del programa", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), input_formats=["%Y-%m-%d"])
    confirmed = forms.BooleanField(label="Verifiqué personalmente la contratación. Esta acción no realiza un cobro.")


@transaction.atomic
def assign_program(student, mentor, tier, starts_on):
    get_user_model().objects.select_for_update().get(pk=student.pk)
    existing = ProgramAssignment.objects.filter(user=student, ended_at__isnull=True).first()
    if existing and existing.tier == tier and existing.starts_on == starts_on:
        return existing
    if existing:
        existing.ended_at = timezone.now()
        existing.save(update_fields=["ended_at"])
    return ProgramAssignment.objects.create(user=student, assigned_by=mentor, tier=tier, starts_on=starts_on,
        ends_on=None if tier == ProgramAssignment.Tier.SINGLE else six_month_end(starts_on))


@transaction.atomic
def close_program(student):
    get_user_model().objects.select_for_update().get(pk=student.pk)
    ProgramAssignment.objects.filter(user=student, ended_at__isnull=True).update(ended_at=timezone.now())
