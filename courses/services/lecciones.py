import os
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from django.utils.html import escape as html_escape

from courses.models import Curso, Leccion
from users.models import CustomUser

_RE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_RE_ITALIC = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_RE_CODE = re.compile(r"`([^`]+)`")


def usuario_puede_ver_curso(usuario: Any, curso: Curso) -> bool:
    """Valida si el usuario tiene permiso para visualizar el contenido del curso."""
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return False
    if (
        usuario.is_superuser
        or usuario.is_staff
        or getattr(usuario, "rol", None)
        in (CustomUser.Rol.ADMIN, CustomUser.Rol.INSTRUCTOR)
    ):
        return True
    return curso.estado == Curso.Estado.PUBLICADO


def resolver_embed_video(url: str) -> dict[str, Any]:
    """Valida URLs HTTP/HTTPS y normaliza embeds de YouTube, Vimeo, Loom y Drive."""
    if not url or not isinstance(url, str):
        return {"valido": False, "proveedor": None, "embed_url": ""}

    limpia = url.strip()
    parsed = urlparse(limpia)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return {"valido": False, "proveedor": None, "embed_url": ""}

    host = parsed.netloc.lower()
    path = parsed.path.strip("/")
    partes = [p for p in path.split("/") if p]

    # YouTube
    if host in ("youtu.be", "www.youtu.be"):
        if partes:
            return {
                "valido": True,
                "proveedor": "youtube",
                "embed_url": f"https://www.youtube.com/embed/{partes[0]}",
            }
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        video_id = None
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif len(partes) >= 2 and partes[0] in ("embed", "shorts", "live"):
            video_id = partes[1]
        if video_id:
            return {
                "valido": True,
                "proveedor": "youtube",
                "embed_url": f"https://www.youtube.com/embed/{video_id}",
            }

    # Vimeo
    if "vimeo.com" in host and partes:
        video_id = partes[1] if partes[0] == "video" and len(partes) >= 2 else partes[-1]
        if video_id.isdigit():
            return {
                "valido": True,
                "proveedor": "vimeo",
                "embed_url": f"https://player.vimeo.com/video/{video_id}",
            }

    # Loom
    if "loom.com" in host and len(partes) >= 2 and partes[0] in ("share", "embed"):
        return {
            "valido": True,
            "proveedor": "loom",
            "embed_url": f"https://www.loom.com/embed/{partes[1]}",
        }

    # Google Drive
    if "drive.google.com" in host:
        file_id = None
        if len(partes) >= 3 and partes[0] == "file" and partes[1] == "d":
            file_id = partes[2]
        elif parsed.path == "/open":
            file_id = parse_qs(parsed.query).get("id", [None])[0]
        if file_id:
            return {
                "valido": True,
                "proveedor": "drive",
                "embed_url": f"https://drive.google.com/file/d/{file_id}/preview",
            }

    return {"valido": True, "proveedor": "externo", "embed_url": limpia}


def _formatear_inline_seguro(texto_escapado: str) -> str:
    texto_escapado = _RE_CODE.sub(r"<code>\1</code>", texto_escapado)
    texto_escapado = _RE_BOLD.sub(r"<strong>\1</strong>", texto_escapado)
    texto_escapado = _RE_ITALIC.sub(r"<em>\1</em>", texto_escapado)
    return texto_escapado


def renderizar_lectura_segura(texto: str) -> str:
    """Convierte Markdown básico en HTML seguro escapando cualquier etiqueta previa."""
    if not texto or not texto.strip():
        return ""

    escapado = html_escape(texto)
    lineas = escapado.splitlines()
    salida: list[str] = []
    en_lista = False
    en_cita = False
    parrafo_actual: list[str] = []

    def cerrar_parrafo():
        if parrafo_actual:
            contenido = "<br>".join(_formatear_inline_seguro(l) for l in parrafo_actual)
            salida.append(f"<p>{contenido}</p>")
            parrafo_actual.clear()

    def cerrar_lista():
        nonlocal en_lista
        if en_lista:
            salida.append("</ul>")
            en_lista = False

    def cerrar_cita():
        nonlocal en_cita
        if en_cita:
            salida.append("</blockquote>")
            en_cita = False

    for linea_raw in lineas:
        linea = linea_raw.strip()
        if not linea:
            cerrar_parrafo()
            cerrar_lista()
            cerrar_cita()
            continue

        if linea.startswith("### "):
            cerrar_parrafo()
            cerrar_lista()
            cerrar_cita()
            salida.append(f"<h3>{_formatear_inline_seguro(linea[4:])}</h3>")
        elif linea.startswith("## "):
            cerrar_parrafo()
            cerrar_lista()
            cerrar_cita()
            salida.append(f"<h2>{_formatear_inline_seguro(linea[3:])}</h2>")
        elif linea.startswith("# "):
            cerrar_parrafo()
            cerrar_lista()
            cerrar_cita()
            salida.append(f"<h1>{_formatear_inline_seguro(linea[2:])}</h1>")
        elif linea.startswith("&gt; "):
            cerrar_parrafo()
            cerrar_lista()
            if not en_cita:
                salida.append("<blockquote>")
                en_cita = True
            salida.append(f"<p>{_formatear_inline_seguro(linea[5:])}</p>")
        elif linea.startswith("- ") or linea.startswith("* "):
            cerrar_parrafo()
            cerrar_cita()
            if not en_lista:
                salida.append("<ul>")
                en_lista = True
            salida.append(f"<li>{_formatear_inline_seguro(linea[2:])}</li>")
        else:
            cerrar_lista()
            cerrar_cita()
            parrafo_actual.append(linea)

    cerrar_parrafo()
    cerrar_lista()
    cerrar_cita()
    return "\n".join(salida)


def preparar_contexto_leccion(leccion: Leccion) -> dict[str, Any]:
    """Construye el contexto de renderizado según el tipo polimórfico de la lección."""
    base: dict[str, Any] = {
        "tipo": leccion.tipo,
        "titulo": leccion.titulo,
        "duracion_minutos": leccion.duracion_minutos,
    }

    if leccion.tipo == Leccion.Tipo.VIDEO:
        archivo_url = leccion.archivo_video.url if leccion.archivo_video else ""
        if leccion.video_url and leccion.video_url.strip():
            embed = resolver_embed_video(leccion.video_url)
            if embed["valido"]:
                base.update(
                    {
                        "modo": "embed",
                        "embed_url": embed["embed_url"],
                        "proveedor": embed["proveedor"],
                        "archivo_url": archivo_url,
                    }
                )
                return base
        base.update(
            {
                "modo": "archivo",
                "embed_url": "",
                "proveedor": None,
                "archivo_url": archivo_url,
            }
        )
        return base

    if leccion.tipo == Leccion.Tipo.LECTURA:
        base.update(
            {
                "html_lectura": renderizar_lectura_segura(leccion.contenido_texto),
                "texto_plano": leccion.contenido_texto,
            }
        )
        return base

    if leccion.tipo == Leccion.Tipo.DOCUMENTO:
        archivo_url = leccion.archivo_documento.url if leccion.archivo_documento else ""
        nombre_archivo = (
            os.path.basename(leccion.archivo_documento.name)
            if leccion.archivo_documento
            else ""
        )
        extension = os.path.splitext(nombre_archivo)[1].lower() if nombre_archivo else ""
        base.update(
            {
                "archivo_url": archivo_url,
                "nombre_archivo": nombre_archivo,
                "extension": extension,
                "es_pdf": extension == ".pdf",
            }
        )
        return base

    return base
