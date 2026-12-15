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


def _es_privilegiado(usuario: CustomUser) -> bool:
    return bool(
        usuario.is_superuser
        or usuario.is_staff
        or getattr(usuario, "rol", None)
        in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
    )


def usuario_inscrito(usuario: CustomUser, curso: Curso) -> bool:
    """True si el usuario tiene asignación/inscripción al curso (admin/instructor exentos)."""
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return False
    if _es_privilegiado(usuario):
        return True
    return AsignacionCurso.objects.filter(usuario=usuario, curso=curso).exists()


def _lecciones_pendientes_ids(usuario: CustomUser, lecciones_ids: list[int]) -> bool:
    if not lecciones_ids:
        return False
    completadas = ProgresoLeccion.objects.filter(
        usuario=usuario, leccion_id__in=lecciones_ids, completado=True
    ).count()
    return completadas < len(set(lecciones_ids))


def lecciones_previas_completas(usuario: CustomUser, leccion: Leccion) -> bool:
    """True si todas las lecciones anteriores del curso (orden de módulo y lección) están completas."""
    if _es_privilegiado(usuario):
        return True
    previas: list[int] = []
    for mod in leccion.modulo.curso.modulos.order_by("orden", "id"):
        for lec in mod.lecciones.order_by("orden", "id"):
            if lec.id == leccion.id:
                return not _lecciones_pendientes_ids(usuario, previas)
            previas.append(lec.id)
    return True


def lecciones_requeridas_examen_completas(usuario: CustomUser, examen: Examen) -> bool:
    """Examen de módulo: lecciones del módulo y anteriores. Examen de curso: todas."""
    if _es_privilegiado(usuario):
        return True
    ids: list[int] = []
    if examen.modulo_id is not None:
        modulo = examen.modulo
        for mod in modulo.curso.modulos.order_by("orden", "id"):
            ids.extend(mod.lecciones.values_list("id", flat=True))
            if mod.id == modulo.id:
                break
    else:
        ids = list(
            Leccion.objects.filter(modulo__curso_id=examen.curso_id).values_list(
                "id", flat=True
            )
        )
    return not _lecciones_pendientes_ids(usuario, ids)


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


def calcular_progreso_cursos_lote(
    usuario: CustomUser, cursos: list[Curso]
) -> dict[int, dict[str, Any]]:
    """Calcula en lote el avance de lecciones y exámenes para una lista de cursos."""
    curso_ids = list({c.id for c in cursos if c is not None and c.id is not None})
    if not curso_ids:
        return {}

    lecciones_por_curso: dict[int, list[int]] = {cid: [] for cid in curso_ids}
    todas_lecciones_ids: list[int] = []
    for cid, lid in Leccion.objects.filter(modulo__curso_id__in=curso_ids).values_list(
        "modulo__curso_id", "id"
    ):
        lecciones_por_curso[cid].append(lid)
        todas_lecciones_ids.append(lid)

    completadas_ids = (
        set(
            ProgresoLeccion.objects.filter(
                usuario=usuario, leccion_id__in=todas_lecciones_ids, completado=True
            ).values_list("leccion_id", flat=True)
        )
        if todas_lecciones_ids
        else set()
    )

    examenes_por_curso: dict[int, set[int]] = {cid: set() for cid in curso_ids}
    todos_examenes_ids: set[int] = set()
    for ex_id, ex_curso_id, ex_mod_curso_id in (
        Examen.objects.filter(
            Q(curso_id__in=curso_ids) | Q(modulo__curso_id__in=curso_ids),
            preguntas__isnull=False,
        )
        .distinct()
        .values_list("id", "curso_id", "modulo__curso_id")
    ):
        cid = ex_curso_id if ex_curso_id is not None else ex_mod_curso_id
        if cid in examenes_por_curso:
            examenes_por_curso[cid].add(ex_id)
            todos_examenes_ids.add(ex_id)

    aprobados_ids = (
        set(
            IntentoExamen.objects.filter(
                usuario=usuario, examen_id__in=todos_examenes_ids, aprobado=True
            ).values_list("examen_id", flat=True)
        )
        if todos_examenes_ids
        else set()
    )

    resultados: dict[int, dict[str, Any]] = {}
    for cid in curso_ids:
        lecs = lecciones_por_curso[cid]
        lecciones_totales = len(lecs)
        lecciones_completadas = sum(1 for lid in lecs if lid in completadas_ids)
        porcentaje_lecciones = (
            round((lecciones_completadas / lecciones_totales) * 100)
            if lecciones_totales > 0
            else 0
        )

        exs = examenes_por_curso[cid]
        examenes_requeridos = len(exs)
        examenes_aprobados = sum(1 for eid in exs if eid in aprobados_ids)
        tiene_contenido = lecciones_totales > 0 or examenes_requeridos > 0
        curso_completado = (
            tiene_contenido
            and lecciones_completadas == lecciones_totales
            and examenes_aprobados == examenes_requeridos
        )

        resultados[cid] = {
            "lecciones_totales": lecciones_totales,
            "lecciones_completadas": lecciones_completadas,
            "porcentaje_lecciones": porcentaje_lecciones,
            "examenes_requeridos": examenes_requeridos,
            "examenes_aprobados": examenes_aprobados,
            "curso_completado": curso_completado,
        }

    return resultados


def calcular_progreso_curso(usuario: CustomUser, curso: Curso) -> dict[str, Any]:
    """Calcula el avance consolidado de lecciones y exámenes de todo el curso."""
    return calcular_progreso_cursos_lote(usuario, [curso])[curso.id]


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


PORCENTAJE_MIN_VIDEO = 80
PORCENTAJE_MIN_LECTURA = 100
PROVEEDORES_VIDEO_MEDIBLES = ("youtube",)


class AvanceInsuficiente(Exception):
    """El usuario aún no vio lo mínimo requerido de la lección."""


def porcentaje_requerido(leccion: Leccion) -> int:
    """Porcentaje mínimo para completar: video 80%, lectura 100% (scroll)."""
    if leccion.tipo == Leccion.Tipo.LECTURA:
        return PORCENTAJE_MIN_LECTURA
    if leccion.tipo == Leccion.Tipo.VIDEO:
        # Solo se puede medir YouTube y archivos propios; el resto no exige.
        from courses.services.lecciones import resolver_embed_video

        if leccion.archivo_video and not (leccion.video_url or "").strip():
            return PORCENTAJE_MIN_VIDEO
        embed = resolver_embed_video(leccion.video_url)
        if embed["valido"] and embed["proveedor"] in PROVEEDORES_VIDEO_MEDIBLES:
            return PORCENTAJE_MIN_VIDEO
        if not embed["valido"] and leccion.archivo_video:
            return PORCENTAJE_MIN_VIDEO
        return 0
    return 0


def porcentaje_guardado(usuario: CustomUser, leccion: Leccion) -> int:
    """Mayor porcentaje visto registrado; 100 si la lección ya está completada."""
    progreso = ProgresoLeccion.objects.filter(usuario=usuario, leccion=leccion).first()
    if not progreso:
        return 0
    return 100 if progreso.completado else progreso.porcentaje_visto


def registrar_avance_leccion(
    usuario: CustomUser, leccion: Leccion, porcentaje: int
) -> int:
    """Guarda el mayor porcentaje visto (nunca baja). Devuelve el valor guardado."""
    curso = leccion.modulo.curso
    if not usuario_puede_ver_curso(usuario, curso):
        raise PermissionDenied("No tienes permiso para acceder a este curso.")
    if not modulo_desbloqueado(usuario, leccion.modulo):
        raise PermissionDenied("Este módulo está bloqueado.")
    if not usuario_inscrito(usuario, curso):
        # Sin inscripción se puede ver la lección, pero no se guarda avance.
        return 0
    if not lecciones_previas_completas(usuario, leccion):
        raise PermissionDenied("Debes completar las lecciones anteriores.")
    porcentaje = max(0, min(100, int(porcentaje)))
    progreso, _ = ProgresoLeccion.objects.get_or_create(
        usuario=usuario, leccion=leccion
    )
    if porcentaje > progreso.porcentaje_visto:
        progreso.porcentaje_visto = porcentaje
        progreso.save(update_fields=["porcentaje_visto"])
    return progreso.porcentaje_visto


def marcar_leccion_completada(
    usuario: CustomUser, leccion: Leccion, exigir_avance: bool = False
) -> ProgresoLeccion:
    """Registra una lección como completada verificando permisos y desbloqueo.

    Con exigir_avance=True también valida el porcentaje visto mínimo.
    """
    curso = leccion.modulo.curso
    if not usuario_puede_ver_curso(usuario, curso):
        raise PermissionDenied("No tienes permiso para acceder a este curso.")
    if not modulo_desbloqueado(usuario, leccion.modulo):
        raise PermissionDenied(
            "Debes aprobar la evaluación del módulo anterior para continuar."
        )
    if not usuario_inscrito(usuario, curso):
        raise PermissionDenied("Debes estar inscrito en el curso.")
    if not lecciones_previas_completas(usuario, leccion):
        raise PermissionDenied("Debes completar las lecciones anteriores.")
    if exigir_avance:
        requerido = porcentaje_requerido(leccion)
        if requerido and porcentaje_guardado(usuario, leccion) < requerido:
            raise AvanceInsuficiente(
                "Aún no completas el avance mínimo de la lección "
                f"({requerido}%)."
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
