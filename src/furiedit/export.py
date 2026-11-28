"""Exportación a HTML independiente y a texto plano. No importa Qt.

(La exportación a PDF la hace Chromium desde la ventana: ver main_window.py.)
"""

from __future__ import annotations

from typing import Any

from . import document
from .html_utils import HtmlElement, es_elemento, etiqueta, parsear_fragmento
from .io_utils import atomic_write_text


def export_html(path: str, editor_html: str, datos: dict[str, Any] | None = None) -> None:
    """Copia independiente del documento (mismo formato que Guardar)."""
    document.save(path, editor_html, datos)


def export_text(path: str, editor_html: str, datos: dict[str, Any] | None = None) -> None:
    """Texto plano: `datos` no se usa (está para que todos exporten igual)."""
    atomic_write_text(path, to_text(editor_html), encoding="utf-8")


def _es_salto(el: HtmlElement) -> bool:
    """¿Es el <div class="salto"> del salto de página (Fase 6g)?"""
    clases = el.get("class") or ""
    return "salto" in clases.split()


def _salto(partes: list[str]) -> None:
    if partes and not partes[-1].endswith("\n"):
        partes.append("\n")


def _recorrer_texto(el: HtmlElement, partes: list[str], oculto: bool = False, en_salto: bool = False) -> None:
    """Texto de `el` (sin su tail), sin las lecturas. Las mismas reglas que el HTMLParser de antes de la Fase 2:

    - <div> y <p> cortan la línea al abrirse y al cerrarse (también dentro de <rt> o de un salto);
    - el salto de página (<div class="salto">) no es texto: no da ninguna línea, ni vacía;
    - el texto de <rt> y <rp> no cuenta, pero un <br> dentro sí corta la línea;
    - los comentarios no son texto.
    """
    if not es_elemento(el):
        return
    tag = etiqueta(el)
    if tag in ("div", "p"):
        _salto(partes)
        en_salto = en_salto or (tag == "div" and _es_salto(el))
    elif en_salto:
        pass  # dentro de un salto solo cuentan los bloques
    elif tag in ("rt", "rp"):
        oculto = True
    elif tag == "br":
        partes.append("\n")
    visible = not oculto and not en_salto
    if el.text and visible:
        partes.append(el.text)
    for hijo in el:
        _recorrer_texto(hijo, partes, oculto, en_salto)
        if hijo.tail and visible:
            partes.append(hijo.tail)
    if tag in ("div", "p"):
        _salto(partes)


ANCLA = "\u200b"
CASILLAS_400, LINEAS_400 = 20, 20


def contar_caracteres(editor_html: str) -> int:
    """Caracteres del texto (文字数): sin lecturas, espacios ni saltos de línea."""
    return sum(1 for c in to_text(editor_html) if not c.isspace() and c != ANCLA)


def estadisticas(editor_html: str) -> dict[str, int]:
    """Recuento del documento o de una selección (Fase 6f)."""
    lineas = to_text(editor_html).replace(ANCLA, "").split("\n")
    if lineas and lineas[-1] == "":
        lineas.pop()
    con_espacios = sum(len(linea) for linea in lineas)
    filas = sum(max(1, -(-len(linea) // CASILLAS_400)) for linea in lineas)
    return {
        "caracteres": sum(1 for linea in lineas for c in linea if not c.isspace()),
        "caracteres_con_espacios": con_espacios,
        "parrafos": sum(1 for linea in lineas if linea.strip()),
        "lineas_400": filas,
        "paginas_400": -(-filas // LINEAS_400),
    }


def to_text(editor_html: str) -> str:
    """HTML del editor -> texto plano: sin furigana, un salto por línea."""
    if not editor_html:
        return ""
    cuerpo = parsear_fragmento(editor_html)
    partes: list[str] = [cuerpo.text] if cuerpo.text else []
    for nodo in cuerpo:
        _recorrer_texto(nodo, partes)
        if nodo.tail:
            partes.append(nodo.tail)
    texto = "".join(partes).rstrip("\n")
    return texto + "\n" if texto else ""
