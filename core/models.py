from decimal import Decimal, ROUND_HALF_UP, ROUND_UP

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

AREAS = (
    ("mindset", "Mentalidad empresarial", "¿Tienes metas claras y un plan de crecimiento?"),
    ("technical", "Dominio técnico", "¿Puedes delegar trabajos sin comprometer la calidad?"),
    ("sales", "Ventas", "¿Tienes un sistema de cotización, seguimiento y cierre?"),
    ("marketing", "Marketing", "¿Generas oportunidades de venta de forma constante?"),
    ("operations", "Operaciones y finanzas", "¿Conoces tus costos, márgenes y ganancias reales?"),
    ("team", "Construcción de equipo", "¿Tu equipo puede operar sin tu presencia constante?"),
)
SCORE_VALIDATORS = [MinValueValidator(0), MaxValueValidator(10)]
CENT = Decimal("0.01")


class BusinessAssessment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    entrepreneur = models.CharField("Nombre del empresario", max_length=120)
    company = models.CharField("Empresa", max_length=120)
    mindset = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    technical = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    sales = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    marketing = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    operations = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    team = models.PositiveSmallIntegerField(validators=SCORE_VALIDATORS)
    commitment = models.CharField("Próximo paso / compromiso", max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    @property
    def average(self):
        return (Decimal(sum(getattr(self, key) for key, _, _ in AREAS)) / 6).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    @property
    def status(self):
        return "Crítico" if self.average < 4 else "En transición" if self.average < 7 else "Consolidación"

    @property
    def priorities(self):
        return sorted([(getattr(self, key), label) for key, label, _ in AREAS])[:2]


class BusinessQuote(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Servicio o proyecto", max_length=120)
    materials = models.DecimalField("Materiales (USD)", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    hours = models.DecimalField("Horas de trabajo", max_digits=7, decimal_places=2, validators=[MinValueValidator(0)])
    hourly_cost = models.DecimalField("Costo real por hora (USD)", max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    other_costs = models.DecimalField("Otros costos (USD)", max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    margin = models.DecimalField("Margen deseado (%)", max_digits=4, decimal_places=1, validators=[MinValueValidator(0), MaxValueValidator(95)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    @property
    def total_cost(self):
        return (self.materials + self.hours * self.hourly_cost + self.other_costs).quantize(CENT, rounding=ROUND_HALF_UP)

    @property
    def price(self):
        return (self.total_cost / (1 - self.margin / 100)).quantize(CENT, rounding=ROUND_UP)

    @property
    def profit(self):
        return self.price - self.total_cost


class MonthlyBusinessMetrics(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    month = models.DateField("Mes", help_text="Primer día del mes")
    revenue = models.DecimalField("Facturación (USD)", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    expenses = models.DecimalField("Costos y gastos totales (USD)", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    field_hours = models.DecimalField("Horas semanales promedio en campo", max_digits=5, decimal_places=1, validators=[MinValueValidator(0), MaxValueValidator(168)])
    jobs_total = models.PositiveIntegerField("Servicios realizados")
    jobs_delegated = models.PositiveIntegerField("Servicios delegados")

    class Meta:
        ordering = ["-month"]
        constraints = [models.UniqueConstraint(fields=["user", "month"], name="unique_student_month")]

    @property
    def net_profit(self):
        return self.revenue - self.expenses

    @property
    def net_margin(self):
        return (self.net_profit * 100 / self.revenue).quantize(Decimal("0.1")) if self.revenue else None

    @property
    def delegation_rate(self):
        return round(self.jobs_delegated * 100 / self.jobs_total, 1) if self.jobs_total else None

    @property
    def average_ticket(self):
        return (self.revenue / self.jobs_total).quantize(CENT, rounding=ROUND_HALF_UP) if self.jobs_total else None


class MentorshipPlan(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mentorship_plan")
    start_date = models.DateField()
    goal = models.CharField("Meta principal para los próximos 90 días", max_length=300)
    baseline = models.ForeignKey(BusinessAssessment, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def end_date(self):
        from datetime import timedelta
        return self.start_date + timedelta(days=89)

    @property
    def current_week(self):
        from django.utils import timezone
        return max(1, min(13, (timezone.localdate() - self.start_date).days // 7 + 1))

    @property
    def progress(self):
        total = self.tasks.count()
        return round(100 * self.tasks.filter(completed_at__isnull=False).count() / total) if total else 0


class MentorshipTask(models.Model):
    class Source(models.TextChoices):
        ROADMAP = "roadmap", "Plan sugerido"
        STUDENT = "student", "Compromiso propio"
        MENTOR = "mentor", "Asignado por mentor"

    plan = models.ForeignKey(MentorshipPlan, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField("Compromiso", max_length=180)
    description = models.TextField("Resultado esperado / evidencia", max_length=700, blank=True)
    week = models.PositiveSmallIntegerField("Semana", validators=[MinValueValidator(1), MaxValueValidator(13)])
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.STUDENT)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["week", "pk"]

    @property
    def due_date(self):
        from datetime import timedelta
        return self.plan.start_date + timedelta(days=min(self.week * 7 - 1, 89))

    @property
    def overdue(self):
        from django.utils import timezone
        return self.completed_at is None and self.due_date < timezone.localdate()


class MentorFeedback(models.Model):
    plan = models.ForeignKey(MentorshipPlan, on_delete=models.CASCADE, related_name="feedback")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    message = models.TextField("Retroalimentación para el estudiante", max_length=1500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class AssistantRun(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_runs")
    tool = models.CharField(max_length=20)
    topic = models.CharField(max_length=40)
    query = models.TextField(max_length=1800)
    result = models.TextField(max_length=12000)
    mode = models.CharField(max_length=10, choices=[("guided", "Guía interactiva"), ("ai", "IA")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class AssistantQuota(models.Model):
    key = models.CharField(primary_key=True, max_length=80)
    count = models.PositiveIntegerField(default=0)


class CommunityPost(models.Model):
    class Kind(models.TextChoices):
        MILESTONE = "milestone", "Logro empresarial"
        QUESTION = "question", "Pregunta"
        LESSON = "lesson", "Aprendizaje"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente de revisión"
        PUBLISHED = "published", "Publicado"
        HIDDEN = "hidden", "Retirado"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_posts")
    alias = models.CharField("Nombre visible (opcional)", max_length=40, blank=True)
    kind = models.CharField("Tipo de publicación", max_length=15, choices=Kind.choices)
    title = models.CharField("Título", max_length=120)
    body = models.TextField("Contenido", max_length=1500)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    @property
    def display_name(self):
        return self.alias or f"Miembro {self.user_id}"


class CommunityComment(models.Model):
    post = models.ForeignKey(CommunityPost, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    alias = models.CharField("Nombre visible (opcional)", max_length=40, blank=True)
    body = models.TextField("Comentario", max_length=700)
    status = models.CharField(max_length=12, choices=CommunityPost.Status.choices, default=CommunityPost.Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    @property
    def display_name(self):
        return self.alias or f"Miembro {self.user_id}"


class CommunityReaction(models.Model):
    post = models.ForeignKey(CommunityPost, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="unique_community_reaction")]


class CommunityReport(models.Model):
    post = models.ForeignKey(CommunityPost, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reason = models.CharField("Motivo", max_length=400)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "reporter"], name="unique_community_report")]
        ordering = ["-created_at"]
