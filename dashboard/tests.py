from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, Pregunta
from users.models import CustomUser


class DashboardViewsTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="colab_dash",
            first_name="Camila",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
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

        # Marcar progreso y aprobar intento -> aparece en Mi Progreso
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

    def test_alerta_vencido_y_permisos_admin_en_dashboard(self):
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

        # Empleado no puede entrar a stubs de administración
        self.assertEqual(self.client.get(reverse("reportes_admin")).status_code, 403)
        self.assertEqual(self.client.get(reverse("gestion_usuarios")).status_code, 403)

        # Admin sí puede entrar (redirige a /admin/ por ahora)
        self.client.force_login(self.admin)
        resp_admin = self.client.get(reverse("reportes_admin"))
        self.assertRedirects(resp_admin, "/admin/", fetch_redirect_response=False)
