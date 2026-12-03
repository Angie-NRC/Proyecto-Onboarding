from datetime import timedelta

from django.test import TestCase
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
