"""Crea 5 cursos de prueba (corto, medianos y largos) con sus evaluaciones.

Uso: python manage.py crear_cursos_prueba
Es repetible: borra y vuelve a crear los cursos que empiezan con "[Prueba]".
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from courses.models import Curso, Leccion, Modulo
from quizzes.models import Examen, OpcionRespuesta, Pregunta

PREFIJO = "[Prueba] "
VIDEO = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
VIDEOS_LOCALES = "lecciones/videos/"  # dentro de MEDIA_ROOT (carpeta no versionada)

U, V, M = "OPCION_UNICA", "VERDADERO_FALSO", "OPCION_MULTIPLE"

# Temas reutilizables: (titulo, texto, [(tipo, pregunta, [(opcion, correcta)])])
TEMAS = [
    (
        "Bienvenida y cultura",
        "NRC trabaja con respeto, transparencia y servicio. Todo colaborador "
        "debe conocer la misión, los valores y los canales de comunicación.",
        [
            (U, "¿Cuál de estos es un valor de la empresa?",
             [("Transparencia", True), ("Rivalidad", False), ("Secretismo", False)]),
            (V, "Conocer los canales de comunicación es parte de la inducción.",
             [("Verdadero", True), ("Falso", False)]),
            (M, "¿Cuáles son canales de comunicación válidos?",
             [("Correo corporativo", True), ("Reunión de equipo", True),
              ("Rumores de pasillo", False)]),
        ],
    ),
    (
        "Seguridad de la información",
        "Usa contraseñas largas y únicas, activa la verificación en dos pasos "
        "y no compartas tus credenciales. Reporta correos sospechosos.",
        [
            (U, "¿Qué debes hacer ante un correo sospechoso?",
             [("Reportarlo al área de TI", True), ("Abrir el adjunto", False),
              ("Reenviarlo a todos", False)]),
            (V, "Puedes compartir tu contraseña con un compañero de confianza.",
             [("Verdadero", False), ("Falso", True)]),
            (M, "¿Qué prácticas mejoran la seguridad de tu cuenta?",
             [("Verificación en dos pasos", True), ("Contraseña única", True),
              ("Anotarla en un papel visible", False)]),
        ],
    ),
    (
        "Seguridad y salud en el trabajo",
        "Identifica los riesgos de tu puesto, usa los elementos de protección "
        "y conoce las rutas de evacuación. Reporta todo incidente.",
        [
            (U, "¿Qué haces si ves un riesgo en tu puesto?",
             [("Lo reporto", True), ("Lo ignoro", False), ("Espero a que pase", False)]),
            (V, "Las rutas de evacuación solo importan a la brigada.",
             [("Verdadero", False), ("Falso", True)]),
            (M, "¿Cuáles son buenas prácticas de seguridad?",
             [("Usar protección", True), ("Conocer la evacuación", True),
              ("Bloquear las salidas", False)]),
        ],
    ),
    (
        "Código de conducta",
        "Actuamos con integridad, evitamos conflictos de interés y tratamos "
        "a todas las personas con respeto. Las dudas se consultan a tu líder.",
        [
            (U, "¿Ante un posible conflicto de interés, qué corresponde?",
             [("Declararlo", True), ("Ocultarlo", False), ("Resolverlo solo", False)]),
            (V, "El respeto aplica a compañeros, clientes y proveedores.",
             [("Verdadero", True), ("Falso", False)]),
            (M, "¿Qué conductas van contra el código?",
             [("Discriminar", True), ("Aceptar sobornos", True),
              ("Pedir ayuda a tu líder", False)]),
        ],
    ),
    (
        "Herramientas y sistemas",
        "Tu equipo usa correo, calendario, chat y el portal de capacitación. "
        "Aprende a pedir soporte y a mantener tus datos actualizados.",
        [
            (U, "¿Dónde se completan las capacitaciones?",
             [("En el portal de capacitación", True), ("Por teléfono", False),
              ("En papel", False)]),
            (V, "Debes mantener tus datos de perfil actualizados.",
             [("Verdadero", True), ("Falso", False)]),
            (M, "¿Cuáles son herramientas de trabajo habituales?",
             [("Correo", True), ("Calendario", True), ("Fax", False)]),
        ],
    ),
    (
        "Atención al cliente",
        "Escucha con atención, responde con claridad y da seguimiento hasta "
        "resolver. Una buena atención construye confianza.",
        [
            (U, "¿Qué es lo primero ante un cliente molesto?",
             [("Escucharlo con atención", True), ("Interrumpirlo", False),
              ("Transferirlo sin explicar", False)]),
            (V, "Dar seguimiento forma parte de la buena atención.",
             [("Verdadero", True), ("Falso", False)]),
            (M, "¿Qué mejora la atención al cliente?",
             [("Claridad", True), ("Seguimiento", True), ("Evasivas", False)]),
        ],
    ),
]

# (titulo, descripcion, obligatorio, minutos, modulos, lecciones x modulo,
#  examen por modulo, preguntas examen final, limite minutos del final,
#  parrafos por lectura, video local)
CURSOS = [
    ("Corto: Bienvenida express", "Curso corto de 1 módulo para pruebas rápidas.",
     False, 10, 1, 2, False, 3, None, 2, "prueba_corto.mp4"),
    ("Mediano: Seguridad básica", "Curso mediano de 2 módulos con evaluación por módulo.",
     True, 45, 2, 3, True, 5, None, 12, "prueba_mediano.mp4"),
    ("Mediano: Cultura y herramientas", "Curso mediano de 3 módulos con examen cronometrado.",
     False, 60, 3, 3, False, 6, 10, 20, "prueba_mediano.mp4"),
    ("Largo: Inducción completa", "Curso largo de 5 módulos con evaluaciones por módulo.",
     True, 180, 5, 4, True, 10, 20, 35, "prueba_largo.mp4"),
    ("Largo: Programa integral", "Curso largo de 6 módulos con examen final extenso.",
     False, 240, 6, 4, True, 12, 25, 50, "prueba_largo.mp4"),
]


def _texto_largo(tema, texto, parrafos):
    """Lectura con tantos párrafos como se pida (para probar el scroll)."""
    partes = [f"## {tema}", texto]
    for n in range(1, parrafos + 1):
        partes.append(
            f"### Sección {n}\n"
            f"Este es el párrafo {n} de {parrafos} sobre {tema.lower()}. "
            "Sigue bajando hasta el final del texto para habilitar el botón "
            "de continuar. El avance se mide con el scroll: solo se completa "
            "al llegar al último párrafo. Lorem ipsum dolor sit amet, "
            "consectetur adipiscing elit, sed do eiusmod tempor incididunt ut "
            "labore et dolore magna aliqua. Ut enim ad minim veniam, quis "
            "nostrud exercitation ullamco laboris nisi ut aliquip ex ea "
            "commodo consequat."
        )
    partes.append("**Fin de la lectura.** Ya puedes continuar.")
    return "\n\n".join(partes)


def _crear_preguntas(examen, banco, cantidad):
    for orden, (tipo, texto, opciones) in enumerate(banco[:cantidad], start=1):
        pregunta = Pregunta.objects.create(
            examen=examen, texto=texto, tipo=tipo, puntos=1, orden=orden
        )
        OpcionRespuesta.objects.bulk_create(
            OpcionRespuesta(pregunta=pregunta, texto=t, es_correcta=c)
            for t, c in opciones
        )


class Command(BaseCommand):
    help = "Crea 5 cursos de prueba (corto, medianos, largos) con evaluaciones."

    @transaction.atomic
    def handle(self, *args, **options):
        Curso.objects.filter(titulo__startswith=PREFIJO).delete()

        for (titulo, desc, oblig, minutos, n_mod, n_lec, exam_mod,
             n_preg, limite, parrafos, video_local) in CURSOS:
            hay_video_local = (
                settings.MEDIA_ROOT / VIDEOS_LOCALES / video_local
            ).exists()
            curso = Curso.objects.create(
                titulo=PREFIJO + titulo,
                descripcion=desc,
                es_obligatorio=oblig,
                tiempo_estimado_minutos=minutos,
                estado=Curso.Estado.PUBLICADO,
            )
            banco_final = []
            for i in range(n_mod):
                tema, texto, preguntas = TEMAS[i % len(TEMAS)]
                modulo = Modulo.objects.create(
                    curso=curso, titulo=f"Módulo {i + 1}: {tema}",
                    descripcion=texto, orden=i + 1,
                )
                for j in range(n_lec):
                    es_video = j % 2 == 1
                    # Videos impares: archivo local (si existe); el resto, YouTube.
                    usa_local = es_video and j % 4 == 1 and hay_video_local
                    Leccion.objects.create(
                        modulo=modulo,
                        titulo=f"Lección {i + 1}.{j + 1}: {tema}",
                        tipo=Leccion.Tipo.VIDEO if es_video else Leccion.Tipo.LECTURA,
                        video_url=VIDEO if es_video and not usa_local else "",
                        archivo_video=(VIDEOS_LOCALES + video_local) if usa_local else None,
                        contenido_texto=""
                        if es_video
                        else _texto_largo(tema, texto, parrafos),
                        duracion_minutos=max(minutos // (n_mod * n_lec), 1),
                        orden=j + 1,
                    )
                if exam_mod:
                    examen = Examen.objects.create(
                        modulo=modulo, titulo=f"Quiz del módulo {i + 1}",
                        puntaje_minimo_aprobacion=60, max_intentos=3,
                    )
                    _crear_preguntas(examen, preguntas, 3)
                banco_final.extend(preguntas)

            # Examen final: si faltan preguntas, repite el banco.
            while len(banco_final) < n_preg:
                banco_final.extend(banco_final)
            final = Examen.objects.create(
                curso=curso, titulo="Examen final",
                puntaje_minimo_aprobacion=70, max_intentos=3,
                tiempo_limite_minutos=limite,
            )
            _crear_preguntas(final, banco_final, n_preg)
            self.stdout.write(
                f"OK {curso.titulo}"
                + ("" if hay_video_local else " (sin video local: usa YouTube)")
            )
        self.stdout.write(self.style.SUCCESS("5 cursos de prueba creados."))
