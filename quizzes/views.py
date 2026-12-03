from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from courses.services.lecciones import usuario_puede_ver_curso
from quizzes.models import Examen, IntentoExamen
from quizzes.services.evaluacion import (
    EvaluacionError,
    ExamenSinPreguntasError,
    ExamenYaAprobadoError,
    IntentosAgotadosError,
    ModuloBloqueadoError,
    TiempoExpiradoError,
    construir_retroalimentacion_intento,
    enviar_respuestas_intento,
    iniciar_intento,
    obtener_curso_de_examen,
    obtener_estado_examen_usuario,
)
from users.models import CustomUser


@login_required
def presentar_examen_view(request, examen_id: int):
    """Renderiza el cuestionario interactivo y procesa el envío de respuestas."""
    examen = get_object_or_404(
        Examen.objects.select_related("curso", "modulo", "modulo__curso").prefetch_related(
            "preguntas__opciones"
        ),
        id=examen_id,
    )
    curso = obtener_curso_de_examen(examen)

    if not usuario_puede_ver_curso(request.user, curso):
        return HttpResponseForbidden("No tienes permisos para acceder a este examen.")

    if request.method == "POST":
        intento = (
            IntentoExamen.objects.filter(
                usuario=request.user,
                examen=examen,
                fecha_finalizacion__isnull=True,
            )
            .order_by("-numero_intento")
            .first()
        )
        if intento is None:
            messages.warning(
                request,
                "No se encontró un intento activo. Inicia la evaluación nuevamente.",
            )
            return redirect("quizzes:presentar_examen", examen_id=examen.id)

        preguntas = list(examen.preguntas.order_by("orden", "id"))
        respuestas_por_pregunta = {}
        for pregunta in preguntas:
            clave = f"pregunta_{pregunta.id}"
            if pregunta.tipo == pregunta.Tipo.OPCION_MULTIPLE:
                respuestas_por_pregunta[pregunta.id] = request.POST.getlist(clave)
            else:
                val = request.POST.get(clave)
                respuestas_por_pregunta[pregunta.id] = [val] if val else []

        try:
            enviar_respuestas_intento(intento, respuestas_por_pregunta)
        except TiempoExpiradoError as exc:
            messages.error(request, str(exc))
            return redirect("quizzes:resultado_intento", intento_id=intento.id)
        except EvaluacionError as exc:
            messages.warning(request, str(exc))
            return redirect("courses:curso_detalle", curso_id=curso.id)

        messages.success(request, "Evaluación enviada y calificada correctamente.")
        return redirect("quizzes:resultado_intento", intento_id=intento.id)

    try:
        intento = iniciar_intento(request.user, examen)
    except (ExamenYaAprobadoError, IntentosAgotadosError) as exc:
        ultimo = (
            IntentoExamen.objects.filter(
                usuario=request.user,
                examen=examen,
                fecha_finalizacion__isnull=False,
            )
            .order_by("-numero_intento")
            .first()
        )
        if ultimo is not None:
            messages.info(request, str(exc))
            return redirect("quizzes:resultado_intento", intento_id=ultimo.id)
        messages.warning(request, str(exc))
        return redirect("courses:curso_detalle", curso_id=curso.id)
    except (ModuloBloqueadoError, ExamenSinPreguntasError, EvaluacionError) as exc:
        messages.warning(request, str(exc))
        return redirect("courses:curso_detalle", curso_id=curso.id)

    segundos_restantes = None
    if examen.tiempo_limite_minutos and intento.fecha_inicio is not None:
        limite_dt = intento.fecha_inicio + timedelta(
            minutes=examen.tiempo_limite_minutos
        )
        segundos_restantes = max(0, int((limite_dt - timezone.now()).total_seconds()))

    preguntas = list(examen.preguntas.prefetch_related("opciones").order_by("orden", "id"))
    estado_examen = obtener_estado_examen_usuario(request.user, examen)

    return render(
        request,
        "cuestionario.html",
        {
            "examen": examen,
            "curso": curso,
            "intento": intento,
            "preguntas": preguntas,
            "segundos_restantes": segundos_restantes,
            "estado_examen": estado_examen,
        },
    )


@login_required
def resultado_intento_view(request, intento_id: int):
    """Muestra la calificación y retroalimentación pregunta por pregunta de un intento."""
    intento = get_object_or_404(
        IntentoExamen.objects.select_related(
            "usuario",
            "examen",
            "examen__curso",
            "examen__modulo",
            "examen__modulo__curso",
        ),
        id=intento_id,
        fecha_finalizacion__isnull=False,
    )

    es_dueno = intento.usuario_id == request.user.id
    es_admin_o_inst = (
        request.user.is_superuser
        or request.user.is_staff
        or request.user.rol in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
    )
    if not (es_dueno or es_admin_o_inst):
        return HttpResponseForbidden(
            "No tienes permisos para consultar los resultados de otro colaborador."
        )

    examen = intento.examen
    curso = obtener_curso_de_examen(examen)
    desglose = construir_retroalimentacion_intento(intento)
    estado_examen = obtener_estado_examen_usuario(intento.usuario, examen)
    historial_intentos = list(
        IntentoExamen.objects.filter(
            usuario=intento.usuario,
            examen=examen,
            fecha_finalizacion__isnull=False,
        ).order_by("-numero_intento")
    )

    correctas_count = sum(1 for item in desglose if item["es_correcta"])
    incorrectas_count = len(desglose) - correctas_count
    dashoffset = round(283 - (283 * intento.puntaje_obtenido / 100), 2)

    return render(
        request,
        "resultados_quiz.html",
        {
            "intento": intento,
            "examen": examen,
            "curso": curso,
            "desglose": desglose,
            "estado_examen": estado_examen,
            "historial_intentos": historial_intentos,
            "correctas_count": correctas_count,
            "incorrectas_count": incorrectas_count,
            "dashoffset": dashoffset,
            "es_dueno": es_dueno,
        },
    )
