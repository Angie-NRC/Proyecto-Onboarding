import csv
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, ProgresoLeccion
from courses.services.asignaciones import recalcular_asignaciones_usuario
from courses.services.progreso import calcular_progreso_curso
from quizzes.models import Examen, IntentoExamen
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


def _es_admin_o_instructor(usuario: CustomUser) -> bool:
    return bool(
        usuario.is_authenticated
        and (
            usuario.is_superuser
            or usuario.is_staff
            or usuario.rol in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
        )
    )


def _es_admin_estricto(usuario: CustomUser) -> bool:
    return bool(
        usuario.is_authenticated
        and (
            usuario.is_superuser
            or usuario.is_staff
            or usuario.rol == CustomUser.Rol.ADMIN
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
def reportes_admin_view(request):
    """Panel de métricas de cumplimiento, filtros y exportación CSV."""
    if not _es_admin_o_instructor(request.user):
        return HttpResponseForbidden(
            "No tienes permisos para acceder a los reportes administrativos."
        )

    unidad_id = (request.GET.get("unidad") or "").strip()
    pais_id = (request.GET.get("pais") or "").strip()
    estado = (request.GET.get("estado") or "").strip()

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

    if request.GET.get("export") == "csv":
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
        for asign in asignaciones_lista:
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

    total_empleados_activos = CustomUser.objects.filter(
        is_active=True, rol=CustomUser.Rol.EMPLEADO
    ).count()
    total_usuarios_activos = CustomUser.objects.filter(is_active=True).count()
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
    promedio_examenes = round(
        intentos_qs.aggregate(prom=Avg("puntaje_obtenido"))["prom"] or 0
    )

    minutos_totales = (
        ProgresoLeccion.objects.filter(completado=True).aggregate(
            total=Sum("leccion__duracion_minutos")
        )["total"]
        or 0
    )
    horas_totales = round(minutos_totales / 60, 1)

    resumen_unidades_map = {}
    for asign in asignaciones_lista:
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

    rendimiento_cursos = []
    for curso in Curso.objects.exclude(estado=Curso.Estado.ARCHIVADO).order_by("titulo"):
        asigns_curso = [a for a in asignaciones_lista if a.curso_id == curso.id]
        comp_c = sum(
            1 for a in asigns_curso if a.estado == AsignacionCurso.Estado.COMPLETADO
        )
        venc_c = sum(
            1 for a in asigns_curso if a.estado == AsignacionCurso.Estado.VENCIDO
        )
        prom_c = (
            intentos_qs.filter(
                Q(examen__curso=curso) | Q(examen__modulo__curso=curso)
            ).aggregate(prom=Avg("puntaje_obtenido"))["prom"]
        )
        rendimiento_cursos.append(
            {
                "curso": curso,
                "inscritos": len(asigns_curso),
                "completados": comp_c,
                "vencidos": venc_c,
                "promedio": round(prom_c) if prom_c is not None else None,
            }
        )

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
            "asignaciones_detalle": asignaciones_lista[:50],
            "unidades": list(Unidad.objects.order_by("nombre")),
            "paises": list(Pais.objects.order_by("nombre")),
            "estados": AsignacionCurso.Estado.choices,
            "filtro_unidad": int(unidad_id) if unidad_id.isdigit() else None,
            "filtro_pais": int(pais_id) if pais_id.isdigit() else None,
            "filtro_estado": estado,
        },
    )


@login_required
def subir_recurso_view(request):
    if not _es_admin_o_instructor(request.user):
        return HttpResponseForbidden("No tienes permisos para acceder a esta sección.")
    messages.info(
        request,
        "La vista visual de 'Gestión de Cursos' se habilitará en el Día 21. Mientras tanto puedes gestionarlo desde Django Admin.",
    )
    return redirect("/admin/")


@login_required
def gestion_usuarios_view(request):
    """Directorio administrativo de usuarios y equivalencias Azure AD (Entra ID)."""
    if not _es_admin_estricto(request.user):
        return HttpResponseForbidden(
            "Solo los administradores pueden gestionar usuarios y equivalencias."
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
                nuevo = CustomUser(
                    username=username[:150],
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    rol=rol,
                    cargo=cargo,
                    unidad=unidad_obj,
                    pais=pais_obj,
                    is_staff=(rol == CustomUser.Rol.ADMIN),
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
                not is_active or rol != CustomUser.Rol.ADMIN
            ):
                messages.error(
                    request,
                    "No puedes desactivar tu propia cuenta ni quitarte el rol de Administrador.",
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
                if not target.is_superuser:
                    target.is_staff = rol == CustomUser.Rol.ADMIN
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

    usuarios_qs = CustomUser.objects.select_related("unidad", "pais").order_by("username")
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

    paginator = Paginator(usuarios_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "usuarios_admin.html",
        {
            "usuarios_page": page_obj,
            "roles": CustomUser.Rol.choices,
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
