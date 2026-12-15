from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from courses.models import Curso
from courses.services.lecciones import usuario_puede_ver_curso
from courses.services.progreso import (
    lecciones_requeridas_examen_completas,
    modulo_desbloqueado,
    sincronizar_estado_asignacion,
    usuario_inscrito,
)
from quizzes.models import Examen, IntentoExamen, RespuestaEstudiante
from users.models import CustomUser


class EvaluacionError(Exception):
    """Error base del motor de evaluación."""


class ExamenSinPreguntasError(EvaluacionError):
    """El examen no contiene preguntas configuradas."""


class ExamenYaAprobadoError(EvaluacionError):
    """El usuario ya aprobó este examen previamente."""


class IntentosAgotadosError(EvaluacionError):
    """El usuario alcanzó el número máximo de intentos permitidos."""


class TiempoExpiradoError(EvaluacionError):
    """El tiempo límite del intento ha expirado."""


class ModuloBloqueadoError(EvaluacionError):
    """El módulo del examen está bloqueado por evaluaciones previas pendientes."""


class IntentoFinalizadoError(EvaluacionError):
    """El intento ya fue enviado y finalizado."""


def obtener_curso_de_examen(examen: Examen) -> Curso:
    """Retorna el Curso asociado directa o indirectamente al Examen."""
    if examen.curso_id is not None:
        return examen.curso
    return examen.modulo.curso


def _intento_expirado(intento: IntentoExamen, ahora) -> bool:
    limite = intento.examen.tiempo_limite_minutos
    if not limite or intento.fecha_inicio is None:
        return False
    return (ahora - intento.fecha_inicio) > timedelta(minutes=limite)


def _cerrar_intento_expirado(intento: IntentoExamen, ahora) -> IntentoExamen:
    intento.puntaje_obtenido = 0
    intento.aprobado = False
    intento.fecha_finalizacion = ahora
    intento.save(
        update_fields=["puntaje_obtenido", "aprobado", "fecha_finalizacion"]
    )
    sincronizar_estado_asignacion(
        intento.usuario, obtener_curso_de_examen(intento.examen)
    )
    return intento


def obtener_estado_examen_usuario(
    usuario: CustomUser, examen: Examen, ahora=None
) -> dict[str, Any]:
    """Resume los intentos, aprobación y elegibilidad de un usuario para un examen."""
    ahora = ahora or timezone.now()
    intentos = list(
        IntentoExamen.objects.filter(usuario=usuario, examen=examen).order_by(
            "numero_intento"
        )
    )

    intento_abierto = next(
        (i for i in intentos if i.fecha_finalizacion is None), None
    )
    if intento_abierto and _intento_expirado(intento_abierto, ahora):
        _cerrar_intento_expirado(intento_abierto, ahora)
        intento_abierto = None

    finalizados = [i for i in intentos if i.fecha_finalizacion is not None]
    intentos_finalizados = len(finalizados)
    ya_aprobado = any(i.aprobado for i in finalizados)
    mejor_puntaje = max((i.puntaje_obtenido for i in finalizados), default=0)
    intentos_restantes = max(0, examen.max_intentos - intentos_finalizados)

    tiene_preguntas = examen.preguntas.exists()
    curso = obtener_curso_de_examen(examen)
    tiene_acceso = usuario_puede_ver_curso(usuario, curso)
    desbloqueado = (
        modulo_desbloqueado(usuario, examen.modulo)
        if examen.modulo_id is not None
        else True
    )

    puede_iniciar = False
    motivo_bloqueo = None

    if not tiene_acceso:
        motivo_bloqueo = "No tienes acceso a este curso."
    elif not usuario_inscrito(usuario, curso):
        motivo_bloqueo = "Debes estar inscrito en el curso para presentar este examen."
    elif not lecciones_requeridas_examen_completas(usuario, examen):
        motivo_bloqueo = "Debes completar todas las lecciones anteriores para presentar este examen."
    elif not tiene_preguntas:
        motivo_bloqueo = "Este examen aún no tiene preguntas configuradas."
    elif not desbloqueado:
        motivo_bloqueo = (
            "Debes aprobar la evaluación del módulo anterior para presentar este examen."
        )
    elif ya_aprobado:
        motivo_bloqueo = "Ya aprobaste este examen."
    elif intento_abierto is not None:
        puede_iniciar = True
    elif intentos_restantes <= 0:
        motivo_bloqueo = "Has alcanzado el número máximo de intentos permitidos."
    else:
        puede_iniciar = True

    return {
        "intento_abierto": intento_abierto,
        "intentos_finalizados": intentos_finalizados,
        "intentos_restantes": intentos_restantes,
        "ya_aprobado": ya_aprobado,
        "mejor_puntaje": mejor_puntaje,
        "puede_iniciar": puede_iniciar,
        "motivo_bloqueo": motivo_bloqueo,
    }


def iniciar_intento(
    usuario: CustomUser, examen: Examen, ahora=None
) -> IntentoExamen:
    """Inicia un nuevo intento de examen o retoma el intento abierto vigente."""
    ahora = ahora or timezone.now()
    curso = obtener_curso_de_examen(examen)

    if not usuario_puede_ver_curso(usuario, curso):
        raise EvaluacionError("No tienes acceso a este curso.")
    if not usuario_inscrito(usuario, curso):
        raise EvaluacionError("Debes estar inscrito en el curso para presentar este examen.")
    if not lecciones_requeridas_examen_completas(usuario, examen):
        raise EvaluacionError(
            "Debes completar todas las lecciones anteriores para presentar este examen."
        )
    if not examen.preguntas.exists():
        raise ExamenSinPreguntasError("El examen no tiene preguntas configuradas.")
    if examen.modulo_id is not None and not modulo_desbloqueado(
        usuario, examen.modulo
    ):
        raise ModuloBloqueadoError(
            "Debes aprobar el examen del módulo anterior para continuar."
        )

    intentos = list(
        IntentoExamen.objects.filter(usuario=usuario, examen=examen).order_by(
            "numero_intento"
        )
    )
    intento_abierto = next(
        (i for i in intentos if i.fecha_finalizacion is None), None
    )
    if intento_abierto is not None:
        if _intento_expirado(intento_abierto, ahora):
            _cerrar_intento_expirado(intento_abierto, ahora)
        else:
            return intento_abierto

    finalizados = [i for i in intentos if i.fecha_finalizacion is not None]
    if any(i.aprobado for i in finalizados):
        raise ExamenYaAprobadoError("El usuario ya aprobó este examen.")
    if len(finalizados) >= examen.max_intentos:
        raise IntentosAgotadosError(
            "Se alcanzó el límite máximo de intentos permitidos."
        )

    siguiente_numero = max((i.numero_intento for i in intentos), default=0) + 1
    intento = IntentoExamen.objects.create(
        usuario=usuario,
        examen=examen,
        numero_intento=siguiente_numero,
        puntaje_obtenido=0,
        aprobado=False,
        fecha_inicio=ahora,
    )
    sincronizar_estado_asignacion(usuario, curso)
    return intento


def _normalizar_ids(valor: Any) -> list[int]:
    if valor is None:
        return []
    if isinstance(valor, (int, str)):
        elementos = [valor]
    else:
        elementos = list(valor)

    ids: list[int] = []
    for elem in elementos:
        try:
            ids.append(int(elem))
        except (TypeError, ValueError):
            continue
    return ids


def enviar_respuestas_intento(
    intento: IntentoExamen,
    respuestas_por_pregunta: dict[int, Any],
    ahora=None,
) -> IntentoExamen:
    """Califica las respuestas enviadas, guarda auditoría y actualiza el progreso."""
    ahora = ahora or timezone.now()
    if intento.fecha_finalizacion is not None:
        raise IntentoFinalizadoError("Este intento ya fue finalizado anteriormente.")

    if _intento_expirado(intento, ahora):
        _cerrar_intento_expirado(intento, ahora)
        raise TiempoExpiradoError(
            "El tiempo límite para completar este examen ha expirado."
        )

    examen = intento.examen
    curso = obtener_curso_de_examen(examen)

    with transaction.atomic():
        preguntas = list(examen.preguntas.prefetch_related("opciones").all())
        puntos_totales = sum(p.puntos for p in preguntas)
        puntos_obtenidos = 0

        for pregunta in preguntas:
            opciones_por_id = {op.id: op for op in pregunta.opciones.all()}
            ids_crudos = _normalizar_ids(respuestas_por_pregunta.get(pregunta.id))
            opciones_validas = [
                opciones_por_id[oid] for oid in ids_crudos if oid in opciones_por_id
            ]
            seleccionadas_ids = {op.id for op in opciones_validas}
            correctas_ids = {
                op.id for op in opciones_por_id.values() if op.es_correcta
            }

            respuesta_obj, _ = RespuestaEstudiante.objects.get_or_create(
                intento=intento,
                pregunta=pregunta,
            )
            respuesta_obj.opciones_seleccionadas.set(opciones_validas)

            if pregunta.tipo == pregunta.Tipo.OPCION_MULTIPLE:
                acertada = bool(correctas_ids) and seleccionadas_ids == correctas_ids
            else:
                acertada = (
                    len(seleccionadas_ids) == 1
                    and next(iter(seleccionadas_ids)) in correctas_ids
                )

            if acertada:
                puntos_obtenidos += pregunta.puntos

        puntaje = (
            round((puntos_obtenidos / puntos_totales) * 100)
            if puntos_totales > 0
            else 0
        )
        aprobado = puntaje >= examen.puntaje_minimo_aprobacion

        intento.puntaje_obtenido = puntaje
        intento.aprobado = aprobado
        intento.fecha_finalizacion = ahora
        intento.save(
            update_fields=["puntaje_obtenido", "aprobado", "fecha_finalizacion"]
        )

        sincronizar_estado_asignacion(intento.usuario, curso)

    return intento


def construir_retroalimentacion_intento(
    intento: IntentoExamen, revelar_correctas: bool | None = None
) -> list[dict[str, Any]]:
    """Genera el detalle pregunta por pregunta para retroalimentación formativa."""
    examen = intento.examen
    if revelar_correctas is None:
        intentos_finalizados = IntentoExamen.objects.filter(
            usuario=intento.usuario,
            examen=examen,
            fecha_finalizacion__isnull=False,
        ).count()
        revelar_correctas = (
            intento.aprobado or intentos_finalizados >= examen.max_intentos
        )

    respuestas = {
        r.pregunta_id: list(r.opciones_seleccionadas.all())
        for r in intento.respuestas.prefetch_related("opciones_seleccionadas").all()
    }
    preguntas = examen.preguntas.prefetch_related("opciones").all()

    detalle: list[dict[str, Any]] = []
    for pregunta in preguntas:
        seleccionadas = respuestas.get(pregunta.id, [])
        seleccionadas_ids = {op.id for op in seleccionadas}
        correctas = [op for op in pregunta.opciones.all() if op.es_correcta]
        correctas_ids = {op.id for op in correctas}

        if pregunta.tipo == pregunta.Tipo.OPCION_MULTIPLE:
            es_correcta = bool(correctas_ids) and seleccionadas_ids == correctas_ids
        else:
            es_correcta = (
                len(seleccionadas_ids) == 1
                and next(iter(seleccionadas_ids)) in correctas_ids
            )

        detalle.append(
            {
                "pregunta": pregunta,
                "opciones_seleccionadas": seleccionadas,
                "es_correcta": es_correcta,
                "puntos_obtenidos": pregunta.puntos if es_correcta else 0,
                "puntos_posibles": pregunta.puntos,
                "opciones_correctas": correctas if revelar_correctas else None,
            }
        )

    return detalle
