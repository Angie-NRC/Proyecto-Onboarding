from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("", views.catalogo_view, name="catalogo"),
    path("<int:curso_id>/", views.curso_detalle_view, name="curso_detalle"),
    path("<int:curso_id>/inscribir/", views.inscribir_curso_view, name="inscribir_curso"),
]
