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
    form = MentoringRequestForm(request.POST if request.method == "POST" else None, initial={"mode": MentoringRequest.Mode.PACKAGE})
    if request.method == "POST" and form.is_valid():
        if MentoringRequest.objects.filter(user=request.user, status=MentoringRequest.Status.PENDING).count() >= 12:
            form.add_error(None, "Ya tienes varias solicitudes pendientes. Espera la revisión del mentor.")
        else:
            try:
                with transaction.atomic():
                    item = form.save(commit=False)
                    item.user = request.user
                    item.mundo = mundo
                    item.save()
                messages.success(request, "Solicitud registrada. Todavía no es una cita confirmada ni un cobro.")
                return redirect("academy:detail", slug=slug)
            except IntegrityError:
                form.add_error(None, "Ya tienes una solicitud pendiente de este tipo para este mundo.")
    metadata = WORLDS.get(mundo.slug)
    return render(request, "academy/detail.html", {
        "mundo": mundo, "description": metadata[1] if metadata else mundo.description,
        "lessons": lessons if has_access(request.user) else [], "form": form,
        "booking_url": booking_url(), "requests": MentoringRequest.objects.filter(user=request.user, mundo=mundo)[:10],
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
    MentoringRequest.objects.filter(pk=item.pk, status=MentoringRequest.Status.PENDING).update(status=MentoringRequest.Status.WITHDRAWN)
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
        elif request.POST.get("action") == "review":
            pk = request.POST.get("id", "")
            if pk.isdigit():
                MentoringRequest.objects.filter(pk=int(pk), status=MentoringRequest.Status.PENDING).update(status=MentoringRequest.Status.REVIEWED)
            return redirect("academy:mentor_requests")
    page = Paginator(MentoringRequest.objects.exclude(status=MentoringRequest.Status.WITHDRAWN).select_related("user", "mundo"), 25).get_page(request.GET.get("page"))
    return render(request, "academy/mentor_requests.html", {"page": page, "form": form, "catalogue": SQUARE_CATALOGUE_URL, "configured_url": configured_url, "package_url": SQUARE_PACKAGE_URL})
