"""URL configuration for taskflow project."""

from django.contrib import admin
from django.urls import include, path

from tasks.views import index_view

urlpatterns = [
    path("", index_view, name="index"),
    path("admin/", admin.site.urls),
    path("api/", include("tasks.urls")),
]
