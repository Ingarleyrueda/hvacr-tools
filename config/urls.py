from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("tools/", include("calculators.urls")),
    path("diagnosis/", include("diagnosis.urls")),
    path("parts/", include("parts.urls")),
    path("academy/", include("academy.urls")),
    path("billing/", include("billing.urls")),
]
