from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from core.models import BusinessAssessment
from core.mentorship import can_mentor
from billing.access import has_access
from billing.programs import current_program
from billing.models import ProgramAssignment
from django.contrib.auth import get_user_model
from django.utils import timezone
from django import forms

from .booking import WORLDS, SQUARE_CATALOGUE_URL, SQUARE_PACKAGE_URL, BookingConfigurationForm, MentoringRequestForm, booking_url
from .models import BookingConfiguration, Enrollment, Lesson, MentoringRequest, Mundo


def actual_lessons(mundo):
    # Hide only the exact seeded placeholder; future real content remains intact.
    return mundo.lessons.filter(published=True).exclude(title="Bienvenida", content="Contenido pendiente de cargar.", video_url="")


def mundo_list(request):
    mundos = list(Mundo.objects.all())
    for mundo in mundos:
        metadata = WORLDS.get(mundo.slug)
        mundo.session_description = metadata[1] if metadata else mundo.description
    priorities = []
    if request.user.is_authenticated:
        assessment = BusinessAssessment.objects.filter(user=request.user).first()
        if assessment:
            matches = [(getattr(assessment, meta[2]), mundo) for mundo in mundos if (meta := WORLDS.get(mundo.slug))]
            priorities = sorted(matches, key=lambda item: item[0])[:2]
    return render(request, "academy/list.html", {"mundos": mundos, "priorities": priorities})


@login_required
@require_http_methods(["GET", "POST"])
def mundo_detail(request, slug):
    mundo = get_object_or_404(Mundo, slug=slug)
    lessons = actual_lessons(mundo)
    if has_access(request.user):
        Enrollment.objects.get_or_create(user=request.user, mundo=mundo)
    program = current_program(request.user)
    form = MentoringRequestForm(request.POST if request.method == "POST" else None, program=program)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                get_user_model().objects.select_for_update().get(pk=request.user.pk)
                current = current_program(request.user)
                if (current.pk if current else None) != (program.pk if program else None):
                    form.add_error(None, "Tu programa cambió. Recarga la página.")
                elif MentoringRequest.objects.filter(user=request.user, status=MentoringRequest.Status.PENDING).count() >= 12:
                    form.add_error(None, "Ya tienes varias solicitudes pendientes. Espera la revisión del mentor.")
                elif current and not current.package and current.mentoring_requests.exclude(status__in=["withdrawn", "declined"]).exists():
                    form.add_error(None, "La sesión de este programa ya fue solicitada. Contacta al mentor.")
                else:
                    item = form.save(commit=False)
                    item.user = request.user
                    item.mundo = mundo
                    item.assignment = current
                    item.save()
                    messages.success(request, "Solicitud registrada. Todavía no es una cita confirmada ni un cobro.")
                    return redirect("academy:detail", slug=slug)
        except IntegrityError:
            form.add_error(None, "Ya tienes una solicitud pendiente de este tipo para este mundo.")
    metadata = WORLDS.get(mundo.slug)
    return render(request, "academy/detail.html", {
        "mundo": mundo, "description": metadata[1] if metadata else mundo.description,
        "lessons": lessons if has_access(request.user) else [], "form": form,
        "booking_url": booking_url() if not program else "", "program": program,
        "package_url": SQUARE_PACKAGE_URL if program and program.package else "",
        "requests": MentoringRequest.objects.filter(user=request.user, mundo=mundo)[:10],
    })


@login_required
def lesson_detail(request, slug, lesson_id):
    mundo = get_object_or_404(Mundo, slug=slug)
    if not has_access(request.user):
        return redirect("memberships")
    lesson = get_object_or_404(actual_lessons(mundo), pk=lesson_id)
    Enrollment.objects.get_or_create(user=request.user, mundo=mundo)
    return render(request, "academy/lesson.html", {"mundo": mundo, "lesson": lesson})


@login_required
@require_POST
def withdraw_request(request, request_id):
    item = get_object_or_404(MentoringRequest, pk=request_id, user=request.user)
    MentoringRequest.objects.filter(pk=item.pk, status__in=[MentoringRequest.Status.PENDING, MentoringRequest.Status.REVIEWED, MentoringRequest.Status.APPROVED]).update(status=MentoringRequest.Status.WITHDRAWN)
    messages.info(request, "Solicitud retirada en el software. Si reservaste una cita en Square, cancélala también allí.")
    return redirect("academy:detail", slug=item.mundo.slug)


@login_required
@require_http_methods(["GET", "POST"])
def mentor_requests(request):
    if not can_mentor(request.user):
        raise PermissionDenied
    configured_url = booking_url()
    form = BookingConfigurationForm(request.POST if request.method == "POST" and request.POST.get("action") == "configure" else None,
        initial={"single_session_url": configured_url})
    if request.method == "POST":
        if request.POST.get("action") == "configure":
            if form.is_valid():
                BookingConfiguration.objects.update_or_create(pk=1, defaults={"single_session_url": form.cleaned_data.get("single_session_url", "")})
                messages.success(request, "Configuración de reservas guardada.")
                return redirect("academy:mentor_requests")
        elif request.POST.get("action") in ("review", "approve", "decline", "complete"):
            pk = request.POST.get("id", "")
            action = request.POST["action"]
            if pk.isdigit():
                initial = get_object_or_404(MentoringRequest, pk=int(pk))
                with transaction.atomic():
                    get_user_model().objects.select_for_update().get(pk=initial.user_id)
                    item = MentoringRequest.objects.select_for_update().get(pk=initial.pk)
                    if action == "review" and item.status == "pending":
                        item.status = "reviewed"
                    elif action == "decline" and item.status in ("pending", "reviewed", "approved"):
                        item.status = "declined"
                    elif action == "approve" and item.status in ("pending", "reviewed"):
                        program = current_program(item.user)
                        if (not program or (item.assignment_id and item.assignment_id != program.pk)
                                or program.package != (item.mode == "package")):
                            messages.error(request, "El estudiante necesita un programa activo compatible. Revisa su ficha.")
                            return redirect("academy:mentor_requests")
                        if not program.package and program.mentoring_requests.exclude(pk=item.pk).filter(status__in=["approved", "completed"]).exists():
                            messages.error(request, "El programa individual solo incluye una sesión.")
                            return redirect("academy:mentor_requests")
                        item.assignment = program
                        item.status = "approved"
                    elif action == "complete" and item.status == "approved" and item.assignment_id:
                        completion = forms.DateField(input_formats=["%Y-%m-%d"])
                        try:
                            day = completion.clean(request.POST.get("completed_on"))
                        except forms.ValidationError:
                            messages.error(request, "Indica la fecha válida de la sesión realizada.")
                            return redirect("academy:mentor_requests")
                        assigned = item.assignment
                        if day > timezone.localdate() or day < assigned.starts_on or (assigned.ends_on and day >= assigned.ends_on):
                            messages.error(request, "La fecha debe corresponder a una sesión realizada durante el programa.")
                            return redirect("academy:mentor_requests")
                        summary = request.POST.get("session_summary", "").strip()
                        if len(summary) > 1200:
                            messages.error(request, "El resumen admite hasta 1200 caracteres.")
                            return redirect("academy:mentor_requests")
                        item.completed_on = day
                        item.session_summary = summary
                        item.status = "completed"
                    else:
                        messages.error(request, "La acción no corresponde al estado de la solicitud.")
                        return redirect("academy:mentor_requests")
                    item.reviewed_by = request.user
                    item.save()
                    messages.success(request, "Estado de la sesión actualizado.")
            return redirect("academy:mentor_requests")
    student_filter = request.GET.get("student", "")
    items = MentoringRequest.objects.exclude(status=MentoringRequest.Status.WITHDRAWN).select_related("user", "mundo", "assignment")
    if student_filter.isdigit():
        items = items.filter(user_id=int(student_filter))
    else:
        student_filter = ""
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    return render(request, "academy/mentor_requests.html", {"page": page, "form": form, "catalogue": SQUARE_CATALOGUE_URL, "configured_url": configured_url, "package_url": SQUARE_PACKAGE_URL, "student_filter": student_filter})
