"""Main window presenter: furigana, view, zoom, pages and counts. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import conversion, export, page
from ..log import get_logger
from ..readings import candidate_readings
from ..render import furiganize_html, ime_furigana
from ..texts import t
from .ports import (
    EditorMain,
    JobsPort,
    MainView,
    Scheduler,
    Settings,
)
from .state import DocumentState
from .texts import count_text, page_text, saved_text, statistics_table, window_title

logger = get_logger(__name__)

WAIT_LIMIT = 3000
MAX_LISTED_READINGS = 6
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.5, 3.0, 0.1


class MainPresenter:
    """Decides what the main window does with furigana, view, zoom, pages and counts."""

    def __init__(
        self,
        editor: EditorMain,
        view: MainView,
        state: DocumentState,
        settings: Settings,
        jobs: JobsPort,
        schedule: Scheduler,
        *,
        zoom: float = 1.0,
        request_format: Callable[[], None] = lambda: None,
        panels_up_to_date: Callable[[], bool] = lambda: False,
        furiganize: Callable[[str], str] = furiganize_html,
        ime_furigana: Callable[[str, str | None], str | None] = ime_furigana,
        candidate_readings: Callable[..., list[str]] = candidate_readings,
    ) -> None:
        """The keyword callables come from other presenters and the reading functions."""
        self.editor, self.view, self.state = editor, view, state
        self.settings, self.jobs = settings, jobs
        self.schedule = schedule
        self.zoom = zoom
        self._request_format = request_format
        self._panels_up_to_date = panels_up_to_date
        self._furiganize = furiganize
        self._ime_furigana = ime_furigana
        self._candidate_readings = candidate_readings


    def on_read_requested(self) -> None:
        """Edit the reading after a double click on a word with furigana, once the editor signal ends."""
        self.schedule(0, self.edit_reading)

    def on_marks_requested(self) -> None:
        """Show or hide the formatting marks (Ctrl+Shift+8 in the editor)."""
        self.view.toggle_marks()

    def on_selection_moved(self) -> None:
        self._request_format()
        self.view.restart_count()
        self.update_page()

    def on_document_changed(self) -> None:
        self.view.restart_count()
        if self._panels_up_to_date():
            self.view.restart_panels()
        self.mark_modified()


    def mark_modified(self) -> None:
        if self.state.mark_modified():
            self.update_title()

    def update_title(self) -> None:
        self.view.set_title(
            window_title(self.state.path, self.state.dirty),
            saved_text(self.state.path, self.state.dirty),
        )

    def count(self) -> None:
        """Show how many characters the document and the selection have."""

        def on_info(info: Any) -> None:
            info = info or {}
            selection = info.get("seleccion") or ""
            self.state.characters = export.count_characters(info.get("documento") or "")
            self.view.set_count(
                count_text(self.state.characters, export.count_characters(selection) if selection else None)
            )

        self.editor.statistics_data(on_info)

    def show_statistics(self) -> None:
        """Show the statistics of the document and, if there is one, of the selection."""

        def on_info(info: Any) -> None:
            info = info or {}
            document_stats: dict[str, Any] = dict(export.statistics(info.get("documento") or ""))
            selection = info.get("seleccion") or ""
            selection_stats = export.statistics(selection) if selection else None
            sheets = info.get("paginas") or {}
            document_stats["paginas_a4"] = sheets.get("paginas") if sheets.get("activo") else None
            self.view.display_statistics(statistics_table(document_stats, selection_stats))

        self.editor.statistics_data_with_pages(on_info)


    def apply_view(self) -> None:
        """Apply the text orientation to the editor and store it in the settings."""
        vertical = self.view.is_vertical()
        self.editor.apply_vertical(vertical)
        self.settings.write("vista/vertical", vertical)
        self.view.allow_page_mode(not vertical)
        if vertical and self.view.page_mode_checked() and self.view.editor_loaded():
            self.view.show_notice(t("aviso.pagina_solo_horizontal"))
        self.apply_zoom()
        self.update_page()

    def apply_page(self) -> None:
        """Switch between page mode and continuous view. The settings store it, not the document."""
        active = self.view.page_mode_checked()
        self.editor.page_mode(active)
        self.settings.write("vista/pagina", active)
        self.apply_zoom()
        self.update_page()

    def apply_marks(self, visible: bool) -> None:
        """Show or hide the formatting marks. The settings store it, not the document."""
        self.editor.show_marks(visible)
        self.settings.write("vista/marcas", bool(visible))

    def change_zoom(self, step: int) -> None:
        """Zoom in (step > 0), zoom out (step < 0) or return to 100 % (step 0)."""
        new_zoom = 1.0 if step == 0 else self.zoom + step * ZOOM_STEP
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(new_zoom, 2)))
        self.apply_zoom()
        self.settings.write("vista/zoom", self.zoom)
        self.view.show_notice(t("aviso.zoom", pct=round(self.zoom * 100)))

    def apply_zoom(self) -> None:
        """Apply the zoom: the editor scales the sheets in page mode, and Qt scales the rest."""
        in_page = self.view.page_mode_checked() and not self.view.is_vertical()
        self.view.set_qt_zoom(1.0 if in_page else self.zoom)
        self.editor.set_view_zoom(self.zoom if in_page else 1)

    def update_page(self) -> None:
        """Update "Page X of Y" in the status bar, or hide it outside page mode."""
        if not (self.view.page_mode_checked() and self.view.page_mode_allowed()):
            self.view.set_page(None)
            return
        self.editor.page_info(lambda info: self.view.set_page(page_text(info)))

    def go_to_page(self) -> None:
        """Ask for a sheet and move the cursor to it (Edit → Go to page)."""
        if self.view.is_vertical():
            self.view.show_notice(t("aviso.go_to_page_en_vertical"))
            return
        if not self.view.page_mode_checked():
            self.view.enable_page_mode()

        def on_info(info: Any) -> None:
            info = info or {}
            total = info.get("paginas") or 0
            if not total:
                return
            number = self.view.ask_page(total, info.get("actual") or 1)
            if number is not None:
                self.editor.go_to_page(int(number), self._after_go_to_page)

        self.editor.page_info(on_info)

    def _after_go_to_page(self, sheet: Any) -> None:
        if not sheet:
            self.view.show_notice(t("aviso.termina_ime"))
        self.update_page()

    def prepare_editor(self) -> None:
        """Send the search tables and the page size to the new editor."""
        self.editor.search_tables(conversion.search_tables())
        self.editor.configure_page(page.editor_metrics())


    def set_furigana_on_type(self, active: bool) -> None:
        self.editor.set_furigana_on_type(active)
        self.settings.write("furigana/auto", active)

    def add_furigana(self) -> None:
        """Add furigana to the selection in the background."""
        self.editor.request_furigana_selection(self._on_furigana_selection)

    def _on_furigana_selection(self, request: Any) -> None:
        if not request or not request.get("html"):
            return
        content, version = request["html"], int(request["version"])
        waiting = len(content) > WAIT_LIMIT
        if waiting:
            self.view.start_wait(t("espera.furigana"))

        def on_done(new_content: str) -> None:
            change = new_content if new_content != content else None

            def on_apply(applied: Any) -> None:
                self.view.end_wait(waiting)
                if not applied and new_content != content:
                    self.view.show_notice(t("aviso.furigana_texto_cambiado"))

            self.editor.finish_furigana_request(version, change, on_apply)

        def on_error(error: Exception) -> None:
            self.view.end_wait(waiting)
            self.view.show_error(t("error.anadir_furigana"), error)

        self.jobs.run_job("furigana", lambda: self._furiganize(content), on_done, on_error)

    def discard_furigana(self) -> None:
        """Drop the furigana job of the previous document."""
        if self.jobs.discard_job("furigana"):
            self.view.end_wait(True)

    def on_furigana_requested(self, ident: int) -> None:
        """Add furigana to the text that the user confirmed in the IME."""

        def on_pending(pending: Any) -> None:
            if not pending:
                return
            content = self._ime_furigana(pending["texto"], pending["kana"])
            if content:
                self.editor.set_pending_furigana(ident, content)

        self.editor.request_pending_text(ident, on_pending)

    def edit_reading(self) -> None:
        """List the readings of the word next to the cursor or under the click, and apply the chosen one."""

        def on_info(info: Any) -> None:
            if not info:
                self.view.show_notice(t("aviso.cursor_junto_a_furigana"))
                return
            base, current = info["base"], info["lectura"]
            candidates = self._candidate_readings(base, current)[:MAX_LISTED_READINGS]
            reading = self.view.choose_reading(candidates, current, info["caja"])
            if reading is None or reading == current:
                return
            self.editor.set_reading(base, reading)

        self.editor.word_reading(on_info)

    def manual_furigana(self) -> None:
        """Ask for the reading of the selected text and apply it."""

        def on_info(info: Any) -> None:
            if not info or not info["texto"].strip():
                self.view.show_notice(t("aviso.selecciona_para_furigana"))
                return
            if info["multilinea"]:
                self.view.show_notice(t("aviso.una_sola_linea"))
                return
            text = info["texto"].strip()
            title = t("dialogo.lectura.titulo_manual")
            reading = self.view.ask_reading(title, text, self._candidate_readings(text))
            if not reading:
                return
            self.editor.set_selection_reading(info["texto"], reading)

        self.editor.selected_text(on_info)

    def remove_furigana(self) -> None:
        """Remove the furigana of the selection or of the word next to the cursor."""

        def on_removed(removed: Any) -> None:
            if not removed:
                self.view.show_notice(t("aviso.nada_que_quitar"))

        self.editor.remove_furigana(on_removed)
