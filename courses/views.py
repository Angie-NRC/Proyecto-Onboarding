from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from courses.models import AsignacionCurso, Curso, ProgresoLeccion
from courses.services.asignaciones import inscribir_curso_optativo
from courses.services.lecciones import usuario_puede_ver_curso
from courses.services.progreso import (
    calcular_progreso_curso,
    calcular_progreso_modulo,
)
from quizzes.services.evaluacion import obtener_estado_examen_usuario
from users.models import CustomUser, Unidad


def _es_admin_o_instructor(usuario: CustomUser) -> bool:
    return bool(
        usuario.is_authenticated
        and (
            usuario.is_superuser
            or usuario.is_staff
            or usuario.rol in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
        )
    )


@login_required
def catalogo_view(request):
    """Catálogo corporativo de cursos con búsqueda y filtros por tipo y unidad."""
    q = (request.GET.get("q") or "").strip()
    tipo = (request.GET.get("tipo") or "todos").strip().lower()
    unidad_id = (request.GET.get("unidad") or "").strip()

    if _es_admin_o_instructor(request.user):
        cursos_qs = Curso.objects.exclude(estado=Curso.Estado.ARCHIVADO)
    else:
        cursos_qs = Curso.objects.filter(estado=Curso.Estado.PUBLICADO)

    if q:
        cursos_qs = cursos_qs.filter(
            Q(titulo__icontains=q) | Q(descripcion__icontains=q)
        )
    if tipo == "obligatorios":
        cursos_qs = cursos_qs.filter(es_obligatorio=True)
    elif tipo == "optativos":
        cursos_qs = cursos_qs.filter(es_obligatorio=False)

    if unidad_id.isdigit():
        cursos_qs = cursos_qs.filter(unidades_objetivo__id=int(unidad_id))

    cursos_lista = list(
        cursos_qs.prefetch_related("unidades_objetivo", "modulos__lecciones")
        .distinct()
        .order_by("-es_obligatorio", "titulo")
    )

    asignaciones_map = {
        a.curso_id: a
        for a in AsignacionCurso.objects.filter(usuario=request.user)
    }

    cursos_items = []
    for curso in cursos_lista:
        asignacion = asignaciones_map.get(curso.id)
        progreso = (
            calcular_progreso_curso(request.user, curso)
            if asignacion is not None
            else None
        )
        modulos = list(curso.modulos.all())
        total_lecciones = sum(m.lecciones.count() for m in modulos)
        cursos_items.append(
            {
                "curso": curso,
                "asignacion": asignacion,
                "progreso": progreso,
                "total_modulos": len(modulos),
                "total_lecciones": total_lecciones,
            }
        )

    curso_hero = next(
        (item for item in cursos_items if item["curso"].es_obligatorio),
        cursos_items[0] if cursos_items else None,
    )
    unidades = list(Unidad.objects.order_by("nombre"))

    return render(
        request,
        "catalogo.html",
        {
            "cursos_items": cursos_items,
            "curso_hero": curso_hero,
            "unidades": unidades,
            "filtro_q": q,
            "filtro_tipo": tipo,
            "filtro_unidad": int(unidad_id) if unidad_id.isdigit() else None,
        },
    )


@login_required
def curso_detalle_view(request, curso_id: int):
    """Vista de detalle modular de un curso con acordeón de lecciones y candados."""
    curso = get_object_or_404(
        Curso.objects.prefetch_related("unidades_objetivo", "paises_objetivo"),
        id=curso_id,
    )
    if not usuario_puede_ver_curso(request.user, curso):
        return HttpResponseForbidden("No tienes permisos para ver este curso.")

    asignacion = AsignacionCurso.objects.filter(
        usuario=request.user, curso=curso
    ).first()
    progreso_curso = calcular_progreso_curso(request.user, curso)

    completadas_ids = set(
        ProgresoLeccion.objects.filter(
            usuario=request.user, leccion__modulo__curso=curso, completado=True
        ).values_list("leccion_id", flat=True)
    )

    modulos_detalle = []
    for modulo in (
        curso.modulos.prefetch_related("lecciones", "examenes__preguntas")
        .order_by("orden", "id")
    ):
        prog_mod = calcular_progreso_modulo(request.user, modulo)
        lecciones_mod = [
            {
                "leccion": lec,
                "completado": lec.id in completadas_ids,
            }
            for lec in modulo.lecciones.order_by("orden", "id")
        ]
        examenes_mod = [
            {
                "examen": ex,
                "estado": obtener_estado_examen_usuario(request.user, ex),
            }
            for ex in modulo.examenes.all()
            if ex.preguntas.exists()
        ]
        modulos_detalle.append(
            {
                "modulo": modulo,
                "progreso": prog_mod,
                "lecciones": lecciones_mod,
                "examenes": examenes_mod,
            }
        )

    examenes_globales = [
        {
            "examen": ex,
            "estado": obtener_estado_examen_usuario(request.user, ex),
        }
        for ex in curso.examenes.prefetch_related("preguntas").all()
        if ex.preguntas.exists()
    ]

    return render(
        request,
        "courses/curso_detalle.html",
        {
            "curso": curso,
            "asignacion": asignacion,
            "progreso_curso": progreso_curso,
            "modulos_detalle": modulos_detalle,
            "examenes_globales": examenes_globales,
        },
    )


@login_required
@require_POST
def inscribir_curso_view(request, curso_id: int):
    """Inscribe al colaborador actual en un curso publicado."""
    curso = get_object_or_404(Curso, id=curso_id)
    try:
        _, creada = inscribir_curso_optativo(request.user, curso)
        if creada:
            messages.success(
                request, f"Te has inscrito correctamente en «{curso.titulo}»."
            )
        else:
            messages.info(request, f"Ya estabas inscrito en «{curso.titulo}».")
    except ValidationError as exc:
        messages.error(request, exc.message)

    return redirect("courses:curso_detalle", curso_id=curso.id)
