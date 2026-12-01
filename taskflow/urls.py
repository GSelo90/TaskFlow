"""URL configuration for taskflow project."""

from django.contrib import admin
from django.urls import include, path

from tasks.views import health_view, index_view, ready_view

urlpatterns = [
    path("", index_view, name="index"),
    path("health/", health_view, name="health"),
    path("ready/", ready_view, name="ready"),
    path("admin/", admin.site.urls),
    path("api/", include("tasks.urls")),
]
