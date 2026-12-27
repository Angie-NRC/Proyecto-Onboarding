from importlib import import_module
from io import StringIO
from pathlib import Path
import sqlite3
import tempfile

from unittest.mock import MagicMock, patch

from django.apps import apps as django_apps
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
import requests

from courses.models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, OpcionRespuesta, Pregunta
from users.models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad
from users.services.microsoft_auth import (
    MicrosoftAuthError,
    _scopes_graph,
    generar_url_autorizacion,
    intercambiar_codigo_por_token,
    obtener_perfil_graph,
    sincronizar_usuario_microsoft,
)


class CustomUserModelTests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="ICT", descripcion="Tecnología")

    def test_crear_usuario_y_email_repetido_permitido(self):
        u1 = CustomUser.objects.create_user(
            username="admin",
            email="compartido@nrc.no",
            password="Password123!",
            rol=CustomUser.Rol.RRHH,
            pais=self.pais,
            unidad=self.unidad,
        )
        u2 = CustomUser.objects.create_user(
            username="ADMIN",
            email="compartido@nrc.no",
            password="Password123!",
            rol=CustomUser.Rol.EMPLEADO,
        )
        self.assertEqual(CustomUser.objects.filter(email="compartido@nrc.no").count(), 2)
        self.assertEqual(u1.pais, self.pais)
        self.assertEqual(u2.rol, CustomUser.Rol.EMPLEADO)

    def test_azure_oid_vacio_se_normaliza_a_none_y_unico_no_vacio(self):
        u1 = CustomUser.objects.create_user(
            username="u1", password="Password123!", azure_oid=""
        )
        u2 = CustomUser.objects.create_user(
            username="u2", password="Password123!", azure_oid="   "
        )
        self.assertIsNone(u1.azure_oid)
        self.assertIsNone(u2.azure_oid)

        CustomUser.objects.create_user(
            username="u3", password="Password123!", azure_oid="oid-unico-1"
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.create_user(
                    username="u4", password="Password123!", azure_oid="oid-unico-1"
                )

    def test_mapeos_azure_unicos(self):
        MapeoUnidadAzure.objects.create(texto_azure="IT Dept", unidad=self.unidad)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MapeoUnidadAzure.objects.create(
                    texto_azure="IT Dept", unidad=self.unidad
                )

        MapeoPaisAzure.objects.create(texto_azure="CO", pais=self.pais)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MapeoPaisAzure.objects.create(texto_azure="CO", pais=self.pais)


class MigrarLegacyCommandTests(TestCase):
    def _crear_sqlite_legacy(self, ruta_sqlite: Path, password_hash: str):
        conn = sqlite3.connect(str(ruta_sqlite))
        try:
            conn.executescript(
                """
                CREATE TABLE auth_user (
                    id INTEGER PRIMARY KEY,
                    password VARCHAR(128) NOT NULL,
                    last_login DATETIME,
                    is_superuser BOOL NOT NULL,
                    username VARCHAR(150) NOT NULL UNIQUE,
                    first_name VARCHAR(150) NOT NULL,
                    last_name VARCHAR(150) NOT NULL,
                    email VARCHAR(254) NOT NULL,
                    is_staff BOOL NOT NULL,
                    is_active BOOL NOT NULL,
                    date_joined DATETIME NOT NULL
                );
                CREATE TABLE WebDjango_rol (
                    id INTEGER PRIMARY KEY,
                    rol VARCHAR(45) NOT NULL
                );
                CREATE TABLE WebDjango_pais (
                    id INTEGER PRIMARY KEY,
                    nombrePais VARCHAR(45) NOT NULL
                );
                CREATE TABLE WebDjango_unidad (
                    id INTEGER PRIMARY KEY,
                    nombreUnidad VARCHAR(45) NOT NULL,
                    icono VARCHAR(100)
                );
                CREATE TABLE WebDjango_unidad_paises (
                    id INTEGER PRIMARY KEY,
                    unidad_id INTEGER NOT NULL,
                    pais_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_user (
                    id INTEGER PRIMARY KEY,
                    nombreUser VARCHAR(45) NOT NULL,
                    cargo VARCHAR(45) NOT NULL,
                    ROL_idrol_id INTEGER,
                    Unidad_idUnidad_id INTEGER,
                    paisUser_id INTEGER
                );
                CREATE TABLE WebDjango_modulo (
                    id INTEGER PRIMARY KEY,
                    nombre VARCHAR(250),
                    descripcionModulo VARCHAR(550) NOT NULL,
                    imagenModulo VARCHAR(100) NOT NULL
                );
                CREATE TABLE WebDjango_modulo_paisModulos (
                    id INTEGER PRIMARY KEY,
                    modulo_id INTEGER NOT NULL,
                    pais_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_modulo_unidadModulos (
                    id INTEGER PRIMARY KEY,
                    modulo_id INTEGER NOT NULL,
                    unidad_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_curso (
                    id INTEGER PRIMARY KEY,
                    nombreCurso VARCHAR(45) NOT NULL,
                    moduloCurso_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_videos (
                    id INTEGER PRIMARY KEY,
                    nombreVideo VARCHAR(100) NOT NULL,
                    video VARCHAR(100) NOT NULL,
                    ordenVideos INTEGER NOT NULL,
                    curso_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_examen (
                    id INTEGER PRIMARY KEY,
                    tituloExamen VARCHAR(200) NOT NULL,
                    video_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_preguntaexamen (
                    id INTEGER PRIMARY KEY,
                    textoPregunta VARCHAR(500) NOT NULL,
                    examen_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_opcionexamen (
                    id INTEGER PRIMARY KEY,
                    textoOpcion VARCHAR(600) NOT NULL,
                    opcionCorrecta BOOL NOT NULL,
                    pregunta_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_resultadocuestionario (
                    id INTEGER PRIMARY KEY,
                    puntaje INTEGER NOT NULL,
                    aprobado BOOL NOT NULL,
                    intento INTEGER NOT NULL,
                    examen_id INTEGER NOT NULL,
                    usuario_id INTEGER NOT NULL
                );
                CREATE TABLE WebDjango_progresocurso (
                    id INTEGER PRIMARY KEY,
                    curso_id INTEGER NOT NULL,
                    ultimo_video_id INTEGER,
                    usuario_id INTEGER NOT NULL
                );
                """
            )

            conn.execute(
                "INSERT INTO WebDjango_rol (id, rol) VALUES (1, 'admin'), (2, 'instructor')"
            )
            conn.execute(
                "INSERT INTO WebDjango_pais (id, nombrePais) VALUES (1, 'Colombia'), (2, 'Guatemala')"
            )
            conn.execute(
                "INSERT INTO WebDjango_unidad (id, nombreUnidad, icono) VALUES (5, 'ICT', 'iconos_unidades/ict.png')"
            )
            conn.execute(
                "INSERT INTO WebDjango_unidad_paises (id, unidad_id, pais_id) VALUES (1, 5, 1)"
            )

            conn.execute(
                """
                INSERT INTO auth_user
                (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined)
                VALUES
                (1, ?, NULL, 0, 'admin', 'Ana', 'Diaz', 'dup@nrc.no', 0, 1, '2026-01-10 10:00:00'),
                (2, ?, '2026-01-11 12:30:00.123456', 1, 'ADMIN', '', '', 'dup@nrc.no', 1, 1, '2026-01-10 09:00:00.123456')
                """,
                (password_hash, password_hash),
            )
            conn.execute(
                """
                INSERT INTO WebDjango_user (id, nombreUser, cargo, ROL_idrol_id, Unidad_idUnidad_id, paisUser_id)
                VALUES
                (10, 'admin', 'Analista', 2, 5, 1),
                (11, 'ADMIN', 'Director', NULL, 5, 2),
                (12, 'huerfano', 'Fantasma', NULL, NULL, NULL)
                """
            )

            conn.execute(
                """
                INSERT INTO WebDjango_modulo (id, nombre, descripcionModulo, imagenModulo)
                VALUES
                (1, 'Duplicado', 'Primer curso', 'WebDjango/dup/uno.png'),
                (2, 'Duplicado', 'Segundo curso', 'WebDjango/dup/dos.png')
                """
            )
            conn.execute(
                "INSERT INTO WebDjango_modulo_paisModulos (id, modulo_id, pais_id) VALUES (1, 1, 1)"
            )
            conn.execute(
                "INSERT INTO WebDjango_modulo_unidadModulos (id, modulo_id, unidad_id) VALUES (1, 1, 5)"
            )

            conn.execute(
                "INSERT INTO WebDjango_curso (id, nombreCurso, moduloCurso_id) VALUES (10, 'Módulo A', 1), (11, 'Módulo B', 2)"
            )
            conn.execute(
                """
                INSERT INTO WebDjango_videos (id, nombreVideo, video, ordenVideos, curso_id)
                VALUES
                (101, 'Video Tercero', 'WebDjango/Modulo_10/v3.mp4', 2, 10),
                (102, 'Video Primero', 'WebDjango/Modulo_10/v1.mp4', 0, 10),
                (103, 'Video Segundo', 'WebDjango/Modulo_10/v2.mp4', 1, 10)
                """
            )

            conn.execute(
                """
                INSERT INTO WebDjango_examen (id, tituloExamen, video_id)
                VALUES
                (201, 'Examen Valido', 102),
                (202, 'Examen Vacio', 103)
                """
            )
            conn.execute(
                """
                INSERT INTO WebDjango_preguntaexamen (id, textoPregunta, examen_id)
                VALUES
                (301, 'Pregunta con opciones', 201),
                (302, 'Pregunta sin opciones', 201)
                """
            )
            conn.execute(
                """
                INSERT INTO WebDjango_opcionexamen (id, textoOpcion, opcionCorrecta, pregunta_id)
                VALUES
                (401, 'Correcta', 1, 301),
                (402, 'Incorrecta', 0, 301)
                """
            )
            conn.execute(
                """
                INSERT INTO WebDjango_resultadocuestionario (id, puntaje, aprobado, intento, examen_id, usuario_id)
                VALUES
                (501, 90, 1, 1, 201, 11),
                (502, 50, 0, 1, 202, 11)
                """
            )
            conn.execute(
                """
                INSERT INTO WebDjango_progresocurso (id, curso_id, ultimo_video_id, usuario_id)
                VALUES
                (601, 10, 103, 11)
                """
            )
            conn.commit()
        finally:
            conn.close()

    def test_etl_migrar_legacy_completo_e_idempotente(self):
        password_hash = make_password("ClaveSecreta123!")
        with tempfile.TemporaryDirectory() as tmpdir:
            sqlite_path = Path(tmpdir) / "legacy.sqlite3"
            self._crear_sqlite_legacy(sqlite_path, password_hash)

            out1 = StringIO()
            call_command("migrar_legacy", sqlite=str(sqlite_path), stdout=out1)

            self.assertEqual(Pais.objects.count(), 2)
            self.assertEqual(Unidad.objects.count(), 1)
            self.assertEqual(CustomUser.objects.count(), 2)

            user_lower = CustomUser.objects.get(username="admin")
            user_upper = CustomUser.objects.get(username="ADMIN")
            self.assertEqual(user_lower.rol, CustomUser.Rol.SUPERVISOR)
            self.assertEqual(user_upper.rol, CustomUser.Rol.RRHH)
            self.assertEqual(user_lower.password, password_hash)
            self.assertTrue(user_lower.check_password("ClaveSecreta123!"))
            self.assertIsNone(user_lower.last_login)
            self.assertIsNotNone(user_upper.last_login)
            self.assertIn("omitido", out1.getvalue())

            self.assertEqual(Curso.objects.count(), 2)
            self.assertEqual(
                Curso.objects.filter(estado=Curso.Estado.PUBLICADO).count(), 2
            )
            self.assertEqual(Modulo.objects.count(), 2)

            lecciones = list(Leccion.objects.filter(modulo__titulo="Módulo A"))
            self.assertEqual(
                [l.titulo for l in lecciones],
                ["Video Primero", "Video Segundo", "Video Tercero"],
            )

            self.assertEqual(Examen.objects.count(), 1)
            examen = Examen.objects.first()
            self.assertEqual(examen.titulo, "Examen Valido")
            self.assertEqual(Pregunta.objects.count(), 2)
            self.assertEqual(OpcionRespuesta.objects.count(), 2)

            self.assertEqual(IntentoExamen.objects.count(), 1)
            intento = IntentoExamen.objects.first()
            self.assertEqual(intento.usuario, user_upper)
            self.assertEqual(intento.puntaje_obtenido, 90)
            self.assertTrue(intento.aprobado)

            progresos = ProgresoLeccion.objects.filter(
                usuario=user_upper, completado=True
            )
            self.assertEqual(
                list(progresos.order_by("leccion__orden").values_list("leccion__titulo", flat=True)),
                ["Video Primero", "Video Segundo"],
            )

            out2 = StringIO()
            call_command("migrar_legacy", sqlite=str(sqlite_path), stdout=out2)
            salida2 = out2.getvalue()

            self.assertEqual(Curso.objects.count(), 2)
            self.assertEqual(Modulo.objects.count(), 2)
            self.assertEqual(Leccion.objects.count(), 3)
            self.assertEqual(Examen.objects.count(), 1)
            self.assertEqual(Pregunta.objects.count(), 2)
            self.assertEqual(OpcionRespuesta.objects.count(), 2)
            self.assertEqual(IntentoExamen.objects.count(), 1)
            self.assertEqual(ProgresoLeccion.objects.count(), 2)
            self.assertNotIn("_creados:", salida2)
            self.assertIn("cursos_actualizados: 2", salida2)


class MicrosoftAuthServiceTests(TestCase):
    def setUp(self):
        self.pais_co = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.pais_pe = Pais.objects.create(nombre="Perú", codigo="PE")
        self.unidad_ict = Unidad.objects.create(nombre="ICT")
        self.unidad_rrhh = Unidad.objects.create(nombre="Talento Humano")

        MapeoUnidadAzure.objects.create(texto_azure="Information Technology", unidad=self.unidad_ict)
        MapeoUnidadAzure.objects.create(texto_azure="RRHH", unidad=self.unidad_rrhh)
        MapeoPaisAzure.objects.create(texto_azure="CO", pais=self.pais_co)
        MapeoPaisAzure.objects.create(texto_azure="Lima Office", pais=self.pais_pe)

        self.curso_ict_co = Curso.objects.create(
            titulo="Inducción ICT Colombia",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_ict_co.unidades_objetivo.add(self.unidad_ict)
        self.curso_ict_co.paises_objetivo.add(self.pais_co)

        self.curso_rrhh = Curso.objects.create(
            titulo="Inducción RRHH",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        self.curso_rrhh.unidades_objetivo.add(self.unidad_rrhh)

    @override_settings(
        AZURE_CLIENT_ID="cid-123",
        AZURE_CLIENT_SECRET="sec-456",
        AZURE_TENANT_ID="ten-789",
        AZURE_REDIRECT_URI="http://localhost:8000/auth/microsoft/callback/",
    )
    @patch("users.services.microsoft_auth.msal.ConfidentialClientApplication")
    def test_generar_url_e_intercambiar_token_msal(self, mock_msal_cls):
        mock_app = MagicMock()
        mock_app.get_authorization_request_url.return_value = "https://login.microsoftonline.com/auth"
        mock_app.acquire_token_by_authorization_code.return_value = {"access_token": "tok-abc"}
        mock_msal_cls.return_value = mock_app

        url = generar_url_autorizacion(state="state-xyz")
        self.assertEqual(url, "https://login.microsoftonline.com/auth")

        token = intercambiar_codigo_por_token("code-123")
        self.assertEqual(token["access_token"], "tok-abc")

        mock_app.acquire_token_by_authorization_code.return_value = {
            "error": "invalid_grant",
            "error_description": "Código expirado",
        }
        with self.assertRaises(MicrosoftAuthError):
            intercambiar_codigo_por_token("code-malo")

    @patch("users.services.microsoft_auth.requests.get")
    def test_obtener_perfil_graph_ok_y_error(self, mock_get):
        resp_ok = MagicMock(status_code=200)
        resp_ok.json.return_value = {"id": "oid-1", "displayName": "Ana"}
        mock_get.return_value = resp_ok

        datos = obtener_perfil_graph("token-valido")
        self.assertEqual(datos["id"], "oid-1")

        resp_err = MagicMock(status_code=401)
        mock_get.return_value = resp_err
        with self.assertRaises(MicrosoftAuthError):
            obtener_perfil_graph("token-invalido")

    def test_sincronizar_usuario_microsoft_crea_actualiza_y_asigna(self):
        payload_1 = {
            "id": "oid-laura-01",
            "givenName": "Laura",
            "surname": "Gómez",
            "mail": "laura@nrc.no",
            "userPrincipalName": "laura@nrc.no",
            "jobTitle": "Analista TI",
            "department": "  information technology ",
            "country": "co",
            "officeLocation": "Bogota",
        }
        user, creado = sincronizar_usuario_microsoft(payload_1)
        self.assertTrue(creado)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.unidad, self.unidad_ict)
        self.assertEqual(user.pais, self.pais_co)
        self.assertEqual(user.rol, CustomUser.Rol.EMPLEADO)
        self.assertTrue(
            AsignacionCurso.objects.filter(usuario=user, curso=self.curso_ict_co).exists()
        )
        self.assertFalse(
            AsignacionCurso.objects.filter(usuario=user, curso=self.curso_rrhh).exists()
        )

        # Segundo login con cambio de puesto, departamento y alias sin mapeo no corrompe
        payload_2 = {
            "id": "oid-laura-01",
            "givenName": "Laura",
            "surname": "Gómez",
            "mail": "laura@nrc.no",
            "userPrincipalName": "laura@nrc.no",
            "jobTitle": "Especialista RRHH",
            "department": "RRHH",
            "country": "PaisDesconocido",
            "officeLocation": "OficinaDesconocida",
        }
        user2, creado2 = sincronizar_usuario_microsoft(payload_2)
        self.assertFalse(creado2)
        self.assertEqual(user2.id, user.id)
        self.assertEqual(user2.cargo, "Especialista RRHH")
        self.assertEqual(user2.unidad, self.unidad_rrhh)
        self.assertEqual(user2.pais, self.pais_co)  # Conserva pais previo
        self.assertEqual(Unidad.objects.count(), 2)  # No crea basura
        self.assertTrue(
            AsignacionCurso.objects.filter(usuario=user2, curso=self.curso_rrhh).exists()
        )


class RolesYSupervisorTests(TestCase):
    def setUp(self):
        self.jefe = CustomUser.objects.create_user(
            username="jefe@nrc.no", rol=CustomUser.Rol.SUPERVISOR, azure_oid="oid-jefe"
        )

    def _perfil(self, **extra):
        return {"id": "oid-emp", "userPrincipalName": "emp@nrc.no", **extra}

    def test_migracion_traspasa_roles_en_ambos_sentidos(self):
        migracion = import_module("users.migrations.0002_roles_supervisor_rrhh")
        a = CustomUser.objects.create_user(username="a", rol="ADMIN")
        i = CustomUser.objects.create_user(username="i", rol="INSTRUCTOR")
        e = CustomUser.objects.create_user(username="e")
        migracion.aplicar(django_apps, None)
        for u, rol in ((a, "RRHH"), (i, "SUPERVISOR"), (e, "EMPLEADO")):
            u.refresh_from_db()
            self.assertEqual(u.rol, rol)
        migracion.revertir(django_apps, None)
        a.refresh_from_db()
        i.refresh_from_db()
        self.assertEqual((a.rol, i.rol), ("ADMIN", "INSTRUCTOR"))

    def test_microsoft_asigna_actualiza_y_quita_supervisor(self):
        user, _ = sincronizar_usuario_microsoft(self._perfil(manager={"id": "oid-jefe"}))
        self.assertEqual(user.supervisor, self.jefe)
        # Sin lectura del jefe se conserva el actual
        user, _ = sincronizar_usuario_microsoft(self._perfil())
        self.assertEqual(user.supervisor, self.jefe)
        # Microsoft informa que ya no tiene jefe
        user, _ = sincronizar_usuario_microsoft(self._perfil(manager=None))
        self.assertIsNone(user.supervisor)

    def test_microsoft_no_reemplaza_supervisor_asignado_por_rrhh(self):
        user, _ = sincronizar_usuario_microsoft(self._perfil())
        otro = CustomUser.objects.create_user(username="otro", rol=CustomUser.Rol.SUPERVISOR)
        user.supervisor, user.supervisor_manual = otro, True
        user.save()
        user, _ = sincronizar_usuario_microsoft(self._perfil(manager={"id": "oid-jefe"}))
        self.assertEqual(user.supervisor, otro)
        # Si se elimina la cuenta del supervisor manual, vuelve a mandar Microsoft
        otro.delete()
        user, _ = sincronizar_usuario_microsoft(self._perfil(manager={"id": "oid-jefe"}))
        self.assertEqual((user.supervisor, user.supervisor_manual), (self.jefe, False))

    def test_jefe_sin_cuenta_o_uno_mismo_no_se_asigna(self):
        for oid in ("oid-desconocido", "oid-emp"):
            user, _ = sincronizar_usuario_microsoft(self._perfil(manager={"id": oid}))
            self.assertIsNone(user.supervisor)
        user.supervisor = user
        with self.assertRaises(ValidationError):
            user.clean()

    @patch("users.services.microsoft_auth.requests.get")
    def test_lectura_del_jefe_en_graph(self, mock_get):
        def resp(codigo, datos=None):
            r = MagicMock(status_code=codigo)
            r.json.return_value = datos
            return r

        # Apagado por defecto: una sola consulta y solo el permiso básico
        mock_get.side_effect = [resp(200, self._perfil())]
        self.assertNotIn("manager", obtener_perfil_graph("t"))
        self.assertEqual(_scopes_graph(), ["User.Read"])

        with override_settings(AZURE_SYNC_SUPERVISOR=True):
            self.assertIn("User.Read.All", _scopes_graph())
            mock_get.side_effect = [resp(200, self._perfil()), resp(200, {"id": "oid-jefe"})]
            self.assertEqual(obtener_perfil_graph("t")["manager"]["id"], "oid-jefe")
            mock_get.side_effect = [resp(200, self._perfil()), resp(404)]
            self.assertIsNone(obtener_perfil_graph("t")["manager"])
            # Un fallo al leer el jefe no impide el ingreso
            for fallo in (resp(403), requests.ConnectionError("red")):
                mock_get.side_effect = [resp(200, self._perfil()), fallo]
                self.assertNotIn("manager", obtener_perfil_graph("t"))


class AuthViewsTests(TestCase):
    def setUp(self):
        self.u1 = CustomUser.objects.create_user(
            username="admin", email="compartido@nrc.no", password="Password123!"
        )
        self.u2 = CustomUser.objects.create_user(
            username="ADMIN", email="compartido@nrc.no", password="Password456!"
        )
        self.u_unico = CustomUser.objects.create_user(
            username="unico.user", email="unico@nrc.no", password="Password789!"
        )

    def test_login_local_y_bloqueo_open_redirect(self):
        resp_get = self.client.get(reverse("users:login"))
        self.assertEqual(resp_get.status_code, 200)

        # Login exacto con email ambiguo no autentica por email si hay >1
        resp_amb = self.client.post(
            reverse("users:login"),
            {"username": "compartido@nrc.no", "password": "Password123!"},
        )
        self.assertEqual(resp_amb.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

        # Login por username exacto + intento de open redirect bloqueado
        resp_ok = self.client.post(
            reverse("users:login"),
            {
                "username": "ADMIN",
                "password": "Password456!",
                "next": "https://evil.example.com/steal",
            },
        )
        self.assertRedirects(resp_ok, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.u2.id)

        self.client.logout()

        # Login por email único sí funciona y respeta next interno
        resp_email = self.client.post(
            reverse("users:login"),
            {
                "username": "UNICO@nrc.no",
                "password": "Password789!",
                "next": "/admin/",
            },
        )
        self.assertRedirects(resp_email, "/admin/", fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.u_unico.id)

    def test_saludo_distinto_en_el_primer_ingreso(self):
        datos = {"username": "ADMIN", "password": "Password456!"}
        primera = self.client.post(reverse("users:login"), datos, follow=True)
        self.assertContains(primera, "Te damos la bienvenida")
        self.client.logout()
        segunda = self.client.post(reverse("users:login"), datos, follow=True)
        self.assertContains(segunda, "Hola de nuevo")

    @override_settings(AZURE_MOCK_LOGIN=False)
    def test_microsoft_mock_bloqueado_si_deshabilitado(self):
        resp = self.client.get(reverse("users:microsoft_mock"))
        self.assertEqual(resp.status_code, 403)

    @override_settings(
        AZURE_MOCK_LOGIN=True,
        AZURE_CLIENT_ID="",
        AZURE_CLIENT_SECRET="",
        AZURE_TENANT_ID="",
    )
    def test_microsoft_mock_login_flujo_completo(self):
        resp_ini = self.client.get(reverse("users:microsoft_login"))
        self.assertRedirects(resp_ini, reverse("users:microsoft_mock"))

        resp_post = self.client.post(
            reverse("users:microsoft_mock"), {"profile_key": "empleado"}
        )
        self.assertRedirects(resp_post, reverse("dashboard"), fetch_redirect_response=False)
        self.assertTrue(
            CustomUser.objects.filter(azure_oid="mock-oid-empleado-001").exists()
        )

    @override_settings(
        AZURE_CLIENT_ID="cid",
        AZURE_CLIENT_SECRET="sec",
        AZURE_TENANT_ID="ten",
    )
    @patch("users.views.obtener_perfil_graph")
    @patch("users.views.intercambiar_codigo_por_token")
    def test_microsoft_callback_valida_state_y_autentica(self, mock_token, mock_graph):
        # State inválido redirige a login sin autenticar
        resp_bad = self.client.get(
            reverse("users:microsoft_callback"),
            {"state": "invalido", "code": "abc"},
        )
        self.assertRedirects(resp_bad, reverse("users:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

        # State válido en sesión
        session = self.client.session
        session["ms_auth_state"] = "estado-seguro"
        session["ms_auth_next"] = "/admin/"
        session.save()

        mock_token.return_value = {"access_token": "tok-1"}
        mock_graph.return_value = {
            "id": "oid-callback-1",
            "displayName": "Sofia Ruiz",
            "mail": "sofia@nrc.no",
            "userPrincipalName": "sofia@nrc.no",
        }
        resp_ok = self.client.get(
            reverse("users:microsoft_callback"),
            {"state": "estado-seguro", "code": "code-ok"},
        )
        self.assertRedirects(resp_ok, "/admin/", fetch_redirect_response=False)
        self.assertTrue(CustomUser.objects.filter(azure_oid="oid-callback-1").exists())


class PerfilCuentaTests(TestCase):
    def setUp(self):
        self.local = CustomUser.objects.create_user(
            username="local", email="local@nrc.no", password="ClaveVieja123!"
        )
        self.ms = CustomUser.objects.create_user(
            username="ms", email="ms@nrc.no", password="x", azure_oid="oid-perfil-1"
        )
        self.url = reverse("users:perfil_cuenta")

    def _png_bytes(self):
        from io import BytesIO

        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (2, 2), "red").save(buf, format="PNG")
        return buf.getvalue()

    def test_requiere_login(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)

    def test_avatar_mayor_a_2mb_se_rechaza(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from users.forms import AvatarForm

        contenido = self._png_bytes() + b"\0" * (2 * 1024 * 1024)
        archivo = SimpleUploadedFile("grande.png", contenido, content_type="image/png")
        form = AvatarForm({}, {"avatar": archivo}, instance=self.local)
        self.assertFalse(form.is_valid())
        self.assertIn("avatar", form.errors)

    def test_avatar_gif_se_rechaza(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        from users.forms import AvatarForm

        buf = BytesIO()
        Image.new("RGB", (2, 2)).save(buf, format="GIF")
        archivo = SimpleUploadedFile("anim.GIF", buf.getvalue(), content_type="image/gif")
        form = AvatarForm({}, {"avatar": archivo}, instance=self.local)
        self.assertFalse(form.is_valid())
        self.assertIn("JPG o PNG", form.errors["avatar"][0])

    def test_usuario_microsoft_no_ve_formulario_password(self):
        self.client.force_login(self.ms)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Tu contraseña se administra en Microsoft 365.")
        self.assertNotContains(resp, 'name="new_password1"')

    def test_usuario_local_cambia_password(self):
        self.client.force_login(self.local)
        resp = self.client.get(self.url)
        self.assertContains(resp, 'name="new_password1"')
        resp = self.client.post(
            self.url,
            {
                "accion": "password",
                "old_password": "ClaveVieja123!",
                "new_password1": "ClaveNueva456!xyz",
                "new_password2": "ClaveNueva456!xyz",
            },
        )
        self.assertRedirects(resp, self.url)
        self.local.refresh_from_db()
        self.assertTrue(self.local.check_password("ClaveNueva456!xyz"))
        # La sesión sigue activa
        self.assertEqual(self.client.get(self.url).status_code, 200)


@override_settings(
    AZURE_CLIENT_ID="cid",
    AZURE_CLIENT_SECRET="sec",
    AZURE_TENANT_ID="ten",
)
class MicrosoftCallbackErroresTests(TestCase):
    def _preparar_state(self):
        session = self.client.session
        session["ms_auth_state"] = "estado-ok"
        session["ms_auth_next"] = "/"
        session.save()

    def _mensajes(self, resp):
        return [str(m) for m in resp.wsgi_request._messages]

    def _assert_login_con_mensaje(self, resp, fragmento):
        self.assertRedirects(resp, reverse("users:login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        mensajes = self._mensajes(resp)
        self.assertTrue(
            any(fragmento in m for m in mensajes), f"{fragmento!r} no en {mensajes}"
        )

    def test_usuario_cancela_access_denied(self):
        self._preparar_state()
        resp = self.client.get(
            reverse("users:microsoft_callback"),
            {
                "state": "estado-ok",
                "error": "access_denied",
                "error_description": "AADSTS65004: The user declined to consent",
            },
        )
        self._assert_login_con_mensaje(resp, "Cancelaste el inicio de sesión")
        self.assertFalse(any("AADSTS" in m for m in self._mensajes(resp)))

    def test_state_invalido_mensaje_en_espanol(self):
        self._preparar_state()
        resp = self.client.get(
            reverse("users:microsoft_callback"), {"state": "otro", "code": "x"}
        )
        self._assert_login_con_mensaje(resp, "validación de seguridad")

    @patch("users.services.microsoft_auth.msal.ConfidentialClientApplication")
    def test_codigo_invalido_o_expirado(self, mock_msal_cls):
        mock_msal_cls.return_value.acquire_token_by_authorization_code.return_value = {
            "error": "invalid_grant",
            "error_description": "AADSTS70008: The provided authorization code expired",
        }
        self._preparar_state()
        resp = self.client.get(
            reverse("users:microsoft_callback"),
            {"state": "estado-ok", "code": "vencido"},
        )
        self._assert_login_con_mensaje(resp, "expirado o ser inválido")
        self.assertFalse(any("AADSTS" in m for m in self._mensajes(resp)))

    @patch("users.views.obtener_perfil_graph")
    @patch("users.views.intercambiar_codigo_por_token")
    def test_graph_falla(self, mock_token, mock_graph):
        mock_token.return_value = {"access_token": "tok"}
        mock_graph.side_effect = MicrosoftAuthError(
            "Error de conexión al consultar el perfil en Microsoft Graph."
        )
        self._preparar_state()
        resp = self.client.get(
            reverse("users:microsoft_callback"),
            {"state": "estado-ok", "code": "ok"},
        )
        self._assert_login_con_mensaje(resp, "Microsoft Graph")


class AccionAdminRecalcularInduccionesTests(TestCase):
    def test_accion_masiva_crea_asignaciones(self):
        pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        unidad = Unidad.objects.create(nombre="ICT")
        empleado = CustomUser.objects.create_user(
            username="emp_accion", password="Password123!", unidad=unidad, pais=pais
        )
        curso = Curso.objects.create(
            titulo="Inducción ICT",
            estado=Curso.Estado.PUBLICADO,
            es_obligatorio=True,
        )
        curso.unidades_objetivo.add(unidad)
        curso.paises_objetivo.add(pais)
        AsignacionCurso.objects.filter(usuario=empleado).delete()

        admin_user = CustomUser.objects.create_superuser(
            username="root_accion", password="Password123!", email="r@nrc.no"
        )
        self.client.force_login(admin_user)

        url = reverse("admin:users_customuser_changelist")
        resp_lista = self.client.get(url)
        self.assertContains(
            resp_lista, "Recalcular inducciones de usuarios seleccionados"
        )

        resp = self.client.post(
            url,
            {
                "action": "recalcular_asignaciones_seleccionados",
                "_selected_action": [str(empleado.pk)],
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(
            AsignacionCurso.objects.filter(usuario=empleado, curso=curso).exists()
        )
        self.assertContains(resp, "Asignaciones recalculadas para 1 usuario(s)")
