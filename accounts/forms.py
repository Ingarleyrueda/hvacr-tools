from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Profile


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(label="Nombre", max_length=150, required=False)
    last_name = forms.CharField(label="Apellido", max_length=150, required=False)
    business_name = forms.CharField(label="Nombre de tu empresa", max_length=120, required=False)
    user_type = forms.ChoiceField(choices=[(v, label) for v, label in Profile.UserType.choices if v != Profile.UserType.ADMIN], initial=Profile.UserType.TECHNICIAN)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email"
        self.fields["username"].help_text = ""

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        forms.EmailField().clean(username)
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["username"]
        if commit:
            user.save()
            Profile.objects.create(user=user, user_type=self.cleaned_data["user_type"], business_name=self.cleaned_data["business_name"])
        return user
