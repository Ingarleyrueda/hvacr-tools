from django.contrib.auth import views as auth_views
from django.urls import path

from .views import SignUpView, public_info
from .recovery import RecoveryView

urlpatterns = [
    path("signup/", SignUpView.as_view(), name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("recuperar/", RecoveryView.as_view(), name="password_reset"),
    path("recuperar/enviado/", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("recuperar/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("recuperar/completado/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("terminos/", public_info, {"page":"terms"}, name="legal_terms"),
    path("privacidad/", public_info, {"page":"privacy"}, name="legal_privacy"),
    path("soporte/", public_info, {"page":"support"}, name="support"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
