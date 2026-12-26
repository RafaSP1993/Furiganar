"""Presenter ports: ``Protocol`` interfaces to the editor, each view, and Qt-backed services."""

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
    def set_furigana_on_type(self, active: bool) -> None: ...

    def request_furigana_selection(self, response: Response) -> None:
        """Reply ``{html, version}`` or None. The HTML is opaque to the presenter."""
        ...

    def finish_furigana_request(self, version: int, content: str | None, response: Response) -> None:
        """Set the new content (None means nothing to change) and reply whether it was applied."""
        ...

    def request_pending_text(self, ident: int, response: Response) -> None:
        """Reply ``{text, kana}`` for pending ``ident`` or None."""
        ...

    def set_pending_furigana(self, ident: int, content: str) -> None: ...

    def word_reading(self, response: Response) -> None:
        """Reply ``{base, lectura, caja}`` for the furigana word next to the cursor (or under the click), or None."""
        ...

    def set_reading(self, word: str, reading: str) -> None:
        """Change the reading of the word next to the cursor (empty reading means no furigana)."""
        ...

    def selected_text(self, response: Response) -> None:
        """Reply ``{texto, multilinea}`` for the selection or None."""
        ...

    def set_selection_reading(self, text: str, reading: str) -> None: ...

    def remove_furigana(self, response: Response) -> None:
        """Remove furigana from the selection or the word next to the cursor; reply whether anything was removed."""
        ...


class EditorViewPort(Protocol):
    """View and page: operations that do not change the document."""

    def apply_vertical(self, vertical: bool) -> None: ...

    def page_mode(self, active: bool) -> None: ...

    def set_view_zoom(self, zoom: float) -> None: ...

    def show_marks(self, visible: bool) -> None: ...

    def search_tables(self, tables: dict[str, dict[str, str]]) -> None: ...

    def configure_page(self, measurements: dict[str, int | float]) -> None: ...

    def page_info(self, response: Response) -> None:
        """Reply ``{active, pages, current}`` or None."""
        ...

    def go_to_page(self, number: int, response: Response) -> None:
        """Move the cursor to the start of sheet ``number``; reply False if the IME is composing."""
        ...

    def statistics_data(self, response: Response) -> None:
        """Reply ``{document, selection}``."""
        ...

    def statistics_data_with_pages(self, response: Response) -> None:
        """Same, with ``{pages: sheet info}``."""
        ...


class EditorFormat(Protocol):
    """Selection formatting. Every query replies with a result code or a state."""

    def toggle_format(self, key: str, response: Response) -> None: ...

    def remove_format(self, response: Response) -> None: ...

    def highlight(self, ident: str, response: Response) -> None: ...

    def remove_highlight(self, response: Response) -> None: ...

    def color_text(self, ident: str, response: Response) -> None: ...

    def remove_color(self, response: Response) -> None: ...

    def set_spacing(self, value: str, response: Response) -> None:
        """``value`` in CSS ("0.1em"); empty means no custom spacing."""
        ...

    def set_font(self, family: str, response: Response) -> None: ...

    def set_size(self, points: int, response: Response) -> None: ...

    def apply_style(self, ident: str, response: Response) -> None: ...

    def format_state(self, response: Response) -> None:
        """Selection format: bold, underline, bouten, strikethrough, tcy, spacing, font, size, style."""
        ...

    def state_and_uses(self, response: Response) -> None:
        """Reply ``{state: selection format, uses: times each document data entry is used}``."""
        ...

    def data_uses(self, response: Response) -> None: ...

    def format_for_style(self, response: Response) -> None:
        """What the selection has different from its style: ``{style, changes}`` or None."""
        ...

    def texts_to_convert(self, response: Response) -> None:
        """Selection text chunks without furigana words: ``{texts, rubies}`` or None."""
        ...

    def apply_conversion(self, new_texts: list[str], response: Response) -> None: ...

    def horizontal_digits(self, response: Response) -> None: ...

    def insert_symbol(self, opening: str, closing: str) -> None: ...

    def insert_break(self, response: Response) -> None:
        """Insert a page break; answer "ok", "sin-cursor" (also while the IME composes) or "en-tabla"."""
        ...


class EditorParagraph(Protocol):
    """Direct paragraph format on the selected paragraphs. Replies "ok", "sin-cambio" or "componiendo"."""

    def align(self, value: str, response: Response) -> None:
        """``value``: "izquierda", "centro", "derecha" or "justificado"; the active one toggles off."""
        ...

    def indent(self, step: int, response: Response) -> None:
        """Increase (1) or decrease (-1) the indent by 1 em."""
        ...

    def toggle_first_line(self, response: Response) -> None: ...

    def set_line_spacing(self, value: str, response: Response) -> None:
        """``value``: "18", "20", "23", "25" or "30"; empty means the style's."""
        ...

    def set_list(self, value: str, response: Response) -> None:
        """``value``: "disco", "punto", "cifras", "circulo" or "kanji"; empty removes it; the active one toggles off."""
        ...

    def set_border(self, value: str, response: Response) -> None:
        """``value``: "caja" or "abajo"; empty removes it; the active one toggles off."""
        ...

    def set_shading(self, ident: str, response: Response) -> None:
        """``ident``: a highlight id; empty removes it; the active one toggles off."""
        ...


class EditorLink(Protocol):
    def link_info(self, response: Response) -> None:
        """Answer ``{texto, href, seleccion, varios}`` for the selection or the link at the cursor."""
        ...

    def set_link(self, text: str, href: str, response: Response) -> None:
        """Put a link on the selection or the link at the cursor, or insert ``text`` there."""
        ...

    def remove_link(self, response: Response) -> None:
        """Remove the link from the selection or the one at the cursor."""
        ...


class EditorImage(Protocol):
    def insert_image(self, src: str, alt: str, width: str, response: Response) -> None:
        """Insert the image at the cursor; answer "ok", "componiendo", "no-valida" or "en-tabla"."""
        ...

    def image_info(self, response: Response) -> None:
        """Answer ``{ancho, alineacion, alt}`` of the selected image, or None."""
        ...

    def set_image(self, width: str, alignment: str, alt: str, response: Response) -> None:
        """Change the selected image; answer "ok", "sin-imagen" or "componiendo"."""
        ...


class EditorTable(Protocol):
    def insert_table(self, rows: int, columns: int, response: Response) -> None:
        """Insert a table at the cursor; answer "ok", "componiendo", "no-valida" or "en-tabla"."""
        ...

    def edit_table(self, action: str, response: Response) -> None:
        """Run an action of ``TABLE_ACTIONS``; answer "ok", "sin-tabla", "componiendo" or "no-valida"."""
        ...


class EditorData(Protocol):
    """Document data: highlights, colors, styles, furigana size, and numbering."""

    def apply_data_css(self, css: str) -> None: ...

    def configure_numbering(self, numbering: dict[str, Any]) -> None: ...

    def forget_data(self, highlights: list[str], colors: list[str], styles: list[str]) -> None:
        """Remove from the text whatever used a deleted data entry."""
        ...


class EditorAnalysis(Protocol):
    """Grammar analysis and navigation outline."""

    def apply_analysis_css(self, css: str) -> None: ...

    def analysis_mode(self, mode: str) -> None: ...

    def show_categories(self, visible: list[str]) -> None: ...

    def analysis_available(self, response: Response) -> None: ...

    def analysis_data(self, response: Response) -> None:
        """Reply ``{texto, breaks, version}`` or None."""
        ...

    def paint_analysis(self, version: int, spans: list[Any], response: Response) -> None:
        """Paint the spans; reply False if the text changed since ``version``."""
        ...

    def clear_analysis(self) -> None: ...

    def outline(self, response: Response) -> None:
        """Reply with the list of headings."""
        ...

    def go_to_heading(self, line: int, text: str, response: Response) -> None: ...


class EditorTranslation(Protocol):
    def texts_to_translate(self, response: Response) -> None:
        """Reply with the text of each selected paragraph, or of all of them without a selection. No readings."""
        ...


class EditorDocument(Protocol):
    """The whole document: open, save, export, and auto-recovery copies."""

    def document_html(self, response: Response) -> None:
        """Content for save/export (without non-document items: anchors, marks, sheets)."""
        ...

    def current_html(self, response: Response) -> None:
        """Content as-is, without touching the document: for the copy (does not disturb the IME mid-word)."""
        ...

    def set_content(self, content: str, response: Response) -> None:
        """Replace the whole document and focus the editor; reply when it is in place."""
        ...

    def remove_focus(self, response: Response) -> None:
        """Before printing the PDF, so the cursor is not printed; reply when focus is gone."""
        ...

    def focus(self) -> None: ...


class EditorMain(EditorFurigana, EditorViewPort, Protocol):
    """What ``MainPresenter`` needs."""


class EditorStyle(EditorFormat, EditorParagraph, EditorLink, EditorData, Protocol):
    """What ``StylePresenter`` needs."""


class Editor(
    EditorMain, EditorStyle, EditorImage, EditorTable, EditorAnalysis, EditorTranslation, EditorDocument, Protocol
):
    """The whole editor: implemented by one adapter (``ui.adapters.EditorAdapter``)."""


class Settings(Protocol):
    """View preferences (``QSettings``): only written here; read when the window is built."""

    def write(self, key: str, value: object) -> None: ...


class JobsPort(Protocol):
    """Turn-taking background jobs (``ui.jobs.Jobs``): only the latest job per key counts."""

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
        """Return the image in the file, upright, or None when it cannot be read."""
        ...

    def read_clipboard(self) -> LoadedImage | None:
        """Return the image on the clipboard, or None when there is none. Call it on the window thread."""
        ...

    def encode(self, image: LoadedImage, size: tuple[int, int], image_format: str, quality: int) -> bytes:
        """Return the image scaled to ``size`` and encoded in ``image_format`` (JPEG with ``quality``)."""
        ...


class BaseView(Protocol):
    def focus_editor(self) -> None: ...

    def editor_loaded(self) -> bool:
        """Until ``editor.html`` loads there are no editor functions to call."""
        ...

    def show_notice(self, text: str, ms: int = 4000) -> None:
        """Temporary message in the status bar."""
        ...

    def show_error(self, title: str, error: Exception | str) -> None:
        """An error dialog: the presenter passes a translated text or an exception."""
        ...


class ModeView(Protocol):
    """What is read from the View menu toggles (vertical, page mode)."""

    def is_vertical(self) -> bool: ...

    def page_mode_checked(self) -> bool: ...

    def page_mode_allowed(self) -> bool:
        """Page mode is horizontal only: in vertical, the toggle is disabled."""
        ...


class MainView(BaseView, ModeView, Protocol):
    def set_title(self, title: str, saved: str) -> None: ...

    def set_count(self, text: str) -> None: ...

    def display_statistics(self, table: str) -> None: ...

    def set_page(self, text: str | None) -> None:
        """Show "Page X of Y" in the status bar; None hides it."""
        ...

    def ask_page(self, total: int, current: int) -> int | None:
        """Ask "Go to page". Return the sheet, or None when cancelled. Focus returns to the editor."""
        ...

    def enable_page_mode(self) -> None: ...

    def allow_page_mode(self, allowed: bool) -> None: ...

    def toggle_marks(self) -> None: ...

    def set_qt_zoom(self, factor: float) -> None: ...

    def start_wait(self, message: str) -> None:
        """Wait cursor and message: a long background job."""
        ...

    def end_wait(self, was_waiting: bool) -> None: ...

    def restart_count(self) -> None:
        """Restart the 300 ms wait before counting characters."""
        ...

    def restart_panels(self) -> None:
        """Restart the 600 ms wait before rebuilding the panels."""
        ...

    def choose_reading(self, readings: list[str], current: str, box: dict[str, float]) -> str | None:
        """List readings next to the word. Return the chosen or typed one, or None when closed."""
        ...

    def ask_reading(self, title: str, word: str, candidates: list[str]) -> str | None:
        """Reading dialog. Return the reading, or None when cancelled."""
        ...


class StyleView(BaseView, ModeView, Protocol):
    def fill_highlight_menu(self) -> None: ...

    def fill_color_menu(self) -> None: ...

    def refresh_data(self) -> None:
        """Rebuild highlight/color menus, the style combo, and the furigana-size checkmarks."""
        ...

    def show_format(self, state: FormatState) -> None:
        """Set the format toolbar to match the selection."""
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
        """Link dialog. Return ``(text, address)`` with a valid address, or None when cancelled."""
        ...

    def open_link(self, address: str) -> None:
        """Open a valid address in the system browser or mail program."""
        ...


class ImageView(BaseView, ModeView, Protocol):
    def ask_image_file(self) -> str | None:
        """Open dialog for PNG, JPEG, GIF and WebP. Return the path, or None when cancelled."""
        ...

    def ask_image(self, width: str, alignment: str, alt: str) -> tuple[str, str, str] | None:
        """Image dialog. Return ``(width, alignment, alt)``, or None when cancelled."""
        ...


class TableView(BaseView, Protocol):
    def ask_table(self) -> tuple[int, int] | None:
        """Table dialog. Return ``(rows, columns)``, or None when cancelled."""
        ...


class FileView(BaseView, Protocol):
    """File dialogs and the PDF: the view opens them; ``FilePresenter`` decides what to do."""

    def ask_open_path(self, title: str, filter_text: str) -> str | None:
        """Open dialog. Return the chosen path, or None when cancelled."""
        ...

    def ask_save_path(self, title: str, proposal: str, filter_text: str) -> str | None:
        """Save dialog (``proposal``: starting name and folder; empty means the usual one). None cancels."""
        ...

    def ask_save_changes(self) -> str | None:
        """Unsaved changes: "guardar", "descartar", or None when cancelled."""
        ...

    def ask_recovery(self, name: str, date: str) -> str | None:
        """A crash copy: "recuperar", "descartar", or None ("Not now")."""
        ...

    def show_warning(self, title: str, text: str) -> None: ...

    def prepare_pdf(self) -> None:
        """The PDF uses the light theme at 100%: white background and Qt zoom at 1."""
        ...

    def print_pdf(self, path: str) -> None:
        """Print the editor to ``path`` (A4 from ``page.py``); the view reports completion."""
        ...

    def restore_after_pdf(self) -> None:
        """Restore the view's theme background and zoom."""
        ...


class AnalysisView(BaseView, Protocol):
    def analysis_enabled(self) -> bool:
        """Does the web engine support analysis (CSS.highlights)?"""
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
    """The translation panel. It only shows the translation: the document does not change."""

    def start(self, language: str, total: int) -> None:
        """Open the panel, empty, for a translation of ``total`` paragraphs."""
        ...

    def add_paragraph(self, text: str) -> None: ...

    def finish(self) -> None:
        """No more paragraphs will come: the translation is complete, cancelled or failed."""
        ...

    def mark_outdated(self) -> None:
        """Say that the document has changed since the translation started."""
        ...

    def clear(self) -> None: ...

    def copy_text(self, text: str) -> None:
        """Put plain text on the clipboard."""
        ...
