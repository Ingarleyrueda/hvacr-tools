from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods
from django.utils import timezone

from .forms import AssessmentForm, MetricsForm, QuoteForm
from .models import AREAS, BusinessAssessment, BusinessQuote, MonthlyBusinessMetrics
from django.shortcuts import render

from accounts.models import Profile

from academy.models import Lesson, Mundo
from billing.access import active_subscription, has_access, has_assessment_access
from billing.programs import current_program, ProgramAssignmentForm, assign_program, close_program
from billing.models import ProgramAssignment
from academy.models import MentoringRequest
from billing.models import Plan
from calculators.definitions import REGISTRY
from diagnosis.models import DiagnosisSession
from calculators.models import CalculationRun


def home(request):
    return render(
        request,
        "core/home.html",
        {
            "mundos": Mundo.objects.order_by("order"),
            "calculators": REGISTRY,
            "pilot_access": settings.PILOT_ACCESS,
        },
    )


@login_required
def dashboard(request):
    return render(
        request,
        "core/dashboard.html",
        {
            "has_access": has_access(request.user),
            "program": current_program(request.user),
            "session_history": MentoringRequest.objects.filter(user=request.user).select_related("mundo")[:10],
            "pilot_access": settings.PILOT_ACCESS,
            "plan": Plan.objects.filter(code="mensual", active=True).first(),
            "subscription": active_subscription(request.user),
            "profile": Profile.objects.get_or_create(user=request.user)[0],
            "recent_runs": CalculationRun.objects.filter(user=request.user)[:5],
            "recent_sessions": DiagnosisSession.objects.filter(user=request.user)[:5],
            "lesson_count": Lesson.objects.filter(published=True).count(),
            "assessment": BusinessAssessment.objects.filter(user=request.user).first(),
            "assessment_count": BusinessAssessment.objects.filter(user=request.user).count(),
            "latest_quote": BusinessQuote.objects.filter(user=request.user).first(),
            "quote_count": BusinessQuote.objects.filter(user=request.user).count(),
            "metrics": MonthlyBusinessMetrics.objects.filter(user=request.user).first(),
            "mentorship_plan": MentorshipPlan.objects.filter(user=request.user).first(),
            **metric_comparison(request.user),
            "worlds_started": request.user.enrollments.count(),
            "worlds_total": Mundo.objects.count(),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def assessment(request):
    if not has_assessment_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = AssessmentForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Diagnóstico guardado en tu historial.")
            return redirect("assessment")
    else:
        profile = Profile.objects.filter(user=request.user).first()
        form = AssessmentForm(initial={"entrepreneur": request.user.get_full_name(), "company": profile.business_name if profile else ""})
    history = BusinessAssessment.objects.filter(user=request.user)
    return render(request, "core/assessment.html", {"form": form, "area_fields": [form[key] for key, _, _ in AREAS], "history": history[:12], "latest": history.first()})


@login_required
@require_http_methods(["GET", "POST"])
def quote(request):
    if not has_assessment_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = QuoteForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Cotización guardada.")
            return redirect("quote")
    else:
        form = QuoteForm(initial={"materials": 0, "hours": 0, "hourly_cost": 0, "other_costs": 0, "margin": 30})
    history = BusinessQuote.objects.filter(user=request.user)
    return render(request, "core/quote.html", {"form": form, "history": history[:12], "latest": history.first()})


@login_required
@require_http_methods(["GET", "POST"])
def metrics(request):
    if not has_access(request.user):
        messages.error(request, "Necesitas acceso activo para usar esta herramienta.")
        return redirect("dashboard")
    if request.method == "POST":
        form = MetricsForm(request.POST)
        if form.is_valid():
            values = form.cleaned_data.copy()
            month = values.pop("month")
            MonthlyBusinessMetrics.objects.update_or_create(user=request.user, month=month, defaults=values)
            messages.success(request, "Indicadores mensuales guardados.")
            return redirect("dashboard")
    else:
        month = timezone.localdate().replace(day=1)
        existing = MonthlyBusinessMetrics.objects.filter(user=request.user, month=month).first()
        form = MetricsForm(instance=existing, initial={"month": month})
    return render(request, "core/metrics.html", {"form": form, "history": MonthlyBusinessMetrics.objects.filter(user=request.user)[:12], **metric_comparison(request.user)})


from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from .forms import MentorshipPlanForm, MentorshipTaskForm, MentorFeedbackForm
from .mentorship import can_mentor, create_roadmap, metric_comparison
from .models import MentorshipPlan, MentorshipTask


def _plan_context(plan):
    tasks = list(plan.tasks.all()) if plan else []
    weeks = []
    if plan:
        for week in range(1, 14):
            group = [task for task in tasks if task.week == week]
            weeks.append({"number": week, "tasks": group, "done": sum(t.completed_at is not None for t in group), "total": len(group)})
    return dict(plan=plan, weeks=weeks, overdue_count=sum(t.overdue for t in tasks),
                completed_count=sum(t.completed_at is not None for t in tasks), task_count=len(tasks))


@login_required
@require_http_methods(["GET", "POST"])
def mentorship_plan(request):
    if not has_access(request.user):
        return redirect("dashboard")
    plan = MentorshipPlan.objects.filter(user=request.user).first()
    assessment = BusinessAssessment.objects.filter(user=request.user).first()
    form = MentorshipPlanForm(request.POST if request.method == "POST" else None, instance=plan)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            existing = MentorshipPlan.objects.filter(user=request.user).first()
            if existing:
                existing.goal = form.cleaned_data["goal"]
                existing.save(update_fields=["goal"])
            else:
                plan = form.save(commit=False)
                plan.user = request.user
                plan.start_date = timezone.localdate()
                plan.baseline = assessment
                plan.save()
                create_roadmap(plan)
        messages.success(request, "Plan de acción guardado.")
        return redirect("mentorship_plan")
    return render(request, "core/mentorship_plan.html", {
        **_plan_context(plan), "form": form, "assessment": assessment,
        "task_form": MentorshipTaskForm(initial={"week": plan.current_week if plan else 1}),
        **metric_comparison(request.user),
    })


@login_required
@require_POST
def add_commitment(request):
    if not has_access(request.user):
        return redirect("dashboard")
    plan = get_object_or_404(MentorshipPlan, user=request.user)
    form = MentorshipTaskForm(request.POST)
    if form.is_valid():
        task = form.save(commit=False)
        task.plan = plan
        task.source = MentorshipTask.Source.STUDENT
        task.save()
        messages.success(request, "Compromiso agregado.")
        return redirect("mentorship_plan")
    return render(request, "core/mentorship_plan.html", {
        **_plan_context(plan), "form": MentorshipPlanForm(instance=plan), "task_form": form,
        "assessment": BusinessAssessment.objects.filter(user=request.user).first(), **metric_comparison(request.user),
    })


@login_required
@require_POST
def update_commitment(request, task_id):
    if not has_access(request.user):
        return redirect("dashboard")
    task = get_object_or_404(MentorshipTask, pk=task_id, plan__user=request.user)
    state = request.POST.get("state")
    if state == "complete" and task.completed_at is None:
        task.completed_at = timezone.now()
        task.save(update_fields=["completed_at"])
    elif state == "reopen" and task.completed_at is not None:
        task.completed_at = None
        task.save(update_fields=["completed_at"])
    return redirect("mentorship_plan")


@login_required
def mentor_dashboard(request):
    if not can_mentor(request.user):
        raise PermissionDenied
    from django.db.models import Q
    query = request.GET.get("q", "").strip()[:120]
    students = get_user_model().objects.filter(is_staff=False, is_active=True).select_related("profile", "mentorship_plan").order_by("username")
    if query:
        students = students.filter(Q(username__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(profile__business_name__icontains=query))
    from django.core.paginator import Paginator
    page = Paginator(students, 25).get_page(request.GET.get("page"))
    rows = []
    for student in page:
        plan = getattr(student, "mentorship_plan", None)
        assessment = BusinessAssessment.objects.filter(user=student).first()
        metrics = MonthlyBusinessMetrics.objects.filter(user=student).first()
        rows.append(dict(student=student, plan=plan, assessment=assessment, metrics=metrics, program=current_program(student),
                         overdue_count=sum(t.overdue for t in plan.tasks.all()) if plan else 0))
    return render(request, "core/mentor_dashboard.html", {"rows": rows, "page": page, "query": query, "pending_sessions": MentoringRequest.objects.filter(status=MentoringRequest.Status.PENDING).count()})


@login_required
@require_http_methods(["GET", "POST"])
def mentor_student(request, student_id):
    if not can_mentor(request.user):
        raise PermissionDenied
    student = get_object_or_404(get_user_model(), pk=student_id, is_staff=False, is_active=True)
    plan = MentorshipPlan.objects.filter(user=student).first()
    task_form = MentorshipTaskForm(initial={"week": plan.current_week if plan else 1})
    feedback_form = MentorFeedbackForm()
    program_form = ProgramAssignmentForm(initial={"starts_on": timezone.localdate()})
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "program":
            program_form = ProgramAssignmentForm(request.POST)
            if program_form.is_valid():
                assign_program(student, request.user, program_form.cleaned_data["tier"], program_form.cleaned_data["starts_on"])
                messages.success(request, "Programa registrado. No se ha realizado ningún cobro.")
                return redirect("mentor_student", student_id=student.pk)
        elif action == "close_program":
            close_program(student)
            messages.success(request, "Programa cerrado. El historial se conserva.")
            return redirect("mentor_student", student_id=student.pk)
    if request.method == "POST" and plan:
        if request.POST.get("action") == "assign":
            task_form = MentorshipTaskForm(request.POST)
            if task_form.is_valid():
                task = task_form.save(commit=False)
                task.plan = plan
                task.source = MentorshipTask.Source.MENTOR
                task.save()
                messages.success(request, "Compromiso asignado al estudiante.")
                return redirect("mentor_student", student_id=student.pk)
        elif request.POST.get("action") == "feedback":
            feedback_form = MentorFeedbackForm(request.POST)
            if feedback_form.is_valid():
                feedback = feedback_form.save(commit=False)
                feedback.plan = plan
                feedback.author = request.user
                feedback.save()
                messages.success(request, "Retroalimentación enviada.")
                return redirect("mentor_student", student_id=student.pk)
    return render(request, "core/mentor_student.html", {
        "student": student, **_plan_context(plan), "task_form": task_form, "feedback_form": feedback_form,
        "assessments": BusinessAssessment.objects.filter(user=student)[:6],
        "program": current_program(student), "program_form": program_form,
        "program_history": ProgramAssignment.objects.filter(user=student)[:15],
        "session_history": MentoringRequest.objects.filter(user=student).select_related("mundo")[:15],
        **metric_comparison(student),
    })

