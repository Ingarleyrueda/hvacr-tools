"""Password recovery without console email, host-header URLs or account disclosure."""
import hashlib
import hmac
import time

from django.conf import settings
from django.contrib.auth import views as auth_views
from django.db import transaction
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.shortcuts import redirect

from .models import PasswordResetBucket


def ready():
    if not settings.IGNICION_RESET_EMAIL_ENABLED:
        return False
    if settings.EMAIL_BACKEND == "accounts.email_backend.ResendEmailBackend":
        from .email_backend import configured
        return configured()
    return (settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
            and bool(settings.EMAIL_HOST and settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD
                     and settings.DEFAULT_FROM_EMAIL) and (settings.EMAIL_USE_TLS != settings.EMAIL_USE_SSL))


@transaction.atomic
def reserve(email):
    hour = int(time.time()) // 3600
    digest = hmac.new(settings.SECRET_KEY.encode(), email.strip().casefold().encode(), hashlib.sha256).hexdigest()
    # A global ceiling bounds the number of stored keys, including unknown emails.
    for key, limit in (("total", 60), (digest, 3)):
        bucket, _ = PasswordResetBucket.objects.get_or_create(hour=hour, key=key)
        bucket = PasswordResetBucket.objects.select_for_update().get(pk=bucket.pk)
        if bucket.count >= limit:
            return False
        bucket.count += 1
        bucket.save(update_fields=["count"])
    PasswordResetBucket.objects.filter(hour__lt=hour-24).delete()
    return True


@method_decorator(never_cache, name="dispatch")
class RecoveryView(auth_views.PasswordResetView):
    template_name = "registration/password_reset_form.html"
    email_template_name = "registration/password_reset_email.html"
    subject_template_name = "registration/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "recovery_ready": ready()}

    def form_valid(self, form):
        if ready() and reserve(form.cleaned_data["email"]):
            form.save(domain_override="ignicionhvacr.com", use_https=True,
                      token_generator=self.token_generator, from_email=self.from_email,
                      email_template_name=self.email_template_name,
                      subject_template_name=self.subject_template_name)
        # Same response for unknown accounts, throttled requests and disabled delivery.
        return redirect(self.success_url)
