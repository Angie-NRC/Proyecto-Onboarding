from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from courses.services.asignaciones import (
    inscribir_curso_optativo,
    recalcular_asignaciones_curso,
    recalcular_asignaciones_usuario,
)
from courses.services.lecciones import (
    preparar_contexto_leccion,
    renderizar_lectura_segura,
    resolver_embed_video,
    usuario_puede_ver_curso,
)
from courses.services.progreso import (
    calcular_progreso_curso,
    marcar_leccion_completada,
    modulo_desbloqueado,
    sincronizar_estado_asignacion,
)
from quizzes.models import Examen, IntentoExamen, Pregunta
from users.models import CustomUser, Pais, Unidad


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


class AsignacionesServiceTests(TestCase):
    def setUp(self):
        self.pais_co = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.pais_gt = Pais.objects.create(nombre="Guatemala", codigo="GT")
        self.unidad_ict = Unidad.objects.create(nombre="ICT")
        self.unidad_ops = Unidad.objects.create(nombre="Operaciones")

        self.user_co_ict = CustomUser.objects.create_user(
            username="emp_co_ict",
            password="Password123!",
            pais=self.pais_co,
            unidad=self.unidad_ict,
        )

        self.curso_global = Curso.objects.create(
            titulo="Ética Corporativa",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_ict_co = Curso.objects.create(
            titulo="Seguridad ICT CO",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_ict_co.unidades_objetivo.add(self.unidad_ict)
        self.curso_ict_co.paises_objetivo.add(self.pais_co)

        self.curso_gt = Curso.objects.create(
            titulo="Normativa Guatemala",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_gt.paises_objetivo.add(self.pais_gt)

        self.curso_borrador = Curso.objects.create(
            titulo="Borrador Obligatorio",
            estado=Curso.Estado.BORRADOR,
            es_obligatorio=True,
        )
        self.curso_optativo = Curso.objects.create(
            titulo="Excel Avanzado",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=False,
        )

    def test_recalcular_asignaciones_usuario_y_vencimiento(self):
        hoy = date(2026, 12, 1)
        res = recalcular_asignaciones_usuario(self.user_co_ict, fecha_referencia=hoy)
        self.assertEqual(res["creadas"], 2)

        asign_global = AsignacionCurso.objects.get(
            usuario=self.user_co_ict, curso=self.curso_global
        )
        self.assertEqual(asign_global.fecha_limite, hoy + timedelta(days=30))
        self.assertFalse(
            AsignacionCurso.objects.filter(
                usuario=self.user_co_ict, curso=self.curso_gt
            ).exists()
        )
        self.assertFalse(
            AsignacionCurso.objects.filter(
                usuario=self.user_co_ict, curso=self.curso_borrador
            ).exists()
        )

        # Marcar completado uno y vencer el otro
        asign_global.estado = AsignacionCurso.Estado.COMPLETADO
        asign_global.fecha_limite = hoy - timedelta(days=1)
        asign_global.save()

        asign_ict = AsignacionCurso.objects.get(
            usuario=self.user_co_ict, curso=self.curso_ict_co
        )
        asign_ict.fecha_limite = hoy - timedelta(days=2)
        asign_ict.save()

        res2 = recalcular_asignaciones_usuario(self.user_co_ict, fecha_referencia=hoy)
        self.assertEqual(res2["creadas"], 0)
        self.assertEqual(res2["vencidas"], 1)

        asign_global.refresh_from_db()
        asign_ict.refresh_from_db()
        self.assertEqual(asign_global.estado, AsignacionCurso.Estado.COMPLETADO)
        self.assertEqual(asign_ict.estado, AsignacionCurso.Estado.VENCIDO)

    def test_inscribir_optativo_y_recalcular_por_curso(self):
        asign, creada = inscribir_curso_optativo(self.user_co_ict, self.curso_optativo)
        self.assertTrue(creada)
        self.assertIsNone(asign.fecha_limite)

        with self.assertRaises(ValidationError):
            inscribir_curso_optativo(self.user_co_ict, self.curso_borrador)

        otro_ict = CustomUser.objects.create_user(
            username="otro_ict",
            password="Password123!",
            pais=self.pais_co,
            unidad=self.unidad_ict,
        )
        res_curso = recalcular_asignaciones_curso(self.curso_ict_co)
        self.assertGreaterEqual(res_curso["creadas"], 2)
        self.assertTrue(
            AsignacionCurso.objects.filter(
                usuario=otro_ict, curso=self.curso_ict_co
            ).exists()
        )


class LeccionesVisorServiceTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_visor", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_visor", password="Password123!", rol=CustomUser.Rol.RRHH
        )
        self.curso_pub = Curso.objects.create(
            titulo="Curso Pub", estado=Curso.Estado.PUBLICADO
        )
        self.curso_borr = Curso.objects.create(
            titulo="Curso Borr", estado=Curso.Estado.BORRADOR
        )
        self.modulo = Modulo.objects.create(curso=self.curso_pub, titulo="M1", orden=1)

    def test_permisos_y_embeds_video(self):
        self.assertTrue(usuario_puede_ver_curso(self.empleado, self.curso_pub))
        self.assertFalse(usuario_puede_ver_curso(self.empleado, self.curso_borr))
        self.assertTrue(usuario_puede_ver_curso(self.instructor, self.curso_borr))

        yt = resolver_embed_video("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertEqual(
            yt,
            {
                "valido": True,
                "proveedor": "youtube",
                "embed_url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
            },
        )
        yt_short = resolver_embed_video("https://youtu.be/abc123")
        self.assertEqual(yt_short["embed_url"], "https://www.youtube.com/embed/abc123")
        vimeo = resolver_embed_video("https://vimeo.com/987654")
        self.assertEqual(vimeo["embed_url"], "https://player.vimeo.com/video/987654")
        loom = resolver_embed_video("https://www.loom.com/share/xyz999")
        self.assertEqual(loom["embed_url"], "https://www.loom.com/embed/xyz999")
        drive = resolver_embed_video("https://drive.google.com/file/d/fileABC/view")
        self.assertEqual(
            drive["embed_url"], "https://drive.google.com/file/d/fileABC/preview"
        )

        mal = resolver_embed_video("javascript:alert(1)")
        self.assertFalse(mal["valido"])

    def test_lectura_segura_xss_y_contexto_polimorfico(self):
        html = renderizar_lectura_segura(
            "# Título\n\nTexto con **negrita** y <script>alert(1)</script>\n\n- Punto 1"
        )
        self.assertIn("<h1>Título</h1>", html)
        self.assertIn("<strong>negrita</strong>", html)
        self.assertIn("<ul>", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

        l_video = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Video YT",
            tipo=Leccion.Tipo.VIDEO,
            video_url="https://youtu.be/demo1",
            orden=1,
        )
        ctx_v = preparar_contexto_leccion(l_video)
        self.assertEqual(ctx_v["modo"], "embed")
        self.assertEqual(ctx_v["proveedor"], "youtube")

        l_lectura = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Lectura",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="## Bienvenida",
            orden=2,
        )
        ctx_l = preparar_contexto_leccion(l_lectura)
        self.assertIn("<h2>Bienvenida</h2>", ctx_l["html_lectura"])

        l_doc = Leccion(
            modulo=self.modulo,
            titulo="Manual PDF",
            tipo=Leccion.Tipo.DOCUMENTO,
        )
        l_doc.archivo_documento.name = "lecciones/documentos/guia.pdf"
        ctx_d = preparar_contexto_leccion(l_doc)
        self.assertTrue(ctx_d["es_pdf"])
        self.assertEqual(ctx_d["extension"], ".pdf")


class ProgresoYDesbloqueoTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_prog", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_prog", password="Password123!", rol=CustomUser.Rol.RRHH
        )
        self.curso = Curso.objects.create(
            titulo="Ruta Completa",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.mod1 = Modulo.objects.create(curso=self.curso, titulo="Módulo 1", orden=1)
        self.mod2 = Modulo.objects.create(curso=self.curso, titulo="Módulo 2", orden=2)

        self.l1 = Leccion.objects.create(
            modulo=self.mod1,
            titulo="L1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Uno",
            orden=1,
        )
        self.l2 = Leccion.objects.create(
            modulo=self.mod2,
            titulo="L2",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Dos",
            orden=1,
        )
        self.examen_m1 = Examen.objects.create(modulo=self.mod1, titulo="Examen M1")
        Pregunta.objects.create(examen=self.examen_m1, texto="P1", orden=1)
        self.asignacion = AsignacionCurso.objects.create(
            usuario=self.empleado, curso=self.curso
        )

    def test_bloqueo_condicional_y_transicion_estado(self):
        self.assertTrue(modulo_desbloqueado(self.empleado, self.mod1))
        self.assertFalse(modulo_desbloqueado(self.empleado, self.mod2))
        self.assertTrue(modulo_desbloqueado(self.instructor, self.mod2))

        with self.assertRaises(PermissionDenied):
            marcar_leccion_completada(self.empleado, self.l2)

        marcar_leccion_completada(self.empleado, self.l1)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado, AsignacionCurso.Estado.EN_PROCESO)

        # Aprobar examen del módulo 1 desbloquea módulo 2
        IntentoExamen.objects.create(
            usuario=self.empleado,
            examen=self.examen_m1,
            numero_intento=1,
            puntaje_obtenido=100,
            aprobado=True,
        )
        self.assertTrue(modulo_desbloqueado(self.empleado, self.mod2))

        marcar_leccion_completada(self.empleado, self.l2)
        progreso = calcular_progreso_curso(self.empleado, self.curso)
        self.assertEqual(progreso["porcentaje_lecciones"], 100)
        self.assertTrue(progreso["curso_completado"])

        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado, AsignacionCurso.Estado.COMPLETADO)


class ExamenFinalCursoCompletadoTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_final", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.curso = Curso.objects.create(
            titulo="Curso con Examen Final",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.mod1 = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        self.mod2 = Modulo.objects.create(curso=self.curso, titulo="M2", orden=2)
        self.l1 = Leccion.objects.create(
            modulo=self.mod1, titulo="L1", tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Uno", orden=1,
        )
        self.l2 = Leccion.objects.create(
            modulo=self.mod2, titulo="L2", tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Dos", orden=1,
        )
        self.examen_m1 = Examen.objects.create(modulo=self.mod1, titulo="Examen M1")
        Pregunta.objects.create(examen=self.examen_m1, texto="P1", orden=1)
        self.examen_final = Examen.objects.create(curso=self.curso, titulo="Final")
        Pregunta.objects.create(examen=self.examen_final, texto="PF", orden=1)
        self.asignacion = AsignacionCurso.objects.create(
            usuario=self.empleado, curso=self.curso
        )

    def _aprobar(self, examen):
        IntentoExamen.objects.create(
            usuario=self.empleado, examen=examen, numero_intento=1,
            puntaje_obtenido=100, aprobado=True,
        )

    def test_lecciones_completas_sin_examen_final_no_completa(self):
        marcar_leccion_completada(self.empleado, self.l1)
        # M2 sigue bloqueado hasta aprobar el examen del módulo 1
        self.assertFalse(modulo_desbloqueado(self.empleado, self.mod2))
        with self.assertRaises(PermissionDenied):
            marcar_leccion_completada(self.empleado, self.l2)
        self._aprobar(self.examen_m1)
        self.assertTrue(modulo_desbloqueado(self.empleado, self.mod2))
        marcar_leccion_completada(self.empleado, self.l2)

        progreso = calcular_progreso_curso(self.empleado, self.curso)
        self.assertEqual(progreso["porcentaje_lecciones"], 100)
        self.assertEqual(progreso["examenes_requeridos"], 2)
        self.assertEqual(progreso["examenes_aprobados"], 1)
        # 2 lecciones y 1 de 2 exámenes: 3 de 4 pasos
        self.assertEqual(progreso["porcentaje"], 75)
        self.assertFalse(progreso["curso_completado"])
        self.asignacion.refresh_from_db()
        self.assertNotEqual(self.asignacion.estado, AsignacionCurso.Estado.COMPLETADO)

        # Aprobar el examen final completa la asignación
        self._aprobar(self.examen_final)
        sincronizar_estado_asignacion(self.empleado, self.curso)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado, AsignacionCurso.Estado.COMPLETADO)


class CoursesViewsTests(TestCase):
    def setUp(self):
        self.unidad_ict = Unidad.objects.create(nombre="ICT")
        self.empleado = CustomUser.objects.create_user(
            username="emp_cat", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_cat", password="Password123!", rol=CustomUser.Rol.RRHH
        )

        self.curso_obl = Curso.objects.create(
            titulo="Inducción General",
            descripcion="Bienvenida",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_obl.unidades_objetivo.add(self.unidad_ict)

        self.curso_opt = Curso.objects.create(
            titulo="Excel Corporativo",
            descripcion="Tablas dinámicas",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=False,
        )
        self.curso_borr = Curso.objects.create(
            titulo="Curso Oculto",
            estado=Curso.Estado.BORRADOR,
        )

        self.m1 = Modulo.objects.create(curso=self.curso_obl, titulo="Módulo 1", orden=1)
        self.m2 = Modulo.objects.create(curso=self.curso_obl, titulo="Módulo 2", orden=2)
        Leccion.objects.create(
            modulo=self.m1,
            titulo="Lección Intro",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Hola",
            orden=1,
        )
        ex = Examen.objects.create(modulo=self.m1, titulo="Quiz M1")
        Pregunta.objects.create(examen=ex, texto="¿Ok?", orden=1)

    def test_catalogo_filtros_e_inscripcion_optativa(self):
        self.client.force_login(self.empleado)

        resp_all = self.client.get(reverse("catalogo"))
        self.assertEqual(resp_all.status_code, 200)
        self.assertContains(resp_all, "Inducción General")
        self.assertContains(resp_all, "Excel Corporativo")
        self.assertNotContains(resp_all, "Curso Oculto")

        resp_opt = self.client.get(reverse("catalogo"), {"tipo": "optativos", "q": "Excel"})
        self.assertContains(resp_opt, "Excel Corporativo")
        self.assertNotContains(resp_opt, "Inducción General")

        resp_unidad = self.client.get(reverse("catalogo"), {"unidad": self.unidad_ict.id})
        self.assertContains(resp_unidad, "Inducción General")
        self.assertNotContains(resp_unidad, "Excel Corporativo")

        resp_inscr = self.client.post(
            reverse("courses:inscribir_curso", args=[self.curso_opt.id])
        )
        self.assertRedirects(
            resp_inscr, reverse("courses:curso_detalle", args=[self.curso_opt.id])
        )
        self.assertTrue(
            AsignacionCurso.objects.filter(
                usuario=self.empleado, curso=self.curso_opt
            ).exists()
        )

    def test_inscripcion_en_obligatorio_no_asignado(self):
        otra = Unidad.objects.create(nombre="Otra unidad")
        curso = Curso.objects.create(
            titulo="Obligatorio de otra unidad",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        curso.unidades_objetivo.add(otra)
        self.client.force_login(self.empleado)
        url_detalle = reverse("courses:curso_detalle", args=[curso.id])
        url_inscribir = reverse("courses:inscribir_curso", args=[curso.id])
        self.assertContains(self.client.get(url_detalle), "Inscribirme al Curso")

        # Voluntario: el curso no le corresponde por perfil, así que no tiene plazo.
        self.client.post(url_inscribir)
        asignacion = AsignacionCurso.objects.get(usuario=self.empleado, curso=curso)
        self.assertIsNone(asignacion.fecha_limite)

        # Si le corresponde por perfil, inscribirse no evita la fecha límite.
        asignacion.delete()
        curso.unidades_objetivo.clear()
        self.client.post(url_inscribir)
        asignacion = AsignacionCurso.objects.get(usuario=self.empleado, curso=curso)
        self.assertIsNotNone(asignacion.fecha_limite)

    def test_curso_detalle_candados_y_permisos_borrador(self):
        self.client.force_login(self.empleado)

        resp_borr = self.client.get(
            reverse("courses:curso_detalle", args=[self.curso_borr.id])
        )
        self.assertEqual(resp_borr.status_code, 403)

        resp_det = self.client.get(
            reverse("courses:curso_detalle", args=[self.curso_obl.id])
        )
        self.assertEqual(resp_det.status_code, 200)
        self.assertContains(resp_det, "Módulo 1")
        self.assertContains(resp_det, "Módulo 2")
        self.assertContains(resp_det, "Bloqueado")

        # Instructor sí ve curso en borrador
        self.client.force_login(self.instructor)
        resp_inst = self.client.get(
            reverse("courses:curso_detalle", args=[self.curso_borr.id])
        )
        self.assertEqual(resp_inst.status_code, 200)


class LeccionViewsTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_lec", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.curso = Curso.objects.create(
            titulo="Curso Multimedia",
            estado=Curso.Estado.PUBLICADO,
        )
        self.m1 = Modulo.objects.create(curso=self.curso, titulo="Módulo 1", orden=1)
        self.m2 = Modulo.objects.create(curso=self.curso, titulo="Módulo 2", orden=2)

        self.l_video = Leccion.objects.create(
            modulo=self.m1,
            titulo="Video YouTube",
            tipo=Leccion.Tipo.VIDEO,
            video_url="https://youtu.be/dQw4w9WgXcQ",
            orden=1,
        )
        self.l_lectura = Leccion.objects.create(
            modulo=self.m1,
            titulo="Lectura Política",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="## Normas Clave\n\nTexto <script>alert(1)</script> seguro.",
            orden=2,
        )
        self.l_doc = Leccion(
            modulo=self.m1,
            titulo="Guía PDF",
            tipo=Leccion.Tipo.DOCUMENTO,
            orden=3,
        )
        self.l_doc.archivo_documento.name = "lecciones/documentos/manual_seguridad.pdf"
        self.l_doc.save()

        self.l_m2 = Leccion.objects.create(
            modulo=self.m2,
            titulo="Lección Bloqueada",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Contenido M2",
            orden=1,
        )
        self.examen_m1 = Examen.objects.create(modulo=self.m1, titulo="Quiz M1")
        Pregunta.objects.create(examen=self.examen_m1, texto="¿Aprobado?", orden=1)

    def test_visor_polimorfico_bloqueo_y_completar_redirige_a_examen(self):
        self.client.force_login(self.empleado)

        # Módulo 2 bloqueado redirige al detalle del curso
        resp_bloq = self.client.get(
            reverse("courses:leccion_detalle", args=[self.l_m2.id])
        )
        self.assertRedirects(
            resp_bloq, reverse("courses:curso_detalle", args=[self.curso.id])
        )

        # Video embed
        resp_v = self.client.get(
            reverse("courses:leccion_detalle", args=[self.l_video.id])
        )
        self.assertEqual(resp_v.status_code, 200)
        self.assertContains(resp_v, "https://www.youtube.com/embed/dQw4w9WgXcQ")

        # Lectura XSS neutralizado
        resp_l = self.client.get(
            reverse("courses:leccion_detalle", args=[self.l_lectura.id])
        )
        self.assertEqual(resp_l.status_code, 200)
        self.assertContains(resp_l, "<h2>Normas Clave</h2>")
        self.assertNotContains(resp_l, "<script>alert(1)</script>")

        # Documento PDF en iframe
        resp_d = self.client.get(
            reverse("courses:leccion_detalle", args=[self.l_doc.id])
        )
        self.assertEqual(resp_d.status_code, 200)
        self.assertContains(resp_d, "<iframe")
        self.assertContains(resp_d, "manual_seguridad.pdf")

        # Sin inscripción se puede ver la lección, pero no completarla
        resp_sin = self.client.post(
            reverse("courses:completar_leccion", args=[self.l_video.id])
        )
        self.assertRedirects(
            resp_sin, reverse("courses:curso_detalle", args=[self.curso.id])
        )
        AsignacionCurso.objects.create(usuario=self.empleado, curso=self.curso)

        # Sin avance suficiente no se puede completar (video 80%, lectura 100%)
        resp_x = self.client.post(
            reverse("courses:completar_leccion", args=[self.l_video.id])
        )
        self.assertRedirects(
            resp_x, reverse("courses:leccion_detalle", args=[self.l_video.id])
        )
        self.client.post(
            reverse("courses:avance_leccion", args=[self.l_video.id]), {"porcentaje": 79}
        )
        self.assertFalse(
            ProgresoLeccion.objects.filter(
                usuario=self.empleado, leccion=self.l_video, completado=True
            ).exists()
        )
        r = self.client.post(
            reverse("courses:avance_leccion", args=[self.l_video.id]), {"porcentaje": 80}
        )
        self.assertTrue(r.json()["cumple"])
        # El avance nunca baja
        r = self.client.post(
            reverse("courses:avance_leccion", args=[self.l_video.id]), {"porcentaje": 10}
        )
        self.assertEqual(r.json()["porcentaje"], 80)

        # Completar primera lección redirige a la segunda
        resp_c1 = self.client.post(
            reverse("courses:completar_leccion", args=[self.l_video.id])
        )
        self.assertRedirects(
            resp_c1, reverse("courses:leccion_detalle", args=[self.l_lectura.id])
        )

        # La lectura exige 100% de scroll
        resp_l = self.client.post(
            reverse("courses:completar_leccion", args=[self.l_lectura.id])
        )
        self.assertRedirects(
            resp_l, reverse("courses:leccion_detalle", args=[self.l_lectura.id])
        )
        self.client.post(
            reverse("courses:avance_leccion", args=[self.l_lectura.id]), {"porcentaje": 100}
        )
        self.client.post(
            reverse("courses:completar_leccion", args=[self.l_lectura.id])
        )

        # Completar última lección del módulo redirige al examen del módulo
        resp_c3 = self.client.post(
            reverse("courses:completar_leccion", args=[self.l_doc.id])
        )
        self.assertRedirects(
            resp_c3, reverse("quizzes:presentar_examen", args=[self.examen_m1.id])
        )
        self.assertTrue(
            ProgresoLeccion.objects.filter(
                usuario=self.empleado, leccion=self.l_doc, completado=True
            ).exists()
        )


class NavegacionYConstanciaTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_const",
            first_name="Sofía",
            last_name="Lara",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            cargo="Especialista",
        )
        self.otro_emp = CustomUser.objects.create_user(
            username="emp_ajeno",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_const",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
        )
        self.curso = Curso.objects.create(
            titulo="Inducción Humanitaria",
            estado=Curso.Estado.PUBLICADO,
            tiempo_estimado_minutos=30,
        )
        self.modulo = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        self.leccion = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Principios",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto base",
            orden=1,
        )

    def test_drawer_movil_y_constancia_curso_completado(self):
        self.client.force_login(self.empleado)

        # Sin barra lateral ni drawer; rol y cierre de sesión en cabecera
        resp_det = self.client.get(
            reverse("courses:curso_detalle", args=[self.curso.id])
        )
        self.assertEqual(resp_det.status_code, 200)
        self.assertNotContains(resp_det, 'id="mobileSidebar"')
        self.assertNotContains(resp_det, 'id="mobileMenuBtn"')
        self.assertContains(resp_det, "Empleado")
        self.assertContains(resp_det, "door_open")

        # Si aún no completa el curso, constancia redirige al detalle
        resp_pend = self.client.get(
            reverse("courses:constancia_curso", args=[self.curso.id])
        )
        self.assertRedirects(
            resp_pend, reverse("courses:curso_detalle", args=[self.curso.id])
        )

        # Completar lección habilita la constancia imprimible
        ProgresoLeccion.objects.create(
            usuario=self.empleado,
            leccion=self.leccion,
            completado=True,
            fecha_completado=timezone.now(),
        )
        resp_ok = self.client.get(
            reverse("courses:constancia_curso", args=[self.curso.id])
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertContains(resp_ok, f"NRC-{self.curso.id:03d}-{self.empleado.id:04d}")
        self.assertContains(resp_ok, "Sofía Lara")

        # Empleado no puede consultar constancia ajena (403)
        self.client.force_login(self.otro_emp)
        resp_403 = self.client.get(
            reverse("courses:constancia_curso", args=[self.curso.id]),
            {"usuario_id": self.empleado.id},
        )
        self.assertEqual(resp_403.status_code, 403)

        # Instructor sí puede consultar la constancia de un colaborador
        self.client.force_login(self.instructor)
        resp_inst = self.client.get(
            reverse("courses:constancia_curso", args=[self.curso.id]),
            {"usuario_id": self.empleado.id},
        )
        self.assertEqual(resp_inst.status_code, 200)
        self.assertContains(resp_inst, f"NRC-{self.curso.id:03d}-{self.empleado.id:04d}")


class PdfExtractorTests(TestCase):
    @staticmethod
    def _pdf_de_prueba(paginas):
        import pymupdf

        doc = pymupdf.open()
        for numero, lineas_cuerpo in enumerate(paginas, start=1):
            pagina = doc.new_page()
            pagina.insert_text((72, 40), "ACME Manual Corporativo", fontsize=9)
            y = 90
            for texto, tamano in lineas_cuerpo:
                pagina.insert_text((72, y), texto, fontsize=tamano)
                y += tamano * 1.6
            pagina.insert_text((72, 810), f"Página {numero}", fontsize=9)
        return doc.tobytes()

    def test_extrae_titulos_y_quita_cabecera_y_pie(self):
        from courses.services.pdf_extractor import extraer_estructura_pdf

        pdf = self._pdf_de_prueba([
            [("1. Seguridad", 18), ("Usa siempre tu credencial.", 11)],
            [("Reporta incidentes al líder.", 11), ("2. Ética", 18), ("Trata a todos con respeto.", 11)],
        ])
        secciones = extraer_estructura_pdf(pdf)
        titulos = [s.titulo for s in secciones]
        self.assertEqual(titulos, ["1. Seguridad", "2. Ética"])
        self.assertIn("Usa siempre tu credencial.", secciones[0].texto)
        self.assertIn("Reporta incidentes al líder.", secciones[0].texto)
        self.assertIn("Trata a todos con respeto.", secciones[1].texto)
        textos = " ".join(s.texto for s in secciones)
        self.assertNotIn("ACME", textos)
        self.assertNotIn("Página", textos)

    def test_texto_antes_del_primer_titulo_va_a_introduccion(self):
        from courses.services.pdf_extractor import extraer_estructura_pdf

        pdf = self._pdf_de_prueba([
            [("Texto de bienvenida inicial.", 11), ("1. Objetivo", 18), ("Detalle del objetivo.", 11)],
        ])
        secciones = extraer_estructura_pdf(pdf)
        self.assertEqual(secciones[0].titulo, "Introducción")
        self.assertEqual(secciones[1].titulo, "1. Objetivo")

    def test_parte_textos_largos_en_bloques_acotados(self):
        from courses.services.pdf_extractor import _partir_texto

        texto = "\n".join(["Párrafo número %d con algo de texto." % i for i in range(10)])
        bloques = _partir_texto(texto, max_caracteres=80)
        self.assertGreater(len(bloques), 1)
        self.assertTrue(all(len(b) <= 80 for b in bloques))
        self.assertIn("Párrafo número 9 con algo de texto.", " ".join(bloques))

    def test_partir_texto_sin_espacios_corta_por_caracteres(self):
        from courses.services.pdf_extractor import _partir_texto

        bloques = _partir_texto("x" * 250, max_caracteres=100)
        self.assertTrue(all(len(b) <= 100 for b in bloques))
        self.assertEqual("".join(bloques), "x" * 250)


class MisCursosViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="mc_user", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.otro = CustomUser.objects.create_user(
            username="mc_otro", password="Password123!", rol=CustomUser.Rol.EMPLEADO
        )
        self.curso_a = Curso.objects.create(
            titulo="Curso Propio", estado=Curso.Estado.PUBLICADO
        )
        self.curso_b = Curso.objects.create(
            titulo="Curso Ajeno", estado=Curso.Estado.PUBLICADO
        )
        AsignacionCurso.objects.create(usuario=self.user, curso=self.curso_a)
        AsignacionCurso.objects.create(usuario=self.otro, curso=self.curso_b)

    def test_usuario_ve_solo_sus_asignaciones(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("courses:mis_cursos"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Curso Propio")
        self.assertNotContains(resp, "Curso Ajeno")
        self.assertEqual(len(resp.context["items"]), 1)

    def test_anonimo_redirige_a_login(self):
        resp = self.client.get(reverse("courses:mis_cursos"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp["Location"])
