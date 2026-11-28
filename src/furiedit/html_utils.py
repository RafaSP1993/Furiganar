"""Parseo del HTML del editor con lxml: una sola forma de leer fragmentos y documentos. No importa Qt.

Por qué no se usan directamente `lxml.html.fragments_fromstring` ni `fragment_fromstring`: las dos tiran el
texto inicial que solo tiene espacios o saltos de línea, y en el editor (`white-space: pre-wrap`) ese texto
se ve. Aquí el fragmento se mete en un `<body>` y se lee entero.

Los comentarios (`<!--StartFragment-->` al pegar desde la web) e instrucciones de proceso son nodos cuyo
`tag` no es un texto: `es_elemento` los distingue, para que nadie lea su contenido como texto del documento.
"""

from __future__ import annotations

import re
from html import escape

import lxml.html
from lxml import etree
from lxml.html import HtmlElement

__all__ = ["HtmlElement", "es_elemento", "etiqueta", "etiquetas_bien_escritas", "html_interior", "html_nodo",
           "nuevo_elemento", "parsear_documento", "parsear_fragmento"]

# Cada «<» que abre algo (letra, «/», «!» o «?») tiene que abrir una etiqueta, un comentario o una declaración
# bien escritos. Un «<» seguido de otra cosa (un espacio, una cifra) es texto: se deja pasar. El nombre de la
# etiqueta solo lleva letras, cifras, «:», «_» y «-»; los valores de los atributos pueden llevar «>» entre comillas.
_APERTURA = re.compile(r"<(?=[A-Za-z/!?])")
_BIEN_ESCRITO = re.compile(
    r"""</?[A-Za-z][A-Za-z0-9:_-]*(?:\s(?:[^<>"']|"[^"]*"|'[^']*')*)?/?>"""  # <b>, </b>, <br/>, <a href=".">
    r"|<!--.*?-->"  # comentario
    r"|<![A-Za-z][^>]*>"  # <!DOCTYPE html>
    r"|<\?[^>]*>",  # instrucción de proceso
    re.DOTALL,
)


def etiquetas_bien_escritas(html: str) -> bool:
    """¿Todas las etiquetas del fragmento están bien escritas? Sin lxml, para no depender de libxml2.

    Con una etiqueta mal escrita («a<b&c»), cada versión de libxml2 hace una cosa: una la corta (`<b></b>`),
    otra lanza un error al escribirla. Esta comprobación va antes de leer el fragmento y da siempre lo mismo.
    El HTML que sale del editor (`innerHTML`) cumple esto siempre: escapa «<» y «&» en el texto.
    """
    hasta = 0
    for apertura in _APERTURA.finditer(html):
        if apertura.start() < hasta:  # dentro de una etiqueta o un comentario que ya se leyó
            continue
        leido = _BIEN_ESCRITO.match(html, apertura.start())
        if leido is None:
            return False
        hasta = leido.end()
    return True


def parsear_fragmento(html: str) -> HtmlElement:
    """Fragmento HTML -> el `<body>` que lo contiene (con su texto inicial tal cual)."""
    doc = lxml.html.document_fromstring(f"<html><body>{html}</body></html>")
    cuerpo = doc.find("body")
    if cuerpo is None:  # no pasa: libxml2 siempre crea el <body>
        raise ValueError("No se pudo leer el HTML.")
    return cuerpo


def parsear_documento(texto: str) -> HtmlElement:
    """Documento HTML completo -> su elemento <html>. Lanza ValueError si no se puede leer."""
    try:
        return lxml.html.document_fromstring(texto)
    except (etree.ParserError, ValueError) as err:
        raise ValueError("No se pudo leer el HTML.") from err


def es_elemento(nodo: HtmlElement) -> bool:
    """¿Es una etiqueta? (no un comentario ni una instrucción de proceso)."""
    return isinstance(nodo.tag, str)


def etiqueta(nodo: HtmlElement) -> str:
    """Nombre de la etiqueta en minúsculas ("" si no es una etiqueta)."""
    return nodo.tag.lower() if isinstance(nodo.tag, str) else ""


def nuevo_elemento(tag: str, atributos: dict[str, str]) -> HtmlElement:
    """Elemento vacío con esa etiqueta y esos atributos."""
    elem: HtmlElement = lxml.html.Element(tag, attrib=atributos)
    return elem


def html_nodo(nodo: HtmlElement) -> str:
    """HTML del nodo, sin el texto que lo sigue (tail). Lanza ValueError si la etiqueta no es válida."""
    html: str = lxml.html.tostring(nodo, encoding="unicode", with_tail=False)
    return html


def html_interior(nodo: HtmlElement) -> str:
    """HTML de lo que hay dentro del nodo (como innerHTML): su texto, escapado, y sus hijos con su tail."""
    partes = [escape(nodo.text, quote=False) if nodo.text else ""]
    for hijo in nodo:
        partes.append(html_nodo(hijo))
        if hijo.tail:
            partes.append(escape(hijo.tail, quote=False))
    return "".join(partes)
