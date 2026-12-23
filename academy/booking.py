from urllib.parse import urlparse

from django import forms
from django.core.exceptions import ValidationError

from .models import BookingConfiguration, MentoringRequest

# Public general catalogue provided by Arley. It currently lists a different $1,000 service.
# It is shown ONLY to mentors as a reference, not offered as a $100 booking.
SQUARE_CATALOGUE_URL = "https://app.squareup.com/appointments/book/borkmw1zckelhs/L7N2CW03APK4K/start"

WORLDS = {
    "termostato": ("Mentalidad empresarial", "Define visión, objetivos y hábitos de dirección. Identifica qué debes cambiar para pasar de técnico a empresario.", "mindset"),
    "maquina-cierres": ("Ventas y cierres", "Estructura tu proceso comercial, seguimiento de cotizaciones, manejo de objeciones y cierre.", "sales"),
    "iman-clientes": ("Marketing y adquisición de clientes", "Identifica tu cliente ideal, posicionamiento y canales de atracción medibles.", "marketing"),
    "sistemas-tecnicos": ("Sistemas técnicos", "Documenta estándares de servicio y procedimientos para mejorar calidad y reducir dependencia del dueño.", "technical"),
    "dinero-rentabilidad": ("Operaciones y finanzas", "Revisa tus costos, precios, márgenes, indicadores y decisiones de rentabilidad.", "operations"),
    "equipo-delegacion": ("Equipo y delegación", "Define roles, responsabilidades, contratación y procesos que se puedan delegar con calidad.", "team"),
}


def validate_booking_url(value):
    parsed = urlparse(value)
    if (parsed.scheme != "https" or parsed.netloc != "book.squareup.com"
            or not parsed.path.startswith("/appointments/")
            or "/services/" not in parsed.path or not parsed.path.rsplit("/", 1)[-1]
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValidationError("Pega el enlace directo del servicio de Square (book.squareup.com/appointments/.../services/ID), no el catálogo general.")
    return value


class BookingConfigurationForm(forms.Form):
    single_session_url = forms.URLField(label="Enlace específico del servicio de $100 / 45 min", required=False, max_length=500)
    confirmed = forms.BooleanField(label="Verifiqué que el enlace corresponde a la mentoría por Zoom de $100 y 45 minutos.", required=False)

    def clean(self):
        data = super().clean()
        url = data.get("single_session_url")
        if url:
            try:
                validate_booking_url(url)
            except ValidationError as e:
                self.add_error("single_session_url", e)
            if not data.get("confirmed"):
                self.add_error("confirmed", "Confirma el precio, duración y modalidad antes de publicar el enlace.")
        return data


class MentoringRequestForm(forms.ModelForm):
    class Meta:
        model = MentoringRequest
        fields = ["mode", "goal"]
        widgets = {"goal": forms.Textarea(attrs={"rows": 3, "placeholder": "Describe brevemente qué quieres mejorar en este mundo."})}


def booking_url():
    value = BookingConfiguration.objects.filter(pk=1).values_list("single_session_url", flat=True).first() or ""
    if not value:
        return ""
    try:
        return validate_booking_url(value)
    except (ValidationError, ValueError):
        return ""
