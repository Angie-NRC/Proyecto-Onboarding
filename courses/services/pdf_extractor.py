"""Extracción estructurada de texto desde PDFs para el generador de cursos."""

import re
from collections import Counter
from dataclasses import dataclass, field
from math import ceil

import pymupdf

MAX_CARACTERES_BLOQUE = 6000
FACTOR_TITULO = 1.2
# Porcentaje de la altura de página que se considera zona de cabecera o pie.
ZONA_MARGEN = 0.10
PATRON_NUMERACION = re.compile(
    r"^(\d+(\.\d+)*[\.\)]?\s+\S|cap[ií]tulo\s+\d+|m[oó]dulo\s+\d+|secci[oó]n\s+\d+)",
    re.IGNORECASE,
)


@dataclass
class Seccion:
    """Sección del documento: un título y sus bloques de texto."""

    titulo: str
    bloques: list[str] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "\n".join(self.bloques)


@dataclass
class _Linea:
    texto: str
    tamano: float
    pagina: int
    en_margen: bool


def _leer_lineas(origen) -> tuple[list[_Linea], int]:
    """Devuelve las líneas del PDF con su tamaño de letra y si están en cabecera/pie.

    `origen` puede ser bytes o una ruta a archivo.
    """
    if isinstance(origen, (bytes, bytearray)):
        doc = pymupdf.open(stream=bytes(origen), filetype="pdf")
    else:
        doc = pymupdf.open(origen)

    lineas: list[_Linea] = []
    with doc:
        total_paginas = doc.page_count
        for numero, pagina in enumerate(doc, start=1):
            alto = pagina.rect.height
            for bloque in pagina.get_text("dict")["blocks"]:
                if bloque.get("type") != 0:
                    continue
                for linea in bloque["lines"]:
                    spans = [s for s in linea["spans"] if s["text"].strip()]
                    if not spans:
                        continue
                    texto = " ".join(s["text"].strip() for s in spans)
                    tamano = max(s["size"] for s in spans)
                    y_medio = (linea["bbox"][1] + linea["bbox"][3]) / 2
                    en_margen = (
                        y_medio < alto * ZONA_MARGEN
                        or y_medio > alto * (1 - ZONA_MARGEN)
                    )
                    lineas.append(_Linea(texto, tamano, numero, en_margen))
    return lineas, total_paginas


def _clave_repetida(texto: str) -> str:
    """Normaliza un texto quitando números para detectar pies como 'Página 3 de 10'."""
    return re.sub(r"\d+", "#", texto).strip().lower()


def _quitar_cabeceras_y_pies(lineas: list[_Linea], total_paginas: int) -> list[_Linea]:
    """Elimina líneas de margen que se repiten en la mayoría de las páginas."""
    if total_paginas < 2:
        return [l for l in lineas if not l.en_margen]

    minimo_paginas = max(2, ceil(total_paginas / 2))
    paginas_por_clave: dict[str, set[int]] = {}
    for linea in lineas:
        if linea.en_margen:
            paginas_por_clave.setdefault(_clave_repetida(linea.texto), set()).add(
                linea.pagina
            )

    repetidas = {
        clave for clave, paginas in paginas_por_clave.items()
        if len(paginas) >= minimo_paginas
    }
    resultado = []
    for linea in lineas:
        if linea.en_margen and _clave_repetida(linea.texto) in repetidas:
            continue
        if linea.en_margen and re.fullmatch(r"\d+", linea.texto.strip()):
            continue  # número de página suelto
        resultado.append(linea)
    return resultado


def _tamano_cuerpo(lineas: list[_Linea]) -> float:
    """Tamaño de letra más frecuente ponderado por cantidad de caracteres."""
    conteo: Counter[float] = Counter()
    for linea in lineas:
        conteo[round(linea.tamano, 1)] += len(linea.texto)
    return conteo.most_common(1)[0][0] if conteo else 0.0


def _es_titulo(linea: _Linea, tamano_cuerpo: float) -> bool:
    if tamano_cuerpo and linea.tamano >= tamano_cuerpo * FACTOR_TITULO:
        return True
    return bool(PATRON_NUMERACION.match(linea.texto.strip())) and len(linea.texto) <= 120


def _partir_texto(texto: str, max_caracteres: int) -> list[str]:
    """Parte un texto en bloques de como máximo `max_caracteres`, respetando líneas."""
    bloques: list[str] = []
    actual = ""
    for fragmento in texto.split("\n"):
        while len(fragmento) > max_caracteres:
            corte = fragmento.rfind(" ", 0, max_caracteres)
            corte = corte if corte > 0 else max_caracteres
            if actual:
                bloques.append(actual)
                actual = ""
            bloques.append(fragmento[:corte].strip())
            fragmento = fragmento[corte:].strip()
        candidato = f"{actual}\n{fragmento}" if actual else fragmento
        if len(candidato) > max_caracteres and actual:
            bloques.append(actual)
            actual = fragmento
        else:
            actual = candidato
    if actual.strip():
        bloques.append(actual.strip())
    return bloques


def extraer_estructura_pdf(
    origen, max_caracteres_bloque: int = MAX_CARACTERES_BLOQUE
) -> list[Seccion]:
    """Extrae secciones con títulos y bloques de texto de un PDF.

    Quita cabeceras y pies repetidos, detecta títulos por tamaño de letra o
    numeración, y reparte el texto en bloques de tamaño acotado.
    """
    lineas, total_paginas = _leer_lineas(origen)
    lineas = _quitar_cabeceras_y_pies(lineas, total_paginas)
    tamano_cuerpo = _tamano_cuerpo(lineas)

    secciones: list[Seccion] = []
    titulo: str | None = None
    cuerpo: list[str] = []
    ultimo_fue_titulo = False

    def cerrar_seccion():
        nonlocal titulo, cuerpo
        bloques = _partir_texto("\n".join(cuerpo), max_caracteres_bloque)
        if bloques:
            secciones.append(Seccion(titulo=titulo or "Introducción", bloques=bloques))
        titulo = None
        cuerpo = []

    for linea in lineas:
        if _es_titulo(linea, tamano_cuerpo):
            texto = linea.texto.strip()
            if ultimo_fue_titulo and titulo is not None:
                # Un título de varias líneas forma un solo título.
                titulo = f"{titulo} {texto}"
            else:
                cerrar_seccion()
                titulo = texto
            ultimo_fue_titulo = True
        else:
            cuerpo.append(linea.texto.strip())
            ultimo_fue_titulo = False

    cerrar_seccion()
    return secciones
