from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from users.models import CustomUser


class LeccionValidationTests(TestCase):
    def setUp(self):
        self.curso = Curso.objects.create(titulo="Inducción General")
        self.modulo = Modulo.objects.create(curso=self.curso, titulo="Módulo 1", orden=1)

    def test_leccion_video_requiere_url_o_archivo(self):
        leccion = Leccion(modulo=self.modulo, titulo="Video vacío", tipo=Leccion.Tipo.VIDEO)
        with self.assertRaises(ValidationError):
            leccion.full_clean()

        leccion_url = Leccion(
            modulo=self.modulo,
            titulo="Video URL",
            tipo=Leccion.Tipo.VIDEO,
            video_url="https://example.com/video.mp4",
        )
        leccion_url.full_clean()

        leccion_file = Leccion(
            modulo=self.modulo,
            titulo="Video Archivo",
            tipo=Leccion.Tipo.VIDEO,
            archivo_video=SimpleUploadedFile("demo.mp4", b"video-bytes", content_type="video/mp4"),
        )
        leccion_file.full_clean()

    def test_leccion_lectura_requiere_contenido_texto(self):
        leccion = Leccion(
            modulo=self.modulo,
            titulo="Lectura vacía",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="   ",
        )
        with self.assertRaises(ValidationError):
            leccion.full_clean()

        leccion_ok = Leccion(
            modulo=self.modulo,
            titulo="Lectura válida",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Contenido de la política interna.",
        )
        leccion_ok.full_clean()

    def test_leccion_documento_requiere_archivo_documento(self):
        leccion = Leccion(
            modulo=self.modulo,
            titulo="Documento vacío",
            tipo=Leccion.Tipo.DOCUMENTO,
        )
        with self.assertRaises(ValidationError):
            leccion.full_clean()

        leccion_ok = Leccion(
            modulo=self.modulo,
            titulo="Manual PDF",
            tipo=Leccion.Tipo.DOCUMENTO,
            archivo_documento=SimpleUploadedFile(
                "manual.pdf", b"%PDF-1.4", content_type="application/pdf"
            ),
        )
        leccion_ok.full_clean()


class OrderingAndConstraintsTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="colaborador", password="Password123!"
        )
        self.curso = Curso.objects.create(titulo="Seguridad")

    def test_ordering_modulo_y_leccion(self):
        m2 = Modulo.objects.create(curso=self.curso, titulo="Segundo", orden=2)
        m1 = Modulo.objects.create(curso=self.curso, titulo="Primero", orden=1)
        m2_b = Modulo.objects.create(curso=self.curso, titulo="Segundo B", orden=2)

        self.assertEqual(list(self.curso.modulos.all()), [m1, m2, m2_b])

        l2 = Leccion.objects.create(
            modulo=m1, titulo="L2", tipo=Leccion.Tipo.LECTURA, contenido_texto="B", orden=2
        )
        l1 = Leccion.objects.create(
            modulo=m1, titulo="L1", tipo=Leccion.Tipo.LECTURA, contenido_texto="A", orden=1
        )
        self.assertEqual(list(m1.lecciones.all()), [l1, l2])

    def test_unique_asignacion_curso_y_progreso_leccion(self):
        modulo = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        leccion = Leccion.objects.create(
            modulo=modulo,
            titulo="L1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            orden=1,
        )

        AsignacionCurso.objects.create(usuario=self.user, curso=self.curso)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AsignacionCurso.objects.create(usuario=self.user, curso=self.curso)

        ProgresoLeccion.objects.create(
            usuario=self.user, leccion=leccion, completado=True
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProgresoLeccion.objects.create(
                    usuario=self.user, leccion=leccion, completado=False
                )
