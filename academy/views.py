from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .models import Enrollment, Lesson, Mundo


def mundo_list(request):
    return render(request, "academy/list.html", {"mundos": Mundo.objects.all()})


@login_required
def mundo_detail(request, slug):
    mundo = get_object_or_404(Mundo, slug=slug)
    lessons = mundo.lessons.filter(published=True)
    enrollment, _ = Enrollment.objects.get_or_create(user=request.user, mundo=mundo)

    if request.method == "POST":
        Enrollment.objects.get_or_create(user=request.user, mundo=mundo)
        first = lessons.first()
        if first:
            return redirect("academy:lesson", slug=mundo.slug, lesson_id=first.id)
        return redirect("academy:list")

    return render(request, "academy/detail.html", {"mundo": mundo, "lessons": lessons, "enrollment": enrollment})


@login_required
def lesson_detail(request, slug, lesson_id):
    mundo = get_object_or_404(Mundo, slug=slug)
    lesson = get_object_or_404(Lesson, pk=lesson_id, mundo=mundo, published=True)
    Enrollment.objects.get_or_create(user=request.user, mundo=mundo)
    return render(request, "academy/lesson.html", {"mundo": mundo, "lesson": lesson})
