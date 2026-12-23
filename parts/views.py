from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from .models import Part


@login_required
def search(request):
    query = request.GET.get("q", "").strip()
    parts = Part.objects.select_related("equipment_model__brand")
    if query:
        parts = parts.filter(
            Q(part_number__icontains=query)
            | Q(description__icontains=query)
            | Q(category__icontains=query)
            | Q(equipment_model__name__icontains=query)
            | Q(equipment_model__brand__name__icontains=query)
        )
    return render(request, "parts/search.html", {"parts": parts[:200], "query": query})
