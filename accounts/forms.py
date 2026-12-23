from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Profile


class SignUpForm(UserCreationForm):
    user_type = forms.ChoiceField(choices=[(v, label) for v, label in Profile.UserType.choices if v != Profile.UserType.ADMIN], initial=Profile.UserType.TECHNICIAN)

    class Meta:
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email"
        self.fields["username"].help_text = ""

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        if "@" not in username:
            raise forms.ValidationError("Usa un email válido.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["username"]
        if commit:
            user.save()
            Profile.objects.create(user=user, user_type=self.cleaned_data["user_type"])
        return user
