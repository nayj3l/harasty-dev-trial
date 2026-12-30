from django.urls import include, path

from apps.accounts.views import home

urlpatterns = [
    path("", home, name="home"),
    path("suppliers/", include("apps.examples.urls")),
    path("equipment/", include("apps.equipment.urls")),
    path("accounts/", include("apps.accounts.urls")),
]
