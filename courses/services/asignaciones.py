from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen
from users.models import CustomUser


def _dias_plazo_default() -> int:
    return max(1, int(getattr(settings, "ONBOARDING_DEFAULT_DEADLINE_DAYS", 30)))


def curso_aplica_a_usuario(curso: Curso, usuario: CustomUser) -> bool:
    """Determina si un curso obligatorio publicado corresponde al perfil del usuario."""
    if curso.estado != Curso.Estado.PUBLICADO or not curso.es_obligatorio:
        return False

    unidades_ids = {u.id for u in curso.unidades_objetivo.all()}
    if unidades_ids and usuario.unidad_id not in unidades_ids:
        return False

    paises_ids = {p.id for p in curso.paises_objetivo.all()}
    if paises_ids and usuario.pais_id not in paises_ids:
        return False

    return True


def marcar_asignaciones_vencidas(
    asignaciones=None, fecha_referencia: date | None = None
) -> int:
    """Pasa a VENCIDO lo no completado con fecha límite pasada. Sin argumento revisa todas."""
    hoy = fecha_referencia or timezone.localdate()
    if asignaciones is None:
        asignaciones = AsignacionCurso.objects.all()
    return (
        asignaciones.filter(fecha_limite__lt=hoy)
        .exclude(
            estado__in=(
                AsignacionCurso.Estado.COMPLETADO,
                AsignacionCurso.Estado.VENCIDO,
            )
        )
        .update(estado=AsignacionCurso.Estado.VENCIDO)
    )


def recalcular_asignaciones_usuario(
    usuario: CustomUser, fecha_referencia: date | None = None
) -> dict[str, int]:
    """Crea asignaciones obligatorias faltantes y actualiza estados vencidos del usuario."""
    hoy = fecha_referencia or timezone.localdate()
    fecha_limite_default = hoy + timedelta(days=_dias_plazo_default())

    creadas = 0
    existentes_count = 0

    with transaction.atomic():
        if usuario.is_active:
            cursos_obligatorios = Curso.objects.filter(
                estado=Curso.Estado.PUBLICADO,
                es_obligatorio=True,
            ).prefetch_related("unidades_objetivo", "paises_objetivo")

            existentes = {
                a.curso_id: a
                for a in AsignacionCurso.objects.filter(usuario=usuario)
            }

            for curso in cursos_obligatorios:
                if not curso_aplica_a_usuario(curso, usuario):
                    continue
                if curso.id in existentes:
                    existentes_count += 1
                else:
                    AsignacionCurso.objects.create(
                        usuario=usuario,
                        curso=curso,
                        fecha_limite=fecha_limite_default,
                        estado=AsignacionCurso.Estado.PENDIENTE,
                    )
                    creadas += 1

        vencidas = marcar_asignaciones_vencidas(
            AsignacionCurso.objects.filter(usuario=usuario), fecha_referencia=hoy
        )

    return {
        "creadas": creadas,
        "vencidas": vencidas,
        "existentes": existentes_count,
    }


def recalcular_asignaciones_curso(
    curso: Curso, fecha_referencia: date | None = None
) -> dict[str, int]:
    """Asigna un curso obligatorio publicado a todos los usuarios activos aplicables."""
    if curso.estado != Curso.Estado.PUBLICADO or not curso.es_obligatorio:
        return {"creadas": 0, "existentes": 0}

    hoy = fecha_referencia or timezone.localdate()
    fecha_limite_default = hoy + timedelta(days=_dias_plazo_default())

    unidades_ids = list(curso.unidades_objetivo.values_list("id", flat=True))
    paises_ids = list(curso.paises_objetivo.values_list("id", flat=True))

    usuarios_qs = CustomUser.objects.filter(is_active=True)
    if unidades_ids:
        usuarios_qs = usuarios_qs.filter(unidad_id__in=unidades_ids)
    if paises_ids:
        usuarios_qs = usuarios_qs.filter(pais_id__in=paises_ids)

    creadas = 0
    existentes_count = 0

    with transaction.atomic():
        ya_asignados = set(
            AsignacionCurso.objects.filter(curso=curso).values_list(
                "usuario_id", flat=True
            )
        )
        for usuario_id in usuarios_qs.values_list("id", flat=True):
            if usuario_id in ya_asignados:
                existentes_count += 1
                continue
            AsignacionCurso.objects.create(
                usuario_id=usuario_id,
                curso=curso,
                fecha_limite=fecha_limite_default,
                estado=AsignacionCurso.Estado.PENDIENTE,
            )
            creadas += 1

    return {"creadas": creadas, "existentes": existentes_count}


def inscribir_curso_optativo(
    usuario: CustomUser, curso: Curso
) -> tuple[AsignacionCurso, bool]:
    """Inscribe a un usuario en un curso publicado (o recupera su asignación).

    Si el curso es obligatorio para su perfil, conserva el plazo de la inducción.
    """
    if curso.estado != Curso.Estado.PUBLICADO:
        raise ValidationError("Solo es posible inscribirse a cursos publicados.")
    fecha_limite = (
        timezone.localdate() + timedelta(days=_dias_plazo_default())
        if curso_aplica_a_usuario(curso, usuario)
        else None
    )
    return AsignacionCurso.objects.get_or_create(
        usuario=usuario,
        curso=curso,
        defaults={
            "fecha_limite": fecha_limite,
            "estado": AsignacionCurso.Estado.PENDIENTE,
        },
    )


def _usuario_tiene_avance_en_curso(usuario: CustomUser, curso: Curso) -> bool:
    """Indica si el usuario registra al menos una lección o intento en el curso."""
    if ProgresoLeccion.objects.filter(
        usuario=usuario, leccion__modulo__curso=curso, completado=True
    ).exists():
        return True
    return IntentoExamen.objects.filter(
        usuario=usuario, fecha_finalizacion__isnull=False
    ).filter(Q(examen__curso=curso) | Q(examen__modulo__curso=curso)).exists()


def extender_fecha_limite_asignacion(
    asignacion: AsignacionCurso,
    nueva_fecha_limite: date | None,
    fecha_referencia: date | None = None,
) -> AsignacionCurso:
    """Actualiza la fecha límite de una asignación y ajusta su estado si sigue abierta."""
    hoy = fecha_referencia or timezone.localdate()
    asignacion.fecha_limite = nueva_fecha_limite

    if asignacion.estado != AsignacionCurso.Estado.COMPLETADO:
        if nueva_fecha_limite and nueva_fecha_limite < hoy:
            asignacion.estado = AsignacionCurso.Estado.VENCIDO
        elif _usuario_tiene_avance_en_curso(asignacion.usuario, asignacion.curso):
            asignacion.estado = AsignacionCurso.Estado.EN_PROCESO
        else:
            asignacion.estado = AsignacionCurso.Estado.PENDIENTE

    asignacion.save(update_fields=["fecha_limite", "estado"])
    return asignacion


def asignar_curso_manualmente(
    usuario: CustomUser, curso: Curso, fecha_limite: date | None = None
) -> tuple[AsignacionCurso, bool]:
    """Asigna manualmente un curso publicado a un usuario con fecha límite opcional."""
    if curso.estado != Curso.Estado.PUBLICADO:
        raise ValidationError("Solo es posible asignar manualmente cursos publicados.")

    hoy = timezone.localdate()
    estado_inicial = (
        AsignacionCurso.Estado.VENCIDO
        if fecha_limite and fecha_limite < hoy
        else AsignacionCurso.Estado.PENDIENTE
    )
    asignacion, creada = AsignacionCurso.objects.get_or_create(
        usuario=usuario,
        curso=curso,
        defaults={
            "fecha_limite": fecha_limite,
            "estado": estado_inicial,
        },
    )
    if (
        not creada
        and fecha_limite is not None
        and asignacion.estado != AsignacionCurso.Estado.COMPLETADO
    ):
        extender_fecha_limite_asignacion(asignacion, fecha_limite, fecha_referencia=hoy)
    return asignacion, creada


def reiniciar_intentos_reprobados_curso(asignacion: AsignacionCurso) -> int:
    """Elimina intentos finalizados reprobados en exámenes aún no aprobados del curso."""
    examenes = Examen.objects.filter(
        Q(curso=asignacion.curso) | Q(modulo__curso=asignacion.curso)
    ).distinct()
    eliminados = 0
    with transaction.atomic():
        for examen in examenes:
            if IntentoExamen.objects.filter(
                usuario=asignacion.usuario, examen=examen, aprobado=True
            ).exists():
                continue
            cant, _ = IntentoExamen.objects.filter(
                usuario=asignacion.usuario,
                examen=examen,
                aprobado=False,
                fecha_finalizacion__isnull=False,
            ).delete()
            eliminados += cant
    return eliminados


def reiniciar_progreso_asignacion(
    asignacion: AsignacionCurso, nueva_fecha_limite: date | None = None
) -> None:
    """Reinicia el progreso de lecciones, intentos de examen y estado de una asignación."""
    with transaction.atomic():
        ProgresoLeccion.objects.filter(
            usuario=asignacion.usuario, leccion__modulo__curso=asignacion.curso
        ).delete()
        IntentoExamen.objects.filter(usuario=asignacion.usuario).filter(
            Q(examen__curso=asignacion.curso) | Q(examen__modulo__curso=asignacion.curso)
        ).delete()
        asignacion.estado = AsignacionCurso.Estado.PENDIENTE
        if nueva_fecha_limite is not None:
            asignacion.fecha_limite = nueva_fecha_limite
            asignacion.save(update_fields=["estado", "fecha_limite"])
        else:
            asignacion.save(update_fields=["estado"])
