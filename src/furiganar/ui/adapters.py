"""Adapters from the presenter ports to the editor and ``QSettings``."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from ..render import ruby_html
from ..schemas import EditorCommand

Response = Callable[[Any], None]
CallBridge = Callable[[EditorCommand, Sequence[Any], Response | None], None]


class EditorAdapter:
    """The editor for the presenters. It calls ``editor.html`` through the bridge."""

    def __init__(self, call: CallBridge) -> None:
        self._call = call

    def _send(self, function: EditorCommand, *args: Any) -> None:
        self._call(function, args, None)

    def _request(self, function: EditorCommand, response: Response, *args: Any) -> None:
        self._call(function, args, response)


    def set_furigana_on_type(self, active: bool) -> None:
        self._send("activarAutoFurigana", bool(active))

    def request_furigana_selection(self, response: Response) -> None:
        self._request("pedirSeleccionFurigana", response)

    def finish_furigana_request(self, version: int, content: str | None, response: Response) -> None:
        self._request("terminarPedidoFurigana", response, version, content)

    def request_pending_text(self, ident: int, response: Response) -> None:
        self._request("textoPendiente", response, ident)

    def set_pending_furigana(self, ident: int, content: str) -> None:
        self._send("aplicarPendiente", ident, content)

    def word_reading(self, response: Response) -> None:
        self._request("infoRuby", response)

    def set_reading(self, word: str, reading: str) -> None:
        self._send("reemplazarRuby", ruby_html(word, reading))

    def selected_text(self, response: Response) -> None:
        self._request("textoSeleccion", response)

    def set_selection_reading(self, text: str, reading: str) -> None:
        self._send("reemplazarSeleccion", ruby_html(text, reading))

    def remove_furigana(self, response: Response) -> None:
        self._request("quitarFurigana", response)


    def document_html(self, response: Response) -> None:
        self._request("htmlDocumento", response)

    def current_html(self, response: Response) -> None:
        self._request("htmlActual", response)

    def set_content(self, content: str, response: Response) -> None:
        self._request("ponerContenido", response, content)

    def remove_focus(self, response: Response) -> None:
        self._request("quitarFoco", response)

    def focus(self) -> None:
        self._send("darFoco")

    def undo(self) -> None:
        self._send("deshacer")

    def redo(self) -> None:
        self._send("rehacer")


    def apply_vertical(self, vertical: bool) -> None:
        self._send("aplicarVista", bool(vertical))

    def page_mode(self, active: bool) -> None:
        self._send("modoPagina", bool(active))

    def set_view_zoom(self, zoom: float) -> None:
        self._send("ponerZoomVista", zoom)

    def show_marks(self, visible: bool) -> None:
        self._send("mostrarMarcas", bool(visible))

    def search_tables(self, tables: dict[str, dict[str, str]]) -> None:
        self._send("tablasBusqueda", tables)

    def configure_page(self, measurements: dict[str, int | float]) -> None:
        self._send("configurarPagina", measurements)

    def page_info(self, response: Response) -> None:
        self._request("infoPaginas", response)

    def go_to_page(self, number: int, response: Response) -> None:
        self._request("irAPagina", response, int(number))

    def statistics_data(self, response: Response) -> None:
        self._request("datosEstadisticas", response)

    def statistics_data_with_pages(self, response: Response) -> None:
        self._request("estadisticasConPaginas", response)


    def toggle_format(self, key: str, response: Response) -> None:
        self._request("formatear", response, key, None)

    def remove_format(self, response: Response) -> None:
        self._request("quitarFormato", response)

    def highlight(self, ident: str, response: Response) -> None:
        self._request("resaltar", response, ident)

    def remove_highlight(self, response: Response) -> None:
        self._request("formatear", response, "resaltado", "")

    def color_text(self, ident: str, response: Response) -> None:
        self._request("colorear", response, ident)

    def remove_color(self, response: Response) -> None:
        self._request("formatear", response, "color", "")

    def set_spacing(self, value: str, response: Response) -> None:
        self._request("formatear", response, "espaciado", value)

    def set_font(self, family: str, response: Response) -> None:
        self._request("formatear", response, "fuente", f'"{family}"')

    def set_size(self, points: int, response: Response) -> None:
        self._request("formatear", response, "tamano", f"{points}pt")

    def apply_style(self, ident: str, response: Response) -> None:
        self._request("aplicarEstilo", response, ident)

    def align(self, value: str, response: Response) -> None:
        self._request("alinear", response, value)

    def indent(self, step: int, response: Response) -> None:
        self._request("sangrar", response, step)

    def toggle_first_line(self, response: Response) -> None:
        self._request("primeraLinea", response)

    def set_line_spacing(self, value: str, response: Response) -> None:
        self._request("interlinear", response, value)

    def set_list(self, value: str, response: Response) -> None:
        self._request("listar", response, value)

    def set_border(self, value: str, response: Response) -> None:
        self._request("bordear", response, value)

    def set_shading(self, ident: str, response: Response) -> None:
        self._request("sombrear", response, ident)

    def link_info(self, response: Response) -> None:
        self._request("infoEnlace", response)

    def set_link(self, text: str, href: str, response: Response) -> None:
        self._request("ponerEnlace", response, text, href)

    def remove_link(self, response: Response) -> None:
        self._request("quitarEnlace", response)

    def insert_image(self, src: str, alt: str, width: str, response: Response) -> None:
        self._request("insertarImagen", response, src, alt, width)

    def image_info(self, response: Response) -> None:
        self._request("infoImagen", response)

    def set_image(self, width: str, alignment: str, alt: str, response: Response) -> None:
        self._request("ponerImagen", response, width, alignment, alt)

    def insert_table(self, rows: int, columns: int, response: Response) -> None:
        self._request("insertarTabla", response, rows, columns)

    def edit_table(self, action: str, response: Response) -> None:
        self._request("editarTabla", response, action)

    def format_state(self, response: Response) -> None:
        self._request("formatoSeleccion", response)

    def state_and_uses(self, response: Response) -> None:
        self._request("estadoYUsos", response)

    def data_uses(self, response: Response) -> None:
        self._request("usosDatos", response)

    def format_for_style(self, response: Response) -> None:
        self._request("formatoParaEstilo", response)

    def texts_to_convert(self, response: Response) -> None:
        self._request("textosParaConvertir", response)

    def apply_conversion(self, new_texts: list[str], response: Response) -> None:
        self._request("aplicarConversion", response, list(new_texts))

    def horizontal_digits(self, response: Response) -> None:
        self._request("cifrasEnHorizontal", response)

    def insert_symbol(self, opening: str, closing: str) -> None:
        self._send("insertarSimbolo", opening, closing)

    def insert_break(self, response: Response) -> None:
        self._request("insertarSalto", response)


    def apply_data_css(self, css: str) -> None:
        self._send("aplicarCSSDatos", css)

    def configure_numbering(self, numbering: dict[str, Any]) -> None:
        self._send("configurarNumeracion", numbering)

    def forget_data(self, highlights: list[str], colors: list[str], styles: list[str]) -> None:
        self._send("olvidarDatos", list(highlights), list(colors), list(styles))


    def apply_analysis_css(self, css: str) -> None:
        self._send("aplicarCSSAnalisis", css)

    def analysis_mode(self, mode: str) -> None:
        self._send("modoAnalisis", mode)

    def show_categories(self, visible: list[str]) -> None:
        self._send("mostrarCategorias", list(visible))

    def analysis_available(self, response: Response) -> None:
        self._request("analisisDisponible", response)

    def analysis_data(self, response: Response) -> None:
        self._request("datosAnalisis", response)

    def paint_analysis(self, version: int, spans: list[Any], response: Response) -> None:
        self._request("pintarAnalisis", response, version, spans)

    def clear_analysis(self) -> None:
        self._send("borrarAnalisis")

    def outline(self, response: Response) -> None:
        self._request("esquema", response)

    def go_to_heading(self, line: int, text: str, response: Response) -> None:
        self._request("irATitulo", response, int(line), text)


    def texts_to_translate(self, response: Response) -> None:
        self._request("textosParaTraducir", response)


    def show_furigana(self, visible: bool) -> None:
        self._send("mostrarFurigana", bool(visible))

    def menu_state(self, response: Response) -> None:
        self._request("estadoMenu", response)

    def apply_theme(self, css_theme: str) -> None:
        self._send("aplicarTema", css_theme)

    def temporary_notice(self, text: str) -> None:
        self._send("avisoTemporal", text)

    def set_texts(self, editor_texts: dict[str, str]) -> None:
        """Send the texts of the editor (notices and page-break label) in the UI language."""
        self._send("ponerTextos", editor_texts)

    def find(self, text: str, backwards: bool, options: dict[str, bool], response: Response) -> None:
        self._request("buscar", response, text, bool(backwards), options)

    def replace(self, text: str, new_text: str, options: dict[str, bool], response: Response) -> None:
        self._request("reemplazar", response, text, new_text, options)

    def replace_all(self, text: str, new_text: str, options: dict[str, bool], response: Response) -> None:
        self._request("reemplazarTodo", response, text, new_text, options)


class QtSettings:
    """The app settings, stored in ``QSettings``."""

    def __init__(self, settings: Any) -> None:
        self._settings = settings

    def read(self, key: str) -> object:
        return self._settings.value(key)

    def write(self, key: str, value: object) -> None:
        self._settings.setValue(key, value)


__all__ = ["EditorAdapter", "QtSettings"]
