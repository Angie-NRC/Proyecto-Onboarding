from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from courses.models import Curso, Modulo
from quizzes.models import Examen, IntentoExamen, Pregunta, RespuestaEstudiante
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
