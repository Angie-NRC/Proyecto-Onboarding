from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("dashboard/", views.dashboard_view, name="dashboard_alt"),
    path("mi-progreso/", views.mi_progreso_view, name="mi_progreso"),
    path("panel/reportes/", views.reportes_admin_view, name="reportes_admin"),
    path("panel/contenido/", views.subir_recurso_view, name="subir_recurso"),
    path("panel/cursos/", views.subir_recurso_view, name="gestion_cursos"),
    path(
        "panel/cursos/<int:curso_id>/",
        views.panel_curso_detalle_view,
        name="panel_curso_detalle",
    ),
    path(
        "panel/cursos/<int:curso_id>/reordenar/",
        views.panel_reordenar_estructura_view,
        name="panel_reordenar_estructura",
    ),
    path(
        "panel/lecciones/<int:leccion_id>/",
        views.panel_editar_leccion_view,
        name="panel_editar_leccion",
    ),
    path(
        "panel/examenes/<int:examen_id>/",
        views.panel_editar_examen_view,
        name="panel_editar_examen",
    ),
    path("panel/usuarios/", views.gestion_usuarios_view, name="gestion_usuarios"),
    path("panel/usuarios/gestion/", views.gestion_usuarios_view, name="usuarios_admin"),
]
