import csv
import json
from datetime import date
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q, Sum
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from courses.services.asignaciones import (
    asignar_curso_manualmente,
    extender_fecha_limite_asignacion,
    marcar_asignaciones_vencidas,
    recalcular_asignaciones_curso,
    recalcular_asignaciones_usuario,
    reiniciar_intentos_reprobados_curso,
    reiniciar_progreso_asignacion,
)
from courses.services.builder import (
    duplicar_curso,
    duplicar_leccion,
    duplicar_modulo,
    reordenar_lecciones_modulo,
    reordenar_modulos_curso,
)
from courses.services.lecciones import preparar_contexto_leccion
from courses.services.progreso import (
    calcular_progreso_curso,
    calcular_progreso_cursos_lote,
)
from quizzes.models import Examen, IntentoExamen, OpcionRespuesta, Pregunta
from quizzes.services.evaluacion import obtener_estado_examen_usuario
from users.models import (
    CustomUser,
    MapeoPaisAzure,
    MapeoUnidadAzure,
    Pais,
    Unidad,
)

_PRIORIDAD_ESTADO = {
    AsignacionCurso.Estado.VENCIDO: 0,
    AsignacionCurso.Estado.EN_PROCESO: 1,
    AsignacionCurso.Estado.PENDIENTE: 2,
    AsignacionCurso.Estado.COMPLETADO: 3,
}


def _etiqueta_alerta_asignacion(asignacion: AsignacionCurso, hoy: date) -> tuple[str, str]:
    if asignacion.estado == AsignacionCurso.Estado.COMPLETADO:
        return "Completado", "bg-green-100 text-green-800"
    if asignacion.estado == AsignacionCurso.Estado.VENCIDO:
        return "Vencido", "bg-red-100 text-red-700"
    if asignacion.fecha_limite:
        dias = (asignacion.fecha_limite - hoy).days
        if dias < 0:
            return "Vencido", "bg-red-100 text-red-700"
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

    progresos_map = calcular_progreso_cursos_lote(
        request.user, [a.curso for a in asignaciones]
    )

    tarjetas = []
    for asign in asignaciones:
        progreso = progresos_map[asign.curso_id]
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
    cursos_activos_ids = [item["curso"].id for item in activas]
    if cursos_activos_ids:
        examenes_por_curso: dict[int, list[Examen]] = {}
        examenes_activos = list(
            Examen.objects.filter(
                Q(curso_id__in=cursos_activos_ids)
                | Q(modulo__curso_id__in=cursos_activos_ids),
                preguntas__isnull=False,
            )
            .select_related("curso", "modulo", "modulo__curso")
            .distinct()
            .order_by("id")
        )
        for ex in examenes_activos:
            cid = ex.curso_id if ex.curso_id is not None else ex.modulo.curso_id
            examenes_por_curso.setdefault(cid, []).append(ex)

        intentos_usuario_por_ex: dict[int, list[tuple[bool, object]]] = {}
        for ex_id, aprob, f_fin in IntentoExamen.objects.filter(
            usuario=request.user,
            examen_id__in=[e.id for e in examenes_activos],
            fecha_finalizacion__isnull=False,
        ).values_list("examen_id", "aprobado", "fecha_finalizacion"):
            intentos_usuario_por_ex.setdefault(ex_id, []).append((aprob, f_fin))

        for item in activas:
            curso_obj = item["curso"]
            for ex in examenes_por_curso.get(curso_obj.id, []):
                prevs = intentos_usuario_por_ex.get(ex.id, [])
                if any(aprob for aprob, _ in prevs) or len(prevs) >= ex.max_intentos:
                    continue
                estado_ex = obtener_estado_examen_usuario(request.user, ex)
                if not estado_ex["ya_aprobado"] and estado_ex["puede_iniciar"]:
                    examen_pendiente = {
                        "examen": ex,
                        "curso": curso_obj,
                        "estado": estado_ex,
                    }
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
            "primer_ingreso": request.session.get("primer_ingreso", False),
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
    progresos_map = calcular_progreso_cursos_lote(
        request.user, [a.curso for a in asignaciones]
    )

    asignaciones_detalle = []
    for asign in asignaciones:
        progreso = progresos_map[asign.curso_id]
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
def mi_equipo_view(request):
    """Avance (solo lectura) de los empleados directos de quien consulta."""
    if not (request.user.es_supervisor or request.user.es_rrhh):
        raise PermissionDenied("Solo los supervisores pueden ver el avance de su equipo.")

    hoy = timezone.localdate()
    empleados = list(
        request.user.empleados_a_cargo.filter(is_active=True)
        .select_related("unidad", "pais")
        .prefetch_related(
            Prefetch(
                "asignaciones_curso",
                queryset=AsignacionCurso.objects.select_related("curso").order_by(
                    "fecha_limite", "id"
                ),
            )
        )
        .order_by("first_name", "last_name", "username")
    )
    equipo = []
    for empleado in empleados:
        asignaciones = list(empleado.asignaciones_curso.all())
        progresos = calcular_progreso_cursos_lote(
            empleado, [a.curso for a in asignaciones]
        )
        filas = []
        for asignacion in asignaciones:
            alerta_texto, alerta_clase = _etiqueta_alerta_asignacion(asignacion, hoy)
            filas.append(
                {
                    "asignacion": asignacion,
                    "progreso": progresos[asignacion.curso_id],
                    "alerta_texto": alerta_texto,
                    "alerta_clase": alerta_clase,
                }
            )
        equipo.append(
            {
                "empleado": empleado,
                "filas": filas,
                "completados": sum(1 for f in filas if f["alerta_texto"] == "Completado"),
                "vencidos": sum(1 for f in filas if f["alerta_texto"] == "Vencido"),
            }
        )

    return render(request, "mi_equipo.html", {"equipo": equipo})


def _resolver_supervisor(valor: str, persona: CustomUser | None = None) -> CustomUser | None:
    """Convierte el valor del formulario en un supervisor válido (nunca la propia persona)."""
    if not valor.isdigit():
        return None
    supervisor = CustomUser.objects.filter(id=int(valor)).first()
    if supervisor is None or (persona is not None and supervisor.id == persona.id):
        return None
    ya_asignado = persona is not None and persona.supervisor_id == supervisor.id
    if ya_asignado or (
        supervisor.is_active
        and supervisor.rol in (CustomUser.Rol.SUPERVISOR, CustomUser.Rol.RRHH)
    ):
        return supervisor
    return None


def _parse_fecha_iso(valor: str | None) -> tuple[date | None, bool]:
    """Parsea YYYY-MM-DD devolviendo (fecha_o_none, es_valida)."""
    texto = (valor or "").strip()
    if not texto:
        return None, True
    try:
        return date.fromisoformat(texto), True
    except ValueError:
        return None, False


@login_required
def reportes_admin_view(request):
    """Panel de métricas de cumplimiento, filtros, gestión de asignaciones y CSV."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para acceder a los reportes administrativos."
        )

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "asignar_manual":
            curso_id = (request.POST.get("curso_id") or "").strip()
            usuario_id = (request.POST.get("usuario_id") or "").strip()
            unidad_id = (request.POST.get("unidad_id") or "").strip()
            fecha_limite, fecha_ok = _parse_fecha_iso(request.POST.get("fecha_limite"))

            if not curso_id.isdigit():
                messages.error(request, "Selecciona un curso publicado para asignar.")
            elif not fecha_ok:
                messages.error(request, "La fecha límite ingresada no es válida.")
            elif not usuario_id.isdigit() and not unidad_id.isdigit():
                messages.error(
                    request, "Selecciona un colaborador o una unidad para asignar el curso."
                )
            else:
                curso = get_object_or_404(Curso, id=int(curso_id))
                destinatarios = (
                    [get_object_or_404(CustomUser, id=int(usuario_id))]
                    if usuario_id.isdigit()
                    else list(
                        CustomUser.objects.filter(
                            is_active=True, unidad_id=int(unidad_id)
                        )
                    )
                )
                creadas = 0
                existentes = 0
                try:
                    for usr in destinatarios:
                        _, fue_creada = asignar_curso_manualmente(
                            usr, curso, fecha_limite=fecha_limite
                        )
                        if fue_creada:
                            creadas += 1
                        else:
                            existentes += 1
                    messages.success(
                        request,
                        f"Asignación de «{curso.titulo}» procesada: {creadas} nueva(s), {existentes} actualizada(s)/existente(s).",
                    )
                except ValidationError as exc:
                    messages.error(request, exc.message)

        elif action == "actualizar_fecha_limite":
            asignacion_id = (request.POST.get("asignacion_id") or "").strip()
            nueva_fecha, fecha_ok = _parse_fecha_iso(request.POST.get("fecha_limite"))
            if not asignacion_id.isdigit() or not fecha_ok:
                messages.error(request, "No se pudo actualizar la fecha límite.")
            else:
                asignacion = get_object_or_404(AsignacionCurso, id=int(asignacion_id))
                extender_fecha_limite_asignacion(asignacion, nueva_fecha)
                messages.success(
                    request,
                    f"Fecha límite de «{asignacion.curso.titulo}» para {asignacion.usuario.username} actualizada.",
                )

        elif action == "liberar_intentos":
            asignacion_id = (request.POST.get("asignacion_id") or "").strip()
            if asignacion_id.isdigit():
                asignacion = get_object_or_404(AsignacionCurso, id=int(asignacion_id))
                eliminados = reiniciar_intentos_reprobados_curso(asignacion)
                messages.success(
                    request,
                    f"Se liberaron {eliminados} intento(s) reprobado(s) para {asignacion.usuario.username}.",
                )

        elif action == "reiniciar_asignacion":
            asignacion_id = (request.POST.get("asignacion_id") or "").strip()
            nueva_fecha, fecha_ok = _parse_fecha_iso(request.POST.get("fecha_limite"))
            if asignacion_id.isdigit() and fecha_ok:
                asignacion = get_object_or_404(AsignacionCurso, id=int(asignacion_id))
                reiniciar_progreso_asignacion(asignacion, nueva_fecha_limite=nueva_fecha)
                messages.success(
                    request,
                    f"Progreso e intentos de {asignacion.usuario.username} en «{asignacion.curso.titulo}» reiniciados.",
                )

        elif action == "eliminar_asignacion":
            asignacion_id = (request.POST.get("asignacion_id") or "").strip()
            if asignacion_id.isdigit():
                asignacion = get_object_or_404(AsignacionCurso, id=int(asignacion_id))
                nombre_u = asignacion.usuario.username
                nombre_c = asignacion.curso.titulo
                asignacion.delete()
                messages.success(
                    request, f"Asignación de «{nombre_c}» para {nombre_u} eliminada."
                )

        params_post = {
            k: (request.GET.get(k) or "").strip()
            for k in (
                "unidad",
                "pais",
                "estado",
                "q_asig",
                "curso_asig",
                "unidad_asig",
                "pais_asig",
                "estado_asig",
                "tipo_asig",
                "plazo_asig",
            )
            if (request.GET.get(k) or "").strip()
        }
        if params_post:
            return redirect(
                f"{reverse('reportes_admin')}?{urlencode(params_post)}#detalle-asignaciones"
            )
        return redirect("reportes_admin")

    unidad_id = (request.GET.get("unidad") or "").strip()
    pais_id = (request.GET.get("pais") or "").strip()
    estado = (request.GET.get("estado") or "").strip()

    q_asig = (request.GET.get("q_asig") or "").strip()
    curso_asig = (request.GET.get("curso_asig") or "").strip()
    unidad_asig = (request.GET.get("unidad_asig") or "").strip()
    pais_asig = (request.GET.get("pais_asig") or "").strip()
    estado_asig = (request.GET.get("estado_asig") or "").strip()
    tipo_asig = (request.GET.get("tipo_asig") or "").strip().lower()
    plazo_asig = (request.GET.get("plazo_asig") or "").strip().lower()

    # El reporte incluye a quienes no han vuelto a entrar al portal.
    marcar_asignaciones_vencidas()
    asignaciones_qs = AsignacionCurso.objects.select_related(
        "usuario", "usuario__unidad", "usuario__pais", "curso"
    ).order_by("-fecha_asignacion", "usuario__username")

    if unidad_id.isdigit():
        asignaciones_qs = asignaciones_qs.filter(usuario__unidad_id=int(unidad_id))
    if pais_id.isdigit():
        asignaciones_qs = asignaciones_qs.filter(usuario__pais_id=int(pais_id))
    if estado in AsignacionCurso.Estado.values:
        asignaciones_qs = asignaciones_qs.filter(estado=estado)

    asignaciones_lista = list(asignaciones_qs)
    hoy = timezone.localdate()

    estado_asig_valido = estado_asig if estado_asig in AsignacionCurso.Estado.values else ""
    tipo_asig_valido = tipo_asig if tipo_asig in ("obligatorios", "optativos") else ""
    plazo_asig_valido = (
        plazo_asig
        if plazo_asig in ("vencidos", "por_vencer", "en_plazo", "sin_fecha")
        else ""
    )

    detalle_filtradas = asignaciones_lista
    if q_asig:
        q_lower = q_asig.lower()
        detalle_filtradas = [
            a
            for a in detalle_filtradas
            if q_lower in (a.usuario.get_full_name() or "").lower()
            or q_lower in (a.usuario.username or "").lower()
            or q_lower in (a.usuario.email or "").lower()
            or q_lower in (a.curso.titulo or "").lower()
        ]
    if curso_asig.isdigit():
        cid_filtro = int(curso_asig)
        detalle_filtradas = [a for a in detalle_filtradas if a.curso_id == cid_filtro]
    if unidad_asig == "sin_unidad":
        detalle_filtradas = [a for a in detalle_filtradas if a.usuario.unidad_id is None]
    elif unidad_asig.isdigit():
        uid_filtro = int(unidad_asig)
        detalle_filtradas = [
            a for a in detalle_filtradas if a.usuario.unidad_id == uid_filtro
        ]
    if pais_asig == "sin_pais":
        detalle_filtradas = [a for a in detalle_filtradas if a.usuario.pais_id is None]
    elif pais_asig.isdigit():
        pid_filtro = int(pais_asig)
        detalle_filtradas = [
            a for a in detalle_filtradas if a.usuario.pais_id == pid_filtro
        ]
    if estado_asig_valido:
        detalle_filtradas = [a for a in detalle_filtradas if a.estado == estado_asig_valido]
    if tipo_asig_valido == "obligatorios":
        detalle_filtradas = [a for a in detalle_filtradas if a.curso.es_obligatorio]
    elif tipo_asig_valido == "optativos":
        detalle_filtradas = [a for a in detalle_filtradas if not a.curso.es_obligatorio]
    if plazo_asig_valido == "vencidos":
        detalle_filtradas = [
            a
            for a in detalle_filtradas
            if a.estado != AsignacionCurso.Estado.COMPLETADO
            and (
                a.estado == AsignacionCurso.Estado.VENCIDO
                or (a.fecha_limite is not None and a.fecha_limite < hoy)
            )
        ]
    elif plazo_asig_valido == "por_vencer":
        detalle_filtradas = [
            a
            for a in detalle_filtradas
            if a.estado != AsignacionCurso.Estado.COMPLETADO
            and a.fecha_limite is not None
            and 0 <= (a.fecha_limite - hoy).days <= 7
        ]
    elif plazo_asig_valido == "en_plazo":
        detalle_filtradas = [
            a
            for a in detalle_filtradas
            if a.estado != AsignacionCurso.Estado.COMPLETADO
            and a.fecha_limite is not None
            and (a.fecha_limite - hoy).days > 7
        ]
    elif plazo_asig_valido == "sin_fecha":
        detalle_filtradas = [a for a in detalle_filtradas if a.fecha_limite is None]

    hay_filtros_detalle = bool(
        q_asig
        or curso_asig.isdigit()
        or unidad_asig == "sin_unidad"
        or unidad_asig.isdigit()
        or pais_asig == "sin_pais"
        or pais_asig.isdigit()
        or estado_asig_valido
        or tipo_asig_valido
        or plazo_asig_valido
    )

    if request.GET.get("export") == "csv":
        filas_csv = (
            detalle_filtradas
            if request.GET.get("scope") == "detalle" or hay_filtros_detalle
            else asignaciones_lista
        )
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            'attachment; filename="reporte_cumplimiento_onboarding.csv"'
        )
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(
            [
                "Usuario",
                "Nombre Completo",
                "Correo",
                "Unidad",
                "País",
                "Curso",
                "Obligatorio",
                "Estado",
                "Fecha Límite",
            ]
        )
        for asign in filas_csv:
            writer.writerow(
                [
                    asign.usuario.username,
                    asign.usuario.get_full_name() or asign.usuario.username,
                    asign.usuario.email,
                    asign.usuario.unidad.nombre if asign.usuario.unidad else "Sin unidad",
                    asign.usuario.pais.nombre if asign.usuario.pais else "Sin país",
                    asign.curso.titulo,
                    "Sí" if asign.curso.es_obligatorio else "No",
                    asign.get_estado_display(),
                    asign.fecha_limite.isoformat() if asign.fecha_limite else "",
                ]
            )
        return response

    usuarios_asignables = list(
        CustomUser.objects.filter(is_active=True)
        .select_related("unidad")
        .order_by("first_name", "last_name", "username")
    )
    total_empleados_activos = sum(
        1 for u in usuarios_asignables if u.rol == CustomUser.Rol.EMPLEADO
    )
    total_usuarios_activos = len(usuarios_asignables)
    total_asignaciones = len(asignaciones_lista)
    completadas_count = sum(
        1 for a in asignaciones_lista if a.estado == AsignacionCurso.Estado.COMPLETADO
    )
    vencidas_count = sum(
        1 for a in asignaciones_lista if a.estado == AsignacionCurso.Estado.VENCIDO
    )
    tasa_finalizacion = (
        round((completadas_count / total_asignaciones) * 100)
        if total_asignaciones > 0
        else 0
    )

    intentos_qs = IntentoExamen.objects.filter(fecha_finalizacion__isnull=False)
    if unidad_id.isdigit():
        intentos_qs = intentos_qs.filter(usuario__unidad_id=int(unidad_id))
    if pais_id.isdigit():
        intentos_qs = intentos_qs.filter(usuario__pais_id=int(pais_id))

    puntajes_totales: list[int] = []
    puntajes_por_curso: dict[int, list[int]] = {}
    for punt, ex_curso_id, ex_mod_curso_id in intentos_qs.values_list(
        "puntaje_obtenido", "examen__curso_id", "examen__modulo__curso_id"
    ):
        puntajes_totales.append(punt)
        cid = ex_curso_id if ex_curso_id is not None else ex_mod_curso_id
        if cid is not None:
            puntajes_por_curso.setdefault(cid, []).append(punt)

    promedio_examenes = (
        round(sum(puntajes_totales) / len(puntajes_totales))
        if puntajes_totales
        else 0
    )

    minutos_totales = (
        ProgresoLeccion.objects.filter(completado=True).aggregate(
            total=Sum("leccion__duracion_minutos")
        )["total"]
        or 0
    )
    horas_totales = round(minutos_totales / 60, 1)

    resumen_unidades_map = {}
    asigns_por_curso: dict[int, list[AsignacionCurso]] = {}
    for asign in asignaciones_lista:
        asigns_por_curso.setdefault(asign.curso_id, []).append(asign)
        nombre_u = asign.usuario.unidad.nombre if asign.usuario.unidad else "Sin unidad"
        bucket = resumen_unidades_map.setdefault(
            nombre_u,
            {"nombre": nombre_u, "total": 0, "completadas": 0, "vencidas": 0},
        )
        bucket["total"] += 1
        if asign.estado == AsignacionCurso.Estado.COMPLETADO:
            bucket["completadas"] += 1
        elif asign.estado == AsignacionCurso.Estado.VENCIDO:
            bucket["vencidas"] += 1

    resumen_unidades = []
    for bucket in sorted(resumen_unidades_map.values(), key=lambda x: x["nombre"]):
        bucket["tasa"] = (
            round((bucket["completadas"] / bucket["total"]) * 100)
            if bucket["total"] > 0
            else 0
        )
        resumen_unidades.append(bucket)

    cursos_no_archivados = list(
        Curso.objects.exclude(estado=Curso.Estado.ARCHIVADO).order_by("titulo")
    )
    rendimiento_cursos = []
    for curso in cursos_no_archivados:
        asigns_curso = asigns_por_curso.get(curso.id, [])
        comp_c = sum(
            1 for a in asigns_curso if a.estado == AsignacionCurso.Estado.COMPLETADO
        )
        venc_c = sum(
            1 for a in asigns_curso if a.estado == AsignacionCurso.Estado.VENCIDO
        )
        puntajes_c = puntajes_por_curso.get(curso.id, [])
        prom_c = (sum(puntajes_c) / len(puntajes_c)) if puntajes_c else None
        rendimiento_cursos.append(
            {
                "curso": curso,
                "inscritos": len(asigns_curso),
                "completados": comp_c,
                "vencidos": venc_c,
                "promedio": round(prom_c) if prom_c is not None else None,
            }
        )

    filtros_globales_dict = {
        k: v
        for k, v in (
            ("unidad", unidad_id if unidad_id.isdigit() else ""),
            ("pais", pais_id if pais_id.isdigit() else ""),
            ("estado", estado if estado in AsignacionCurso.Estado.values else ""),
        )
        if v
    }
    filtros_todos_dict = {
        **filtros_globales_dict,
        **{
            k: v
            for k, v in (
                ("q_asig", q_asig),
                ("curso_asig", curso_asig if curso_asig.isdigit() else ""),
                (
                    "unidad_asig",
                    unidad_asig
                    if (unidad_asig.isdigit() or unidad_asig == "sin_unidad")
                    else "",
                ),
                (
                    "pais_asig",
                    pais_asig
                    if (pais_asig.isdigit() or pais_asig == "sin_pais")
                    else "",
                ),
                ("estado_asig", estado_asig_valido),
                ("tipo_asig", tipo_asig_valido),
                ("plazo_asig", plazo_asig_valido),
            )
            if v
        },
    }
    query_global = urlencode(filtros_globales_dict)
    query_actual = urlencode(filtros_todos_dict)

    return render(
        request,
        "reportes_admin.html",
        {
            "total_empleados_activos": total_empleados_activos,
            "total_usuarios_activos": total_usuarios_activos,
            "total_asignaciones": total_asignaciones,
            "completadas_count": completadas_count,
            "vencidas_count": vencidas_count,
            "tasa_finalizacion": tasa_finalizacion,
            "promedio_examenes": promedio_examenes,
            "horas_totales": horas_totales,
            "resumen_unidades": resumen_unidades,
            "rendimiento_cursos": rendimiento_cursos,
            "asignaciones_detalle": detalle_filtradas[:50],
            "total_asignaciones_detalle": len(detalle_filtradas),
            "unidades": list(Unidad.objects.order_by("nombre")),
            "paises": list(Pais.objects.order_by("nombre")),
            "estados": AsignacionCurso.Estado.choices,
            "usuarios_asignables": usuarios_asignables,
            "cursos_filtro": cursos_no_archivados,
            "cursos_publicados": [
                c for c in cursos_no_archivados if c.estado == Curso.Estado.PUBLICADO
            ],
            "filtro_unidad": int(unidad_id) if unidad_id.isdigit() else None,
            "filtro_pais": int(pais_id) if pais_id.isdigit() else None,
            "filtro_estado": estado,
            "filtro_q_asig": q_asig,
            "filtro_curso_asig": int(curso_asig) if curso_asig.isdigit() else None,
            "filtro_unidad_asig": (
                int(unidad_asig)
                if unidad_asig.isdigit()
                else ("sin_unidad" if unidad_asig == "sin_unidad" else None)
            ),
            "filtro_pais_asig": (
                int(pais_asig)
                if pais_asig.isdigit()
                else ("sin_pais" if pais_asig == "sin_pais" else None)
            ),
            "filtro_estado_asig": estado_asig_valido,
            "filtro_tipo_asig": tipo_asig_valido,
            "filtro_plazo_asig": plazo_asig_valido,
            "hay_filtros_detalle": hay_filtros_detalle,
            "query_actual": query_actual,
            "query_global": query_global,
        },
    )


def _entero_no_negativo(valor: str | None, default: int = 0) -> int:
    texto = (valor or "").strip()
    if texto.isdigit():
        return int(texto)
    return default


def _ids_validos(post_data, campo: str) -> list[int]:
    return [int(v) for v in post_data.getlist(campo) if str(v).strip().isdigit()]


def _reordenar_en_lista(items: list, objetivo_id: int, direccion: str) -> bool:
    """Intercambia un elemento con su vecino normalizando órdenes 1..N."""
    idx = next((i for i, item in enumerate(items) if item.id == objetivo_id), None)
    if idx is None:
        return False
    if direccion == "subir" and idx > 0:
        items[idx - 1], items[idx] = items[idx], items[idx - 1]
    elif direccion == "bajar" and idx < len(items) - 1:
        items[idx], items[idx + 1] = items[idx + 1], items[idx]
    else:
        return False

    with transaction.atomic():
        for pos, item in enumerate(items, start=1):
            if item.orden != pos:
                item.orden = pos
                item.save(update_fields=["orden"])
    return True


def _guardar_datos_curso(curso: Curso, request, es_creacion: bool = False) -> None:
    """Aplica título, descripción, audiencia, estado y recalcula asignaciones si aplica."""
    curso.titulo = (request.POST.get("titulo") or "").strip()[:250]
    curso.descripcion = (request.POST.get("descripcion") or "").strip()
    curso.tiempo_estimado_minutos = _entero_no_negativo(
        request.POST.get("tiempo_estimado_minutos"), 0
    )
    curso.es_obligatorio = request.POST.get("es_obligatorio") in ("on", "true", "1")

    estado_solicitado = (request.POST.get("estado") or "").strip()
    if estado_solicitado in Curso.Estado.values:
        curso.estado = estado_solicitado
    elif es_creacion:
        curso.estado = Curso.Estado.BORRADOR

    portada = request.FILES.get("portada")
    if portada:
        curso.portada = portada
    elif not es_creacion and request.POST.get("limpiar_portada") in ("on", "true", "1"):
        if curso.portada:
            curso.portada.delete(save=False)
        curso.portada = None

    with transaction.atomic():
        curso.save()
        unidades_ids = _ids_validos(request.POST, "unidades_objetivo")
        paises_ids = _ids_validos(request.POST, "paises_objetivo")
        curso.unidades_objetivo.set(Unidad.objects.filter(id__in=unidades_ids))
        curso.paises_objetivo.set(Pais.objects.filter(id__in=paises_ids))

    if curso.estado == Curso.Estado.PUBLICADO and curso.es_obligatorio:
        recalcular_asignaciones_curso(curso)


@login_required
def panel_crear_curso_view(request):
    """Página dedicada para crear un nuevo curso con configuración general y audiencia."""
    if not request.user.es_rrhh:
        raise PermissionDenied("No tienes permisos para crear cursos.")

    estados_iniciales = [
        (Curso.Estado.BORRADOR, "Borrador"),
        (Curso.Estado.PUBLICADO, "Publicado"),
    ]
    estados_permitidos = {codigo for codigo, _ in estados_iniciales}

    form_data = {
        "titulo": "",
        "descripcion": "",
        "tiempo_estimado_minutos": 30,
        "estado": Curso.Estado.BORRADOR,
        "es_obligatorio": False,
        "unidades_seleccionadas": set(),
        "paises_seleccionados": set(),
    }

    if request.method == "POST":
        estado_post = (request.POST.get("estado") or "").strip()
        if estado_post not in estados_permitidos:
            estado_post = Curso.Estado.BORRADOR

        form_data = {
            "titulo": (request.POST.get("titulo") or "").strip(),
            "descripcion": (request.POST.get("descripcion") or "").strip(),
            "tiempo_estimado_minutos": _entero_no_negativo(
                request.POST.get("tiempo_estimado_minutos"), 30
            ),
            "estado": estado_post,
            "es_obligatorio": request.POST.get("es_obligatorio") in ("on", "true", "1"),
            "unidades_seleccionadas": set(_ids_validos(request.POST, "unidades_objetivo")),
            "paises_seleccionados": set(_ids_validos(request.POST, "paises_objetivo")),
        }

        if not form_data["titulo"]:
            messages.error(request, "El título del curso es obligatorio.")
        else:
            curso = Curso()
            _guardar_datos_curso(curso, request, es_creacion=True)
            messages.success(
                request, f"Curso «{curso.titulo}» creado correctamente."
            )
            return redirect("panel_curso_detalle", curso_id=curso.id)

    return render(
        request,
        "admin_panel/curso_crear.html",
        {
            "unidades": list(Unidad.objects.order_by("nombre")),
            "paises": list(Pais.objects.order_by("nombre")),
            "estados_iniciales": estados_iniciales,
            "form_data": form_data,
        },
    )


@login_required
def subir_recurso_view(request):
    """Gestión administrativa de cursos: listado, filtros y publicación rápida."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para acceder a la gestión de cursos."
        )

    if request.method == "POST":
        action = (request.POST.get("action") or "crear_curso").strip()

        if action == "crear_curso":
            titulo = (request.POST.get("titulo") or "").strip()
            if not titulo:
                messages.error(request, "El título del curso es obligatorio.")
                return redirect("subir_recurso")

            curso = Curso()
            _guardar_datos_curso(curso, request, es_creacion=True)
            messages.success(
                request, f"Curso «{curso.titulo}» creado correctamente."
            )
            return redirect("panel_curso_detalle", curso_id=curso.id)

        if action == "cambiar_estado_curso":
            curso_id = (request.POST.get("curso_id") or "").strip()
            nuevo_estado = (request.POST.get("estado") or "").strip()
            if not curso_id.isdigit() or nuevo_estado not in Curso.Estado.values:
                messages.error(request, "No se pudo actualizar el estado del curso.")
                return redirect("subir_recurso")

            curso = get_object_or_404(Curso, id=int(curso_id))
            curso.estado = nuevo_estado
            curso.save(update_fields=["estado", "fecha_actualizacion"])
            if curso.estado == Curso.Estado.PUBLICADO and curso.es_obligatorio:
                res = recalcular_asignaciones_curso(curso)
                messages.success(
                    request,
                    f"Curso «{curso.titulo}» publicado (nuevas asignaciones: {res['creadas']}).",
                )
            else:
                messages.success(
                    request,
                    f"Estado de «{curso.titulo}» actualizado a {curso.get_estado_display()}.",
                )
            return redirect("subir_recurso")

        if action == "duplicar_curso":
            curso_id = (request.POST.get("curso_id") or "").strip()
            if not curso_id.isdigit():
                messages.error(request, "No se pudo duplicar el curso seleccionado.")
                return redirect("subir_recurso")
            curso = get_object_or_404(Curso, id=int(curso_id))
            copia = duplicar_curso(curso)
            messages.success(
                request,
                f"Se creó una copia en borrador: «{copia.titulo}».",
            )
            return redirect("panel_curso_detalle", curso_id=copia.id)

        return redirect("subir_recurso")

    q = (request.GET.get("q") or "").strip()
    filtro_estado = (request.GET.get("estado") or "").strip()
    filtro_tipo = (request.GET.get("tipo") or "").strip().lower()

    cursos_qs = (
        Curso.objects.annotate(
            total_modulos=Count("modulos", distinct=True),
            total_lecciones=Count("modulos__lecciones", distinct=True),
            total_examenes_curso=Count("examenes", distinct=True),
            total_examenes_modulo=Count("modulos__examenes", distinct=True),
            total_asignaciones=Count("asignaciones", distinct=True),
        )
        .prefetch_related("unidades_objetivo", "paises_objetivo")
        .order_by("-fecha_actualizacion", "id")
    )
    if q:
        cursos_qs = cursos_qs.filter(Q(titulo__icontains=q) | Q(descripcion__icontains=q))
    if filtro_estado in Curso.Estado.values:
        cursos_qs = cursos_qs.filter(estado=filtro_estado)
    if filtro_tipo == "obligatorios":
        cursos_qs = cursos_qs.filter(es_obligatorio=True)
    elif filtro_tipo == "optativos":
        cursos_qs = cursos_qs.filter(es_obligatorio=False)

    cursos = list(cursos_qs)
    for c in cursos:
        c.total_examenes = c.total_examenes_curso + c.total_examenes_modulo

    resumen = Curso.objects.aggregate(
        total_cursos=Count("id"),
        total_publicados=Count("id", filter=Q(estado=Curso.Estado.PUBLICADO)),
        total_borradores=Count("id", filter=Q(estado=Curso.Estado.BORRADOR)),
        total_archivados=Count("id", filter=Q(estado=Curso.Estado.ARCHIVADO)),
        total_obligatorios=Count("id", filter=Q(es_obligatorio=True)),
    )
    hay_filtros = bool(
        q
        or (filtro_estado in Curso.Estado.values)
        or (filtro_tipo in ("obligatorios", "optativos"))
    )

    return render(
        request,
        "subir_recurso.html",
        {
            "cursos": cursos,
            "estados": Curso.Estado.choices,
            "filtro_q": q,
            "filtro_estado": filtro_estado,
            "filtro_tipo": filtro_tipo,
            "hay_filtros": hay_filtros,
            "total_cursos": resumen["total_cursos"],
            "total_publicados": resumen["total_publicados"],
            "total_borradores": resumen["total_borradores"],
            "total_archivados": resumen["total_archivados"],
            "total_obligatorios": resumen["total_obligatorios"],
        },
    )


def _aplicar_campos_leccion_post(leccion: Leccion, request) -> list[str]:
    """Aplica datos polimórficos de Leccion desde POST/FILES y devuelve errores de validación."""
    titulo = (request.POST.get("titulo") or "").strip()[:255]
    tipo = (request.POST.get("tipo") or leccion.tipo or Leccion.Tipo.VIDEO).strip()
    if not titulo:
        return ["El título de la lección es obligatorio."]
    if tipo not in Leccion.Tipo.values:
        return ["El tipo de lección seleccionado no es válido."]

    leccion.titulo = titulo
    leccion.tipo = tipo
    leccion.duracion_minutos = _entero_no_negativo(
        request.POST.get("duracion_minutos"), 0
    )
    leccion.video_url = (request.POST.get("video_url") or "").strip()[:500]
    leccion.contenido_texto = request.POST.get("contenido_texto") or ""

    if request.POST.get("limpiar_archivo_video") in ("on", "true", "1"):
        leccion.archivo_video = None
    if request.POST.get("limpiar_archivo_documento") in ("on", "true", "1"):
        leccion.archivo_documento = None

    archivo_video = request.FILES.get("archivo_video")
    if archivo_video:
        leccion.archivo_video = archivo_video
    archivo_documento = request.FILES.get("archivo_documento")
    if archivo_documento:
        leccion.archivo_documento = archivo_documento

    try:
        leccion.full_clean()
    except ValidationError as exc:
        return list(exc.messages)
    return []


@login_required
def panel_curso_detalle_view(request, curso_id: int):
    """Editor administrativo de la estructura de un curso, módulos y lecciones."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para editar la estructura de cursos."
        )

    curso = get_object_or_404(Curso, id=curso_id)

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        modulo_redirect_id: int | None = None

        if action == "actualizar_curso":
            titulo = (request.POST.get("titulo") or "").strip()
            if not titulo:
                messages.error(request, "El título del curso no puede quedar vacío.")
            else:
                _guardar_datos_curso(curso, request, es_creacion=False)
                messages.success(request, "Datos del curso actualizados correctamente.")

        elif action == "cambiar_estado_curso":
            nuevo_estado = (request.POST.get("estado") or "").strip()
            if nuevo_estado in Curso.Estado.values:
                curso.estado = nuevo_estado
                curso.save(update_fields=["estado", "fecha_actualizacion"])
                if curso.estado == Curso.Estado.PUBLICADO and curso.es_obligatorio:
                    res = recalcular_asignaciones_curso(curso)
                    messages.success(
                        request,
                        f"Curso publicado. Asignaciones nuevas creadas: {res['creadas']}.",
                    )
                else:
                    messages.success(
                        request,
                        f"Estado cambiado a {curso.get_estado_display()}.",
                    )

        elif action == "crear_modulo":
            titulo = (request.POST.get("titulo") or "").strip()[:255]
            descripcion = (request.POST.get("descripcion") or "").strip()
            orden_raw = (request.POST.get("orden") or "").strip()
            if not titulo:
                messages.error(request, "El título del módulo es obligatorio.")
            else:
                if orden_raw.isdigit():
                    orden = int(orden_raw)
                else:
                    ultimo = curso.modulos.order_by("-orden", "-id").first()
                    orden = (ultimo.orden + 1) if ultimo else 1
                nuevo_mod = Modulo.objects.create(
                    curso=curso, titulo=titulo, descripcion=descripcion, orden=orden
                )
                modulo_redirect_id = nuevo_mod.id
                messages.success(request, f"Módulo «{titulo}» agregado al curso.")

        elif action == "editar_modulo":
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            modulo = get_object_or_404(Modulo, id=int(modulo_id), curso=curso) if modulo_id.isdigit() else None
            titulo = (request.POST.get("titulo") or "").strip()[:255]
            if modulo is None or not titulo:
                messages.error(request, "Indica un título válido para el módulo.")
            else:
                modulo.titulo = titulo
                modulo.descripcion = (request.POST.get("descripcion") or "").strip()
                orden_raw = (request.POST.get("orden") or "").strip()
                if orden_raw.isdigit():
                    modulo.orden = int(orden_raw)
                modulo.save()
                modulo_redirect_id = modulo.id
                messages.success(request, f"Módulo «{modulo.titulo}» actualizado.")

        elif action == "mover_modulo":
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            direccion = (request.POST.get("direccion") or "").strip()
            if modulo_id.isdigit():
                modulo_redirect_id = int(modulo_id)
                modulos = list(curso.modulos.order_by("orden", "id"))
                if _reordenar_en_lista(modulos, int(modulo_id), direccion):
                    messages.success(request, "Orden de módulos actualizado.")

        elif action == "eliminar_modulo":
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            if modulo_id.isdigit():
                modulo = get_object_or_404(Modulo, id=int(modulo_id), curso=curso)
                nombre = modulo.titulo
                modulo.delete()
                messages.success(request, f"Módulo «{nombre}» eliminado.")

        elif action == "crear_leccion":
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            if not modulo_id.isdigit():
                messages.error(request, "Selecciona un módulo válido para la lección.")
            else:
                modulo = get_object_or_404(Modulo, id=int(modulo_id), curso=curso)
                modulo_redirect_id = modulo.id
                orden_raw = (request.POST.get("orden") or "").strip()
                if orden_raw.isdigit():
                    orden = int(orden_raw)
                else:
                    ultima = modulo.lecciones.order_by("-orden", "-id").first()
                    orden = (ultima.orden + 1) if ultima else 1
                leccion = Leccion(modulo=modulo, orden=orden)
                errores = _aplicar_campos_leccion_post(leccion, request)
                if errores:
                    for err in errores:
                        messages.error(request, err)
                else:
                    leccion.save()
                    messages.success(
                        request,
                        f"Lección «{leccion.titulo}» ({leccion.get_tipo_display()}) agregada al módulo.",
                    )

        elif action == "mover_leccion":
            leccion_id = (request.POST.get("leccion_id") or "").strip()
            direccion = (request.POST.get("direccion") or "").strip()
            if leccion_id.isdigit():
                leccion = get_object_or_404(
                    Leccion, id=int(leccion_id), modulo__curso=curso
                )
                modulo_redirect_id = leccion.modulo_id
                lecciones_mod = list(leccion.modulo.lecciones.order_by("orden", "id"))
                if _reordenar_en_lista(lecciones_mod, leccion.id, direccion):
                    messages.success(request, "Orden de lecciones actualizado.")

        elif action == "eliminar_leccion":
            leccion_id = (request.POST.get("leccion_id") or "").strip()
            if leccion_id.isdigit():
                leccion = get_object_or_404(
                    Leccion, id=int(leccion_id), modulo__curso=curso
                )
                modulo_redirect_id = leccion.modulo_id
                nombre = leccion.titulo
                leccion.delete()
                messages.success(request, f"Lección «{nombre}» eliminada.")

        elif action == "crear_examen":
            titulo = (request.POST.get("titulo") or "").strip()[:255]
            descripcion = (request.POST.get("descripcion") or "").strip()
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            puntaje_minimo = _entero_no_negativo(
                request.POST.get("puntaje_minimo_aprobacion"), 70
            )
            max_intentos = max(
                1, _entero_no_negativo(request.POST.get("max_intentos"), 3)
            )
            tiempo_raw = (request.POST.get("tiempo_limite_minutos") or "").strip()
            tiempo_limite = (
                int(tiempo_raw) if tiempo_raw.isdigit() and int(tiempo_raw) > 0 else None
            )

            if not titulo:
                messages.error(request, "El título del examen es obligatorio.")
            else:
                modulo_obj = (
                    get_object_or_404(Modulo, id=int(modulo_id), curso=curso)
                    if modulo_id.isdigit()
                    else None
                )
                examen = Examen(
                    curso=None if modulo_obj else curso,
                    modulo=modulo_obj,
                    titulo=titulo,
                    descripcion=descripcion,
                    puntaje_minimo_aprobacion=puntaje_minimo,
                    max_intentos=max_intentos,
                    tiempo_limite_minutos=tiempo_limite,
                )
                try:
                    examen.full_clean()
                except ValidationError as exc:
                    for err in exc.messages:
                        messages.error(request, err)
                else:
                    examen.save()
                    messages.success(
                        request,
                        f"Examen «{examen.titulo}» creado. Ahora puedes agregar preguntas.",
                    )
                    return redirect("panel_editar_examen", examen_id=examen.id)

        elif action == "eliminar_examen":
            examen_id = (request.POST.get("examen_id") or "").strip()
            if examen_id.isdigit():
                examen = get_object_or_404(
                    Examen,
                    Q(curso=curso) | Q(modulo__curso=curso),
                    id=int(examen_id),
                )
                if examen.modulo_id:
                    modulo_redirect_id = examen.modulo_id
                nombre = examen.titulo
                examen.delete()
                messages.success(request, f"Examen «{nombre}» eliminado.")

        elif action == "duplicar_curso":
            copia = duplicar_curso(curso)
            messages.success(
                request,
                f"Curso duplicado en borrador como «{copia.titulo}».",
            )
            return redirect("panel_curso_detalle", curso_id=copia.id)

        elif action == "duplicar_modulo":
            modulo_id = (request.POST.get("modulo_id") or "").strip()
            if modulo_id.isdigit():
                modulo = get_object_or_404(Modulo, id=int(modulo_id), curso=curso)
                copia_mod = duplicar_modulo(modulo)
                modulo_redirect_id = copia_mod.id
                messages.success(
                    request,
                    f"Módulo duplicado como «{copia_mod.titulo}».",
                )

        elif action == "duplicar_leccion":
            leccion_id = (request.POST.get("leccion_id") or "").strip()
            if leccion_id.isdigit():
                leccion = get_object_or_404(
                    Leccion, id=int(leccion_id), modulo__curso=curso
                )
                modulo_redirect_id = leccion.modulo_id
                copia_lec = duplicar_leccion(leccion)
                messages.success(
                    request,
                    f"Lección duplicada como «{copia_lec.titulo}».",
                )

        if modulo_redirect_id:
            return redirect(
                f"{reverse('panel_curso_detalle', args=[curso.id])}?modulo={modulo_redirect_id}"
            )
        return redirect("panel_curso_detalle", curso_id=curso.id)

    modulos = list(
        curso.modulos.prefetch_related("lecciones", "examenes").order_by("orden", "id")
    )
    examenes_curso = list(curso.examenes.order_by("id"))
    modulo_param = (request.GET.get("modulo") or "").strip()
    ids_modulos = {m.id for m in modulos}
    modulo_abierto_id = (
        int(modulo_param)
        if modulo_param.isdigit() and int(modulo_param) in ids_modulos
        else None
    )

    return render(
        request,
        "admin_panel/curso_estructura.html",
        {
            "curso": curso,
            "modulos": modulos,
            "modulo_abierto_id": modulo_abierto_id,
            "examenes_curso": examenes_curso,
            "tipos_leccion": Leccion.Tipo.choices,
            "unidades": list(Unidad.objects.order_by("nombre")),
            "paises": list(Pais.objects.order_by("nombre")),
            "estados": Curso.Estado.choices,
            "unidades_seleccionadas": set(
                curso.unidades_objetivo.values_list("id", flat=True)
            ),
            "paises_seleccionados": set(
                curso.paises_objetivo.values_list("id", flat=True)
            ),
        },
    )


@login_required
def panel_editar_leccion_view(request, leccion_id: int):
    """Editor administrativo para modificar o convertir el tipo de una lección."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para editar lecciones."
        )

    leccion = get_object_or_404(
        Leccion.objects.select_related("modulo", "modulo__curso"), id=leccion_id
    )
    curso = leccion.modulo.curso

    if request.method == "POST":
        modulo_id = (request.POST.get("modulo_id") or "").strip()
        if modulo_id.isdigit():
            leccion.modulo = get_object_or_404(Modulo, id=int(modulo_id), curso=curso)
        orden_raw = (request.POST.get("orden") or "").strip()
        if orden_raw.isdigit():
            leccion.orden = int(orden_raw)

        errores = _aplicar_campos_leccion_post(leccion, request)
        if errores:
            for err in errores:
                messages.error(request, err)
        else:
            leccion.save()
            messages.success(
                request,
                f"Lección «{leccion.titulo}» guardada como {leccion.get_tipo_display()}.",
            )
        return redirect("panel_editar_leccion", leccion_id=leccion.id)

    return render(
        request,
        "admin_panel/leccion_editar.html",
        {
            "leccion": leccion,
            "curso": curso,
            "modulos_curso": list(curso.modulos.order_by("orden", "id")),
            "tipos_leccion": Leccion.Tipo.choices,
            "preview_ctx": preparar_contexto_leccion(leccion),
        },
    )


@login_required
@require_POST
def panel_reordenar_estructura_view(request, curso_id: int):
    """Endpoint JSON para persistir el orden de módulos o lecciones arrastrando en UI."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para reordenar cursos."
        )

    curso = get_object_or_404(Curso, id=curso_id)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return JsonResponse({"ok": False, "error": "JSON inválido."}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"ok": False, "error": "Formato inválido."}, status=400)

    tipo = (payload.get("tipo") or "").strip()
    ids_raw = payload.get("ids")
    if not isinstance(ids_raw, list) or not all(
        isinstance(x, int) or (isinstance(x, str) and x.isdigit()) for x in ids_raw
    ):
        return JsonResponse(
            {"ok": False, "error": "Lista de identificadores inválida."}, status=400
        )
    ids = [int(x) for x in ids_raw]

    try:
        if tipo == "modulos":
            orden = reordenar_modulos_curso(curso, ids)
        elif tipo == "lecciones":
            modulo_id = payload.get("modulo_id")
            if not (
                isinstance(modulo_id, int)
                or (isinstance(modulo_id, str) and modulo_id.isdigit())
            ):
                return JsonResponse(
                    {"ok": False, "error": "Módulo inválido."}, status=400
                )
            modulo = Modulo.objects.filter(id=int(modulo_id), curso=curso).first()
            if modulo is None:
                return JsonResponse(
                    {"ok": False, "error": "El módulo no pertenece al curso."},
                    status=400,
                )
            orden = reordenar_lecciones_modulo(modulo, ids)
        else:
            return JsonResponse(
                {"ok": False, "error": "Tipo de reordenamiento no soportado."},
                status=400,
            )
    except ValidationError as exc:
        return JsonResponse({"ok": False, "error": exc.message}, status=400)

    return JsonResponse({"ok": True, "orden": orden})


def _parsear_opciones_pregunta(
    tipo: str, post_data
) -> tuple[list[tuple[str, bool]], str | None]:
    """Valida y extrae pares (texto, es_correcta) desde el formulario de pregunta."""
    if tipo == Pregunta.Tipo.VERDADERO_FALSO:
        respuesta_vf = (post_data.get("respuesta_vf") or "V").strip().upper()
        if respuesta_vf not in ("V", "F"):
            return [], "Selecciona si la respuesta correcta es Verdadero o Falso."
        return [
            ("Verdadero", respuesta_vf == "V"),
            ("Falso", respuesta_vf == "F"),
        ], None

    if tipo not in (Pregunta.Tipo.OPCION_UNICA, Pregunta.Tipo.OPCION_MULTIPLE):
        return [], "El tipo de pregunta seleccionado no es válido."

    correctas_set = {str(v).strip() for v in post_data.getlist("opcion_correcta")}
    opciones: list[tuple[str, bool]] = []
    for idx in range(1, 7):
        texto = (post_data.get(f"opcion_texto_{idx}") or "").strip()[:600]
        if texto:
            opciones.append((texto, str(idx) in correctas_set))

    if len(opciones) < 2:
        return [], "Debes ingresar al menos 2 opciones de respuesta."

    num_correctas = sum(1 for _, ok in opciones if ok)
    if num_correctas < 1:
        return [], "Marca al menos una opción como respuesta correcta."
    if tipo == Pregunta.Tipo.OPCION_UNICA and num_correctas != 1:
        return [], "Las preguntas de opción única deben tener exactamente 1 respuesta correcta."

    return opciones, None


def _sincronizar_opciones_pregunta(
    pregunta: Pregunta, opciones: list[tuple[str, bool]]
) -> None:
    """Actualiza opciones existentes por posición antes de crear o borrar sobrantes."""
    existentes = list(pregunta.opciones.order_by("id"))
    for opt, (texto, es_correcta) in zip(existentes, opciones):
        if opt.texto != texto or opt.es_correcta != es_correcta:
            opt.texto = texto
            opt.es_correcta = es_correcta
            opt.save(update_fields=["texto", "es_correcta"])

    if len(opciones) > len(existentes):
        for texto, es_correcta in opciones[len(existentes) :]:
            OpcionRespuesta.objects.create(
                pregunta=pregunta, texto=texto, es_correcta=es_correcta
            )
    elif len(existentes) > len(opciones):
        ids_borrar = [opt.id for opt in existentes[len(opciones) :]]
        OpcionRespuesta.objects.filter(id__in=ids_borrar).delete()


def _extraer_borrador_pregunta(
    post_data,
    default_tipo: str = Pregunta.Tipo.OPCION_UNICA,
    default_puntos: int = 1,
    default_orden: int = 1,
) -> dict:
    """Preserva los campos ingresados para una pregunta si falla la validación."""
    correctas_set = {str(v).strip() for v in post_data.getlist("opcion_correcta")}
    opciones_slots = [
        {
            "num": idx,
            "texto": (post_data.get(f"opcion_texto_{idx}") or "").strip()[:600],
            "es_correcta": str(idx) in correctas_set,
        }
        for idx in range(1, 5)
    ]
    respuesta_vf = (post_data.get("respuesta_vf") or "V").strip().upper()
    if respuesta_vf not in ("V", "F"):
        respuesta_vf = "V"
    return {
        "texto": (post_data.get("texto") or "").strip(),
        "tipo": (post_data.get("tipo") or default_tipo).strip(),
        "puntos": max(1, _entero_no_negativo(post_data.get("puntos"), default_puntos)),
        "orden": _entero_no_negativo(post_data.get("orden"), default_orden),
        "respuesta_vf": respuesta_vf,
        "opciones_slots": opciones_slots,
    }


@login_required
def panel_editar_examen_view(request, examen_id: int):
    """Editor administrativo de exámenes, preguntas y opciones de respuesta."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "No tienes permisos para editar exámenes."
        )

    examen = get_object_or_404(
        Examen.objects.select_related("curso", "modulo", "modulo__curso"),
        id=examen_id,
    )
    curso = examen.curso or examen.modulo.curso
    borrador_pregunta = None
    edicion_fallida = None

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        hay_error_formulario = False

        if action == "actualizar_examen":
            titulo = (request.POST.get("titulo") or "").strip()[:255]
            if not titulo:
                messages.error(request, "El título del examen es obligatorio.")
            else:
                examen.titulo = titulo
                examen.descripcion = (request.POST.get("descripcion") or "").strip()
                examen.puntaje_minimo_aprobacion = _entero_no_negativo(
                    request.POST.get("puntaje_minimo_aprobacion"), 70
                )
                examen.max_intentos = max(
                    1, _entero_no_negativo(request.POST.get("max_intentos"), 3)
                )
                tiempo_raw = (request.POST.get("tiempo_limite_minutos") or "").strip()
                examen.tiempo_limite_minutos = (
                    int(tiempo_raw)
                    if tiempo_raw.isdigit() and int(tiempo_raw) > 0
                    else None
                )
                try:
                    examen.full_clean()
                except ValidationError as exc:
                    for err in exc.messages:
                        messages.error(request, err)
                else:
                    examen.save()
                    messages.success(request, "Configuración del examen actualizada.")

        elif action == "agregar_pregunta":
            texto = (request.POST.get("texto") or "").strip()
            tipo = (request.POST.get("tipo") or Pregunta.Tipo.OPCION_UNICA).strip()
            puntos = max(1, _entero_no_negativo(request.POST.get("puntos"), 1))
            orden_raw = (request.POST.get("orden") or "").strip()

            if not texto:
                messages.error(request, "El enunciado de la pregunta es obligatorio.")
                borrador_pregunta = _extraer_borrador_pregunta(request.POST)
                hay_error_formulario = True
            else:
                opciones, err = _parsear_opciones_pregunta(tipo, request.POST)
                if err:
                    messages.error(request, err)
                    borrador_pregunta = _extraer_borrador_pregunta(request.POST)
                    hay_error_formulario = True
                else:
                    if orden_raw.isdigit():
                        orden = int(orden_raw)
                    else:
                        ultima = examen.preguntas.order_by("-orden", "-id").first()
                        orden = (ultima.orden + 1) if ultima else 1

                    with transaction.atomic():
                        pregunta = Pregunta.objects.create(
                            examen=examen,
                            texto=texto,
                            tipo=tipo,
                            puntos=puntos,
                            orden=orden,
                        )
                        for opt_texto, es_correcta in opciones:
                            OpcionRespuesta.objects.create(
                                pregunta=pregunta,
                                texto=opt_texto,
                                es_correcta=es_correcta,
                            )
                    messages.success(request, "Pregunta agregada al examen.")

        elif action == "editar_pregunta":
            pregunta_id = (request.POST.get("pregunta_id") or "").strip()
            if pregunta_id.isdigit():
                pregunta = get_object_or_404(
                    Pregunta, id=int(pregunta_id), examen=examen
                )
                texto = (request.POST.get("texto") or "").strip()
                tipo = (request.POST.get("tipo") or pregunta.tipo).strip()
                puntos = max(
                    1, _entero_no_negativo(request.POST.get("puntos"), pregunta.puntos)
                )
                orden_raw = (request.POST.get("orden") or "").strip()
                if not texto:
                    messages.error(request, "El enunciado de la pregunta no puede quedar vacío.")
                    edicion_fallida = {
                        "pregunta_id": pregunta.id,
                        **_extraer_borrador_pregunta(
                            request.POST, pregunta.tipo, pregunta.puntos, pregunta.orden
                        ),
                    }
                    hay_error_formulario = True
                else:
                    opciones, err = _parsear_opciones_pregunta(tipo, request.POST)
                    if err:
                        messages.error(request, err)
                        edicion_fallida = {
                            "pregunta_id": pregunta.id,
                            **_extraer_borrador_pregunta(
                                request.POST, pregunta.tipo, pregunta.puntos, pregunta.orden
                            ),
                        }
                        hay_error_formulario = True
                    else:
                        with transaction.atomic():
                            pregunta.texto = texto
                            pregunta.tipo = tipo
                            pregunta.puntos = puntos
                            if orden_raw.isdigit():
                                pregunta.orden = int(orden_raw)
                            pregunta.save()
                            _sincronizar_opciones_pregunta(pregunta, opciones)
                        messages.success(request, "Pregunta actualizada correctamente.")

        elif action == "mover_pregunta":
            pregunta_id = (request.POST.get("pregunta_id") or "").strip()
            direccion = (request.POST.get("direccion") or "").strip()
            if pregunta_id.isdigit():
                preguntas = list(examen.preguntas.order_by("orden", "id"))
                if _reordenar_en_lista(preguntas, int(pregunta_id), direccion):
                    messages.success(request, "Orden de preguntas actualizado.")

        elif action == "eliminar_pregunta":
            pregunta_id = (request.POST.get("pregunta_id") or "").strip()
            if pregunta_id.isdigit():
                pregunta = get_object_or_404(
                    Pregunta, id=int(pregunta_id), examen=examen
                )
                pregunta.delete()
                messages.success(request, "Pregunta eliminada del examen.")

        if not hay_error_formulario:
            return redirect("panel_editar_examen", examen_id=examen.id)

    if borrador_pregunta is None:
        borrador_pregunta = {
            "texto": "",
            "tipo": Pregunta.Tipo.OPCION_UNICA,
            "puntos": 1,
            "respuesta_vf": "V",
            "opciones_slots": [
                {"num": idx, "texto": "", "es_correcta": False} for idx in range(1, 5)
            ],
        }

    preguntas_data = []
    for pregunta in examen.preguntas.prefetch_related("opciones").order_by("orden", "id"):
        opciones_lista = list(pregunta.opciones.order_by("id"))
        respuesta_vf = "V"
        if pregunta.tipo == Pregunta.Tipo.VERDADERO_FALSO:
            for opt in opciones_lista:
                if opt.es_correcta and opt.texto.strip().lower().startswith("f"):
                    respuesta_vf = "F"
                    break
        opciones_slots = []
        for idx in range(1, 5):
            if idx <= len(opciones_lista):
                opt = opciones_lista[idx - 1]
                opciones_slots.append(
                    {"num": idx, "texto": opt.texto, "es_correcta": opt.es_correcta}
                )
            else:
                opciones_slots.append({"num": idx, "texto": "", "es_correcta": False})

        if edicion_fallida and edicion_fallida["pregunta_id"] == pregunta.id:
            preguntas_data.append(
                {
                    "pregunta": pregunta,
                    "opciones": opciones_lista,
                    "texto_form": edicion_fallida["texto"],
                    "tipo_form": edicion_fallida["tipo"],
                    "puntos_form": edicion_fallida["puntos"],
                    "orden_form": edicion_fallida["orden"],
                    "opciones_slots": edicion_fallida["opciones_slots"],
                    "respuesta_vf": edicion_fallida["respuesta_vf"],
                    "edicion_abierta": True,
                }
            )
        else:
            preguntas_data.append(
                {
                    "pregunta": pregunta,
                    "opciones": opciones_lista,
                    "texto_form": pregunta.texto,
                    "tipo_form": pregunta.tipo,
                    "puntos_form": pregunta.puntos,
                    "orden_form": pregunta.orden,
                    "opciones_slots": opciones_slots,
                    "respuesta_vf": respuesta_vf,
                    "edicion_abierta": False,
                }
            )

    return render(
        request,
        "admin_panel/examen_detalle.html",
        {
            "examen": examen,
            "curso": curso,
            "preguntas_data": preguntas_data,
            "borrador_pregunta": borrador_pregunta,
            "tipos_pregunta": Pregunta.Tipo.choices,
        },
    )


@login_required
def gestion_usuarios_view(request):
    """Directorio administrativo de usuarios y equivalencias Azure AD (Entra ID)."""
    if not request.user.es_rrhh:
        raise PermissionDenied(
            "Solo RRHH puede gestionar usuarios y equivalencias."
        )

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "crear_usuario":
            email = (request.POST.get("email") or "").strip()
            username = (request.POST.get("username") or "").strip() or email
            first_name = (request.POST.get("first_name") or "").strip()[:150]
            last_name = (request.POST.get("last_name") or "").strip()[:150]
            password = request.POST.get("password") or ""
            rol = (request.POST.get("rol") or CustomUser.Rol.EMPLEADO).strip()
            cargo = (request.POST.get("cargo") or "").strip()[:150]
            unidad_id = (request.POST.get("unidad") or "").strip()
            pais_id = (request.POST.get("pais") or "").strip()

            if not username:
                messages.error(request, "Debes indicar un usuario o correo electrónico.")
            elif rol not in CustomUser.Rol.values:
                messages.error(request, "El rol seleccionado no es válido.")
            elif CustomUser.objects.filter(username=username).exists():
                messages.error(
                    request, f"Ya existe un usuario registrado con «{username}»."
                )
            else:
                unidad_obj = (
                    Unidad.objects.filter(id=int(unidad_id)).first()
                    if unidad_id.isdigit()
                    else None
                )
                pais_obj = (
                    Pais.objects.filter(id=int(pais_id)).first()
                    if pais_id.isdigit()
                    else None
                )
                supervisor = _resolver_supervisor(
                    (request.POST.get("supervisor") or "").strip()
                )
                nuevo = CustomUser(
                    username=username[:150],
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    rol=rol,
                    cargo=cargo,
                    unidad=unidad_obj,
                    pais=pais_obj,
                    is_staff=(rol == CustomUser.Rol.RRHH),
                    supervisor=supervisor,
                    supervisor_manual=supervisor is not None,
                )
                if password:
                    nuevo.set_password(password)
                else:
                    nuevo.set_unusable_password()
                nuevo.save()
                recalcular_asignaciones_usuario(nuevo)
                messages.success(
                    request, f"Usuario «{nuevo.username}» creado correctamente."
                )

        elif action == "actualizar_usuario":
            target = get_object_or_404(CustomUser, id=request.POST.get("usuario_id"))
            rol = (request.POST.get("rol") or target.rol).strip()
            cargo = (request.POST.get("cargo") or "").strip()[:150]
            unidad_id = (request.POST.get("unidad") or "").strip()
            pais_id = (request.POST.get("pais") or "").strip()
            is_active = request.POST.get("is_active") in ("on", "true", "1")

            if rol not in CustomUser.Rol.values:
                messages.error(request, "Rol inválido.")
            elif target.id == request.user.id and (
                not is_active or rol != CustomUser.Rol.RRHH
            ):
                messages.error(
                    request,
                    "No puedes desactivar tu propia cuenta ni quitarte el rol de RRHH.",
                )
            else:
                target.rol = rol
                target.cargo = cargo
                target.unidad = (
                    Unidad.objects.filter(id=int(unidad_id)).first()
                    if unidad_id.isdigit()
                    else None
                )
                target.pais = (
                    Pais.objects.filter(id=int(pais_id)).first()
                    if pais_id.isdigit()
                    else None
                )
                target.is_active = is_active
                if "supervisor" in request.POST:
                    supervisor = _resolver_supervisor(
                        request.POST["supervisor"].strip(), target
                    )
                    # Solo un cambio real cuenta como manual; vacío lo devuelve a Microsoft.
                    if supervisor != target.supervisor:
                        target.supervisor = supervisor
                        target.supervisor_manual = supervisor is not None
                if not target.is_superuser:
                    target.is_staff = rol == CustomUser.Rol.RRHH
                target.save()
                recalcular_asignaciones_usuario(target)
                messages.success(
                    request, f"Usuario «{target.username}» actualizado correctamente."
                )

        elif action == "crear_mapeo_unidad":
            texto = (request.POST.get("texto_azure") or "").strip()[:150]
            unidad_id = (request.POST.get("unidad") or "").strip()
            unidad_obj = (
                Unidad.objects.filter(id=int(unidad_id)).first()
                if unidad_id.isdigit()
                else None
            )
            if not texto or unidad_obj is None:
                messages.error(
                    request, "Ingresa el texto de Azure y selecciona una Unidad."
                )
            elif MapeoUnidadAzure.objects.filter(texto_azure__iexact=texto).exists():
                messages.error(
                    request, f"Ya existe una equivalencia para «{texto}»."
                )
            else:
                MapeoUnidadAzure.objects.create(texto_azure=texto, unidad=unidad_obj)
                messages.success(
                    request, f"Equivalencia «{texto} -> {unidad_obj.nombre}» creada."
                )

        elif action == "eliminar_mapeo_unidad":
            mapeo_id = (request.POST.get("mapeo_id") or "").strip()
            if mapeo_id.isdigit():
                MapeoUnidadAzure.objects.filter(id=int(mapeo_id)).delete()
                messages.success(request, "Equivalencia de unidad eliminada.")

        elif action == "crear_mapeo_pais":
            texto = (request.POST.get("texto_azure") or "").strip()[:150]
            pais_id = (request.POST.get("pais") or "").strip()
            pais_obj = (
                Pais.objects.filter(id=int(pais_id)).first()
                if pais_id.isdigit()
                else None
            )
            if not texto or pais_obj is None:
                messages.error(
                    request, "Ingresa el texto de Azure y selecciona un País."
                )
            elif MapeoPaisAzure.objects.filter(texto_azure__iexact=texto).exists():
                messages.error(
                    request, f"Ya existe una equivalencia para «{texto}»."
                )
            else:
                MapeoPaisAzure.objects.create(texto_azure=texto, pais=pais_obj)
                messages.success(
                    request, f"Equivalencia «{texto} -> {pais_obj.nombre}» creada."
                )

        elif action == "eliminar_mapeo_pais":
            mapeo_id = (request.POST.get("mapeo_id") or "").strip()
            if mapeo_id.isdigit():
                MapeoPaisAzure.objects.filter(id=int(mapeo_id)).delete()
                messages.success(request, "Equivalencia de país eliminada.")

        return redirect("gestion_usuarios")

    q = (request.GET.get("q") or "").strip()
    filtro_rol = (request.GET.get("rol") or "").strip()
    filtro_unidad_id = (request.GET.get("unidad") or "").strip()

    usuarios_qs = CustomUser.objects.select_related("unidad", "pais", "supervisor").order_by(
        "username"
    )
    if q:
        usuarios_qs = usuarios_qs.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
            | Q(cargo__icontains=q)
        )
    if filtro_rol in CustomUser.Rol.values:
        usuarios_qs = usuarios_qs.filter(rol=filtro_rol)
    if filtro_unidad_id.isdigit():
        usuarios_qs = usuarios_qs.filter(unidad_id=int(filtro_unidad_id))

    # Sin unidad o país no se asignan los cursos dirigidos a esa área.
    perfil_incompleto = Q(is_active=True) & (
        Q(unidad__isnull=True) | Q(pais__isnull=True)
    )
    filtro_incompletos = request.GET.get("incompletos") == "1"
    if filtro_incompletos:
        usuarios_qs = usuarios_qs.filter(perfil_incompleto)

    paginator = Paginator(usuarios_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "usuarios_admin.html",
        {
            "usuarios_page": page_obj,
            "total_incompletos": CustomUser.objects.filter(perfil_incompleto).count(),
            "filtro_incompletos": filtro_incompletos,
            "roles": CustomUser.Rol.choices,
            "supervisores": list(
                CustomUser.objects.filter(
                    is_active=True,
                    rol__in=(CustomUser.Rol.SUPERVISOR, CustomUser.Rol.RRHH),
                ).order_by("first_name", "last_name", "username")
            ),
            "unidades": list(Unidad.objects.order_by("nombre")),
            "paises": list(Pais.objects.order_by("nombre")),
            "mapeos_unidad": list(
                MapeoUnidadAzure.objects.select_related("unidad").order_by("texto_azure")
            ),
            "mapeos_pais": list(
                MapeoPaisAzure.objects.select_related("pais").order_by("texto_azure")
            ),
            "filtro_q": q,
            "filtro_rol": filtro_rol,
            "filtro_unidad": int(filtro_unidad_id) if filtro_unidad_id.isdigit() else None,
        },
    )
