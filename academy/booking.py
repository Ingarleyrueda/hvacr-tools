from urllib.parse import urlparse

from django import forms
from django.core.exceptions import ValidationError

from .models import BookingConfiguration, MentoringRequest

# Public catalogue is a mentor-only reference. Direct services verified in Square.
SQUARE_CATALOGUE_URL = "https://app.squareup.com/appointments/book/borkmw1zckelhs/L7N2CW03APK4K/start"

SQUARE_SINGLE_URL = "https://book.squareup.com/appointments/borkmw1zckelhs/location/L7N2CW03APK4K/services/GIH4UWMOD36EN3CZ2QRIUFSN"
SQUARE_PACKAGE_URL = "https://book.squareup.com/appointments/borkmw1zckelhs/location/L7N2CW03APK4K/services/SJZZH3TG5NIY4CLUOB5OH2T6"

# Canonical names and business outcomes. Keep legacy slugs for existing links and records.
WORLDS = {
    "termostato": ("Mundo 1 — Termostato", "Deja de pensar como técnico autoempleado: toma el control de tu tiempo, tus metas y las decisiones de tu empresa.", "mindset"),
    "maquina-cierres": ("Mundo 2 — Máquina de Cierres", "Convierte cotizaciones en ventas rentables, maneja objeciones y aprende a cerrar sin competir solo por precio.", "sales"),
    "iman-clientes": ("Mundo 3 — Imán de Clientes", "Construye una estrategia para atraer a tus clientes ideales de forma constante, sin depender exclusivamente de los referidos.", "marketing"),
    "sistemas-tecnicos": ("Mundo 4 — Sistemas Técnicos", "Crea procesos y sistemas para que tu empresa opere con calidad sin depender de tu presencia en cada servicio.", "technical"),
    "dinero-rentabilidad": ("Mundo 5 — Dinero y Rentabilidad", "Conoce tus utilidades reales, fija precios rentables y controla tu flujo de caja para crecer con claridad financiera.", "operations"),
    "equipo-delegacion": ("Mundo 6 — Equipo y Delegación", "Construye un equipo con roles claros, aprende a contratar y delegar sin perder el control ni la calidad.", "team"),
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
    single_session_url = forms.URLField(label="Enlace específico del servicio de $100 / 30 min", required=False, max_length=500)
    confirmed = forms.BooleanField(label="Verifiqué que el enlace corresponde a la mentoría por Zoom de $100 y 30 minutos.", required=False)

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
    def __init__(self, *args, program=None, **kwargs):
        super().__init__(*args, **kwargs)
        if program and program.package:
            self.fields["mode"].choices = [(MentoringRequest.Mode.PACKAGE, "Sesión incluida en mi acompañamiento")]
            self.initial["mode"] = MentoringRequest.Mode.PACKAGE
        else:
            label = "Sesión individual ya contratada" if program else "Solicitar información sobre sesión de $100"
            self.fields["mode"].choices = [(MentoringRequest.Mode.SINGLE, label)]
            self.initial["mode"] = MentoringRequest.Mode.SINGLE

    class Meta:
        model = MentoringRequest
        fields = ["mode", "goal"]
        widgets = {"goal": forms.Textarea(attrs={"rows": 3, "placeholder": "Describe brevemente qué quieres mejorar en este mundo."})}


def booking_url():
    value = BookingConfiguration.objects.filter(pk=1).values_list("single_session_url", flat=True).first()
    if value is None:
        value = SQUARE_SINGLE_URL
    if not value:
        return ""
    try:
        return validate_booking_url(value)
    except (ValidationError, ValueError):
        return ""
