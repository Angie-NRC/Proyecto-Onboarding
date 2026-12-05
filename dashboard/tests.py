from datetime import timedelta
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, Pregunta
from users.models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad


class DashboardViewsTests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="ICT")
        self.empleado = CustomUser.objects.create_user(
            username="colab_dash",
            first_name="Camila",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
            pais=self.pais,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_dash",
            password="Password123!",
            rol=CustomUser.Rol.INSTRUCTOR,
        )
        self.admin = CustomUser.objects.create_user(
            username="admin_dash",
            password="Password123!",
            rol=CustomUser.Rol.ADMIN,
        )
        self.curso_obl = Curso.objects.create(
            titulo="Inducción Seguridad",
            descripcion="Curso obligatorio",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
            tiempo_estimado_minutos=60,
        )
        self.modulo = Modulo.objects.create(curso=self.curso_obl, titulo="M1", orden=1)
        self.leccion = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Política 1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            duracion_minutos=30,
            orden=1,
        )
        self.examen = Examen.objects.create(modulo=self.modulo, titulo="Examen Seg")
        Pregunta.objects.create(examen=self.examen, texto="P1", orden=1)

    def test_dashboard_y_mi_progreso_requieren_login_y_muestran_datos_reales(self):
        resp_anon = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            resp_anon, f"{reverse('users:login')}?next={reverse('dashboard')}"
        )

        self.client.force_login(self.empleado)
        resp_dash = self.client.get(reverse("dashboard"))
        self.assertEqual(resp_dash.status_code, 200)
        self.assertContains(resp_dash, "Inducción Seguridad")
        self.assertContains(resp_dash, "Examen Seg")

        ProgresoLeccion.objects.create(
            usuario=self.empleado, leccion=self.leccion, completado=True
        )
        IntentoExamen.objects.create(
            usuario=self.empleado,
            examen=self.examen,
            numero_intento=1,
            puntaje_obtenido=100,
            aprobado=True,
            fecha_finalizacion=timezone.now(),
        )
        asign = AsignacionCurso.objects.get(usuario=self.empleado, curso=self.curso_obl)
        asign.estado = AsignacionCurso.Estado.COMPLETADO
        asign.save()

        resp_prog = self.client.get(reverse("mi_progreso"))
        self.assertEqual(resp_prog.status_code, 200)
        self.assertContains(resp_prog, "0.5")
        self.assertContains(resp_prog, "100%")
        self.assertContains(resp_prog, "Examen Seg")

    def test_reportes_admin_permisos_kpis_y_export_csv(self):
        self.client.force_login(self.empleado)
        asign = AsignacionCurso.objects.create(
            usuario=self.empleado,
            curso=self.curso_obl,
            fecha_limite=timezone.localdate() - timedelta(days=2),
            estado=AsignacionCurso.Estado.PENDIENTE,
        )
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Vencido")

        # Empleado bloqueado en reportes y usuarios
        self.assertEqual(self.client.get(reverse("reportes_admin")).status_code, 403)
        self.assertEqual(self.client.get(reverse("gestion_usuarios")).status_code, 403)

        # Admin ve reportes con KPIs reales y exporta CSV
        self.client.force_login(self.admin)
        resp_rep = self.client.get(reverse("reportes_admin"))
        self.assertEqual(resp_rep.status_code, 200)
        self.assertContains(resp_rep, "Inducción Seguridad")
        self.assertContains(resp_rep, "ICT")

        resp_csv = self.client.get(reverse("reportes_admin"), {"export": "csv"})
        self.assertEqual(resp_csv.status_code, 200)
        self.assertIn("text/csv", resp_csv["Content-Type"])
        self.assertIn("colab_dash", resp_csv.content.decode("utf-8"))

    def test_gestion_usuarios_y_equivalencias_azure(self):
        self.client.force_login(self.instructor)
        self.assertEqual(self.client.get(reverse("gestion_usuarios")).status_code, 403)

        self.client.force_login(self.admin)
        resp_get = self.client.get(reverse("gestion_usuarios"))
        self.assertEqual(resp_get.status_code, 200)

        # Crear usuario asigna curso obligatorio publicado automáticamente
        resp_create = self.client.post(
            reverse("gestion_usuarios"),
            {
                "action": "crear_usuario",
                "username": "nuevo.colab",
                "first_name": "Mateo",
                "last_name": "Rivas",
                "email": "mateo@nrc.no",
                "cargo": "Logístico",
                "rol": CustomUser.Rol.EMPLEADO,
                "unidad": self.unidad.id,
                "pais": self.pais.id,
            },
        )
        self.assertRedirects(resp_create, reverse("gestion_usuarios"))
        nuevo = CustomUser.objects.get(username="nuevo.colab")
        self.assertTrue(
            AsignacionCurso.objects.filter(
                usuario=nuevo, curso=self.curso_obl
            ).exists()
        )

        # Actualizar usuario
        self.client.post(
            reverse("gestion_usuarios"),
            {
                "action": "actualizar_usuario",
                "usuario_id": nuevo.id,
                "rol": CustomUser.Rol.INSTRUCTOR,
                "cargo": "Líder Logístico",
                "unidad": self.unidad.id,
                "pais": self.pais.id,
                "is_active": "on",
            },
        )
        nuevo.refresh_from_db()
        self.assertEqual(nuevo.rol, CustomUser.Rol.INSTRUCTOR)
        self.assertEqual(nuevo.cargo, "Líder Logístico")

        # Crear y eliminar equivalencias Azure
        self.client.post(
            reverse("gestion_usuarios"),
            {
                "action": "crear_mapeo_unidad",
                "texto_azure": "Sistemas TI",
                "unidad": self.unidad.id,
            },
        )
        mapeo_u = MapeoUnidadAzure.objects.get(texto_azure="Sistemas TI")

        self.client.post(
            reverse("gestion_usuarios"),
            {
                "action": "crear_mapeo_pais",
                "texto_azure": "Bogota HQ",
                "pais": self.pais.id,
            },
        )
        mapeo_p = MapeoPaisAzure.objects.get(texto_azure="Bogota HQ")

        self.client.post(
            reverse("gestion_usuarios"),
            {"action": "eliminar_mapeo_unidad", "mapeo_id": mapeo_u.id},
        )
        self.client.post(
            reverse("gestion_usuarios"),
            {"action": "eliminar_mapeo_pais", "mapeo_id": mapeo_p.id},
        )
        self.assertFalse(MapeoUnidadAzure.objects.filter(id=mapeo_u.id).exists())
        self.assertFalse(MapeoPaisAzure.objects.filter(id=mapeo_p.id).exists())


class PanelCursosModulosTests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="Operaciones")
        self.empleado = CustomUser.objects.create_user(
            username="emp_mod",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
            pais=self.pais,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_mod",
            password="Password123!",
            rol=CustomUser.Rol.INSTRUCTOR,
        )

    def test_empleado_bloqueado_en_panel_cursos_y_modulos(self):
        curso = Curso.objects.create(titulo="Curso Base", estado=Curso.Estado.BORRADOR)
        self.client.force_login(self.empleado)
        self.assertEqual(self.client.get(reverse("subir_recurso")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("panel_curso_detalle", args=[curso.id])).status_code,
            403,
        )

    def test_crear_editar_reordenar_modulos_y_publicar_curso_con_asignacion(self):
        self.client.force_login(self.instructor)

        resp_crear = self.client.post(
            reverse("subir_recurso"),
            {
                "action": "crear_curso",
                "titulo": "Inducción Logística",
                "descripcion": "Ruta base del área",
                "tiempo_estimado_minutos": "45",
                "estado": Curso.Estado.BORRADOR,
                "es_obligatorio": "on",
                "unidades_objetivo": [str(self.unidad.id)],
                "paises_objetivo": [str(self.pais.id)],
            },
        )
        curso = Curso.objects.get(titulo="Inducción Logística")
        self.assertRedirects(
            resp_crear, reverse("panel_curso_detalle", args=[curso.id])
        )
        self.assertEqual(curso.estado, Curso.Estado.BORRADOR)
        self.assertFalse(
            AsignacionCurso.objects.filter(usuario=self.empleado, curso=curso).exists()
        )

        # Crear dos módulos en el curso
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Módulo Inicial", "descripcion": "Desc 1"},
        )
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Módulo Avanzado", "descripcion": "Desc 2"},
        )
        m1 = Modulo.objects.get(curso=curso, titulo="Módulo Inicial")
        m2 = Modulo.objects.get(curso=curso, titulo="Módulo Avanzado")
        self.assertLess(m1.orden, m2.orden)

        # Subir Módulo Avanzado y editar Módulo Inicial
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "mover_modulo", "modulo_id": m2.id, "direccion": "subir"},
        )
        m1.refresh_from_db()
        m2.refresh_from_db()
        self.assertLess(m2.orden, m1.orden)

        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {
                "action": "editar_modulo",
                "modulo_id": m1.id,
                "titulo": "Módulo Fundamentos",
                "descripcion": "Actualizada",
                "orden": str(m1.orden),
            },
        )
        m1.refresh_from_db()
        self.assertEqual(m1.titulo, "Módulo Fundamentos")

        # Publicar curso dispara asignación automática al empleado objetivo
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "cambiar_estado_curso", "estado": Curso.Estado.PUBLICADO},
        )
        curso.refresh_from_db()
        self.assertEqual(curso.estado, Curso.Estado.PUBLICADO)
        self.assertTrue(
            AsignacionCurso.objects.filter(usuario=self.empleado, curso=curso).exists()
        )

        # Eliminar segundo módulo
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "eliminar_modulo", "modulo_id": m2.id},
        )
        self.assertFalse(Modulo.objects.filter(id=m2.id).exists())

        # Listado filtra por estado y búsqueda
        resp_list = self.client.get(
            reverse("subir_recurso"), {"q": "Logística", "estado": Curso.Estado.PUBLICADO}
        )
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, "Inducción Logística")


class PanelLeccionesPolimorficasTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_lec_panel",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_lec_panel",
            password="Password123!",
            rol=CustomUser.Rol.INSTRUCTOR,
        )
        self.curso = Curso.objects.create(
            titulo="Curso Multimedia Admin",
            estado=Curso.Estado.PUBLICADO,
        )
        self.modulo = Modulo.objects.create(
            curso=self.curso, titulo="Módulo Único", orden=1
        )

    def test_crear_validar_reordenar_y_convertir_lecciones(self):
        self.client.force_login(self.empleado)
        l_tmp = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Previa",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            orden=1,
        )
        self.assertEqual(
            self.client.get(
                reverse("panel_editar_leccion", args=[l_tmp.id])
            ).status_code,
            403,
        )

        self.client.force_login(self.instructor)

        # Error de validación al crear lectura sin contenido
        resp_err = self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {
                "action": "crear_leccion",
                "modulo_id": self.modulo.id,
                "titulo": "Lectura Inválida",
                "tipo": Leccion.Tipo.LECTURA,
                "contenido_texto": "   ",
            },
            follow=True,
        )
        self.assertEqual(resp_err.status_code, 200)
        self.assertFalse(Leccion.objects.filter(titulo="Lectura Inválida").exists())

        # Crear VIDEO, LECTURA y DOCUMENTO PDF (con MEDIA_ROOT temporal)
        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {
                "action": "crear_leccion",
                "modulo_id": self.modulo.id,
                "titulo": "Video Bienvenida",
                "tipo": Leccion.Tipo.VIDEO,
                "video_url": "https://youtu.be/dQw4w9WgXcQ",
                "duracion_minutos": "8",
            },
        )
        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {
                "action": "crear_leccion",
                "modulo_id": self.modulo.id,
                "titulo": "Lectura Conducta",
                "tipo": Leccion.Tipo.LECTURA,
                "contenido_texto": "## Código de Ética\n\n- Respeto mutuo",
                "duracion_minutos": "12",
            },
        )

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                pdf_file = SimpleUploadedFile(
                    "manual_interno.pdf",
                    b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF",
                    content_type="application/pdf",
                )
                self.client.post(
                    reverse("panel_curso_detalle", args=[self.curso.id]),
                    {
                        "action": "crear_leccion",
                        "modulo_id": self.modulo.id,
                        "titulo": "Manual PDF",
                        "tipo": Leccion.Tipo.DOCUMENTO,
                        "archivo_documento": pdf_file,
                        "duracion_minutos": "15",
                    },
                )

                l_video = Leccion.objects.get(titulo="Video Bienvenida")
                l_lectura = Leccion.objects.get(titulo="Lectura Conducta")
                l_doc = Leccion.objects.get(titulo="Manual PDF")
                self.assertEqual(l_doc.tipo, Leccion.Tipo.DOCUMENTO)
                self.assertTrue(l_doc.archivo_documento.name.endswith(".pdf"))

                # Subir orden de Lectura Conducta sobre Video Bienvenida
                self.client.post(
                    reverse("panel_curso_detalle", args=[self.curso.id]),
                    {
                        "action": "mover_leccion",
                        "leccion_id": l_lectura.id,
                        "direccion": "subir",
                    },
                )
                l_lectura.refresh_from_db()
                l_video.refresh_from_db()
                self.assertLess(l_lectura.orden, l_video.orden)

                # Convertir Lectura Conducta a VIDEO desde panel_editar_leccion
                resp_edit = self.client.post(
                    reverse("panel_editar_leccion", args=[l_lectura.id]),
                    {
                        "titulo": "Video Código de Ética",
                        "modulo_id": self.modulo.id,
                        "orden": str(l_lectura.orden),
                        "tipo": Leccion.Tipo.VIDEO,
                        "video_url": "https://vimeo.com/123456789",
                        "duracion_minutos": "10",
                    },
                )
                self.assertRedirects(
                    resp_edit, reverse("panel_editar_leccion", args=[l_lectura.id])
                )
                l_lectura.refresh_from_db()
                self.assertEqual(l_lectura.tipo, Leccion.Tipo.VIDEO)

                # Empleado puede visualizar el video convertido y el PDF en visor
                self.client.force_login(self.empleado)
                resp_vis_v = self.client.get(
                    reverse("courses:leccion_detalle", args=[l_lectura.id])
                )
                self.assertContains(resp_vis_v, "https://player.vimeo.com/video/123456789")
                resp_vis_d = self.client.get(
                    reverse("courses:leccion_detalle", args=[l_doc.id])
                )
                self.assertContains(resp_vis_d, "<iframe")

        # Eliminar lección Previa
        self.client.force_login(self.instructor)
        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {"action": "eliminar_leccion", "leccion_id": l_tmp.id},
        )
        self.assertFalse(Leccion.objects.filter(id=l_tmp.id).exists())
