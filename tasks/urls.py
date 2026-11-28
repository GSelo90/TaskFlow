"""URLs do app tasks."""

from django.urls import path

from tasks.views import organizar_tarefas_view

urlpatterns = [
    path("organizar/", organizar_tarefas_view, name="organizar-tarefas"),
]
