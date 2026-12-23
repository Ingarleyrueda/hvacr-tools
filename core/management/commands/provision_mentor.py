"""Optional secure provisioning. Never elevate an existing student account."""
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction


class Command(BaseCommand):
    help = "Create a mentor account from private Render environment variables. Existing accounts are untouched."

    @transaction.atomic
    def handle(self, *args, **options):
        email = os.getenv("MENTOR_BOOTSTRAP_EMAIL", "").strip().lower()
        password = os.getenv("MENTOR_BOOTSTRAP_PASSWORD", "")
        if not email or not password:
            raise CommandError("Both mentor bootstrap environment variables are required.")
        User = get_user_model()
        existing = User.objects.filter(username__iexact=email).first()
        if existing:
            if existing.is_staff and existing.has_perm("core.change_mentorshipplan") and existing.has_perm("core.view_mentorshipplan"):
                self.stdout.write("Mentor already provisioned; unchanged.")
                return
            raise CommandError("Account already exists; choose a separate mentor email. No account changed.")
        user = User(username=email, email=email, is_staff=True)
        try:
            validate_email(email)
            validate_password(password, user=user)
            if len(password) < 16:
                raise ValidationError("Password must be at least 16 characters.")
        except ValidationError:
            raise CommandError("Invalid mentor email or insufficiently strong password.") from None
        user.set_password(password)
        user.save()
        user.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
        self.stdout.write(self.style.SUCCESS("Mentor account provisioned."))
