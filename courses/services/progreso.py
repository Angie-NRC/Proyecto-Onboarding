from datetime import date
from typing import Any

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from courses.services.lecciones import usuario_puede_ver_curso
from quizzes.models import Examen, IntentoExamen
from users.models import CustomUser


def examenes_activos_modulo(modulo: Modulo):
    """Retorna exámenes del módulo que tienen al menos una pregunta."""
    return modulo.examenes.filter(preguntas__isnull=False).distinct()


def examenes_activos_curso(curso: Curso):
    """Retorna exámenes globales del curso que tienen al menos una pregunta."""
    return curso.examenes.filter(preguntas__isnull=False).distinct()


def usuario_aprobo_examen(usuario: CustomUser, examen: Examen) -> bool:
    """Indica si el usuario tiene al menos un intento aprobado en el examen."""
    return IntentoExamen.objects.filter(
        usuario=usuario, examen=examen, aprobado=True
    ).exists()


def modulo_desbloqueado(usuario: CustomUser, modulo: Modulo) -> bool:
    """Verifica si el usuario aprobó los exámenes de todos los módulos anteriores."""
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return False
    if (
        usuario.is_superuser
        or usuario.is_staff
        or getattr(usuario, "rol", None)
        in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
    ):
        return True

    modulos_ordenados = list(modulo.curso.modulos.order_by("orden", "id"))
    for mod in modulos_ordenados:
        if mod.id == modulo.id:
            return True
        for examen in examenes_activos_modulo(mod):
            if not usuario_aprobo_examen(usuario, examen):
                return False
    return True


def calcular_progreso_modulo(usuario: CustomUser, modulo: Modulo) -> dict[str, Any]:
    """Calcula métricas de avance de lecciones y exámenes para un módulo."""
    lecciones_ids = list(modulo.lecciones.values_list("id", flat=True))
    lecciones_totales = len(lecciones_ids)
    lecciones_completadas = (
        ProgresoLeccion.objects.filter(
            usuario=usuario, leccion_id__in=lecciones_ids, completado=True
        ).count()
        if lecciones_ids
        else 0
    )
    porcentaje = (
        round((lecciones_completadas / lecciones_totales) * 100)
        if lecciones_totales > 0
        else 0
    )

    ex_activos = list(examenes_activos_modulo(modulo))
    examenes_requeridos = len(ex_activos)
    examenes_aprobados = sum(
        1 for ex in ex_activos if usuario_aprobo_examen(usuario, ex)
    )

    tiene_contenido = lecciones_totales > 0 or examenes_requeridos > 0
    modulo_completado = (
        tiene_contenido
        and lecciones_completadas == lecciones_totales
        and examenes_aprobados == examenes_requeridos
    )

    return {
        "lecciones_totales": lecciones_totales,
        "lecciones_completadas": lecciones_completadas,
        "porcentaje": porcentaje,
        "examenes_requeridos": examenes_requeridos,
        "examenes_aprobados": examenes_aprobados,
        "modulo_completado": modulo_completado,
        "desbloqueado": modulo_desbloqueado(usuario, modulo),
    }


def calcular_progreso_curso(usuario: CustomUser, curso: Curso) -> dict[str, Any]:
    """Calcula el avance consolidado de lecciones y exámenes de todo el curso."""
    lecciones_ids = list(
        Leccion.objects.filter(modulo__curso=curso).values_list("id", flat=True)
    )
    lecciones_totales = len(lecciones_ids)
    lecciones_completadas = (
        ProgresoLeccion.objects.filter(
            usuario=usuario, leccion_id__in=lecciones_ids, completado=True
        ).count()
        if lecciones_ids
        else 0
    )
    porcentaje_lecciones = (
        round((lecciones_completadas / lecciones_totales) * 100)
        if lecciones_totales > 0
        else 0
    )

    examenes_curso = list(
        Examen.objects.filter(
            Q(curso=curso) | Q(modulo__curso=curso),
            preguntas__isnull=False,
        ).distinct()
    )
    examenes_requeridos = len(examenes_curso)
    examenes_aprobados = sum(
        1 for ex in examenes_curso if usuario_aprobo_examen(usuario, ex)
    )

    tiene_contenido = lecciones_totales > 0 or examenes_requeridos > 0
    curso_completado = (
        tiene_contenido
        and lecciones_completadas == lecciones_totales
        and examenes_aprobados == examenes_requeridos
    )

    return {
        "lecciones_totales": lecciones_totales,
        "lecciones_completadas": lecciones_completadas,
        "porcentaje_lecciones": porcentaje_lecciones,
        "examenes_requeridos": examenes_requeridos,
        "examenes_aprobados": examenes_aprobados,
        "curso_completado": curso_completado,
    }


def sincronizar_estado_asignacion(
    usuario: CustomUser, curso: Curso, fecha_referencia: date | None = None
) -> AsignacionCurso | None:
    """Actualiza el estado de AsignacionCurso según el avance y fecha límite."""
    asignacion = AsignacionCurso.objects.filter(usuario=usuario, curso=curso).first()
    if asignacion is None:
        return None

    progreso = calcular_progreso_curso(usuario, curso)
    hoy = fecha_referencia or timezone.localdate()

    if progreso["curso_completado"]:
        nuevo_estado = AsignacionCurso.Estado.COMPLETADO
    elif asignacion.fecha_limite and asignacion.fecha_limite < hoy:
        nuevo_estado = AsignacionCurso.Estado.VENCIDO
    else:
        tiene_intentos = IntentoExamen.objects.filter(
            Q(examen__curso=curso) | Q(examen__modulo__curso=curso),
            usuario=usuario,
        ).exists()
        if progreso["lecciones_completadas"] > 0 or tiene_intentos:
            nuevo_estado = AsignacionCurso.Estado.EN_PROCESO
        else:
            nuevo_estado = AsignacionCurso.Estado.PENDIENTE

    if asignacion.estado != nuevo_estado:
        asignacion.estado = nuevo_estado
        asignacion.save(update_fields=["estado"])

    return asignacion


def marcar_leccion_completada(
    usuario: CustomUser, leccion: Leccion
) -> ProgresoLeccion:
    """Registra una lección como completada verificando permisos y desbloqueo."""
    curso = leccion.modulo.curso
    if not usuario_puede_ver_curso(usuario, curso):
        raise PermissionDenied("No tienes permiso para acceder a este curso.")
    if not modulo_desbloqueado(usuario, leccion.modulo):
        raise PermissionDenied(
            "Debes aprobar la evaluación del módulo anterior para continuar."
        )

    progreso, creado = ProgresoLeccion.objects.get_or_create(
        usuario=usuario,
        leccion=leccion,
        defaults={"completado": True, "fecha_completado": timezone.now()},
    )
    if not creado and not progreso.completado:
        progreso.completado = True
        progreso.fecha_completado = timezone.now()
        progreso.save(update_fields=["completado", "fecha_completado"])

    sincronizar_estado_asignacion(usuario, curso)
    return progreso
