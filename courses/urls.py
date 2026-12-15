from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("", views.catalogo_view, name="catalogo"),
    path("mis-cursos/", views.mis_cursos_view, name="mis_cursos"),
    path("<int:curso_id>/", views.curso_detalle_view, name="curso_detalle"),
    path("<int:curso_id>/inscribir/", views.inscribir_curso_view, name="inscribir_curso"),
    path("<int:curso_id>/constancia/", views.constancia_curso_view, name="constancia_curso"),
    path("lecciones/<int:leccion_id>/", views.leccion_detalle_view, name="leccion_detalle"),
    path(
        "lecciones/<int:leccion_id>/avance/",
        views.avance_leccion_view,
        name="avance_leccion",
    ),
    path(
        "lecciones/<int:leccion_id>/completar/",
        views.completar_leccion_view,
        name="completar_leccion",
    ),
]
