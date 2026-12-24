"""Private, explicit mentor provisioning. Existing accounts require verification."""
import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction


class Command(BaseCommand):
    help = "Create a mentor, or explicitly promote an existing account after verifying its current password."

    @transaction.atomic
    def handle(self, *args, **options):
        email = os.getenv("MENTOR_BOOTSTRAP_EMAIL", "").strip().lower()
        password = os.getenv("MENTOR_BOOTSTRAP_PASSWORD", "")
        if not email or not password:
            raise CommandError("Both mentor bootstrap environment variables are required.")
        User = get_user_model()
        promote_existing = os.getenv("MENTOR_BOOTSTRAP_PROMOTE_EXISTING", "") == "1"
        matches = list(User.objects.select_for_update().filter(username__iexact=email)[:2])
        if len(matches) > 1:
            raise CommandError("Ambiguous account; no account changed.")
        existing = matches[0] if matches else None
        if existing:
            if existing.is_active and existing.is_staff and existing.has_perm("core.change_mentorshipplan") and existing.has_perm("core.view_mentorshipplan"):
                self.stdout.write("Mentor already provisioned; unchanged.")
                return
            if not promote_existing:
                raise CommandError("Account already exists; explicit verified promotion is required. No account changed.")
            if not existing.is_active or existing.email.strip().lower() != email or not existing.check_password(password):
                raise CommandError("Existing account could not be verified. No account changed.")
            existing.is_staff = True
            existing.save(update_fields=["is_staff"])
            existing.user_permissions.add(*Permission.objects.filter(content_type__app_label="core", codename__in=["view_mentorshipplan", "change_mentorshipplan"]))
            self.stdout.write(self.style.SUCCESS("Existing account verified and mentor permissions granted."))
            return
        if promote_existing:
            raise CommandError("Existing account not found; no account created.")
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
