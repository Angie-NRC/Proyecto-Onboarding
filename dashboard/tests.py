from datetime import timedelta
import json
import secrets
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, OpcionRespuesta, Pregunta
from quizzes.services.evaluacion import obtener_estado_examen_usuario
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
            rol=CustomUser.Rol.RRHH,
        )
        self.admin = CustomUser.objects.create_user(
            username="admin_dash",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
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

    def test_usuarios_muestra_perfiles_sin_unidad_o_pais(self):
        sin_unidad = CustomUser.objects.create_user(
            username="sin_unidad", password="Password123!", pais=self.pais
        )
        self.curso_obl.unidades_objetivo.add(self.unidad)
        self.client.force_login(self.admin)
        url = reverse("gestion_usuarios")
        self.assertContains(self.client.get(url), "Ver y corregir")

        resp = self.client.get(url, {"incompletos": "1"})
        listados = list(resp.context["usuarios_page"])
        self.assertIn(sin_unidad, listados)
        self.assertNotIn(self.empleado, listados)

        # Al completar la unidad sale de la lista y recibe el curso de su área.
        self.client.post(
            url,
            {
                "action": "actualizar_usuario",
                "usuario_id": sin_unidad.id,
                "rol": sin_unidad.rol,
                "unidad": self.unidad.id,
                "pais": self.pais.id,
                "is_active": "on",
            },
        )
        resp = self.client.get(url, {"incompletos": "1"})
        self.assertNotIn(sin_unidad, list(resp.context["usuarios_page"]))
        self.assertTrue(
            AsignacionCurso.objects.filter(
                usuario=sin_unidad, curso=self.curso_obl
            ).exists()
        )

    def test_reportes_cuenta_vencidos_de_quien_no_ha_entrado(self):
        ayer = timezone.localdate() - timedelta(days=1)
        vencida = AsignacionCurso.objects.create(
            usuario=self.empleado, curso=self.curso_obl, fecha_limite=ayer
        )
        completada = AsignacionCurso.objects.create(
            usuario=self.instructor,
            curso=self.curso_obl,
            fecha_limite=ayer,
            estado=AsignacionCurso.Estado.COMPLETADO,
        )
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("reportes_admin"))
        self.assertEqual(resp.context["vencidas_count"], 1)
        vencida.refresh_from_db()
        completada.refresh_from_db()
        self.assertEqual(vencida.estado, AsignacionCurso.Estado.VENCIDO)
        self.assertEqual(completada.estado, AsignacionCurso.Estado.COMPLETADO)

    def test_dashboard_y_mi_progreso_requieren_login_y_muestran_datos_reales(self):
        resp_anon = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            resp_anon, f"{reverse('users:login')}?next={reverse('dashboard')}"
        )

        self.client.force_login(self.empleado)
        resp_dash = self.client.get(reverse("dashboard"))
        self.assertEqual(resp_dash.status_code, 200)
        self.assertContains(resp_dash, "Inducción Seguridad")
        # El examen solo aparece como pendiente al completar las lecciones
        self.assertNotContains(resp_dash, "Examen Seg")

        ProgresoLeccion.objects.create(
            usuario=self.empleado, leccion=self.leccion, completado=True
        )
        resp_dash = self.client.get(reverse("dashboard"))
        self.assertContains(resp_dash, "Examen Seg")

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

    def test_reportes_desplegables_y_filtros_detalle_asignaciones(self):
        curso_opt = Curso.objects.create(
            titulo="Excel Intermedio",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=False,
        )
        emp_sin_unidad = CustomUser.objects.create_user(
            username="carlos.sinunidad",
            first_name="Carlos",
            last_name="Mora",
            email="carlos@nrc.no",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        hoy = timezone.localdate()

        # Asignación obligatoria vencida (empleado con unidad ICT)
        AsignacionCurso.objects.update_or_create(
            usuario=self.empleado,
            curso=self.curso_obl,
            defaults={
                "fecha_limite": hoy - timedelta(days=2),
                "estado": AsignacionCurso.Estado.VENCIDO,
            },
        )
        # Asignación optativa por vencer (empleado sin unidad)
        AsignacionCurso.objects.create(
            usuario=emp_sin_unidad,
            curso=curso_opt,
            fecha_limite=hoy + timedelta(days=3),
            estado=AsignacionCurso.Estado.EN_PROCESO,
        )
        # Asignación obligatoria completada (empleado sin unidad)
        AsignacionCurso.objects.update_or_create(
            usuario=emp_sin_unidad,
            curso=self.curso_obl,
            defaults={
                "fecha_limite": hoy + timedelta(days=20),
                "estado": AsignacionCurso.Estado.COMPLETADO,
            },
        )

        self.client.force_login(self.admin)

        # Desplegables colapsados por defecto y sin formulario de filtros superior
        resp_base = self.client.get(reverse("reportes_admin"))
        self.assertEqual(resp_base.status_code, 200)
        html_base = resp_base.content.decode("utf-8")
        self.assertNotIn('<!-- Filtros -->', html_base)
        self.assertIn('<details id="panelCumplimientoUnidad"', html_base)
        self.assertIn('<details id="panelRendimientoCurso"', html_base)
        self.assertNotIn('<details id="panelCumplimientoUnidad" open', html_base)
        self.assertNotIn('<details id="panelRendimientoCurso" open', html_base)

        # Filtro pais_asig
        resp_pais = self.client.get(reverse("reportes_admin"), {"pais_asig": self.pais.id})
        self.assertEqual(resp_pais.context["total_asignaciones_detalle"], 1)
        self.assertEqual(resp_pais.context["asignaciones_detalle"][0].usuario, self.empleado)
        resp_sin_pais = self.client.get(reverse("reportes_admin"), {"pais_asig": "sin_pais"})
        self.assertEqual(resp_sin_pais.context["total_asignaciones_detalle"], 2)

        # Filtro q_asig por colaborador
        resp_q = self.client.get(reverse("reportes_admin"), {"q_asig": "carlos"})
        self.assertEqual(resp_q.status_code, 200)
        self.assertEqual(resp_q.context["total_asignaciones_detalle"], 2)

        # Filtro curso_asig específico
        resp_c = self.client.get(reverse("reportes_admin"), {"curso_asig": curso_opt.id})
        self.assertEqual(resp_c.context["total_asignaciones_detalle"], 1)
        self.assertEqual(resp_c.context["asignaciones_detalle"][0].usuario, emp_sin_unidad)

        # Filtro unidad_asig="sin_unidad"
        resp_u = self.client.get(reverse("reportes_admin"), {"unidad_asig": "sin_unidad"})
        self.assertEqual(resp_u.context["total_asignaciones_detalle"], 2)

        # Filtro tipo_asig
        resp_opt = self.client.get(reverse("reportes_admin"), {"tipo_asig": "optativos"})
        self.assertEqual(resp_opt.context["total_asignaciones_detalle"], 1)
        resp_obl = self.client.get(reverse("reportes_admin"), {"tipo_asig": "obligatorios"})
        self.assertEqual(resp_obl.context["total_asignaciones_detalle"], 2)

        # Filtro plazo_asig
        resp_pv = self.client.get(reverse("reportes_admin"), {"plazo_asig": "por_vencer"})
        self.assertEqual(resp_pv.context["total_asignaciones_detalle"], 1)
        self.assertEqual(resp_pv.context["asignaciones_detalle"][0].curso, curso_opt)
        resp_venc = self.client.get(reverse("reportes_admin"), {"plazo_asig": "vencidos"})
        self.assertEqual(resp_venc.context["total_asignaciones_detalle"], 1)
        self.assertEqual(resp_venc.context["asignaciones_detalle"][0].usuario, self.empleado)

        # Filtro estado_asig
        resp_comp = self.client.get(
            reverse("reportes_admin"), {"estado_asig": AsignacionCurso.Estado.COMPLETADO}
        )
        self.assertEqual(resp_comp.context["total_asignaciones_detalle"], 1)

        # Exportación CSV filtrada
        resp_csv = self.client.get(
            reverse("reportes_admin"),
            {"export": "csv", "scope": "detalle", "q_asig": "carlos", "tipo_asig": "optativos"},
        )
        self.assertEqual(resp_csv.status_code, 200)
        csv_txt = resp_csv.content.decode("utf-8")
        self.assertIn("carlos.sinunidad", csv_txt)
        self.assertIn("Excel Intermedio", csv_txt)
        self.assertNotIn("colab_dash", csv_txt)

    def test_gestion_usuarios_y_equivalencias_azure(self):
        self.instructor.rol = CustomUser.Rol.SUPERVISOR
        self.instructor.save()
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
                "rol": CustomUser.Rol.RRHH,
                "cargo": "Líder Logístico",
                "unidad": self.unidad.id,
                "pais": self.pais.id,
                "is_active": "on",
            },
        )
        nuevo.refresh_from_db()
        self.assertEqual(nuevo.rol, CustomUser.Rol.RRHH)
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
            rol=CustomUser.Rol.RRHH,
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

    def test_pagina_separada_crear_curso_validacion_y_listado_sin_form_inline(self):
        Curso.objects.create(
            titulo="Curso Obligatorio Filtro",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        Curso.objects.create(
            titulo="Curso Optativo Filtro",
            estado=Curso.Estado.BORRADOR,
            es_obligatorio=False,
        )

        # Empleado bloqueado en la nueva ruta
        self.client.force_login(self.empleado)
        self.assertEqual(
            self.client.get(reverse("panel_crear_curso")).status_code, 403
        )

        # Instructor ve gestión sin formulario inline de creación y con enlace dedicado
        self.client.force_login(self.instructor)
        resp_gestion = self.client.get(reverse("subir_recurso"))
        self.assertEqual(resp_gestion.status_code, 200)
        self.assertContains(resp_gestion, reverse("panel_crear_curso"))
        self.assertNotContains(
            resp_gestion, '<input type="hidden" name="action" value="crear_curso"'
        )

        # Filtro por tipo: obligatorios / optativos
        resp_obl = self.client.get(reverse("subir_recurso"), {"tipo": "obligatorios"})
        self.assertContains(resp_obl, "Curso Obligatorio Filtro")
        self.assertNotContains(resp_obl, "Curso Optativo Filtro")

        resp_opt = self.client.get(reverse("subir_recurso"), {"tipo": "optativos"})
        self.assertContains(resp_opt, "Curso Optativo Filtro")
        self.assertNotContains(resp_opt, "Curso Obligatorio Filtro")

        # GET de la página de creación
        resp_get = self.client.get(reverse("panel_crear_curso"))
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Crear Nuevo Curso")

        # POST con título vacío preserva datos y muestra error
        resp_err = self.client.post(
            reverse("panel_crear_curso"),
            {
                "titulo": "   ",
                "descripcion": "Descripción conservada",
                "tiempo_estimado_minutos": "45",
                "estado": Curso.Estado.PUBLICADO,
                "es_obligatorio": "on",
                "unidades_objetivo": [str(self.unidad.id)],
            },
        )
        self.assertEqual(resp_err.status_code, 200)
        self.assertFalse(
            Curso.objects.filter(descripcion="Descripción conservada").exists()
        )
        self.assertContains(resp_err, "El título del curso es obligatorio.")
        self.assertContains(resp_err, "Descripción conservada")

        # POST válido crea curso con audiencia y redirige a su editor de estructura
        resp_ok = self.client.post(
            reverse("panel_crear_curso"),
            {
                "titulo": "Seguridad en Terreno",
                "descripcion": "Protocolo operativo",
                "tiempo_estimado_minutos": "60",
                "estado": Curso.Estado.BORRADOR,
                "es_obligatorio": "on",
                "unidades_objetivo": [str(self.unidad.id)],
                "paises_objetivo": [str(self.pais.id)],
            },
        )
        curso_nuevo = Curso.objects.get(titulo="Seguridad en Terreno")
        self.assertRedirects(
            resp_ok, reverse("panel_curso_detalle", args=[curso_nuevo.id])
        )
        self.assertEqual(curso_nuevo.tiempo_estimado_minutos, 60)
        self.assertTrue(curso_nuevo.es_obligatorio)
        self.assertIn(self.unidad, curso_nuevo.unidades_objetivo.all())
        self.assertIn(self.pais, curso_nuevo.paises_objetivo.all())

    def test_portada_preview_limpiar_y_acordeon_modulos_exclusivo(self):
        self.client.force_login(self.instructor)
        gif_1x1 = (
            b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
            b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00"
            b"\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        )

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                portada_file = SimpleUploadedFile(
                    "portada_test.gif", gif_1x1, content_type="image/gif"
                )
                resp_crear = self.client.post(
                    reverse("panel_crear_curso"),
                    {
                        "titulo": "Curso Con Portada",
                        "descripcion": "Desc portada",
                        "tiempo_estimado_minutos": "20",
                        "estado": Curso.Estado.BORRADOR,
                        "portada": portada_file,
                    },
                )
                curso = Curso.objects.get(titulo="Curso Con Portada")
                self.assertRedirects(
                    resp_crear, reverse("panel_curso_detalle", args=[curso.id])
                )
                self.assertTrue(bool(curso.portada))

                resp_det = self.client.get(
                    reverse("panel_curso_detalle", args=[curso.id])
                )
                self.assertEqual(resp_det.status_code, 200)
                self.assertContains(resp_det, 'id="portadaPreviewImg"')
                self.assertContains(resp_det, curso.portada.url)
                self.assertContains(resp_det, 'name="limpiar_portada"')

                self.client.post(
                    reverse("panel_curso_detalle", args=[curso.id]),
                    {
                        "action": "actualizar_curso",
                        "titulo": curso.titulo,
                        "descripcion": curso.descripcion,
                        "tiempo_estimado_minutos": "20",
                        "estado": Curso.Estado.BORRADOR,
                        "limpiar_portada": "on",
                    },
                )
                curso.refresh_from_db()
                self.assertFalse(bool(curso.portada))

        # Crear dos módulos y verificar redirect con ?modulo=<id> y acordeón exclusivo
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Mod Uno"},
        )
        m1 = Modulo.objects.get(curso=curso, titulo="Mod Uno")

        resp_m2 = self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Mod Dos"},
        )
        m2 = Modulo.objects.get(curso=curso, titulo="Mod Dos")
        url_det = reverse("panel_curso_detalle", args=[curso.id])
        self.assertRedirects(resp_m2, f"{url_det}?modulo={m2.id}")

        # Sin ?modulo= ambos módulos aparecen colapsados
        resp_cerrados = self.client.get(url_det)
        self.assertEqual(resp_cerrados.status_code, 200)
        html_cerrados = resp_cerrados.content.decode("utf-8")
        self.assertNotIn('data-abierto="true"', html_cerrados)
        self.assertIn(f'aria-controls="modulo-body-{m1.id}"', html_cerrados)
        self.assertIn(f'aria-controls="modulo-body-{m2.id}"', html_cerrados)

        # Con ?modulo=<m2.id> solo m2 aparece desplegado y m1 permanece colapsado
        resp_abierto = self.client.get(url_det, {"modulo": m2.id})
        self.assertEqual(resp_abierto.status_code, 200)
        html_abierto = resp_abierto.content.decode("utf-8")
        self.assertIn(f'id="modulo-card-{m2.id}"', html_abierto)
        self.assertEqual(html_abierto.count('data-abierto="true"'), 1)
        self.assertEqual(html_abierto.count('data-abierto="false"'), 1)
        self.assertIn(
            f'aria-expanded="true"\n                  aria-controls="modulo-body-{m2.id}"',
            html_abierto,
        )
        self.assertIn(
            f'aria-expanded="false"\n                  aria-controls="modulo-body-{m1.id}"',
            html_abierto,
        )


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
            rol=CustomUser.Rol.RRHH,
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


class SupervisorEquipoTests(TestCase):
    def setUp(self):
        Rol = CustomUser.Rol
        self.rrhh = CustomUser.objects.create_user(username="rrhh", rol=Rol.RRHH)
        self.sup = CustomUser.objects.create_user(username="sup", rol=Rol.SUPERVISOR)
        self.sup2 = CustomUser.objects.create_user(username="sup2", rol=Rol.SUPERVISOR)
        self.emp = CustomUser.objects.create_user(
            username="a_cargo", first_name="Marta", supervisor=self.sup
        )
        self.ajeno = CustomUser.objects.create_user(
            username="ajeno", first_name="Pedro", supervisor=self.sup2
        )
        self.curso = Curso.objects.create(
            titulo="Curso Equipo", estado=Curso.Estado.PUBLICADO
        )
        self.borrador = Curso.objects.create(titulo="Curso Borrador")
        modulo = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        self.l1, self.l2 = (
            Leccion.objects.create(
                modulo=modulo, titulo=f"L{n}", tipo=Leccion.Tipo.DOCUMENTO, orden=n
            )
            for n in (1, 2)
        )
        AsignacionCurso.objects.create(
            usuario=self.emp,
            curso=self.curso,
            fecha_limite=timezone.localdate() - timedelta(days=1),
        )
        ProgresoLeccion.objects.create(usuario=self.emp, leccion=self.l1, completado=True)

    def test_supervisor_ve_solo_a_sus_empleados(self):
        self.client.force_login(self.sup)
        resp = self.client.get(reverse("mi_equipo"))
        self.assertContains(resp, "Marta")
        self.assertContains(resp, "1/2 (50%)")
        self.assertContains(resp, "Vencido")
        self.assertNotContains(resp, "Pedro")
        self.client.force_login(self.emp)
        self.assertEqual(self.client.get(reverse("mi_equipo")).status_code, 403)

    def test_supervisor_toma_cursos_como_empleado(self):
        self.assertFalse(self.sup.es_rrhh)
        self.client.force_login(self.sup)
        inicio = self.client.get(reverse("dashboard"))
        self.assertContains(inicio, reverse("mi_equipo"))
        self.assertNotContains(inicio, reverse("reportes_admin"))
        self.assertEqual(
            self.client.get(
                reverse("courses:curso_detalle", args=[self.borrador.id])
            ).status_code,
            403,
        )
        completar = reverse("courses:completar_leccion", args=[self.l1.id])
        self.client.post(completar)
        progreso = ProgresoLeccion.objects.filter(usuario=self.sup, completado=True)
        self.assertFalse(progreso.exists())
        AsignacionCurso.objects.create(usuario=self.sup, curso=self.curso)
        self.client.post(completar)
        self.assertTrue(progreso.exists())

    def _guardar(self, persona, supervisor, rol=None):
        self.client.post(
            reverse("gestion_usuarios"),
            {
                "action": "actualizar_usuario",
                "usuario_id": persona.id,
                "rol": rol or persona.rol,
                "supervisor": supervisor,
                "is_active": "on",
            },
        )
        persona.refresh_from_db()

    def test_rrhh_asigna_supervisor(self):
        self.client.force_login(self.rrhh)
        # Guardar sin cambiar el supervisor no lo vuelve manual
        self._guardar(self.emp, self.sup.id)
        self.assertEqual((self.emp.supervisor, self.emp.supervisor_manual), (self.sup, False))
        self._guardar(self.emp, self.sup2.id)
        self.assertEqual((self.emp.supervisor, self.emp.supervisor_manual), (self.sup2, True))
        self._guardar(self.emp, "")
        self.assertEqual((self.emp.supervisor, self.emp.supervisor_manual), (None, False))
        # Ni un empleado ni la propia persona son supervisores válidos
        self._guardar(self.emp, self.ajeno.id)
        self.assertIsNone(self.emp.supervisor)
        self._guardar(self.sup, self.sup.id)
        self.assertIsNone(self.sup.supervisor)


class PanelExamenesPreguntasTests(TestCase):
    def setUp(self):
        self.empleado = CustomUser.objects.create_user(
            username="emp_quiz_panel",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_quiz_panel",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
        )
        self.curso = Curso.objects.create(
            titulo="Curso Evaluación Admin",
            estado=Curso.Estado.BORRADOR,
        )
        self.modulo = Modulo.objects.create(
            curso=self.curso, titulo="Módulo Único", orden=1
        )
        self.leccion = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Lectura Base",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Contenido de estudio",
            orden=1,
        )

    def test_crear_editar_reordenar_y_aprobar_examen_creado_en_panel(self):
        self.client.force_login(self.instructor)

        # Crear examen del módulo y examen final del curso
        resp_m = self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {
                "action": "crear_examen",
                "modulo_id": self.modulo.id,
                "titulo": "Quiz del Módulo",
                "puntaje_minimo_aprobacion": "80",
                "max_intentos": "3",
                "tiempo_limite_minutos": "15",
            },
        )
        examen_mod = Examen.objects.get(modulo=self.modulo, titulo="Quiz del Módulo")
        self.assertRedirects(
            resp_m, reverse("panel_editar_examen", args=[examen_mod.id])
        )

        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {
                "action": "crear_examen",
                "modulo_id": "",
                "titulo": "Examen Final Curso",
                "puntaje_minimo_aprobacion": "70",
                "max_intentos": "2",
            },
        )
        examen_final = Examen.objects.get(curso=self.curso, titulo="Examen Final Curso")

        # Empleado recibe 403 en el editor administrativo
        self.client.force_login(self.empleado)
        self.assertEqual(
            self.client.get(
                reverse("panel_editar_examen", args=[examen_mod.id])
            ).status_code,
            403,
        )

        # Instructor agrega preguntas de los 3 tipos
        self.client.force_login(self.instructor)
        self.client.post(
            reverse("panel_editar_examen", args=[examen_mod.id]),
            {
                "action": "agregar_pregunta",
                "texto": "¿Cuál es la clave segura?",
                "tipo": Pregunta.Tipo.OPCION_UNICA,
                "puntos": "2",
                "opcion_texto_1": "123456",
                "opcion_texto_2": "Frase larga con MFA",
                "opcion_correcta": ["2"],
            },
        )
        self.client.post(
            reverse("panel_editar_examen", args=[examen_mod.id]),
            {
                "action": "agregar_pregunta",
                "texto": "Selecciona buenas prácticas",
                "tipo": Pregunta.Tipo.OPCION_MULTIPLE,
                "puntos": "2",
                "opcion_texto_1": "Bloquear pantalla",
                "opcion_texto_2": "Compartir clave",
                "opcion_texto_3": "Reportar phishing",
                "opcion_correcta": ["1", "3"],
            },
        )
        self.client.post(
            reverse("panel_editar_examen", args=[examen_mod.id]),
            {
                "action": "agregar_pregunta",
                "texto": "Nunca se comparte una contraseña",
                "tipo": Pregunta.Tipo.VERDADERO_FALSO,
                "puntos": "1",
                "respuesta_vf": "V",
            },
        )

        p1 = Pregunta.objects.get(examen=examen_mod, texto="¿Cuál es la clave segura?")
        p2 = Pregunta.objects.get(examen=examen_mod, texto="Selecciona buenas prácticas")
        p3 = Pregunta.objects.get(
            examen=examen_mod, texto="Nunca se comparte una contraseña"
        )
        self.assertEqual(p1.opciones.count(), 2)
        self.assertEqual(p2.opciones.filter(es_correcta=True).count(), 2)
        self.assertEqual(p3.opciones.get(es_correcta=True).texto, "Verdadero")

        # Editar p1 conservando los IDs de opciones existentes y actualizar config
        ids_orig = list(p1.opciones.order_by("id").values_list("id", flat=True))
        self.client.post(
            reverse("panel_editar_examen", args=[examen_mod.id]),
            {
                "action": "editar_pregunta",
                "pregunta_id": p1.id,
                "texto": "¿Cuál es la contraseña más robusta?",
                "tipo": Pregunta.Tipo.OPCION_UNICA,
                "puntos": "2",
                "orden": str(p1.orden),
                "opcion_texto_1": "Clave simple",
                "opcion_texto_2": "Frase larga con MFA",
                "opcion_correcta": ["2"],
            },
        )
        ids_nuevos = list(p1.opciones.order_by("id").values_list("id", flat=True))
        self.assertEqual(ids_orig, ids_nuevos)

        # Reordenar p3 hacia arriba
        self.client.post(
            reverse("panel_editar_examen", args=[examen_mod.id]),
            {"action": "mover_pregunta", "pregunta_id": p3.id, "direccion": "subir"},
        )
        p2.refresh_from_db()
        p3.refresh_from_db()
        self.assertLess(p3.orden, p2.orden)

        # Eliminar examen final sobrante
        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {"action": "eliminar_examen", "examen_id": examen_final.id},
        )
        self.assertFalse(Examen.objects.filter(id=examen_final.id).exists())

        # Publicar curso y hacer que el empleado presente y apruebe el examen
        self.client.post(
            reverse("panel_curso_detalle", args=[self.curso.id]),
            {"action": "cambiar_estado_curso", "estado": Curso.Estado.PUBLICADO},
        )

        # Para presentar el examen hay que estar inscrito y completar las lecciones
        AsignacionCurso.objects.create(usuario=self.empleado, curso=self.curso)
        ProgresoLeccion.objects.create(
            usuario=self.empleado, leccion=self.leccion, completado=True
        )
        self.client.force_login(self.empleado)
        resp_get = self.client.get(
            reverse("quizzes:presentar_examen", args=[examen_mod.id])
        )
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "¿Cuál es la contraseña más robusta?")

        opt_p1_ok = p1.opciones.get(es_correcta=True).id
        opt_p2_ok = [str(o.id) for o in p2.opciones.filter(es_correcta=True)]
        opt_p3_ok = p3.opciones.get(es_correcta=True).id

        resp_submit = self.client.post(
            reverse("quizzes:presentar_examen", args=[examen_mod.id]),
            {
                f"pregunta_{p1.id}": str(opt_p1_ok),
                f"pregunta_{p2.id}": opt_p2_ok,
                f"pregunta_{p3.id}": str(opt_p3_ok),
            },
        )
        intento = IntentoExamen.objects.get(usuario=self.empleado, examen=examen_mod)
        self.assertRedirects(
            resp_submit, reverse("quizzes:resultado_intento", args=[intento.id])
        )
        self.assertTrue(intento.aprobado)
        self.assertEqual(intento.puntaje_obtenido, 100)

    def test_guardar_pregunta_sin_respuesta_correcta_conserva_datos_y_alerta(self):
        examen = Examen.objects.create(modulo=self.modulo, titulo="Quiz Validación")
        self.client.force_login(self.instructor)

        resp = self.client.post(
            reverse("panel_editar_examen", args=[examen.id]),
            {
                "action": "agregar_pregunta",
                "texto": "¿Qué color identifica la alerta crítica?",
                "tipo": Pregunta.Tipo.OPCION_UNICA,
                "puntos": "2",
                "opcion_texto_1": "Rojo institucional",
                "opcion_texto_2": "Azul claro",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(examen.preguntas.count(), 0)
        self.assertContains(resp, "¿Qué color identifica la alerta crítica?")
        self.assertContains(resp, "Rojo institucional")
        self.assertContains(resp, "Azul claro")
        self.assertContains(
            resp, "Debes seleccionar la respuesta correcta antes de guardar la pregunta."
        )


class GestionManualAsignacionesTests(TestCase):
    def setUp(self):
        self.unidad = Unidad.objects.create(nombre="Logística")
        self.empleado = CustomUser.objects.create_user(
            username="emp_asig",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
        )
        self.emp_unidad_2 = CustomUser.objects.create_user(
            username="emp_asig_2",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_asig",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
        )
        self.curso = Curso.objects.create(
            titulo="Curso Seguridad Manual",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=False,
        )
        self.modulo = Modulo.objects.create(curso=self.curso, titulo="M1", orden=1)
        self.leccion = Leccion.objects.create(
            modulo=self.modulo,
            titulo="L1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            orden=1,
        )
        self.examen = Examen.objects.create(
            modulo=self.modulo,
            titulo="Quiz Limitado",
            max_intentos=1,
            puntaje_minimo_aprobacion=70,
        )
        Pregunta.objects.create(examen=self.examen, texto="P1", orden=1)

    def test_asignar_manual_prorrogar_liberar_intentos_y_reiniciar(self):
        # Empleado bloqueado en POST administrativo
        self.client.force_login(self.empleado)
        resp_403 = self.client.post(
            reverse("reportes_admin"),
            {"action": "asignar_manual", "curso_id": self.curso.id, "usuario_id": self.empleado.id},
        )
        self.assertEqual(resp_403.status_code, 403)

        self.client.force_login(self.instructor)

        # Asignación manual individual con fecha vencida
        ayer = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.client.post(
            reverse("reportes_admin"),
            {
                "action": "asignar_manual",
                "curso_id": self.curso.id,
                "usuario_id": self.empleado.id,
                "fecha_limite": ayer,
            },
        )
        asign = AsignacionCurso.objects.get(usuario=self.empleado, curso=self.curso)
        self.assertEqual(asign.estado, AsignacionCurso.Estado.VENCIDO)

        # Prórroga reactiva la asignación a PENDIENTE o EN_PROCESO
        ProgresoLeccion.objects.create(
            usuario=self.empleado, leccion=self.leccion, completado=True
        )
        futuro = (timezone.localdate() + timedelta(days=10)).isoformat()
        self.client.post(
            reverse("reportes_admin"),
            {
                "action": "actualizar_fecha_limite",
                "asignacion_id": asign.id,
                "fecha_limite": futuro,
            },
        )
        asign.refresh_from_db()
        self.assertEqual(asign.estado, AsignacionCurso.Estado.EN_PROCESO)

        # Agotar intentos con 1 intento reprobado y luego liberar
        IntentoExamen.objects.create(
            usuario=self.empleado,
            examen=self.examen,
            numero_intento=1,
            puntaje_obtenido=20,
            aprobado=False,
            fecha_finalizacion=timezone.now(),
        )
        self.assertFalse(obtener_estado_examen_usuario(self.empleado, self.examen)["puede_iniciar"])

        self.client.post(
            reverse("reportes_admin"),
            {"action": "liberar_intentos", "asignacion_id": asign.id},
        )
        self.assertTrue(obtener_estado_examen_usuario(self.empleado, self.examen)["puede_iniciar"])

        # Reiniciar asignación limpia progreso e intentos dejando PENDIENTE
        IntentoExamen.objects.create(
            usuario=self.empleado,
            examen=self.examen,
            numero_intento=1,
            puntaje_obtenido=100,
            aprobado=True,
            fecha_finalizacion=timezone.now(),
        )
        self.client.post(
            reverse("reportes_admin"),
            {"action": "reiniciar_asignacion", "asignacion_id": asign.id},
        )
        asign.refresh_from_db()
        self.assertEqual(asign.estado, AsignacionCurso.Estado.PENDIENTE)
        self.assertFalse(
            ProgresoLeccion.objects.filter(usuario=self.empleado, leccion=self.leccion).exists()
        )
        self.assertFalse(
            IntentoExamen.objects.filter(usuario=self.empleado, examen=self.examen).exists()
        )

        # Asignación por unidad asigna a todos los activos de la unidad
        self.client.post(
            reverse("reportes_admin"),
            {
                "action": "asignar_manual",
                "curso_id": self.curso.id,
                "unidad_id": self.unidad.id,
                "fecha_limite": futuro,
            },
        )
        self.assertTrue(
            AsignacionCurso.objects.filter(
                usuario=self.emp_unidad_2, curso=self.curso
            ).exists()
        )


class CourseBuilderDuplicadoYReordenamientoTests(TestCase):
    def setUp(self):
        self.unidad = Unidad.objects.create(nombre="Programas")
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.empleado = CustomUser.objects.create_user(
            username="emp_builder",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_builder",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
        )
        self.curso = Curso.objects.create(
            titulo="Ruta Completa",
            descripcion="Descripción original",
            es_obligatorio=True,
            tiempo_estimado_minutos=50,
            estado=Curso.Estado.PUBLICADO,
        )
        self.curso.unidades_objetivo.add(self.unidad)
        self.curso.paises_objetivo.add(self.pais)

        self.m1 = Modulo.objects.create(curso=self.curso, titulo="Módulo A", orden=1)
        self.m2 = Modulo.objects.create(curso=self.curso, titulo="Módulo B", orden=2)

        self.l1 = Leccion.objects.create(
            modulo=self.m1,
            titulo="Lección 1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto 1",
            orden=1,
        )
        self.l2 = Leccion.objects.create(
            modulo=self.m1,
            titulo="Lección 2",
            tipo=Leccion.Tipo.VIDEO,
            video_url="https://youtu.be/dQw4w9WgXcQ",
            orden=2,
        )

        self.ex_mod = Examen.objects.create(modulo=self.m1, titulo="Quiz M1")
        p_mod = Pregunta.objects.create(examen=self.ex_mod, texto="¿OK?", orden=1)
        OpcionRespuesta.objects.create(pregunta=p_mod, texto="Sí", es_correcta=True)
        OpcionRespuesta.objects.create(pregunta=p_mod, texto="No", es_correcta=False)

        self.ex_final = Examen.objects.create(curso=self.curso, titulo="Examen Final")
        p_fin = Pregunta.objects.create(examen=self.ex_final, texto="¿Final?", orden=1)
        OpcionRespuesta.objects.create(pregunta=p_fin, texto="Sí", es_correcta=True)
        OpcionRespuesta.objects.create(pregunta=p_fin, texto="No", es_correcta=False)

        AsignacionCurso.objects.create(usuario=self.empleado, curso=self.curso)

    def test_duplicar_curso_modulo_leccion_y_reordenar_json(self):
        # Empleado bloqueado en endpoint de reordenamiento
        self.client.force_login(self.empleado)
        resp_403 = self.client.post(
            reverse("panel_reordenar_estructura", args=[self.curso.id]),
            data=json.dumps({"tipo": "modulos", "ids": [self.m2.id, self.m1.id]}),
            content_type="application/json",
        )
        self.assertEqual(resp_403.status_code, 403)

        self.client.force_login(self.instructor)

        # Reordenar módulos y lecciones vía JSON
        resp_mod = self.client.post(
            reverse("panel_reordenar_estructura", args=[self.curso.id]),
            data=json.dumps({"tipo": "modulos", "ids": [self.m2.id, self.m1.id]}),
            content_type="application/json",
        )
        self.assertEqual(resp_mod.status_code, 200)
        self.assertEqual(resp_mod.json()["orden"], [self.m2.id, self.m1.id])
        self.m1.refresh_from_db()
        self.m2.refresh_from_db()
        self.assertEqual((self.m2.orden, self.m1.orden), (1, 2))

        resp_lec = self.client.post(
            reverse("panel_reordenar_estructura", args=[self.curso.id]),
            data=json.dumps(
                {
                    "tipo": "lecciones",
                    "modulo_id": self.m1.id,
                    "ids": [self.l2.id, self.l1.id],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp_lec.status_code, 200)
        self.l1.refresh_from_db()
        self.l2.refresh_from_db()
        self.assertEqual((self.l2.orden, self.l1.orden), (1, 2))

        # ID ajeno devuelve 400
        resp_bad = self.client.post(
            reverse("panel_reordenar_estructura", args=[self.curso.id]),
            data=json.dumps({"tipo": "modulos", "ids": [999999]}),
            content_type="application/json",
        )
        self.assertEqual(resp_bad.status_code, 400)

        # Duplicar curso completo en borrador sin copiar asignaciones
        resp_dup = self.client.post(
            reverse("subir_recurso"),
            {"action": "duplicar_curso", "curso_id": self.curso.id},
        )
        copia = Curso.objects.get(titulo="Ruta Completa (Copia)")
        self.assertRedirects(
            resp_dup, reverse("panel_curso_detalle", args=[copia.id])
        )
        self.assertEqual(copia.estado, Curso.Estado.BORRADOR)
        self.assertEqual(copia.modulos.count(), 2)
        self.assertEqual(Leccion.objects.filter(modulo__curso=copia).count(), 2)
        self.assertEqual(copia.examenes.count(), 1)
        self.assertEqual(
            Examen.objects.filter(modulo__curso=copia).count(), 1
        )
        self.assertEqual(
            OpcionRespuesta.objects.filter(pregunta__examen__modulo__curso=copia).count(),
            2,
        )
        self.assertEqual(AsignacionCurso.objects.filter(curso=copia).count(), 0)

        # Duplicar módulo y lección dentro de la copia
        mod_copia = copia.modulos.get(titulo="Módulo A")
        self.client.post(
            reverse("panel_curso_detalle", args=[copia.id]),
            {"action": "duplicar_modulo", "modulo_id": mod_copia.id},
        )
        self.assertTrue(
            copia.modulos.filter(titulo="Módulo A (Copia)").exists()
        )
        lec_copia = mod_copia.lecciones.first()
        self.client.post(
            reverse("panel_curso_detalle", args=[copia.id]),
            {"action": "duplicar_leccion", "leccion_id": lec_copia.id},
        )
        self.assertEqual(mod_copia.lecciones.count(), 3)


class ViajeCompletoEmpleadoE2ETests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="Sistemas e ICT")
        MapeoUnidadAzure.objects.create(texto_azure="ICT", unidad=self.unidad)
        MapeoPaisAzure.objects.create(texto_azure="Colombia", pais=self.pais)

        self.curso = Curso.objects.create(
            titulo="Inducción Integral Corporativa",
            descripcion="Ruta obligatoria completa",
            es_obligatorio=True,
            tiempo_estimado_minutos=45,
            estado=Curso.Estado.PUBLICADO,
        )
        self.curso.unidades_objetivo.add(self.unidad)
        self.curso.paises_objetivo.add(self.pais)

        self.mod1 = Modulo.objects.create(curso=self.curso, titulo="Módulo 1 Base", orden=1)
        self.mod2 = Modulo.objects.create(curso=self.curso, titulo="Módulo 2 Cierre", orden=2)

        self.lec_video = Leccion.objects.create(
            modulo=self.mod1,
            titulo="Video Bienvenida",
            tipo=Leccion.Tipo.VIDEO,
            video_url="https://youtu.be/dQw4w9WgXcQ",
            duracion_minutos=10,
            orden=1,
        )
        self.lec_lectura = Leccion.objects.create(
            modulo=self.mod1,
            titulo="Lectura Código Ético",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="### Principios\n\n- Integridad",
            duracion_minutos=15,
            orden=2,
        )
        self.lec_doc = Leccion(
            modulo=self.mod1,
            titulo="Manual PDF",
            tipo=Leccion.Tipo.DOCUMENTO,
            duracion_minutos=10,
            orden=3,
        )
        self.lec_doc.archivo_documento.name = "lecciones/documentos/manual_e2e.pdf"
        self.lec_doc.save()

        self.lec_mod2 = Leccion.objects.create(
            modulo=self.mod2,
            titulo="Cierre Operativo",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Lineamientos finales",
            duracion_minutos=10,
            orden=1,
        )

        self.ex_mod1 = Examen.objects.create(
            modulo=self.mod1,
            titulo="Evaluación Módulo 1",
            puntaje_minimo_aprobacion=80,
            max_intentos=2,
        )
        self.p_mod1 = Pregunta.objects.create(
            examen=self.ex_mod1,
            texto="¿Cuál es la regla principal?",
            tipo=Pregunta.Tipo.OPCION_UNICA,
            orden=1,
        )
        self.op_m1_ok = OpcionRespuesta.objects.create(
            pregunta=self.p_mod1, texto="Política oficial correcta", es_correcta=True
        )
        self.op_m1_err = OpcionRespuesta.objects.create(
            pregunta=self.p_mod1, texto="Ignorar lineamiento", es_correcta=False
        )

        self.ex_final = Examen.objects.create(
            curso=self.curso,
            titulo="Evaluación Final Curso",
            puntaje_minimo_aprobacion=70,
            max_intentos=2,
        )
        self.p_fin = Pregunta.objects.create(
            examen=self.ex_final,
            texto="¿Confirmas el compromiso?",
            tipo=Pregunta.Tipo.VERDADERO_FALSO,
            orden=1,
        )
        self.op_fin_ok = OpcionRespuesta.objects.create(
            pregunta=self.p_fin, texto="Verdadero", es_correcta=True
        )
        OpcionRespuesta.objects.create(
            pregunta=self.p_fin, texto="Falso", es_correcta=False
        )

    @override_settings(AZURE_MOCK_LOGIN=True)
    def test_viaje_completo_colaborador_hasta_constancia(self):
        # 1. Login Microsoft simulado sincroniza perfil y asigna curso obligatorio
        resp_login = self.client.post(
            reverse("users:microsoft_mock"), {"profile_key": "empleado"}
        )
        self.assertRedirects(resp_login, reverse("dashboard"))
        colaborador = CustomUser.objects.get(azure_oid="mock-oid-empleado-001")
        self.assertEqual(colaborador.unidad, self.unidad)
        self.assertEqual(colaborador.pais, self.pais)

        resp_dash = self.client.get(reverse("dashboard"))
        self.assertContains(resp_dash, "Inducción Integral Corporativa")

        # 2. Módulo 2 bloqueado antes de aprobar Módulo 1
        resp_bloq = self.client.get(
            reverse("courses:leccion_detalle", args=[self.lec_mod2.id])
        )
        self.assertRedirects(
            resp_bloq, reverse("courses:curso_detalle", args=[self.curso.id])
        )

        # 3. Completar Video, Lectura y PDF del Módulo 1
        for lec in (self.lec_video, self.lec_lectura):
            self.assertEqual(
                self.client.get(reverse("courses:leccion_detalle", args=[lec.id])).status_code,
                200,
            )
            self.client.post(reverse("courses:avance_leccion", args=[lec.id]), {"porcentaje": 100})
            self.client.post(reverse("courses:completar_leccion", args=[lec.id]))

        self.assertEqual(
            self.client.get(reverse("courses:leccion_detalle", args=[self.lec_doc.id])).status_code,
            200,
        )
        resp_fin_m1 = self.client.post(
            reverse("courses:completar_leccion", args=[self.lec_doc.id])
        )
        self.assertRedirects(
            resp_fin_m1, reverse("quizzes:presentar_examen", args=[self.ex_mod1.id])
        )
        asign = AsignacionCurso.objects.get(usuario=colaborador, curso=self.curso)
        self.assertEqual(asign.estado, AsignacionCurso.Estado.EN_PROCESO)

        # 4. Primer intento reprobado: no revela respuesta correcta y Módulo 2 sigue bloqueado
        self.assertEqual(
            self.client.get(reverse("quizzes:presentar_examen", args=[self.ex_mod1.id])).status_code,
            200,
        )
        resp_i1 = self.client.post(
            reverse("quizzes:presentar_examen", args=[self.ex_mod1.id]),
            {f"pregunta_{self.p_mod1.id}": str(self.op_m1_err.id)},
        )
        intento1 = IntentoExamen.objects.get(
            usuario=colaborador, examen=self.ex_mod1, numero_intento=1
        )
        self.assertRedirects(
            resp_i1, reverse("quizzes:resultado_intento", args=[intento1.id])
        )
        self.assertFalse(intento1.aprobado)
        resp_res1 = self.client.get(reverse("quizzes:resultado_intento", args=[intento1.id]))
        self.assertNotContains(resp_res1, "Política oficial correcta")
        self.assertEqual(
            self.client.get(reverse("courses:leccion_detalle", args=[self.lec_mod2.id])).status_code,
            302,
        )

        # 5. Segundo intento aprobado desbloquea Módulo 2
        self.client.get(reverse("quizzes:presentar_examen", args=[self.ex_mod1.id]))
        self.client.post(
            reverse("quizzes:presentar_examen", args=[self.ex_mod1.id]),
            {f"pregunta_{self.p_mod1.id}": str(self.op_m1_ok.id)},
        )
        self.assertEqual(
            self.client.get(reverse("courses:leccion_detalle", args=[self.lec_mod2.id])).status_code,
            200,
        )

        # 6. Completar Módulo 2 y aprobar examen final -> COMPLETADO + Constancia 200
        self.client.post(reverse("courses:avance_leccion", args=[self.lec_mod2.id]), {"porcentaje": 100})
        self.client.post(reverse("courses:completar_leccion", args=[self.lec_mod2.id]))
        self.client.get(reverse("quizzes:presentar_examen", args=[self.ex_final.id]))
        self.client.post(
            reverse("quizzes:presentar_examen", args=[self.ex_final.id]),
            {f"pregunta_{self.p_fin.id}": str(self.op_fin_ok.id)},
        )

        asign.refresh_from_db()
        self.assertEqual(asign.estado, AsignacionCurso.Estado.COMPLETADO)
        resp_prog = self.client.get(reverse("mi_progreso"))
        self.assertContains(resp_prog, "100%")
        resp_const = self.client.get(
            reverse("courses:constancia_curso", args=[self.curso.id])
        )
        self.assertEqual(resp_const.status_code, 200)
        self.assertContains(
            resp_const, f"NRC-{self.curso.id:03d}-{colaborador.id:04d}"
        )


class ViajeCompletoAdministradorE2ETests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="Talento Humano")
        self.admin = CustomUser.objects.create_user(
            username="admin_e2e",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
            is_staff=True,
        )
        self.empleado = CustomUser.objects.create_user(
            username="emp_objetivo_e2e",
            first_name="Andrea",
            last_name="Pérez",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
            pais=self.pais,
        )

    def test_viaje_completo_administrador_contenido_y_cumplimiento(self):
        self.client.force_login(self.admin)

        # 1. Crear curso obligatorio en BORRADOR
        self.client.post(
            reverse("subir_recurso"),
            {
                "action": "crear_curso",
                "titulo": "Gestión de Emergencias",
                "descripcion": "Protocolo operativo",
                "tiempo_estimado_minutos": "40",
                "estado": Curso.Estado.BORRADOR,
                "es_obligatorio": "on",
                "unidades_objetivo": [str(self.unidad.id)],
                "paises_objetivo": [str(self.pais.id)],
            },
        )
        curso = Curso.objects.get(titulo="Gestión de Emergencias")

        # 2. Crear 2 módulos y reordenarlos por JSON
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Módulo Inicial"},
        )
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "crear_modulo", "titulo": "Módulo Respuesta"},
        )
        m1 = Modulo.objects.get(curso=curso, titulo="Módulo Inicial")
        m2 = Modulo.objects.get(curso=curso, titulo="Módulo Respuesta")
        resp_ord = self.client.post(
            reverse("panel_reordenar_estructura", args=[curso.id]),
            data=json.dumps({"tipo": "modulos", "ids": [m2.id, m1.id]}),
            content_type="application/json",
        )
        self.assertEqual(resp_ord.status_code, 200)

        # 3. Añadir VIDEO, LECTURA y DOCUMENTO PDF
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {
                "action": "crear_leccion",
                "modulo_id": m1.id,
                "titulo": "Video Protocolo",
                "tipo": Leccion.Tipo.VIDEO,
                "video_url": "https://vimeo.com/987654321",
                "duracion_minutos": "10",
            },
        )
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {
                "action": "crear_leccion",
                "modulo_id": m1.id,
                "titulo": "Lectura Seguridad",
                "tipo": Leccion.Tipo.LECTURA,
                "contenido_texto": "## Evacuación\n\n- Punto de encuentro",
                "duracion_minutos": "10",
            },
        )
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                pdf_file = SimpleUploadedFile(
                    "protocolo_e2e.pdf",
                    b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF",
                    content_type="application/pdf",
                )
                self.client.post(
                    reverse("panel_curso_detalle", args=[curso.id]),
                    {
                        "action": "crear_leccion",
                        "modulo_id": m1.id,
                        "titulo": "Guía PDF",
                        "tipo": Leccion.Tipo.DOCUMENTO,
                        "archivo_documento": pdf_file,
                        "duracion_minutos": "20",
                    },
                )

        # 4. Crear examen con los 3 tipos de pregunta
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {
                "action": "crear_examen",
                "modulo_id": m1.id,
                "titulo": "Examen Emergencias",
                "puntaje_minimo_aprobacion": "80",
                "max_intentos": "3",
            },
        )
        examen = Examen.objects.get(modulo=m1, titulo="Examen Emergencias")
        self.client.post(
            reverse("panel_editar_examen", args=[examen.id]),
            {
                "action": "agregar_pregunta",
                "texto": "Pregunta única",
                "tipo": Pregunta.Tipo.OPCION_UNICA,
                "puntos": "1",
                "opcion_texto_1": "Correcta",
                "opcion_texto_2": "Incorrecta",
                "opcion_correcta": ["1"],
            },
        )
        self.client.post(
            reverse("panel_editar_examen", args=[examen.id]),
            {
                "action": "agregar_pregunta",
                "texto": "Pregunta múltiple",
                "tipo": Pregunta.Tipo.OPCION_MULTIPLE,
                "puntos": "1",
                "opcion_texto_1": "Sí A",
                "opcion_texto_2": "No",
                "opcion_texto_3": "Sí B",
                "opcion_correcta": ["1", "3"],
            },
        )
        self.client.post(
            reverse("panel_editar_examen", args=[examen.id]),
            {
                "action": "agregar_pregunta",
                "texto": "Pregunta V/F",
                "tipo": Pregunta.Tipo.VERDADERO_FALSO,
                "puntos": "1",
                "respuesta_vf": "V",
            },
        )
        self.assertEqual(examen.preguntas.count(), 3)

        # 5. Duplicar curso en borrador y publicar el original
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "duplicar_curso"},
        )
        self.assertTrue(
            Curso.objects.filter(
                titulo="Gestión de Emergencias (Copia)", estado=Curso.Estado.BORRADOR
            ).exists()
        )
        self.client.post(
            reverse("panel_curso_detalle", args=[curso.id]),
            {"action": "cambiar_estado_curso", "estado": Curso.Estado.PUBLICADO},
        )
        asign = AsignacionCurso.objects.get(usuario=self.empleado, curso=curso)

        # 6. Simular vencimiento, prorrogar desde reportes y exportar CSV
        asign.fecha_limite = timezone.localdate() - timedelta(days=3)
        asign.estado = AsignacionCurso.Estado.VENCIDO
        asign.save()

        nueva_fecha = (timezone.localdate() + timedelta(days=15)).isoformat()
        self.client.post(
            reverse("reportes_admin"),
            {
                "action": "actualizar_fecha_limite",
                "asignacion_id": asign.id,
                "fecha_limite": nueva_fecha,
            },
        )
        asign.refresh_from_db()
        self.assertEqual(asign.estado, AsignacionCurso.Estado.PENDIENTE)

        resp_csv = self.client.get(reverse("reportes_admin"), {"export": "csv"})
        self.assertEqual(resp_csv.status_code, 200)
        csv_txt = resp_csv.content.decode("utf-8")
        self.assertIn("emp_objetivo_e2e", csv_txt)
        self.assertIn("Gestión de Emergencias", csv_txt)

        # 7. El curso publicado aparece en reportes (cumplimiento) del admin
        resp_rep = self.client.get(reverse("reportes_admin"))
        self.assertEqual(resp_rep.status_code, 200)
        self.assertContains(resp_rep, "Gestión de Emergencias")
        self.assertContains(resp_rep, "emp_objetivo_e2e")

        # 8. El empleado asignado lo ve en su dashboard y catálogo
        self.client.force_login(self.empleado)
        resp_dash = self.client.get(reverse("dashboard"))
        self.assertEqual(resp_dash.status_code, 200)
        self.assertContains(resp_dash, "Gestión de Emergencias")
        resp_cat = self.client.get(reverse("catalogo"))
        self.assertEqual(resp_cat.status_code, 200)
        self.assertContains(resp_cat, "Gestión de Emergencias")


class SeguridadYOptimizacionSQLTests(TestCase):
    def setUp(self):
        self.unidad = Unidad.objects.create(nombre="Operaciones")
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.empleado = CustomUser.objects.create_user(
            username="emp_sec",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
            unidad=self.unidad,
            pais=self.pais,
        )
        self.instructor = CustomUser.objects.create_user(
            username="inst_sec",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
        )
        self.admin = CustomUser.objects.create_user(
            username="admin_sec",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
            is_staff=True,
        )

    def _crear_lote_cursos(self, inicio: int, cantidad: int) -> None:
        for i in range(inicio, inicio + cantidad):
            curso = Curso.objects.create(
                titulo=f"Curso Lote {i}",
                descripcion="Contenido de prueba",
                es_obligatorio=False,
                estado=Curso.Estado.PUBLICADO,
            )
            mod = Modulo.objects.create(curso=curso, titulo=f"Módulo {i}", orden=1)
            lec = Leccion.objects.create(
                modulo=mod,
                titulo=f"Lección {i}",
                tipo=Leccion.Tipo.LECTURA,
                contenido_texto="Texto",
                duracion_minutos=10,
                orden=1,
            )
            ProgresoLeccion.objects.create(
                usuario=self.empleado, leccion=lec, completado=True
            )
            ex = Examen.objects.create(modulo=mod, titulo=f"Examen {i}")
            Pregunta.objects.create(examen=ex, texto=f"P {i}", orden=1)
            IntentoExamen.objects.create(
                usuario=self.empleado,
                examen=ex,
                numero_intento=1,
                puntaje_obtenido=90,
                aprobado=True,
                fecha_finalizacion=timezone.now(),
            )
            AsignacionCurso.objects.create(
                usuario=self.empleado,
                curso=curso,
                estado=AsignacionCurso.Estado.EN_PROCESO,
            )

    def _contar_queries_vistas(self) -> dict[str, int]:
        self.client.force_login(self.empleado)
        conteos = {}
        for nombre, url in (
            ("catalogo", reverse("catalogo")),
            ("dashboard", reverse("dashboard")),
            ("mi_progreso", reverse("mi_progreso")),
        ):
            with CaptureQueriesContext(connection) as ctx:
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
            conteos[nombre] = len(ctx)

        self.client.force_login(self.admin)
        with CaptureQueriesContext(connection) as ctx_rep:
            resp_rep = self.client.get(reverse("reportes_admin"))
            self.assertEqual(resp_rep.status_code, 200)
        conteos["reportes_admin"] = len(ctx_rep)
        return conteos

    def test_vistas_principales_sin_consultas_n_mas_uno(self):
        self._crear_lote_cursos(1, 2)
        base = self._contar_queries_vistas()

        self._crear_lote_cursos(3, 8)
        escalado = self._contar_queries_vistas()

        for vista, q_base in base.items():
            with self.subTest(vista=vista):
                self.assertLessEqual(escalado[vista] - q_base, 1)

    def test_auditoria_acceso_anonimo_y_roles_en_todas_las_rutas(self):
        curso = Curso.objects.create(titulo="Auditoría", estado=Curso.Estado.PUBLICADO)
        mod = Modulo.objects.create(curso=curso, titulo="M1", orden=1)
        lec = Leccion.objects.create(
            modulo=mod,
            titulo="L1",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            orden=1,
        )
        ex = Examen.objects.create(modulo=mod, titulo="Ex Audit")
        Pregunta.objects.create(examen=ex, texto="P1", orden=1)

        rutas_privadas = [
            reverse("dashboard"),
            reverse("mi_progreso"),
            reverse("catalogo"),
            reverse("courses:curso_detalle", args=[curso.id]),
            reverse("courses:leccion_detalle", args=[lec.id]),
            reverse("courses:constancia_curso", args=[curso.id]),
            reverse("quizzes:presentar_examen", args=[ex.id]),
            reverse("reportes_admin"),
            reverse("subir_recurso"),
            reverse("panel_crear_curso"),
            reverse("panel_curso_detalle", args=[curso.id]),
            reverse("panel_editar_leccion", args=[lec.id]),
            reverse("panel_editar_examen", args=[ex.id]),
            reverse("gestion_usuarios"),
        ]
        for url in rutas_privadas:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("users:login"), resp["Location"])

        rutas_rrhh = [
            reverse("reportes_admin"),
            reverse("subir_recurso"),
            reverse("panel_crear_curso"),
            reverse("panel_curso_detalle", args=[curso.id]),
            reverse("panel_editar_leccion", args=[lec.id]),
            reverse("panel_editar_examen", args=[ex.id]),
            reverse("gestion_usuarios"),
        ]
        self.client.force_login(self.empleado)
        for url in rutas_rrhh:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("panel_reordenar_estructura", args=[curso.id]),
                data=json.dumps({"tipo": "modulos", "ids": [mod.id]}),
                content_type="application/json",
            ).status_code,
            403,
        )

        supervisor = CustomUser.objects.create_user(
            username="sup_rutas", rol=CustomUser.Rol.SUPERVISOR
        )
        self.client.force_login(supervisor)
        for url in rutas_rrhh:
            self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.instructor)
        for url in rutas_rrhh:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_check_deploy_produccion_y_configuracion_s3(self):
        clave_prod = secrets.token_urlsafe(52)
        with override_settings(
            DEBUG=False,
            SECRET_KEY=clave_prod,
            ALLOWED_HOSTS=["onboarding.nrc.org"],
            SECURE_SSL_REDIRECT=True,
            SESSION_COOKIE_SECURE=True,
            CSRF_COOKIE_SECURE=True,
            SECURE_HSTS_SECONDS=31536000,
            SECURE_HSTS_INCLUDE_SUBDOMAINS=True,
            SECURE_HSTS_PRELOAD=True,
            STORAGES={
                "default": {
                    "BACKEND": "storages.backends.s3.S3Storage",
                    "OPTIONS": {"file_overwrite": False, "default_acl": None},
                },
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
                },
            },
        ):
            call_command("check", deploy=True, fail_level="WARNING")


class PanelAdminPlantillasRenderTests(TestCase):
    """Las pantallas del panel renderizan sin referencias al modelo antiguo."""

    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username="admin_render",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
            is_staff=True,
        )
        self.curso = Curso.objects.create(
            titulo="Curso Render", estado=Curso.Estado.PUBLICADO
        )
        self.modulo = Modulo.objects.create(curso=self.curso, titulo="Mod", orden=1)
        self.leccion = Leccion.objects.create(
            modulo=self.modulo,
            titulo="Lec",
            tipo=Leccion.Tipo.LECTURA,
            contenido_texto="Texto",
            orden=1,
        )
        self.examen = Examen.objects.create(modulo=self.modulo, titulo="Ex")
        self.pregunta = Pregunta.objects.create(
            examen=self.examen, texto="P", orden=1
        )
        OpcionRespuesta.objects.create(
            pregunta=self.pregunta, texto="A", es_correcta=True
        )
        self.client.force_login(self.admin)

    def test_pantallas_panel_renderizan_200(self):
        urls = [
            reverse("subir_recurso"),
            reverse("panel_crear_curso"),
            reverse("panel_curso_detalle", args=[self.curso.id]),
            reverse("panel_editar_leccion", args=[self.leccion.id]),
            reverse("panel_editar_examen", args=[self.examen.id]),
        ]
        for url in urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
        resp = self.client.get(reverse("panel_curso_detalle", args=[self.curso.id]))
        self.assertContains(resp, "Lec")
        self.assertContains(resp, "Ex")
