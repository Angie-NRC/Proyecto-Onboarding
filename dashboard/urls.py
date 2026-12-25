from django.urls import path
from django.views.generic import RedirectView

from users import views as users_views

from . import views

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("dashboard/", views.dashboard_view, name="dashboard_alt"),
    # name "mi_progreso" primero (resuelve y marca el menu); "perfil" es alias de reverse
    path("perfil/", views.mi_progreso_view, name="mi_progreso"),
    path("perfil/", views.mi_progreso_view, name="perfil"),
    path("perfil/cuenta/", users_views.perfil_cuenta_view, name="perfil_cuenta_nuevo"),
    path(
        "mi-progreso/",
        RedirectView.as_view(pattern_name="perfil", permanent=True),
        name="mi_progreso_legacy",
    ),
    path("equipo/", views.mi_equipo_view, name="mi_equipo"),
    path("panel/reportes/", views.reportes_admin_view, name="reportes_admin"),
    path("panel/contenido/", views.subir_recurso_view, name="subir_recurso"),
    path("panel/cursos/", views.subir_recurso_view, name="gestion_cursos"),
    path(
        "panel/cursos/nuevo/",
        views.panel_crear_curso_view,
        name="panel_crear_curso",
    ),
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
