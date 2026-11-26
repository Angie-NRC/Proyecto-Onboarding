from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone as dt_timezone
from pathlib import Path
import sqlite3

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from courses.models import Curso, Leccion, Modulo, ProgresoLeccion
from quizzes.models import Examen, IntentoExamen, OpcionRespuesta, Pregunta
from users.models import CustomUser, Pais, Unidad


def _parse_utc_datetime(raw_value):
    """Convierte un timestamp string/datetime de SQLite en datetime aware UTC."""
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, datetime):
        dt = raw_value
    else:
        dt = datetime.fromisoformat(str(raw_value).strip())
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, dt_timezone.utc)
    return dt


def _map_rol(texto_rol, is_superuser, is_staff):
    """Mapea el rol legacy o permisos Django al TextChoices de CustomUser."""
    if texto_rol:
        normalizado = texto_rol.strip().lower()
        if normalizado == "admin":
            return CustomUser.Rol.ADMIN
        if normalizado == "instructor":
            return CustomUser.Rol.INSTRUCTOR
        return CustomUser.Rol.EMPLEADO
    if is_superuser or is_staff:
        return CustomUser.Rol.ADMIN
    return CustomUser.Rol.EMPLEADO


def _track(stats, clave, creado):
    sufijo = "creados" if creado else "actualizados"
    stats[f"{clave}_{sufijo}"] += 1


class Command(BaseCommand):
    help = "Migra datos desde db.sqlite3 legacy hacia PostgreSQL de forma idempotente."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sqlite",
            default=str(Path(settings.BASE_DIR) / "db.sqlite3"),
            help="Ruta al archivo db.sqlite3 legacy.",
        )

    def handle(self, *args, **options):
        sqlite_path = Path(options["sqlite"]).resolve()
        if not sqlite_path.is_file():
            raise CommandError(f"No se encontró el archivo SQLite: {sqlite_path}")

        stats = defaultdict(int)
        sqlite_uri = f"{sqlite_path.as_uri()}?mode=ro"

        with closing(sqlite3.connect(sqlite_uri, uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            with transaction.atomic():
                paises_map = self._migrar_paises(conn, stats)
                unidades_map = self._migrar_unidades(conn, paises_map, stats)
                legacy_user_map = self._migrar_usuarios(
                    conn, paises_map, unidades_map, stats
                )
                cursos_map = self._migrar_cursos(
                    conn, paises_map, unidades_map, stats
                )
                modulos_map = self._migrar_modulos(conn, cursos_map, stats)
                videos_map, lecciones_por_curso = self._migrar_lecciones(
                    conn, modulos_map, stats
                )
                examenes_map = self._migrar_evaluaciones(conn, videos_map, stats)
                self._migrar_intentos(conn, legacy_user_map, examenes_map, stats)
                self._migrar_progresos(
                    conn, legacy_user_map, lecciones_por_curso, stats
                )

        self._imprimir_resumen(stats)

    def _migrar_paises(self, conn, stats):
        paises_map = {}
        rows = conn.execute(
            "SELECT id, nombrePais FROM WebDjango_pais ORDER BY id"
        ).fetchall()
        for row in rows:
            nombre = (row["nombrePais"] or "").strip() or f"Pais {row['id']}"
            pais, creado = Pais.objects.get_or_create(nombre=nombre)
            _track(stats, "paises", creado)
            paises_map[row["id"]] = pais
        return paises_map

    def _migrar_unidades(self, conn, paises_map, stats):
        unidades_map = {}
        paises_por_unidad = defaultdict(list)
        for rel in conn.execute(
            "SELECT unidad_id, pais_id FROM WebDjango_unidad_paises"
        ).fetchall():
            pais = paises_map.get(rel["pais_id"])
            if pais is not None:
                paises_por_unidad[rel["unidad_id"]].append(pais)

        rows = conn.execute(
            "SELECT id, nombreUnidad, icono FROM WebDjango_unidad ORDER BY id"
        ).fetchall()
        for row in rows:
            nombre = (row["nombreUnidad"] or "").strip() or f"Unidad {row['id']}"
            unidad, creado = Unidad.objects.update_or_create(
                nombre=nombre,
                defaults={"icono": row["icono"] or ""},
            )
            unidad.paises.set(paises_por_unidad.get(row["id"], []))
            _track(stats, "unidades", creado)
            unidades_map[row["id"]] = unidad
        return unidades_map

    def _migrar_usuarios(self, conn, paises_map, unidades_map, stats):
        users_by_username = {}
        auth_rows = conn.execute(
            """
            SELECT id, username, password, email, first_name, last_name,
                   is_staff, is_superuser, is_active, date_joined, last_login
            FROM auth_user
            ORDER BY id
            """
        ).fetchall()

        for row in auth_rows:
            is_staff = bool(row["is_staff"])
            is_superuser = bool(row["is_superuser"])
            defaults = {
                "password": row["password"],
                "email": row["email"] or "",
                "first_name": row["first_name"] or "",
                "last_name": row["last_name"] or "",
                "is_staff": is_staff,
                "is_superuser": is_superuser,
                "is_active": bool(row["is_active"]),
                "date_joined": _parse_utc_datetime(row["date_joined"])
                or timezone.now(),
                "last_login": _parse_utc_datetime(row["last_login"]),
                "rol": _map_rol(None, is_superuser, is_staff),
            }
            user, creado = CustomUser.objects.update_or_create(
                username=row["username"],
                defaults=defaults,
            )
            _track(stats, "usuarios", creado)
            users_by_username[row["username"]] = user

        legacy_user_map = {}
        perfil_rows = conn.execute(
            """
            SELECT u.id, u.nombreUser, u.cargo, u.paisUser_id, u.Unidad_idUnidad_id,
                   r.rol AS rol_texto
            FROM WebDjango_user u
            LEFT JOIN WebDjango_rol r ON u.ROL_idrol_id = r.id
            ORDER BY u.id
            """
        ).fetchall()

        for perfil in perfil_rows:
            username = perfil["nombreUser"]
            custom_user = users_by_username.get(username)
            if custom_user is None:
                stats["perfiles_omitidos"] += 1
                self.stdout.write(
                    self.style.WARNING(
                        f"Perfil legacy id={perfil['id']} ('{username}') sin auth_user coincidente: omitido."
                    )
                )
                continue

            custom_user.cargo = (perfil["cargo"] or "").strip()
            custom_user.pais = paises_map.get(perfil["paisUser_id"])
            custom_user.unidad = unidades_map.get(perfil["Unidad_idUnidad_id"])
            custom_user.rol = _map_rol(
                perfil["rol_texto"],
                custom_user.is_superuser,
                custom_user.is_staff,
            )
            custom_user.save(
                update_fields=["cargo", "pais", "unidad", "rol"]
            )
            stats["perfiles_vinculados"] += 1
            legacy_user_map[perfil["id"]] = custom_user

        return legacy_user_map

    def _migrar_cursos(self, conn, paises_map, unidades_map, stats):
        unidades_por_modulo = defaultdict(list)
        for rel in conn.execute(
            "SELECT modulo_id, unidad_id FROM WebDjango_modulo_unidadModulos"
        ).fetchall():
            unidad = unidades_map.get(rel["unidad_id"])
            if unidad is not None:
                unidades_por_modulo[rel["modulo_id"]].append(unidad)

        paises_por_modulo = defaultdict(list)
        for rel in conn.execute(
            "SELECT modulo_id, pais_id FROM WebDjango_modulo_paisModulos"
        ).fetchall():
            pais = paises_map.get(rel["pais_id"])
            if pais is not None:
                paises_por_modulo[rel["modulo_id"]].append(pais)

        cursos_map = {}
        rows = conn.execute(
            """
            SELECT id, nombre, descripcionModulo, imagenModulo
            FROM WebDjango_modulo
            ORDER BY id
            """
        ).fetchall()
        for row in rows:
            titulo = (row["nombre"] or "").strip() or f"Curso legacy {row['id']}"
            portada = row["imagenModulo"] or ""
            curso, creado = Curso.objects.update_or_create(
                titulo=titulo,
                portada=portada,
                defaults={
                    "descripcion": row["descripcionModulo"] or "",
                    "estado": Curso.Estado.PUBLICADO,
                },
            )
            curso.unidades_objetivo.set(unidades_por_modulo.get(row["id"], []))
            curso.paises_objetivo.set(paises_por_modulo.get(row["id"], []))
            _track(stats, "cursos", creado)
            cursos_map[row["id"]] = curso

        return cursos_map

    def _migrar_modulos(self, conn, cursos_map, stats):
        modulos_map = {}
        contadores = defaultdict(int)
        rows = conn.execute(
            """
            SELECT id, nombreCurso, moduloCurso_id
            FROM WebDjango_curso
            ORDER BY moduloCurso_id, id
            """
        ).fetchall()
        for row in rows:
            curso = cursos_map.get(row["moduloCurso_id"])
            if curso is None:
                stats["modulos_omitidos"] += 1
                continue
            contadores[curso.id] += 1
            orden = contadores[curso.id]
            titulo = (row["nombreCurso"] or "").strip() or f"Módulo legacy {row['id']}"
            modulo, creado = Modulo.objects.update_or_create(
                curso=curso,
                titulo=titulo,
                orden=orden,
                defaults={"descripcion": ""},
            )
            _track(stats, "modulos", creado)
            modulos_map[row["id"]] = modulo
        return modulos_map

    def _migrar_lecciones(self, conn, modulos_map, stats):
        videos_map = {}
        lecciones_por_curso = defaultdict(list)
        contadores = defaultdict(int)
        rows = conn.execute(
            """
            SELECT id, nombreVideo, video, ordenVideos, curso_id
            FROM WebDjango_videos
            ORDER BY curso_id, ordenVideos, id
            """
        ).fetchall()
        for row in rows:
            modulo = modulos_map.get(row["curso_id"])
            if modulo is None:
                stats["lecciones_omitidas"] += 1
                continue
            contadores[modulo.id] += 1
            orden = contadores[modulo.id]
            titulo = (row["nombreVideo"] or "").strip() or f"Lección legacy {row['id']}"
            ruta_video = row["video"] or ""
            lookup = (
                {"modulo": modulo, "archivo_video": ruta_video}
                if ruta_video
                else {"modulo": modulo, "titulo": titulo, "orden": orden}
            )
            leccion, creado = Leccion.objects.update_or_create(
                **lookup,
                defaults={
                    "titulo": titulo,
                    "tipo": Leccion.Tipo.VIDEO,
                    "archivo_video": ruta_video,
                    "orden": orden,
                },
            )
            _track(stats, "lecciones", creado)
            videos_map[row["id"]] = leccion
            lecciones_por_curso[row["curso_id"]].append((row["id"], leccion))
        return videos_map, lecciones_por_curso

    def _migrar_evaluaciones(self, conn, videos_map, stats):
        conteo_preguntas = {
            r["examen_id"]: r["total"]
            for r in conn.execute(
                "SELECT examen_id, COUNT(*) AS total FROM WebDjango_preguntaexamen GROUP BY examen_id"
            ).fetchall()
        }

        examenes_map = {}
        for row in conn.execute(
            "SELECT id, tituloExamen, video_id FROM WebDjango_examen ORDER BY id"
        ).fetchall():
            if conteo_preguntas.get(row["id"], 0) < 1:
                stats["examenes_omitidos"] += 1
                continue
            leccion = videos_map.get(row["video_id"])
            if leccion is None:
                stats["examenes_omitidos"] += 1
                continue
            titulo = (row["tituloExamen"] or "").strip() or f"Examen legacy {row['id']}"
            examen, creado = Examen.objects.update_or_create(
                modulo=leccion.modulo,
                titulo=titulo,
                defaults={"curso": None},
            )
            _track(stats, "examenes", creado)
            examenes_map[row["id"]] = examen

        preguntas_map = {}
        orden_por_examen = defaultdict(int)
        for row in conn.execute(
            "SELECT id, textoPregunta, examen_id FROM WebDjango_preguntaexamen ORDER BY examen_id, id"
        ).fetchall():
            examen = examenes_map.get(row["examen_id"])
            if examen is None:
                continue
            orden_por_examen[examen.id] += 1
            pregunta, creado = Pregunta.objects.update_or_create(
                examen=examen,
                texto=(row["textoPregunta"] or "").strip(),
                defaults={
                    "tipo": Pregunta.Tipo.OPCION_UNICA,
                    "puntos": 1,
                    "orden": orden_por_examen[examen.id],
                },
            )
            _track(stats, "preguntas", creado)
            preguntas_map[row["id"]] = pregunta

        for row in conn.execute(
            "SELECT id, textoOpcion, opcionCorrecta, pregunta_id FROM WebDjango_opcionexamen ORDER BY id"
        ).fetchall():
            pregunta = preguntas_map.get(row["pregunta_id"])
            if pregunta is None:
                continue
            _, creado = OpcionRespuesta.objects.update_or_create(
                pregunta=pregunta,
                texto=(row["textoOpcion"] or "").strip(),
                defaults={"es_correcta": bool(row["opcionCorrecta"])},
            )
            _track(stats, "opciones", creado)

        return examenes_map

    def _migrar_intentos(self, conn, legacy_user_map, examenes_map, stats):
        rows = conn.execute(
            """
            SELECT id, puntaje, aprobado, intento, examen_id, usuario_id
            FROM WebDjango_resultadocuestionario
            ORDER BY id
            """
        ).fetchall()
        for row in rows:
            usuario = legacy_user_map.get(row["usuario_id"])
            examen = examenes_map.get(row["examen_id"])
            if usuario is None or examen is None:
                stats["intentos_omitidos"] += 1
                continue
            _, creado = IntentoExamen.objects.update_or_create(
                usuario=usuario,
                examen=examen,
                numero_intento=row["intento"],
                defaults={
                    "puntaje_obtenido": row["puntaje"],
                    "aprobado": bool(row["aprobado"]),
                },
            )
            _track(stats, "intentos", creado)

    def _migrar_progresos(
        self, conn, legacy_user_map, lecciones_por_curso, stats
    ):
        rows = conn.execute(
            """
            SELECT id, curso_id, ultimo_video_id, usuario_id
            FROM WebDjango_progresocurso
            ORDER BY id
            """
        ).fetchall()
        for row in rows:
            usuario = legacy_user_map.get(row["usuario_id"])
            ultimo_video_id = row["ultimo_video_id"]
            if usuario is None or ultimo_video_id is None:
                stats["progresos_omitidos"] += 1
                continue

            lista = lecciones_por_curso.get(row["curso_id"], [])
            idx_objetivo = next(
                (i for i, (vid, _) in enumerate(lista) if vid == ultimo_video_id),
                None,
            )
            if idx_objetivo is None:
                stats["progresos_omitidos"] += 1
                continue

            for _, leccion in lista[: idx_objetivo + 1]:
                _, creado = ProgresoLeccion.objects.update_or_create(
                    usuario=usuario,
                    leccion=leccion,
                    defaults={"completado": True},
                )
                _track(stats, "progresos_leccion", creado)

    def _imprimir_resumen(self, stats):
        self.stdout.write(self.style.SUCCESS("=== Resumen de migración legacy ==="))
        for clave in sorted(stats.keys()):
            self.stdout.write(f"  {clave}: {stats[clave]}")
