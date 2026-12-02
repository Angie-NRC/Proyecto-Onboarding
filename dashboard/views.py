from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, ProgresoLeccion
from courses.services.asignaciones import recalcular_asignaciones_usuario
from courses.services.progreso import calcular_progreso_curso
from quizzes.models import Examen, IntentoExamen
from quizzes.services.evaluacion import obtener_estado_examen_usuario
from users.models import CustomUser, Unidad

_PRIORIDAD_ESTADO = {
    AsignacionCurso.Estado.VENCIDO: 0,
    AsignacionCurso.Estado.EN_PROCESO: 1,
    AsignacionCurso.Estado.PENDIENTE: 2,
    AsignacionCurso.Estado.COMPLETADO: 3,
}


def _es_admin_o_instructor(usuario: CustomUser) -> bool:
    return bool(
        usuario.is_authenticated
        and (
            usuario.is_superuser
            or usuario.is_staff
            or usuario.rol in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
        )
    )


def _etiqueta_alerta_asignacion(asignacion: AsignacionCurso, hoy: date) -> tuple[str, str]:
    if asignacion.estado == AsignacionCurso.Estado.COMPLETADO:
        return "Completado", "bg-green-100 text-green-800"
    if asignacion.estado == AsignacionCurso.Estado.VENCIDO:
        return "Vencido", "bg-red-100 text-red-700"
    if asignacion.fecha_limite:
        dias = (asignacion.fecha_limite - hoy).days
        if dias == 0:
            return "Vence hoy", "bg-amber-100 text-amber-800"
        if 0 < dias <= 5:
            return f"Por vencer ({dias} d)", "bg-amber-100 text-amber-800"
        return "En plazo", "bg-blue-100 text-blue-800"
    return "Sin fecha límite", "bg-gray-100 text-gray-700"


@login_required
def dashboard_view(request):
    """Panel principal del colaborador con sus inducciones y estado de cumplimiento."""
    hoy = timezone.localdate()
    recalcular_asignaciones_usuario(request.user, fecha_referencia=hoy)

    asignaciones = list(
        AsignacionCurso.objects.filter(usuario=request.user)
        .select_related("curso")
        .prefetch_related("curso__modulos__lecciones")
        .order_by("fecha_limite", "id")
    )
    asignaciones.sort(
        key=lambda a: (
            _PRIORIDAD_ESTADO.get(a.estado, 9),
            a.fecha_limite or date.max,
            a.id,
        )
    )

    tarjetas = []
    for asign in asignaciones:
        progreso = calcular_progreso_curso(request.user, asign.curso)
        alerta_texto, alerta_clase = _etiqueta_alerta_asignacion(asign, hoy)
        tarjetas.append(
            {
                "asignacion": asign,
                "curso": asign.curso,
                "progreso": progreso,
                "alerta_texto": alerta_texto,
                "alerta_clase": alerta_clase,
            }
        )

    activas = [
        t for t in tarjetas if t["asignacion"].estado != AsignacionCurso.Estado.COMPLETADO
    ]
    completadas = [
        t for t in tarjetas if t["asignacion"].estado == AsignacionCurso.Estado.COMPLETADO
    ]
    curso_destacado = activas[0] if activas else (tarjetas[0] if tarjetas else None)

    examen_pendiente = None
    for item in activas:
        curso_obj = item["curso"]
        examenes_curso = (
            Examen.objects.filter(
                Q(curso=curso_obj) | Q(modulo__curso=curso_obj),
                preguntas__isnull=False,
            )
            .distinct()
            .order_by("id")
        )
        for ex in examenes_curso:
            estado_ex = obtener_estado_examen_usuario(request.user, ex)
            if not estado_ex["ya_aprobado"] and estado_ex["puede_iniciar"]:
                examen_pendiente = {"examen": ex, "curso": curso_obj, "estado": estado_ex}
                break
        if examen_pendiente:
            break

    unidades_explorar = (
        Unidad.objects.annotate(
            total_cursos=Count(
                "cursos_objetivo",
                filter=Q(cursos_objetivo__estado=Curso.Estado.PUBLICADO),
                distinct=True,
            )
        )
        .order_by("nombre")[:5]
    )

    return render(
        request,
        "dashboard.html",
        {
            "curso_destacado": curso_destacado,
            "asignaciones_activas": activas,
            "asignaciones_completadas": completadas,
            "total_asignaciones": len(tarjetas),
            "total_vencidas": sum(
                1 for t in activas if t["asignacion"].estado == AsignacionCurso.Estado.VENCIDO
            ),
            "examen_pendiente": examen_pendiente,
            "unidades_explorar": unidades_explorar,
        },
    )


@login_required
def mi_progreso_view(request):
    """Resumen de métricas, avance anual e historial de exámenes del colaborador."""
    hoy = timezone.localdate()
    recalcular_asignaciones_usuario(request.user, fecha_referencia=hoy)

    progresos = list(
        ProgresoLeccion.objects.filter(usuario=request.user, completado=True)
        .select_related("leccion")
    )
    minutos_totales = sum(p.leccion.duracion_minutos for p in progresos)
    horas_capacitacion = round(minutos_totales / 60, 1)

    asignaciones = list(
        AsignacionCurso.objects.filter(usuario=request.user)
        .select_related("curso")
        .order_by("fecha_limite", "id")
    )

    asignaciones_detalle = []
    for asign in asignaciones:
        progreso = calcular_progreso_curso(request.user, asign.curso)
        alerta_texto, alerta_clase = _etiqueta_alerta_asignacion(asign, hoy)
        asignaciones_detalle.append(
            {
                "asignacion": asign,
                "curso": asign.curso,
                "progreso": progreso,
                "alerta_texto": alerta_texto,
                "alerta_clase": alerta_clase,
            }
        )

    obligatorias = [d for d in asignaciones_detalle if d["curso"].es_obligatorio]
    obligatorias_comp = sum(
        1 for d in obligatorias if d["asignacion"].estado == AsignacionCurso.Estado.COMPLETADO
    )
    optativas = [d for d in asignaciones_detalle if not d["curso"].es_obligatorio]
    optativas_comp = sum(
        1 for d in optativas if d["asignacion"].estado == AsignacionCurso.Estado.COMPLETADO
    )
    cursos_completados_count = sum(
        1 for d in asignaciones_detalle if d["asignacion"].estado == AsignacionCurso.Estado.COMPLETADO
    )

    if obligatorias:
        porcentaje_plan = round((obligatorias_comp / len(obligatorias)) * 100)
    elif asignaciones_detalle:
        porcentaje_plan = round((cursos_completados_count / len(asignaciones_detalle)) * 100)
    else:
        porcentaje_plan = 0

    historial_intentos = list(
        IntentoExamen.objects.filter(
            usuario=request.user, fecha_finalizacion__isnull=False
        )
        .select_related("examen", "examen__curso", "examen__modulo", "examen__modulo__curso")
        .order_by("-fecha_finalizacion", "-id")[:20]
    )
    examenes_aprobados_count = (
        IntentoExamen.objects.filter(usuario=request.user, aprobado=True)
        .values("examen_id")
        .distinct()
        .count()
    )

    return render(
        request,
        "mi_progreso.html",
        {
            "horas_capacitacion": horas_capacitacion,
            "lecciones_completadas_count": len(progresos),
            "cursos_completados_count": cursos_completados_count,
            "examenes_aprobados_count": examenes_aprobados_count,
            "porcentaje_plan": porcentaje_plan,
            "obligatorias_completadas": obligatorias_comp,
            "obligatorias_totales": len(obligatorias),
            "optativas_completadas": optativas_comp,
            "optativas_totales": len(optativas),
            "asignaciones_detalle": asignaciones_detalle,
            "historial_intentos": historial_intentos,
        },
    )


@login_required
def _stub_admin_redirect(request, seccion: str):
    if not _es_admin_o_instructor(request.user):
        return HttpResponseForbidden("No tienes permisos para acceder a esta sección.")
    messages.info(
        request,
        f"La vista visual de '{seccion}' se habilitará en la etapa del panel administrativo (Días 20–21). Mientras tanto puedes gestionarlo desde Django Admin.",
    )
    return redirect("/admin/")


@login_required
def reportes_admin_view(request):
    return _stub_admin_redirect(request, "Reportes y Analíticas")


@login_required
def subir_recurso_view(request):
    return _stub_admin_redirect(request, "Gestión de Cursos")


@login_required
def gestion_usuarios_view(request):
    return _stub_admin_redirect(request, "Gestión de Usuarios")
