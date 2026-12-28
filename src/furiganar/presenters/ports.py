"""Presenter ports: ``Protocol`` interfaces to the editor, the views and the Qt services."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

if TYPE_CHECKING:
    from ..images import LoadedImage
    from .style import FormatState

Json: TypeAlias = Any
Response: TypeAlias = Callable[[Json], None]
Scheduler: TypeAlias = Callable[[int, Callable[[], None]], None]


class EditorFurigana(Protocol):
    """Furigana operations of the editor."""

    def set_furigana_on_type(self, active: bool) -> None: ...

    def request_furigana_selection(self, response: Response) -> None:
        """Reply ``{html, version}`` of the selection, or None."""
        ...

    def finish_furigana_request(self, version: int, content: str | None, response: Response) -> None:
        """Replace the selection with ``content``, or leave it with None. Reply whether the text was still the same."""
        ...

    def request_pending_text(self, ident: int, response: Response) -> None:
        """Reply ``{texto, kana}`` of the IME text ``ident``, or None."""
        ...

    def set_pending_furigana(self, ident: int, content: str) -> None: ...

    def word_reading(self, response: Response) -> None:
        """Reply ``{base, lectura, caja}`` of the furigana word next to the cursor or under the click, or None."""
        ...

    def set_reading(self, word: str, reading: str) -> None:
        """Change the reading of the word next to the cursor. An empty reading means no furigana."""
        ...

    def selected_text(self, response: Response) -> None:
        """Reply ``{texto, multilinea}`` of the selection, or None."""
        ...

    def set_selection_reading(self, text: str, reading: str) -> None: ...

    def remove_furigana(self, response: Response) -> None:
        """Remove the furigana of the selection or of the word next to the cursor. Reply whether there was any."""
        ...


class EditorViewPort(Protocol):
    """View and page operations of the editor. They do not change the document."""

    def apply_vertical(self, vertical: bool) -> None: ...

    def page_mode(self, active: bool) -> None: ...

    def set_view_zoom(self, zoom: float) -> None: ...

    def show_marks(self, visible: bool) -> None: ...

    def search_tables(self, tables: dict[str, dict[str, str]]) -> None: ...

    def configure_page(self, measurements: dict[str, int | float]) -> None: ...

    def page_info(self, response: Response) -> None:
        """Reply ``{activo, paginas, actual}``, or None."""
        ...

    def go_to_page(self, number: int, response: Response) -> None:
        """Move the cursor to the start of sheet ``number``. Reply False while the IME composes."""
        ...

    def statistics_data(self, response: Response) -> None:
        """Reply ``{documento, seleccion}``, both as HTML."""
        ...

    def statistics_data_with_pages(self, response: Response) -> None:
        """Reply the same as ``statistics_data``, with the page info in ``paginas``."""
        ...


class EditorFormat(Protocol):
    """Format operations on the selection. Each one replies with a result code or a state."""

    def toggle_format(self, key: str, response: Response) -> None: ...

    def remove_format(self, response: Response) -> None: ...

    def highlight(self, ident: str, response: Response) -> None: ...

    def remove_highlight(self, response: Response) -> None: ...

    def color_text(self, ident: str, response: Response) -> None: ...

    def remove_color(self, response: Response) -> None: ...

    def set_spacing(self, value: str, response: Response) -> None:
        """Set the character spacing in CSS ("0.1em"). An empty value removes it."""
        ...

    def set_font(self, family: str, response: Response) -> None: ...

    def set_size(self, points: int, response: Response) -> None: ...

    def apply_style(self, ident: str, response: Response) -> None: ...

    def format_state(self, response: Response) -> None:
        """Reply with the format of the selection and its paragraphs, as ``FormatState`` reads it."""
        ...

    def state_and_uses(self, response: Response) -> None:
        """Reply ``{estado, usos}``: the selection format, and how many times the text uses each data entry."""
        ...

    def data_uses(self, response: Response) -> None: ...

    def format_for_style(self, response: Response) -> None:
        """Reply ``{estilo, cambios}``: how the selection differs from its style. Reply None without a selection."""
        ...

    def texts_to_convert(self, response: Response) -> None:
        """Reply ``{textos, rubies}``: the selected text without furigana words, and their count. Or None."""
        ...

    def apply_conversion(self, new_texts: list[str], response: Response) -> None: ...

    def horizontal_digits(self, response: Response) -> None: ...

    def insert_symbol(self, opening: str, closing: str) -> None: ...

    def insert_break(self, response: Response) -> None:
        """Insert a page break. Reply "ok", "sin-cursor" (also while the IME composes) or "en-tabla"."""
        ...


class EditorParagraph(Protocol):
    """Direct format of the selected paragraphs. Replies "ok", "sin-cambio" or "componiendo"."""

    def align(self, value: str, response: Response) -> None:
        """Set "izquierda", "centro", "derecha" or "justificado". The active value turns off."""
        ...

    def indent(self, step: int, response: Response) -> None:
        """Increase (1) or decrease (-1) the indent by 1 em."""
        ...

    def toggle_first_line(self, response: Response) -> None: ...

    def set_line_spacing(self, value: str, response: Response) -> None:
        """Set "18", "20", "23", "25" or "30". An empty value returns to the style."""
        ...

    def set_list(self, value: str, response: Response) -> None:
        """Set "disco", "punto", "cifras", "circulo" or "kanji". An empty or active value removes the list."""
        ...

    def set_border(self, value: str, response: Response) -> None:
        """Set "caja" or "abajo". An empty or active value removes the border."""
        ...

    def set_shading(self, ident: str, response: Response) -> None:
        """Set the shading to a highlight id. An empty or active value removes it."""
        ...


class EditorLink(Protocol):
    """Link operations of the editor."""

    def link_info(self, response: Response) -> None:
        """Reply ``{texto, href, seleccion, varios}`` of the selection or the link at the cursor."""
        ...

    def set_link(self, text: str, href: str, response: Response) -> None:
        """Put a link on the selection or on the link at the cursor, or insert ``text`` there."""
        ...

    def remove_link(self, response: Response) -> None:
        """Remove the link of the selection or the link at the cursor."""
        ...


class EditorImage(Protocol):
    """Image operations of the editor."""

    def insert_image(self, src: str, alt: str, width: str, response: Response) -> None:
        """Insert the image at the cursor. Reply "ok", "componiendo", "no-valida" or "en-tabla"."""
        ...

    def image_info(self, response: Response) -> None:
        """Reply ``{ancho, alineacion, alt}`` of the selected image, or None."""
        ...

    def set_image(self, width: str, alignment: str, alt: str, response: Response) -> None:
        """Change the selected image. Reply "ok", "sin-imagen" or "componiendo"."""
        ...


class EditorTable(Protocol):
    """Table operations of the editor."""

    def insert_table(self, rows: int, columns: int, response: Response) -> None:
        """Insert a table at the cursor. Reply "ok", "componiendo", "no-valida" or "en-tabla"."""
        ...

    def edit_table(self, action: str, response: Response) -> None:
        """Run an action of ``TABLE_ACTIONS``. Reply "ok", "sin-tabla", "componiendo" or "no-valida"."""
        ...


class EditorData(Protocol):
    """Document data in the editor: CSS, page numbering and deleted entries."""

    def apply_data_css(self, css: str) -> None: ...

    def configure_numbering(self, numbering: dict[str, Any]) -> None: ...

    def forget_data(self, highlights: list[str], colors: list[str], styles: list[str]) -> None:
        """Remove from the text the format that used the deleted entries."""
        ...


class EditorAnalysis(Protocol):
    """Grammar analysis and outline operations of the editor."""

    def apply_analysis_css(self, css: str) -> None: ...

    def analysis_mode(self, mode: str) -> None: ...

    def show_categories(self, visible: list[str]) -> None: ...

    def analysis_available(self, response: Response) -> None: ...

    def analysis_data(self, response: Response) -> None:
        """Reply ``{texto, cortes, version}``, or None."""
        ...

    def paint_analysis(self, version: int, spans: list[Any], response: Response) -> None:
        """Paint the spans. Reply False if the text changed since ``version``."""
        ...

    def clear_analysis(self) -> None: ...

    def outline(self, response: Response) -> None:
        """Reply with the list of headings."""
        ...

    def go_to_heading(self, line: int, text: str, response: Response) -> None: ...


class EditorTranslation(Protocol):
    """Translation operations of the editor."""

    def texts_to_translate(self, response: Response) -> None:
        """Reply with the texts of the selected paragraphs, or of all without a selection. They have no readings."""
        ...


class EditorDocument(Protocol):
    """Whole document operations: open, save, export and recovery copies."""

    def document_html(self, response: Response) -> None:
        """Reply with the document HTML to save or export, without marks or sheets."""
        ...

    def current_html(self, response: Response) -> None:
        """Reply with the document HTML for the recovery copy. It does not disturb the IME."""
        ...

    def set_content(self, content: str, response: Response) -> None:
        """Replace the whole document and focus the editor. Reply when it is ready."""
        ...

    def remove_focus(self, response: Response) -> None:
        """Remove the focus, so that the PDF does not show the cursor. Reply when it is done."""
        ...

    def focus(self) -> None: ...


class EditorMain(EditorFurigana, EditorViewPort, Protocol):
    """The editor operations that ``MainPresenter`` needs."""


class EditorStyle(EditorFormat, EditorParagraph, EditorLink, EditorData, Protocol):
    """The editor operations that ``StylePresenter`` needs."""


class Editor(
    EditorMain, EditorStyle, EditorImage, EditorTable, EditorAnalysis, EditorTranslation, EditorDocument, Protocol
):
    """All the editor operations. ``ui.adapters.EditorAdapter`` implements them."""


class Settings(Protocol):
    """Writes the app settings (``QSettings``). The window reads them when it opens."""

    def write(self, key: str, value: object) -> None: ...


class JobsPort(Protocol):
    """Background jobs (``ui.jobs.Jobs``). Only the latest job of each key counts."""

    def run_job(
        self,
        key: str,
        function: Callable[[], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[Exception], None],
    ) -> int: ...

    def discard_job(self, key: str) -> bool: ...


class ImageCodec(Protocol):
    """Reads and encodes images (``ui.images.QtImageCodec``)."""

    def read_file(self, path: str) -> LoadedImage | None:
        """Return the image of a file in its right orientation, or None if it is not readable."""
        ...

    def read_clipboard(self) -> LoadedImage | None:
        """Return the image of the clipboard, or None without one. Call it on the window thread."""
        ...

    def encode(self, image: LoadedImage, size: tuple[int, int], image_format: str, quality: int) -> bytes:
        """Return the image scaled to ``size`` in ``image_format``. JPEG uses ``quality``."""
        ...


class BaseView(Protocol):
    """What every presenter needs from the window."""

    def focus_editor(self) -> None: ...

    def editor_loaded(self) -> bool:
        """Return whether the editor is ready for calls."""
        ...

    def show_notice(self, text: str, ms: int = 4000) -> None:
        """Show a temporary message in the status bar."""
        ...

    def show_error(self, title: str, error: Exception | str) -> None:
        """Show an error dialog with a translated text or an exception."""
        ...


class ModeView(Protocol):
    """The state of the View menu: vertical text and page mode."""

    def is_vertical(self) -> bool: ...

    def page_mode_checked(self) -> bool: ...

    def page_mode_allowed(self) -> bool:
        """Return whether page mode is available. It works only with horizontal text."""
        ...


class MainView(BaseView, ModeView, Protocol):
    """What ``MainPresenter`` needs from the window."""

    def set_title(self, title: str, saved: str) -> None: ...

    def set_count(self, text: str) -> None: ...

    def display_statistics(self, table: str) -> None: ...

    def set_page(self, text: str | None) -> None:
        """Show "Page X of Y" in the status bar. None hides it."""
        ...

    def ask_page(self, total: int, current: int) -> int | None:
        """Ask for a sheet and focus the editor. Return its number, or None if the user cancels."""
        ...

    def enable_page_mode(self) -> None: ...

    def allow_page_mode(self, allowed: bool) -> None: ...

    def toggle_marks(self) -> None: ...

    def set_qt_zoom(self, factor: float) -> None: ...

    def start_wait(self, message: str) -> None:
        """Show a wait cursor and a message during a long background job."""
        ...

    def end_wait(self, was_waiting: bool) -> None: ...

    def restart_count(self) -> None:
        """Restart the 300 ms wait before counting characters."""
        ...

    def restart_panels(self) -> None:
        """Restart the 600 ms wait before rebuilding the panels."""
        ...

    def choose_reading(self, readings: list[str], current: str, box: dict[str, float]) -> str | None:
        """List readings next to the word. Return the chosen or typed one, or None if the user closes the list."""
        ...

    def ask_reading(self, title: str, word: str, candidates: list[str]) -> str | None:
        """Show the reading dialog. Return the reading, or None if the user cancels."""
        ...


class StyleView(BaseView, ModeView, Protocol):
    """What ``StylePresenter`` needs from the window."""

    def fill_highlight_menu(self) -> None: ...

    def fill_color_menu(self) -> None: ...

    def refresh_data(self) -> None:
        """Update the menus, the style combo and the furigana size with the document data."""
        ...

    def show_format(self, state: FormatState) -> None:
        """Show the selection format in the toolbars."""
        ...

    def ask_styles(
        self, styles: list[dict[str, Any]], base: dict[str, Any], uses: dict[str, int]
    ) -> list[dict[str, Any]] | None: ...

    def ask_highlights(
        self, rows: list[dict[str, Any]], uses: dict[str, int] | None
    ) -> list[dict[str, Any]] | None: ...

    def ask_colors(
        self, rows: list[dict[str, Any]], uses: dict[str, int] | None
    ) -> list[dict[str, Any]] | None: ...

    def ask_numbering(self, numbering: dict[str, Any]) -> dict[str, Any] | None: ...

    def ask_link(self, text: str, address: str, text_editable: bool) -> tuple[str, str] | None:
        """Show the link dialog. Return ``(text, address)`` with a valid address, or None if the user cancels."""
        ...

    def open_link(self, address: str) -> None:
        """Open a valid address in the system browser or mail program."""
        ...


class ImageView(BaseView, ModeView, Protocol):
    """What ``ImagePresenter`` needs from the window."""

    def ask_image_file(self) -> str | None:
        """Ask for a PNG, JPEG, GIF or WebP file. Return its path, or None if the user cancels."""
        ...

    def ask_image(self, width: str, alignment: str, alt: str) -> tuple[str, str, str] | None:
        """Show the image dialog. Return ``(width, alignment, alt)``, or None if the user cancels."""
        ...


class TableView(BaseView, Protocol):
    """What ``TablePresenter`` needs from the window."""

    def ask_table(self) -> tuple[int, int] | None:
        """Show the table dialog. Return ``(rows, columns)``, or None if the user cancels."""
        ...


class FileView(BaseView, Protocol):
    """What ``FilePresenter`` needs from the window: file dialogs and the PDF."""

    def ask_open_path(self, title: str, filter_text: str) -> str | None:
        """Ask for a file to open. Return its path, or None if the user cancels."""
        ...

    def ask_save_path(self, title: str, proposal: str, filter_text: str) -> str | None:
        """Ask where to save, with ``proposal`` as the first path. Return the path, or None if the user cancels."""
        ...

    def ask_save_changes(self) -> str | None:
        """Ask about the unsaved changes. Return "guardar", "descartar", or None if the user cancels."""
        ...

    def ask_recovery(self, name: str, date: str) -> str | None:
        """Offer a copy of a crash. Return "recuperar", "descartar", or None for later."""
        ...

    def show_warning(self, title: str, text: str) -> None: ...

    def prepare_pdf(self) -> None:
        """Set a white background and a Qt zoom of 1 for the PDF."""
        ...

    def print_pdf(self, path: str) -> None:
        """Print the editor to an A4 PDF. The view calls ``FilePresenter.pdf_finished`` at the end."""
        ...

    def restore_after_pdf(self) -> None:
        """Restore the background and the zoom of the view."""
        ...


class AnalysisView(BaseView, Protocol):
    """What ``AnalysisPresenter`` needs from the window."""

    def analysis_enabled(self) -> bool:
        """Return whether the web engine supports the analysis (CSS.highlights)."""
        ...

    def analysis_open(self) -> bool: ...

    def navigation_open(self) -> bool: ...

    def analysis_mode(self) -> str: ...

    def visible_categories(self) -> list[str]: ...

    def endings(self) -> bool: ...

    def set_analysis_count(self, count: dict[str, int] | None) -> None: ...

    def disable_analysis(self, reason: str) -> None: ...

    def set_outline(self, headings: list[Any]) -> None: ...


class TranslationView(Protocol):
    """The translation panel. It does not change the document."""

    def start(self, total: int) -> None:
        """Open the empty panel for a translation of ``total`` paragraphs."""
        ...

    def add_paragraph(self, text: str) -> None: ...

    def finish(self) -> None:
        """Show that the translation ended: complete, cancelled or failed."""
        ...

    def mark_outdated(self) -> None:
        """Show that the document changed after the translation started."""
        ...

    def clear(self) -> None: ...

    def copy_text(self, text: str) -> None:
        """Copy plain text to the clipboard."""
        ...
