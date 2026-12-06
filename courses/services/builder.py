from django.core.exceptions import ValidationError
from django.db import transaction

from courses.models import Curso, Leccion, Modulo
from quizzes.models import Examen, OpcionRespuesta, Pregunta


def _clonar_examen(
    examen_origen: Examen,
    *,
    curso: Curso | None = None,
    modulo: Modulo | None = None,
) -> Examen:
    """Clona un examen junto con sus preguntas y opciones de respuesta."""
    nuevo_examen = Examen.objects.create(
        curso=curso,
        modulo=modulo,
        titulo=examen_origen.titulo,
        descripcion=examen_origen.descripcion,
        puntaje_minimo_aprobacion=examen_origen.puntaje_minimo_aprobacion,
        max_intentos=examen_origen.max_intentos,
        tiempo_limite_minutos=examen_origen.tiempo_limite_minutos,
    )
    for pregunta in examen_origen.preguntas.prefetch_related("opciones").order_by(
        "orden", "id"
    ):
        nueva_pregunta = Pregunta.objects.create(
            examen=nuevo_examen,
            texto=pregunta.texto,
            tipo=pregunta.tipo,
            puntos=pregunta.puntos,
            orden=pregunta.orden,
        )
        for opcion in pregunta.opciones.order_by("id"):
            OpcionRespuesta.objects.create(
                pregunta=nueva_pregunta,
                texto=opcion.texto,
                es_correcta=opcion.es_correcta,
            )
    return nuevo_examen


def _clonar_contenido_modulo(modulo_origen: Modulo, modulo_destino: Modulo) -> None:
    """Clona las lecciones y exámenes de un módulo en otro módulo destino."""
    for leccion in modulo_origen.lecciones.order_by("orden", "id"):
        Leccion.objects.create(
            modulo=modulo_destino,
            titulo=leccion.titulo,
            tipo=leccion.tipo,
            contenido_texto=leccion.contenido_texto,
            archivo_documento=leccion.archivo_documento,
            video_url=leccion.video_url,
            archivo_video=leccion.archivo_video,
            duracion_minutos=leccion.duracion_minutos,
            orden=leccion.orden,
        )
    for examen in modulo_origen.examenes.order_by("id"):
        _clonar_examen(examen, modulo=modulo_destino)


def duplicar_curso(
    curso_origen: Curso, nuevo_titulo: str | None = None
) -> Curso:
    """Clona un curso completo en estado BORRADOR sin copiar asignaciones ni intentos."""
    titulo = (nuevo_titulo or f"{curso_origen.titulo} (Copia)").strip()[:250]
    with transaction.atomic():
        nuevo_curso = Curso.objects.create(
            titulo=titulo,
            descripcion=curso_origen.descripcion,
            portada=curso_origen.portada,
            es_obligatorio=curso_origen.es_obligatorio,
            tiempo_estimado_minutos=curso_origen.tiempo_estimado_minutos,
            estado=Curso.Estado.BORRADOR,
            generado_por_ia=False,
        )
        nuevo_curso.unidades_objetivo.set(curso_origen.unidades_objetivo.all())
        nuevo_curso.paises_objetivo.set(curso_origen.paises_objetivo.all())

        for modulo in curso_origen.modulos.order_by("orden", "id"):
            nuevo_modulo = Modulo.objects.create(
                curso=nuevo_curso,
                titulo=modulo.titulo,
                descripcion=modulo.descripcion,
                orden=modulo.orden,
            )
            _clonar_contenido_modulo(modulo, nuevo_modulo)

        for examen in curso_origen.examenes.order_by("id"):
            _clonar_examen(examen, curso=nuevo_curso)

    return nuevo_curso


def duplicar_modulo(modulo_origen: Modulo) -> Modulo:
    """Duplica un módulo con sus lecciones y exámenes al final del mismo curso."""
    with transaction.atomic():
        ultimo = modulo_origen.curso.modulos.order_by("-orden", "-id").first()
        nuevo_orden = (ultimo.orden + 1) if ultimo else 1
        nuevo_modulo = Modulo.objects.create(
            curso=modulo_origen.curso,
            titulo=f"{modulo_origen.titulo} (Copia)"[:255],
            descripcion=modulo_origen.descripcion,
            orden=nuevo_orden,
        )
        _clonar_contenido_modulo(modulo_origen, nuevo_modulo)
    return nuevo_modulo


def duplicar_leccion(leccion_origen: Leccion) -> Leccion:
    """Duplica una lección al final de su mismo módulo."""
    with transaction.atomic():
        ultima = leccion_origen.modulo.lecciones.order_by("-orden", "-id").first()
        nuevo_orden = (ultima.orden + 1) if ultima else 1
        return Leccion.objects.create(
            modulo=leccion_origen.modulo,
            titulo=f"{leccion_origen.titulo} (Copia)"[:255],
            tipo=leccion_origen.tipo,
            contenido_texto=leccion_origen.contenido_texto,
            archivo_documento=leccion_origen.archivo_documento,
            video_url=leccion_origen.video_url,
            archivo_video=leccion_origen.archivo_video,
            duracion_minutos=leccion_origen.duracion_minutos,
            orden=nuevo_orden,
        )


def _aplicar_orden_ids(
    objetos_qs, ids_ordenados: list[int], etiqueta: str
) -> list[int]:
    """Valida pertenencia exacta de IDs y actualiza orden secuencial 1..N."""
    if not ids_ordenados:
        raise ValidationError(f"Debes indicar la lista de {etiqueta} a reordenar.")
    if len(set(ids_ordenados)) != len(ids_ordenados):
        raise ValidationError(f"La lista de {etiqueta} contiene identificadores repetidos.")

    mapa = {obj.id: obj for obj in objetos_qs}
    if set(ids_ordenados) != set(mapa.keys()):
        raise ValidationError(
            f"Los identificadores de {etiqueta} no coinciden con los elementos actuales."
        )

    with transaction.atomic():
        for pos, obj_id in enumerate(ids_ordenados, start=1):
            obj = mapa[obj_id]
            if obj.orden != pos:
                obj.orden = pos
                obj.save(update_fields=["orden"])
    return list(ids_ordenados)


def reordenar_modulos_curso(curso: Curso, ids_ordenados: list[int]) -> list[int]:
    """Reordena todos los módulos de un curso según una lista de IDs validados."""
    return _aplicar_orden_ids(curso.modulos.all(), ids_ordenados, "módulos")


def reordenar_lecciones_modulo(
    modulo: Modulo, ids_ordenados: list[int]
) -> list[int]:
    """Reordena todas las lecciones de un módulo según una lista de IDs validados."""
    return _aplicar_orden_ids(modulo.lecciones.all(), ids_ordenados, "lecciones")
