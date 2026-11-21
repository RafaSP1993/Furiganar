"""Exportación a HTML independiente y a texto plano. No importa Qt.

(La exportación a PDF la hace Chromium desde la ventana: ver main_window.py.)
"""
from html.parser import HTMLParser
from pathlib import Path

from . import document


def export_html(path: str, editor_html: str, datos: dict | None = None) -> None:
    """Copia independiente del documento (mismo formato que Guardar).

    `datos` son los del documento (resaltados): viajan en el archivo para que
    se vea igual abriéndolo en cualquier navegador.
    """
    document.save(path, editor_html, datos)


def export_text(path: str, editor_html: str, datos: dict | None = None) -> None:
    """Texto plano: `datos` no se usa (está para que todos exporten igual)."""
    # write_text usa los saltos de línea del sistema (\r\n en Windows).
    Path(path).write_text(to_text(editor_html), encoding="utf-8")


def _es_salto(attrs) -> bool:
    """¿Es el <div class="salto"> del salto de página (Fase 6g)?"""
    clases = dict(attrs).get("class") or ""
    return "salto" in clases.split()


class _Texto(HTMLParser):
    """Recorre el HTML del editor quedándose con el texto, sin las lecturas.

    El salto de página (<div class="salto">) no es texto: no da ninguna línea,
    ni vacía (así no cuenta en el recuento, en las estadísticas ni en el texto
    plano)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self.oculto = 0  # >0 mientras se está dentro de <rt> o <rp>
        self.bloques: list[bool] = []  # un elemento por <div>/<p> abierto: ¿es un salto?

    def _salto(self) -> None:
        if self.partes and not self.partes[-1].endswith("\n"):
            self.partes.append("\n")

    def _en_salto(self) -> bool:
        return any(self.bloques)

    def handle_starttag(self, tag, attrs) -> None:
        if tag in ("div", "p"):
            # El salto corta la línea como cualquier párrafo, pero sin añadir
            # una vacía (_salto no pone dos seguidos) y sin nada dentro.
            self._salto()
            self.bloques.append(tag == "div" and _es_salto(attrs))
        elif self._en_salto():
            return
        elif tag in ("rt", "rp"):
            self.oculto += 1
        elif tag == "br":
            self.partes.append("\n")

    def handle_startendtag(self, tag, attrs) -> None:
        # <div class="salto"/> (no lo escribe el editor, pero no cuesta nada).
        if tag in ("div", "p"):
            return
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag) -> None:
        if tag in ("div", "p"):
            if self.bloques:
                self.bloques.pop()
            self._salto()
        elif self._en_salto():
            return
        elif tag in ("rt", "rp"):
            self.oculto = max(0, self.oculto - 1)

    def handle_data(self, data) -> None:
        if not self.oculto and not self._en_salto():
            self.partes.append(data)


ANCLA = "\u200b"  # la del editor: nunca debería llegar aquí, pero no cuenta
# 原稿用紙 de 400字詰め: 20 casillas por línea y 20 líneas por hoja.
CASILLAS_400, LINEAS_400 = 20, 20


def contar_caracteres(editor_html: str) -> int:
    """Caracteres del texto (文字数): sin lecturas, espacios ni saltos de línea."""
    return sum(1 for c in to_text(editor_html) if not c.isspace() and c != ANCLA)


def estadisticas(editor_html: str) -> dict:
    """Recuento del documento o de una selección (Fase 6f).

    - caracteres: 文字数, sin lecturas, espacios ni saltos (como la barra de estado).
    - caracteres_con_espacios: lo mismo contando los espacios (también 　).
    - parrafos: líneas con algo de texto (las vacías no cuentan, como en Word).
    - lineas_400 y paginas_400: lo que ocuparía en 原稿用紙 de 400字詰め. Cada
      párrafo empieza en una línea nueva y ocupa las líneas de 20 casillas que
      necesite; una línea vacía ocupa una. Es el cálculo simple: un carácter
      por casilla (también las cifras y letras de medio ancho) y sin las reglas
      de puntuación del manuscrito (ぶら下げ).
    """
    lineas = to_text(editor_html).replace(ANCLA, "").split("\n")
    if lineas and lineas[-1] == "":
        lineas.pop()  # to_text acaba en salto de línea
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
    lector = _Texto()
    lector.feed(editor_html)
    lector.close()
    texto = "".join(lector.partes).rstrip("\n")
    return texto + "\n" if texto else ""
