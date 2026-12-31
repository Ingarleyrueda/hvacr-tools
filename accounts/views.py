from django.contrib.auth import login
from django.urls import reverse, reverse_lazy
from django.db import transaction
from django.views.generic import CreateView

from .forms import SignUpForm


class SignUpView(CreateView):
    form_class = SignUpForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("dashboard")

    def from_funnel(self):
        return self.request.GET.get("next") == reverse("lead_profile")

    def get_success_url(self):
        if self.from_funnel():
            return reverse("lead_profile")
        if self.request.GET.get("next") == reverse("memberships"):
            return reverse("memberships")
        return super().get_success_url()

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        if self.from_funnel():
            from core.models import ProspectProfile
            ProspectProfile.objects.get_or_create(user=self.object)
        login(self.request, self.object)
        return response



def public_info(request, page):
    from django.shortcuts import render
    from .legal import context
    return render(request, "legal/" + {"terms":"terms", "privacy":"privacy", "support":"support"}[page] + ".html", context())
