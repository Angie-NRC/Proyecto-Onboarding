from io import StringIO
from pathlib import Path
import sqlite3
import tempfile

from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from courses.models import Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, OpcionRespuesta, Pregunta
from users.models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad


class CustomUserModelTests(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="Colombia", codigo="CO")
        self.unidad = Unidad.objects.create(nombre="ICT", descripcion="Tecnología")

    def test_crear_usuario_y_email_repetido_permitido(self):
        u1 = CustomUser.objects.create_user(
            username="admin",
            email="compartido@nrc.no",
            password="Password123!",
            rol=CustomUser.Rol.ADMIN,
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
            self.assertEqual(user_lower.rol, CustomUser.Rol.INSTRUCTOR)
            self.assertEqual(user_upper.rol, CustomUser.Rol.ADMIN)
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
