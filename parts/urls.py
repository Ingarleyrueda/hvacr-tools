from django.urls import path
from django.views.generic import RedirectView

app_name = "parts"

# Retired public section; retain stored catalog data and support old bookmarks.
urlpatterns = [
    path("", RedirectView.as_view(pattern_name="home", permanent=False), name="search"),
]
