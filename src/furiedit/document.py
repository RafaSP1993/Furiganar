"""Abrir y guardar documentos: HTML estándar con <ruby>. No importa Qt.

Desde la Fase 6c el archivo lleva, además del texto, los **datos del
documento** (los resaltados con nombre, los estilos de párrafo y, desde la 6e,
los colores de texto con nombre) en un `<script
type="application/json">` dentro del `<head>`, y un `<style>` generado a partir
de ellos. Dos ventajas: el archivo se ve bien en cualquier navegador, y
renombrar un resaltado, cambiarle el color o retocar un estilo no toca el
texto, solo la tabla: en el texto va únicamente el id
(`<mark data-r="r1">`, `<div class="e-titulo1">`, `<span data-c="c1">`).

`css_de_datos` es una función pura (datos -> texto CSS) y se usa en los dos
sitios: para el `<style>` del archivo y para el `<style>` de la vista, que
Python le pasa al editor (`aplicarCSSDatos`). Así no hay dos CSS que puedan
acabar diciendo cosas distintas.

Desde la 6g los datos llevan también el tamaño del furigana (`furigana`, en %
de la letra) y aquí está `importar_texto` (Archivo → Importar texto…). Desde la
6h, la numeración de las páginas (`numeracion`, RF-41).
"""

from __future__ import annotations

import codecs
import copy
import html as html_mod
import json
from pathlib import Path
from typing import Any

import jinja2

from .html_utils import HtmlElement, html_interior, parsear_documento
from .io_utils import atomic_write_text
from .log import get_logger
from .schemas import (
    ALINEACIONES,
    COLOR_VALIDO,
    COLORES_POR_DEFECTO,
    ESPACIADO_MAX,
    ESPACIADO_MIN,
    ESTILO_VACIO,
    ESTILOS_POR_DEFECTO,
    FORMATOS_NUMERO,
    FURIGANA_MAX,
    FURIGANA_MIN,
    FURIGANA_NORMAL,
    ID_VALIDO,
    INTERLINEADO_MAX,
    INTERLINEADO_MIN,
    NUMERACION_POR_DEFECTO,
    NUMERO_INICIO_MAX,
    NUMERO_TEXTO_MAX,
    POSICIONES_NUMERO,
    RESALTADOS_POR_DEFECTO,
    DocumentoDatos,
    NumeracionPaginas,
)
from .services.css_builder import (
    CAJAS_NUMERO,
    ESTILOS_NUMERO,
    FUENTE_NUMERO,
    MEZCLA_OSCURO,
    TAMANO_NUMERO_PX,
    css_de_datos,
    interlineado_minimo,
)
from .textos import nombre_por_defecto

__all__ = [
    "ALINEACIONES",
    "CAJAS_NUMERO",
    "COLORES_POR_DEFECTO",
    "COLOR_VALIDO",
    "DATOS_FIN",
    "DATOS_INI",
    "DATOS_POR_DEFECTO",
    "END",
    "ESPACIADO_MAX",
    "ESPACIADO_MIN",
    "ESTILOS_NUMERO",
    "ESTILOS_POR_DEFECTO",
    "ESTILO_VACIO",
    "FORMATOS_NUMERO",
    "FUENTE_NUMERO",
    "FURIGANA_MAX",
    "FURIGANA_MIN",
    "FURIGANA_NORMAL",
    "ID_VALIDO",
    "INTERLINEADO_MAX",
    "INTERLINEADO_MIN",
    "MEZCLA_OSCURO",
    "NUMERACION_POR_DEFECTO",
    "NUMERO_INICIO_MAX",
    "NUMERO_TEXTO_MAX",
    "POSICIONES_NUMERO",
    "RESALTADOS_POR_DEFECTO",
    "SHIFT_JIS",
    "START",
    "TAMANO_NUMERO_PX",
    "TEMPLATE",
    "UTF8",
    "UTF8_BOM",
    "UTF16",
    "colores",
    "css_de_datos",
    "datos_nuevos",
    "decodificar",
    "estilos",
    "importar_texto",
    "interlineado_minimo",
    "load",
    "normalizar",
    "normalizar_modelo",
    "numero_con_formato",
    "resaltados",
    "save",
    "texto_a_html",
    "texto_numero",
]

logger = get_logger(__name__)

START = '<div id="editor">'
END = "</div></body></html>"
DATOS_INI = '<script type="application/json" id="furiedit-datos">'
DATOS_FIN = "</script>"

TEMPLATE = (
    """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
"""
    + DATOS_INI
    + "{{ datos }}"
    + DATOS_FIN
    + """
<style>
  body { font-family: "Noto Serif JP", "Yu Mincho", "Hiragino Mincho ProN", serif;
         font-size: 20px; line-height: 2.4; padding: 2rem; }
  /* 禁則処理: ninguna línea empieza por 、。」, kana pequeña (っゃ…) ni ー. */
  #editor { white-space: pre-wrap; line-break: strict; }
  /* 縦中横: de 2 a 4 cifras en una casilla del texto vertical. */
  .tcy { text-combine-upright: all; }
  /* La lectura no hereda los puntos de énfasis ni el espaciado entre caracteres. */
  rt { font-size: 0.5em; -webkit-text-emphasis: none; text-emphasis: none;
        letter-spacing: normal; }
  /* Puntos de énfasis (傍点). Sin esta regla, un <em> se vería en cursiva, que
     en japonés no se usa. La misma regla está en editor.html: esa es la de la
     vista y esta la del documento guardado. */
  em.bouten { font-style: normal;
         -webkit-text-emphasis: filled sesame; text-emphasis: filled sesame;
         -webkit-text-emphasis-position: under right; text-emphasis-position: under right; }
  /* El resaltado no cambia el color de la letra, y se imprime: sin
     print-color-adjust el navegador no pinta los fondos al imprimir. */
  mark { color: inherit; background: transparent;
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  /* Salto de página (Fase 6g): una línea en pantalla; al imprimir, la hoja
     acaba ahí y el salto no ocupa nada (CSS probado en la 6h.1). */
  .salto { break-after: page; border-top: 1px dashed #999; margin: 1em 0; }
  @media print { .salto { border: 0; height: 0; margin: 0; } }
{{ estilo }}
</style></head>
<body>"""
    + START
    + "{{ content }}"
    + END
)
_PLANTILLA = jinja2.Environment(autoescape=False).from_string(TEMPLATE)


def resaltados(datos: dict[str, Any]) -> list[dict[str, Any]]:
    """Los resaltados de unos datos ya normalizados."""
    val = datos.get("resaltados", [])
    return val if isinstance(val, list) else []


def estilos(datos: dict[str, Any]) -> list[dict[str, Any]]:
    """Los estilos de párrafo de unos datos ya normalizados (Normal primero)."""
    val = datos.get("estilos", [])
    return val if isinstance(val, list) else []


def colores(datos: dict[str, Any]) -> list[dict[str, Any]]:
    """Los colores de texto con nombre de unos datos ya normalizados."""
    val = datos.get("colores", [])
    return val if isinstance(val, list) else []


def normalizar_modelo(datos: Any) -> DocumentoDatos:
    """Devuelve el modelo Pydantic ``DocumentoDatos`` validado y normalizado."""
    return DocumentoDatos.desde_bruto(datos)


def normalizar(datos: Any) -> dict[str, Any]:
    """Datos de un archivo cualquiera -> datos usables como diccionario normalizado.

    Lo que no se entiende se descarta (y si no queda nada, se usan los valores
    por defecto). Las claves que no conoce se conservan tal cual, para no
    perder lo que escriba una versión posterior.
    """
    return normalizar_modelo(datos).model_dump()


def numero_con_formato(v: int, formato: str) -> str:
    """Un número de página como lo escribe el PDF: 12, １２ o 十二. Es lo mismo
    que hacen numeroConFormato (editor.html) y counter(page, …) en @page."""
    if formato == "ancho":
        return "".join(chr(ord(c) + 0xFEE0) if c.isdigit() else c for c in str(v))
    if formato == "kanji":
        return _numero_kanji(v)
    return str(v)


def _numero_kanji(v: int) -> str:
    """Como counter(page, japanese-informal): 一 … 十 十一 … 百 … 千 (sin 一
    delante de 十, 百 y 千), hasta 9999; más allá, en cifras."""
    if v <= 0 or v > 9999:
        return str(v)
    cifras = "〇一二三四五六七八九"
    s = ""
    for valor, signo in ((1000, "千"), (100, "百"), (10, "十")):
        c = v // valor % 10
        if c:
            s += (cifras[c] if c > 1 else "") + signo
    return s + (cifras[v % 10] if v % 10 else "")


def texto_numero(numeracion: dict[str, Any], k: int, total: int) -> str:
    """El texto del número de la hoja k (desde 0) de un documento de total
    hojas; "" si esa hoja no lleva número."""
    n = NumeracionPaginas.desde_bruto(numeracion)
    if not n.activa or (k == 0 and not n.primera):
        return ""
    texto = numero_con_formato(n.inicio + k, n.formato)
    if n.total:
        texto += " / " + numero_con_formato(total, n.formato)
    return n.prefijo + texto + n.sufijo


def save(path: str, editor_html: str, datos: dict[str, Any] | None = None) -> None:
    """Guarda el contenido del editor como un archivo HTML autocontenido (escritura atómica)."""
    normalizados = normalizar(datos)
    contenido = _PLANTILLA.render(
        datos=_json_para_html(normalizados),
        estilo=css_de_datos(normalizados),
        content=editor_html,
    )
    atomic_write_text(path, contenido, encoding="utf-8")


def load(path: str) -> tuple[str, dict[str, Any]]:
    """Devuelve (contenido del editor, datos del documento).

    Los documentos de antes de la Fase 6c no llevan datos: se abren con los de
    por defecto. Lanza ValueError si el archivo no lo generó save() (no tiene el
    <div id="editor">).

    El contenido se lee con lxml (el mismo DOM; la forma puede cambiar: comillas de
    los atributos, &nbsp; como carácter). Si lxml no puede escribirlo (una etiqueta
    inválida), se saca tal cual de entre START y END, como antes de la Fase 2.
    """
    text = Path(path).read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(_NO_ES_DOCUMENTO)
    doc = parsear_documento(text)
    editor = doc.get_element_by_id("editor", None)
    if editor is None:
        raise ValueError(_NO_ES_DOCUMENTO)
    try:
        html = html_interior(editor)
    except ValueError:
        if START not in text or END not in text:
            raise ValueError(_NO_ES_DOCUMENTO) from None
        logger.warning("HTML con etiquetas inválidas en %s: se lee el contenido tal cual.", path)
        html = text.split(START, 1)[1].rsplit(END, 1)[0]
    return html, normalizar(_datos_de(doc))


_NO_ES_DOCUMENTO = "El archivo no es un documento de FuriEdit."


def _json_para_html(datos: dict[str, Any]) -> str:
    """JSON para meter dentro de un <script>: sin «<», que cerraría la etiqueta."""
    return json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c")


def _datos_de(doc: HtmlElement) -> Any:
    el = doc.get_element_by_id("furiedit-datos", None)
    if el is None:
        return None
    try:
        return json.loads(el.text_content())
    except ValueError:
        logger.warning("Datos JSON corruptos en el documento; se usarán los valores por defecto.")
        return None


# ---------- importar texto plano (Fase 6g) ----------

UTF8, UTF8_BOM, UTF16, SHIFT_JIS = "UTF-8", "UTF-8 (con BOM)", "UTF-16", "Shift-JIS"


def decodificar(datos: bytes) -> tuple[str, str]:
    """bytes de un .txt -> (texto, codificación elegida)."""
    if datos.startswith(codecs.BOM_UTF8):
        return datos[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace"), UTF8_BOM
    if datos.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return datos.decode("utf-16", errors="replace"), UTF16
    try:
        return datos.decode("utf-8"), UTF8
    except UnicodeDecodeError:
        pass
    try:
        return datos.decode("cp932"), SHIFT_JIS
    except UnicodeDecodeError:
        return datos.decode("cp932", errors="replace"), SHIFT_JIS + " (con caracteres que no se pudieron leer)"


def texto_a_html(texto: str) -> str:
    """Texto plano -> contenido del editor: un <div> por línea."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    if texto.endswith("\n"):
        texto = texto[:-1]
    if not texto:
        return ""
    return "".join(
        f"<div>{html_mod.escape(linea, quote=False)}</div>" if linea else "<div><br></div>"
        for linea in texto.replace("\u200b", "").split("\n")
    )


def importar_texto(path: str) -> tuple[str, str]:
    """Lee un .txt -> (contenido del editor, codificación elegida)."""
    texto, codificacion = decodificar(Path(path).read_bytes())
    return texto_a_html(texto), codificacion


DATOS_POR_DEFECTO: dict[str, Any] = normalizar({})


def datos_nuevos() -> dict[str, Any]:
    """Los datos de un documento nuevo (RF-43, criterio 6): los de `DATOS_POR_DEFECTO`, con los nombres de los
    estilos, los resaltados y los colores en el idioma de la interfaz (`textos.nombre_por_defecto`). Los documentos
    que se abren conservan los suyos: solo se llama al crear uno."""
    datos = copy.deepcopy(DATOS_POR_DEFECTO)
    for tabla in ("estilos", "resaltados", "colores"):
        for fila in datos[tabla]:
            fila["nombre"] = nombre_por_defecto(tabla, fila["id"], fila["nombre"])
    return datos
