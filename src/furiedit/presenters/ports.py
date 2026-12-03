"""Presenter ports: ``Protocol`` interfaces to the editor, each view, and Qt-backed services."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

if TYPE_CHECKING:
    from .style import FormatState

Json: TypeAlias = Any
Response: TypeAlias = Callable[[Json], None]
Scheduler: TypeAlias = Callable[[int, Callable[[], None]], None]


class EditorFurigana(Protocol):
    def set_furigana_on_type(self, active: bool) -> None: ...

    def request_furigana_selection(self, response: Response) -> None:
        """Reply ``{content, version}`` or None. Content is opaque to the presenter."""
        ...

    def finish_furigana_request(self, version: int, content: str | None, response: Response) -> None:
        """Set the new content (None means nothing to change) and reply whether it was applied."""
        ...

    def request_pending_text(self, ident: int, response: Response) -> None:
        """Reply ``{text, kana}`` for pending ``ident`` or None."""
        ...

    def set_pending_furigana(self, ident: int, content: str) -> None: ...

    def word_reading(self, response: Response) -> None:
        """Reply ``{base, reading}`` for the furigana word next to the cursor (or under the click), or None."""
        ...

    def set_reading(self, word: str, reading: str) -> None:
        """Change the reading of the word next to the cursor (empty reading means no furigana)."""
        ...

    def selected_text(self, response: Response) -> None:
        """Reply ``{text, multiline}`` for the selection or None."""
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

    def insert_break(self, response: Response) -> None: ...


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
        """Reply ``{text, breaks, version}`` or None."""
        ...

    def paint_analysis(self, version: int, spans: list[Any], response: Response) -> None:
        """Paint the spans; reply False if the text changed since ``version``."""
        ...

    def clear_analysis(self) -> None: ...

    def outline(self, response: Response) -> None:
        """Reply with the list of headings."""
        ...

    def go_to_heading(self, line: int, text: str, response: Response) -> None: ...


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


class EditorStyle(EditorFormat, EditorData, Protocol):
    """What ``StylePresenter`` needs."""


class Editor(EditorMain, EditorStyle, EditorAnalysis, EditorDocument, Protocol):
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


class DictionaryPort(Protocol):
    """The personal dictionary: copy of active entries plus save + activate."""

    def entries(self) -> dict[str, str]: ...

    def save(self, entries: dict[str, str]) -> None:
        """Write the file and activate the entries."""
        ...


class BaseView(Protocol):
    def focus_editor(self) -> None: ...

    def editor_loaded(self) -> bool:
        """Until ``editor.html`` loads there are no editor functions to call."""
        ...

    def show_notice(self, text: str, ms: int = 4000) -> None:
        """Temporary message in the status bar."""
        ...

    def show_error(self, title: str, error: Exception) -> None: ...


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

    def ask_reading(
        self, title: str, word: str, candidates: list[str], empty_removes: bool
    ) -> tuple[str, bool] | None:
        """Reading dialog. Return ``(reading, remember)``, or None when cancelled."""
        ...

    def ask_dictionary(self, entries: dict[str, str]) -> dict[str, str] | None: ...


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


class FileView(BaseView, Protocol):
    """File dialogs and the PDF: the view opens them; ``FilePresenter`` decides what to do."""

    def ask_open_path(self, title: str, filter_text: str) -> str | None:
        """Open dialog. Return the chosen path, or None when cancelled."""
        ...

    def ask_save_path(self, title: str, proposal: str, filter_text: str) -> str | None:
        """Save dialog (``proposal``: starting name and folder; empty means the usual one). None cancels."""
        ...

    def ask_save_changes(self) -> str | None:
        """Unsaved changes: "save", "discard", or None when cancelled."""
        ...

    def ask_recovery(self, name: str, date: str) -> str | None:
        """A crash copy: "recover", "discard", or None ("Not now")."""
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
