"""Private progress and bounded activity points. No public financial rankings."""
from django.db.models import Q
from .models import BusinessAssessment, MentorshipPlan, MentorshipTask, MonthlyBusinessMetrics, CommunityPost


def progress_summary(user):
    rows = [
        ("Diagnóstico inicial", 10 if BusinessAssessment.objects.filter(user=user).exists() else 0, 10),
        ("Plan de 90 días iniciado", 15 if MentorshipPlan.objects.filter(user=user).exists() else 0, 15),
        ("Compromisos del plan sugerido", min(13, MentorshipTask.objects.filter(plan__user=user, source=MentorshipTask.Source.ROADMAP, completed_at__isnull=False).count()) * 5, 65),
        ("Meses con indicadores registrados", min(3, MonthlyBusinessMetrics.objects.filter(user=user).count()) * 10, 30),
        ("Logros publicados y moderados", min(3, CommunityPost.objects.filter(user=user, kind=CommunityPost.Kind.MILESTONE, status=CommunityPost.Status.PUBLISHED).count()) * 5, 15),
    ]
    total = sum(value for _, value, _ in rows)
    levels = [(0, "Inicio"), (25, "Constructor de sistemas"), (60, "Empresario en acción"), (100, "Líder en transformación")]
    current = max(i for i, (threshold, _) in enumerate(levels) if total >= threshold)
    next_level = levels[current + 1] if current + 1 < len(levels) else None
    badges = [label for label, value, max_value in rows if value == max_value]
    return {"points": total, "level": levels[current][1], "next_level": next_level, "points_to_next": next_level[0]-total if next_level else 0,
            "rows": rows, "badges": badges, "maximum": sum(max_value for _, _, max_value in rows)}
