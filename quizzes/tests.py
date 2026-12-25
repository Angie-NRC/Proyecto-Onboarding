from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import (
    Examen,
    IntentoExamen,
    OpcionRespuesta,
    Pregunta,
    RespuestaEstudiante,
)
from quizzes.services.evaluacion import (
    ExamenSinPreguntasError,
    ExamenYaAprobadoError,
    IntentoFinalizadoError,
    IntentosAgotadosError,
    ModuloBloqueadoError,
    TiempoExpiradoError,
    construir_retroalimentacion_intento,
    enviar_respuestas_intento,
    iniciar_intento,
    obtener_estado_examen_usuario,
)
from users.models import CustomUser


class ExamenConstraintTests(TestCase):
    def setUp(self):
        self.curso = Curso.objects.create(titulo="Curso Base")
        self.modulo = Modulo.objects.create(curso=self.curso, titulo="Módulo 1", orden=1)

    def test_examen_falla_sin_curso_ni_modulo(self):
        examen = Examen(titulo="Sin padre")
        with self.assertRaises(ValidationError):
            examen.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Examen.objects.create(titulo="Sin padre BD")

    def test_examen_falla_con_curso_y_modulo_simultaneos(self):
        examen = Examen(titulo="Ambos", curso=self.curso, modulo=self.modulo)
        with self.assertRaises(ValidationError):
            examen.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Examen.objects.create(
                    titulo="Ambos BD", curso=self.curso, modulo=self.modulo
                )

    def test_examen_valido_con_curso_o_modulo(self):
        e_curso = Examen.objects.create(titulo="Final Curso", curso=self.curso)
        e_modulo = Examen.objects.create(titulo="Final Módulo", modulo=self.modulo)
        e_curso.full_clean()
        e_modulo.full_clean()
        self.assertEqual(e_curso.puntaje_minimo_aprobacion, 70)
        self.assertEqual(e_modulo.max_intentos, 3)


class QuizzesConstraintsTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="evaluado", password="Password123!"
        )
        self.curso = Curso.objects.create(titulo="Normativa")
        self.examen = Examen.objects.create(titulo="Eval 1", curso=self.curso)
        self.pregunta = Pregunta.objects.create(
            examen=self.examen, texto="¿Cumple?", orden=1
        )

    def test_unique_intento_examen(self):
        intento1 = IntentoExamen.objects.create(
            usuario=self.user, examen=self.examen, numero_intento=1, puntaje_obtenido=60
        )
        self.assertIsNone(intento1.fecha_inicio)
        self.assertIsNone(intento1.fecha_finalizacion)

        IntentoExamen.objects.create(
            usuario=self.user,
            examen=self.examen,
            numero_intento=2,
            puntaje_obtenido=85,
            aprobado=True,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                IntentoExamen.objects.create(
                    usuario=self.user, examen=self.examen, numero_intento=1
                )

    def test_unique_respuesta_estudiante(self):
        intento = IntentoExamen.objects.create(
            usuario=self.user, examen=self.examen, numero_intento=1
        )
        RespuestaEstudiante.objects.create(intento=intento, pregunta=self.pregunta)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RespuestaEstudiante.objects.create(
                    intento=intento, pregunta=self.pregunta
                )


class MotorEvaluacionTests(TestCase):
    def setUp(self):
        self.usuario = CustomUser.objects.create_user(
            username="emp_eval", password="Password123!"
        )
        self.curso = Curso.objects.create(
            titulo="Seguridad Operacional",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.mod1 = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        self.mod2 = Modulo.objects.create(curso=self.curso, titulo="M2", orden=2)
        self.leccion_m1 = Leccion.objects.create(
            modulo=self.mod1,
            titulo="Lectura M1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Contenido",
            orden=1,
        )
        ProgresoLeccion.objects.create(
            usuario=self.usuario, leccion=self.leccion_m1, completado=True
        )
        self.asignacion = AsignacionCurso.objects.create(
            usuario=self.usuario, curso=self.curso
        )

        self.examen_m1 = Examen.objects.create(
            modulo=self.mod1,
            titulo="Quiz M1",
            puntaje_minimo_aprobacion=70,
            max_intentos=2,
            tiempo_limite_minutos=15,
        )
        # Pregunta 1: OPCION_UNICA (2 pts)
        self.p1 = Pregunta.objects.create(
            examen=self.examen_m1,
            texto="¿Clave segura?",
            tipo=Pregunta.Tipo.OPCION_UNICA,
            puntos=2,
            orden=1,
        )
        self.p1_ok = OpcionRespuesta.objects.create(
            pregunta=self.p1, texto="12+ caracteres", es_correcta=True
        )
        self.p1_bad = OpcionRespuesta.objects.create(
            pregunta=self.p1, texto="1234", es_correcta=False
        )

        # Pregunta 2: OPCION_MULTIPLE (2 pts)
        self.p2 = Pregunta.objects.create(
            examen=self.examen_m1,
            texto="¿Medidas válidas?",
            tipo=Pregunta.Tipo.OPCION_MULTIPLE,
            puntos=2,
            orden=2,
        )
        self.p2_ok1 = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="MFA", es_correcta=True
        )
        self.p2_ok2 = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="VPN", es_correcta=True
        )
        self.p2_bad = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="Compartir clave", es_correcta=False
        )

        # Pregunta 3: VERDADERO_FALSO (1 pt)
        self.p3 = Pregunta.objects.create(
            examen=self.examen_m1,
            texto="¿Reportar phishing?",
            tipo=Pregunta.Tipo.VERDADERO_FALSO,
            puntos=1,
            orden=3,
        )
        self.p3_ok = OpcionRespuesta.objects.create(
            pregunta=self.p3, texto="Verdadero", es_correcta=True
        )
        self.p3_bad = OpcionRespuesta.objects.create(
            pregunta=self.p3, texto="Falso", es_correcta=False
        )

        # Examen módulo 2 (bloqueado hasta aprobar M1)
        self.examen_m2 = Examen.objects.create(modulo=self.mod2, titulo="Quiz M2")
        Pregunta.objects.create(examen=self.examen_m2, texto="P M2", orden=1)

        # Examen vacío
        self.examen_vacio = Examen.objects.create(curso=self.curso, titulo="Vacío")

    def test_calificacion_multitipo_retroalimentacion_y_cierre_asignacion(self):
        # Bloqueo módulo 2 y examen vacío
        with self.assertRaises(ModuloBloqueadoError):
            iniciar_intento(self.usuario, self.examen_m2)
        with self.assertRaises(ExamenSinPreguntasError):
            iniciar_intento(self.usuario, self.examen_vacio)

        # Intento 1: reprueba (1/5 = 20%); además intenta inyectar opción de p3 dentro de p1
        i1 = iniciar_intento(self.usuario, self.examen_m1)
        self.assertEqual(i1.numero_intento, 1)

        # Retomar intento abierto devuelve el mismo
        self.assertEqual(iniciar_intento(self.usuario, self.examen_m1).id, i1.id)

        enviar_respuestas_intento(
            i1,
            {
                self.p1.id: [self.p3_ok.id],  # Opción ajena debe ignorarse
                self.p2.id: [self.p2_ok1.id],  # Parcial en múltiple => 0 pts
                self.p3.id: [self.p3_ok.id],  # Correcta => 1 pt
            },
        )
        i1.refresh_from_db()
        self.assertEqual(i1.puntaje_obtenido, 20)
        self.assertFalse(i1.aprobado)
        self.assertIsNotNone(i1.fecha_finalizacion)
        self.assertEqual(
            RespuestaEstudiante.objects.filter(intento=i1, pregunta=self.p1).get().opciones_seleccionadas.count(),
            0,
        )

        # No permite reenviar intento finalizado
        with self.assertRaises(IntentoFinalizadoError):
            enviar_respuestas_intento(i1, {})

        # Retroalimentación oculta respuestas correctas porque quedan intentos
        fb1 = construir_retroalimentacion_intento(i1)
        self.assertIsNone(fb1[0]["opciones_correctas"])
        self.assertFalse(fb1[0]["es_correcta"])
        self.assertTrue(fb1[2]["es_correcta"])

        # Intento 2: aprueba con 80% (p1 + p2 = 4/5)
        i2 = iniciar_intento(self.usuario, self.examen_m1)
        self.assertEqual(i2.numero_intento, 2)
        enviar_respuestas_intento(
            i2,
            {
                self.p1.id: self.p1_ok.id,
                self.p2.id: [self.p2_ok1.id, self.p2_ok2.id],
                self.p3.id: self.p3_bad.id,
            },
        )
        i2.refresh_from_db()
        self.assertEqual(i2.puntaje_obtenido, 80)
        self.assertTrue(i2.aprobado)

        # Al aprobar revela respuestas correctas
        fb2 = construir_retroalimentacion_intento(i2)
        self.assertIsNotNone(fb2[0]["opciones_correctas"])

        # Ya aprobado bloquea nuevos intentos
        with self.assertRaises(ExamenYaAprobadoError):
            iniciar_intento(self.usuario, self.examen_m1)

        # Desbloquea examen módulo 2
        estado_m2 = obtener_estado_examen_usuario(self.usuario, self.examen_m2)
        self.assertTrue(estado_m2["puede_iniciar"])

        # Si el curso no tiene examen pendiente en M2 y se completa M2, asignación pasa a COMPLETADO
        self.examen_m2.delete()
        from courses.services.progreso import sincronizar_estado_asignacion

        sincronizar_estado_asignacion(self.usuario, self.curso)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado, AsignacionCurso.Estado.COMPLETADO)

    def test_limite_intentos_y_tiempo_expirado(self):
        t0 = timezone.now()
        i1 = iniciar_intento(self.usuario, self.examen_m1, ahora=t0)
        # Enviar pasados 20 minutos (> 15 min) persiste intento con puntaje 0 y lanza TiempoExpiradoError
        with self.assertRaises(TiempoExpiradoError):
            enviar_respuestas_intento(
                i1,
                {self.p1.id: self.p1_ok.id},
                ahora=t0 + timedelta(minutes=20),
            )
        i1.refresh_from_db()
        self.assertEqual(i1.puntaje_obtenido, 0)
        self.assertFalse(i1.aprobado)
        self.assertIsNotNone(i1.fecha_finalizacion)

        # Intento 2 reprobado -> agota max_intentos=2 y revela respuestas en retroalimentación
        i2 = iniciar_intento(self.usuario, self.examen_m1, ahora=t0 + timedelta(minutes=21))
        enviar_respuestas_intento(i2, {}, ahora=t0 + timedelta(minutes=22))
        fb2 = construir_retroalimentacion_intento(i2)
        self.assertIsNotNone(fb2[0]["opciones_correctas"])

        with self.assertRaises(IntentosAgotadosError):
            iniciar_intento(self.usuario, self.examen_m1, ahora=t0 + timedelta(minutes=25))


class QuizzesViewsTests(TestCase):
    def setUp(self):
        self.usuario = CustomUser.objects.create_user(
            username="eval_web", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.otro = CustomUser.objects.create_user(
            username="otro_web", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.curso = Curso.objects.create(
            titulo="Seguridad Web", estado=Curso.Estado.PUBLICADO
        )
        self.examen = Examen.objects.create(
            curso=self.curso,
            titulo="Examen Web",
            puntaje_minimo_aprobacion=70,
            max_intentos=2,
        )
        self.p1 = Pregunta.objects.create(
            examen=self.examen,
            texto="¿Protocolo seguro?",
            tipo=Pregunta.Tipo.OPCION_UNICA,
            puntos=1,
            orden=1,
        )
        self.p1_ok = OpcionRespuesta.objects.create(
            pregunta=self.p1, texto="HTTPS", es_correcta=True
        )
        self.p1_bad = OpcionRespuesta.objects.create(
            pregunta=self.p1, texto="Telnet", es_correcta=False
        )

        self.p2 = Pregunta.objects.create(
            examen=self.examen,
            texto="¿Controles válidos?",
            tipo=Pregunta.Tipo.OPCION_MULTIPLE,
            puntos=1,
            orden=2,
        )
        self.p2_ok1 = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="MFA", es_correcta=True
        )
        self.p2_ok2 = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="Backup", es_correcta=True
        )
        self.p2_bad = OpcionRespuesta.objects.create(
            pregunta=self.p2, texto="Clave 123", es_correcta=False
        )

    def test_cuestionario_con_limite_muestra_reloj(self):
        self.examen.tiempo_limite_minutos = 10
        self.examen.save()
        AsignacionCurso.objects.create(usuario=self.usuario, curso=self.curso)
        self.client.force_login(self.usuario)
        resp = self.client.get(
            reverse("quizzes:presentar_examen", args=[self.examen.id])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="quiz-timer"')
        segundos = resp.context["segundos_restantes"]
        self.assertGreater(segundos, 0)
        self.assertLessEqual(segundos, 10 * 60)
        self.assertContains(resp, f'data-segundos="{segundos}"')

    def test_cuestionario_sin_limite_no_muestra_reloj(self):
        AsignacionCurso.objects.create(usuario=self.usuario, curso=self.curso)
        self.client.force_login(self.usuario)
        resp = self.client.get(
            reverse("quizzes:presentar_examen", args=[self.examen.id])
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.context["segundos_restantes"])
        self.assertNotContains(resp, 'id="quiz-timer"')

    def test_presentar_examen_resultados_y_permisos(self):
        self.client.force_login(self.usuario)

        # Sin inscripción no se puede presentar el examen
        resp_sin = self.client.get(
            reverse("quizzes:presentar_examen", args=[self.examen.id])
        )
        self.assertRedirects(
            resp_sin, reverse("courses:curso_detalle", args=[self.curso.id])
        )
        self.assertFalse(IntentoExamen.objects.filter(usuario=self.usuario).exists())
        AsignacionCurso.objects.create(usuario=self.usuario, curso=self.curso)

        # GET inicia intento 1
        resp_get = self.client.get(
            reverse("quizzes:presentar_examen", args=[self.examen.id])
        )
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Intento 1 de 2")
        self.assertContains(resp_get, "¿Protocolo seguro?")

        # POST intento 1 reprobado (0%) -> no revela respuesta correcta
        resp_post1 = self.client.post(
            reverse("quizzes:presentar_examen", args=[self.examen.id]),
            {
                f"pregunta_{self.p1.id}": str(self.p1_bad.id),
                f"pregunta_{self.p2.id}": [str(self.p2_ok1.id)],
            },
        )
        intento1 = IntentoExamen.objects.get(
            usuario=self.usuario, examen=self.examen, numero_intento=1
        )
        self.assertRedirects(
            resp_post1,
            reverse("quizzes:resultado_intento", args=[intento1.id]),
        )

        resp_res1 = self.client.get(
            reverse("quizzes:resultado_intento", args=[intento1.id])
        )
        self.assertEqual(resp_res1.status_code, 200)
        self.assertContains(resp_res1, "No Aprobado")
        self.assertNotContains(resp_res1, "Respuesta correcta:")

        # Otro empleado recibe 403 al intentar ver el resultado ajeno
        self.client.force_login(self.otro)
        self.assertEqual(
            self.client.get(
                reverse("quizzes:resultado_intento", args=[intento1.id])
            ).status_code,
            403,
        )

        # Intento 2 aprobado (100%) -> revela respuesta correcta
        self.client.force_login(self.usuario)
        self.client.get(reverse("quizzes:presentar_examen", args=[self.examen.id]))
        resp_post2 = self.client.post(
            reverse("quizzes:presentar_examen", args=[self.examen.id]),
            {
                f"pregunta_{self.p1.id}": str(self.p1_ok.id),
                f"pregunta_{self.p2.id}": [str(self.p2_ok1.id), str(self.p2_ok2.id)],
            },
        )
        intento2 = IntentoExamen.objects.get(
            usuario=self.usuario, examen=self.examen, numero_intento=2
        )
        self.assertRedirects(
            resp_post2,
            reverse("quizzes:resultado_intento", args=[intento2.id]),
        )
        resp_res2 = self.client.get(
            reverse("quizzes:resultado_intento", args=[intento2.id])
        )
        self.assertContains(resp_res2, "Aprobado")
        self.assertContains(resp_res2, "100%")
