from django.urls import path

from . import views

app_name = "quizzes"

urlpatterns = [
    path("<int:examen_id>/", views.presentar_examen_view, name="presentar_examen"),
    path(
        "intentos/<int:intento_id>/resultado/",
        views.resultado_intento_view,
        name="resultado_intento",
    ),
]
