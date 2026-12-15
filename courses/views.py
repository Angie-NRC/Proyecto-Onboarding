from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import JsonResponse

from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from courses.models import AsignacionCurso, Curso, Leccion, ProgresoLeccion
from courses.services.asignaciones import inscribir_curso_optativo
from courses.services.lecciones import preparar_contexto_leccion, usuario_puede_ver_curso
from courses.services.progreso import (
    calcular_progreso_curso,
    calcular_progreso_cursos_lote,
    calcular_progreso_modulo,
    lecciones_previas_completas,
    marcar_leccion_completada,
    usuario_inscrito,
    modulo_desbloqueado,
    porcentaje_guardado,
    porcentaje_requerido,
    registrar_avance_leccion,
    AvanceInsuficiente,
)
from quizzes.models import IntentoExamen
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


def _ultimo_intento_finalizado(usuario: CustomUser, examen):
    return (
        IntentoExamen.objects.filter(
            usuario=usuario, examen=examen, fecha_finalizacion__isnull=False
        )
        .order_by("-numero_intento")
        .first()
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

    cursos_asignados = [c for c in cursos_lista if c.id in asignaciones_map]
    progresos_map = calcular_progreso_cursos_lote(request.user, cursos_asignados)

    cursos_items = []
    for curso in cursos_lista:
        asignacion = asignaciones_map.get(curso.id)
        progreso = progresos_map.get(curso.id) if asignacion is not None else None
        modulos = list(curso.modulos.all())
        total_lecciones = sum(len(m.lecciones.all()) for m in modulos)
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
def mis_cursos_view(request):
    """Lista las asignaciones del usuario actual con su porcentaje de progreso."""
    asignaciones = list(
        AsignacionCurso.objects.filter(usuario=request.user)
        .select_related("curso")
        .order_by("fecha_limite", "curso__titulo")
    )
    progresos_map = calcular_progreso_cursos_lote(
        request.user, [a.curso for a in asignaciones]
    )
    items = [
        {
            "asignacion": a,
            "curso": a.curso,
            "progreso": progresos_map.get(a.curso_id),
        }
        for a in asignaciones
    ]
    return render(request, "mis_cursos.html", {"items": items})


@login_required
def curso_detalle_view(request, curso_id: int):
    """Vista de detalle modular de un curso con acordeón de lecciones y candados."""
    curso = get_object_or_404(
        Curso.objects.prefetch_related("unidades_objetivo", "paises_objetivo"),
        id=curso_id,
    )
    if not usuario_puede_ver_curso(request.user, curso):
        raise PermissionDenied("No tienes permisos para ver este curso.")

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
                "ultimo_intento": _ultimo_intento_finalizado(request.user, ex),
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
            "ultimo_intento": _ultimo_intento_finalizado(request.user, ex),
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


@login_required
def leccion_detalle_view(request, leccion_id: int):
    """Visor polimórfico de lección (Video, Lectura o Documento/PDF)."""
    leccion = get_object_or_404(
        Leccion.objects.select_related("modulo", "modulo__curso"),
        id=leccion_id,
    )
    modulo = leccion.modulo
    curso = modulo.curso

    if not usuario_puede_ver_curso(request.user, curso):
        raise PermissionDenied("No tienes permisos para acceder a este curso.")

    if not modulo_desbloqueado(request.user, modulo):
        messages.warning(
            request,
            "Este módulo está bloqueado. Debes aprobar la evaluación del módulo anterior para acceder.",
        )
        return redirect("courses:curso_detalle", curso_id=curso.id)

    inscrito = usuario_inscrito(request.user, curso)
    if inscrito and not lecciones_previas_completas(request.user, leccion):
        messages.warning(request, "Debes completar las lecciones anteriores para acceder a esta.")
        return redirect("courses:curso_detalle", curso_id=curso.id)

    contexto_leccion = preparar_contexto_leccion(leccion)
    progreso_modulo = calcular_progreso_modulo(request.user, modulo)

    lecciones_lista = list(modulo.lecciones.order_by("orden", "id"))
    completadas_ids = set(
        ProgresoLeccion.objects.filter(
            usuario=request.user, leccion__modulo=modulo, completado=True
        ).values_list("leccion_id", flat=True)
    )

    idx_actual = next(
        (i for i, lec in enumerate(lecciones_lista) if lec.id == leccion.id), 0
    )
    leccion_anterior = lecciones_lista[idx_actual - 1] if idx_actual > 0 else None
    siguiente_leccion = (
        lecciones_lista[idx_actual + 1]
        if idx_actual + 1 < len(lecciones_lista)
        else None
    )

    lecciones_modulo = [
        {
            "leccion": lec,
            "completado": lec.id in completadas_ids,
            "actual": lec.id == leccion.id,
        }
        for lec in lecciones_lista
    ]

    examenes_modulo = [
        {
            "examen": ex,
            "estado": obtener_estado_examen_usuario(request.user, ex),
            "ultimo_intento": _ultimo_intento_finalizado(request.user, ex),
        }
        for ex in modulo.examenes.prefetch_related("preguntas").all()
        if ex.preguntas.exists()
    ]

    return render(
        request,
        "leccion.html",
        {
            "curso": curso,
            "modulo": modulo,
            "leccion": leccion,
            "contexto_leccion": contexto_leccion,
            "inscrito": inscrito,
            "ya_completada": leccion.id in completadas_ids,
            "avance_requerido": porcentaje_requerido(leccion),
            "avance_guardado": porcentaje_guardado(request.user, leccion),
            "progreso_modulo": progreso_modulo,
            "lecciones_modulo": lecciones_modulo,
            "leccion_anterior": leccion_anterior,
            "siguiente_leccion": siguiente_leccion,
            "examenes_modulo": examenes_modulo,
        },
    )


@login_required
@require_POST
def avance_leccion_view(request, leccion_id: int):
    """Guarda el porcentaje visto de una lección (video o scroll de lectura)."""
    leccion = get_object_or_404(
        Leccion.objects.select_related("modulo", "modulo__curso"), id=leccion_id
    )
    try:
        porcentaje = int(float(request.POST.get("porcentaje", "")))
    except (TypeError, ValueError):
        return JsonResponse({"error": "porcentaje inválido"}, status=400)
    try:
        guardado = registrar_avance_leccion(request.user, leccion, porcentaje)
    except PermissionDenied:
        return JsonResponse({"error": "sin permiso"}, status=403)
    requerido = porcentaje_requerido(leccion)
    return JsonResponse(
        {
            "porcentaje": guardado,
            "requerido": requerido,
            "cumple": guardado >= requerido,
        }
    )


@login_required
@require_POST
def completar_leccion_view(request, leccion_id: int):
    """Marca la lección como completada y avanza al siguiente paso del curso."""
    leccion = get_object_or_404(
        Leccion.objects.select_related("modulo", "modulo__curso"),
        id=leccion_id,
    )
    modulo = leccion.modulo
    curso = modulo.curso

    try:
        marcar_leccion_completada(request.user, leccion, exigir_avance=True)
    except PermissionDenied as exc:
        messages.warning(request, str(exc))
        return redirect("courses:curso_detalle", curso_id=curso.id)
    except AvanceInsuficiente as exc:
        messages.warning(request, str(exc))
        return redirect("courses:leccion_detalle", leccion_id=leccion.id)

    messages.success(request, f"Lección «{leccion.titulo}» marcada como completada.")

    lecciones_lista = list(modulo.lecciones.order_by("orden", "id"))
    idx_actual = next(
        (i for i, lec in enumerate(lecciones_lista) if lec.id == leccion.id), -1
    )
    if 0 <= idx_actual + 1 < len(lecciones_lista):
        return redirect(
            "courses:leccion_detalle", leccion_id=lecciones_lista[idx_actual + 1].id
        )

    for ex in modulo.examenes.prefetch_related("preguntas").order_by("id"):
        if not ex.preguntas.exists():
            continue
        estado = obtener_estado_examen_usuario(request.user, ex)
        if not estado["ya_aprobado"] and estado["puede_iniciar"]:
            return redirect("quizzes:presentar_examen", examen_id=ex.id)

    modulos_curso = list(curso.modulos.order_by("orden", "id"))
    idx_mod = next((i for i, m in enumerate(modulos_curso) if m.id == modulo.id), -1)
    if 0 <= idx_mod + 1 < len(modulos_curso):
        siguiente_mod = modulos_curso[idx_mod + 1]
        if modulo_desbloqueado(request.user, siguiente_mod):
            primera_lec = siguiente_mod.lecciones.order_by("orden", "id").first()
            if primera_lec:
                return redirect("courses:leccion_detalle", leccion_id=primera_lec.id)

    return redirect("courses:curso_detalle", curso_id=curso.id)


@login_required
def constancia_curso_view(request, curso_id: int):
    """Genera una constancia imprimible de finalización cuando el curso está completado."""
    curso = get_object_or_404(Curso, id=curso_id)
    usuario_id_param = (request.GET.get("usuario_id") or "").strip()

    if usuario_id_param and usuario_id_param != str(request.user.id):
        if not _es_admin_o_instructor(request.user):
            raise PermissionDenied(
                "No tienes permisos para consultar la constancia de otro colaborador."
            )
        if not usuario_id_param.isdigit():
            raise PermissionDenied("Identificador de colaborador inválido.")
        titular = get_object_or_404(CustomUser, id=int(usuario_id_param))
    else:
        titular = request.user

    if not usuario_puede_ver_curso(titular, curso) and not _es_admin_o_instructor(
        request.user
    ):
        raise PermissionDenied("No tienes permisos para acceder a este curso.")

    progreso = calcular_progreso_curso(titular, curso)
    asignacion = AsignacionCurso.objects.filter(usuario=titular, curso=curso).first()
    completado = bool(
        progreso["curso_completado"]
        or (asignacion and asignacion.estado == AsignacionCurso.Estado.COMPLETADO)
    )

    if not completado:
        messages.warning(
            request,
            "Debes completar todas las lecciones y aprobar los exámenes del curso para obtener la constancia.",
        )
        return redirect("courses:curso_detalle", curso_id=curso.id)

    ultima_leccion_dt = (
        ProgresoLeccion.objects.filter(
            usuario=titular,
            leccion__modulo__curso=curso,
            completado=True,
            fecha_completado__isnull=False,
        )
        .order_by("-fecha_completado")
        .values_list("fecha_completado", flat=True)
        .first()
    )
    ultimo_examen_dt = (
        IntentoExamen.objects.filter(
            usuario=titular, aprobado=True, fecha_finalizacion__isnull=False
        )
        .filter(Q(examen__curso=curso) | Q(examen__modulo__curso=curso))
        .order_by("-fecha_finalizacion")
        .values_list("fecha_finalizacion", flat=True)
        .first()
    )
    fechas_dt = [dt for dt in (ultima_leccion_dt, ultimo_examen_dt) if dt is not None]
    fecha_finalizacion = (
        timezone.localtime(max(fechas_dt)).date()
        if fechas_dt
        else timezone.localdate()
    )
    folio = f"NRC-{curso.id:03d}-{titular.id:04d}"

    return render(
        request,
        "courses/constancia_curso.html",
        {
            "curso": curso,
            "titular": titular,
            "asignacion": asignacion,
            "progreso": progreso,
            "folio": folio,
            "fecha_finalizacion": fecha_finalizacion,
        },
    )
