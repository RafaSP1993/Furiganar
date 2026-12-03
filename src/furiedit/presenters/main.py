"""Main-window presenter: it decides what to do; the window (view) paints. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import conversion, export, page
from ..log import get_logger
from ..readings import candidate_readings, kata_to_hira
from ..render import furiganize_html, ime_furigana
from ..texts import t
from .ports import (
    DictionaryPort,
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
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.5, 3.0, 0.1


class MainPresenter:
    def __init__(
        self,
        editor: EditorMain,
        view: MainView,
        state: DocumentState,
        settings: Settings,
        jobs: JobsPort,
        dictionary: DictionaryPort,
        schedule: Scheduler,
        *,
        zoom: float = 1.0,
        request_format: Callable[[], None] = lambda: None,
        panels_up_to_date: Callable[[], bool] = lambda: False,
        furiganize: Callable[[str], str] = furiganize_html,
        ime_furigana: Callable[[str, str | None], str | None] = ime_furigana,
        candidate_readings: Callable[..., list[str]] = candidate_readings,
    ) -> None:
        """Wire the other presenters' callables and the reading services."""
        self.editor, self.view, self.state = editor, view, state
        self.settings, self.jobs, self.dictionary = settings, jobs, dictionary
        self.schedule = schedule
        self.zoom = zoom
        self._request_format = request_format
        self._panels_up_to_date = panels_up_to_date
        self._furiganize = furiganize
        self._ime_furigana = ime_furigana
        self._candidate_readings = candidate_readings


    def on_read_requested(self) -> None:
        """Double-click on a furigana word: F2, outside the page signal."""
        self.schedule(0, self.edit_reading)

    def on_marks_requested(self) -> None:
        """Ctrl+Shift+8 in the editor."""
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
        """Ask the editor for content and show how many characters it has (and the selection)."""

        def on_info(info: Any) -> None:
            info = info or {}
            selection = info.get("seleccion") or ""
            self.state.characters = export.count_characters(info.get("documento") or "")
            self.view.set_count(
                count_text(self.state.characters, export.count_characters(selection) if selection else None)
            )

        self.editor.statistics_data(on_info)

    def show_statistics(self) -> None:
        """Document statistics and, when present, selection statistics."""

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
        """Apply text orientation to the editor and remember it. Font and size belong to the document."""
        vertical = self.view.is_vertical()
        self.editor.apply_vertical(vertical)
        self.settings.write("vista/vertical", vertical)
        self.view.allow_page_mode(not vertical)
        if vertical and self.view.page_mode_checked() and self.view.editor_loaded():
            self.view.show_notice(t("aviso.pagina_solo_horizontal"))
        self.apply_zoom()
        self.update_page()

    def apply_page(self) -> None:
        """View → Page mode or continuous. It belongs to the view: remembered, not saved in the document."""
        active = self.view.page_mode_checked()
        self.editor.page_mode(active)
        self.settings.write("vista/pagina", active)
        self.apply_zoom()
        self.update_page()

    def apply_marks(self, visible: bool) -> None:
        """View → Show formatting marks (view-only: remembered, not saved)."""
        self.editor.show_marks(visible)
        self.settings.write("vista/marcas", bool(visible))

    def change_zoom(self, step: int) -> None:
        """View zoom: step > 0 zooms in, < 0 zooms out, 0 returns to 100%."""
        new_zoom = 1.0 if step == 0 else self.zoom + step * ZOOM_STEP
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(new_zoom, 2)))
        self.apply_zoom()
        self.settings.write("vista/zoom", self.zoom)
        self.view.show_notice(t("aviso.zoom", pct=round(self.zoom * 100)))

    def apply_zoom(self) -> None:
        """Zoom the whole editor in page mode and let Qt zoom in continuous mode."""
        in_page = self.view.page_mode_checked() and not self.view.is_vertical()
        self.view.set_qt_zoom(1.0 if in_page else self.zoom)
        self.editor.set_view_zoom(self.zoom if in_page else 1)

    def update_page(self) -> None:
        """Update "Page X of Y" in the status bar for page mode."""
        if not (self.view.page_mode_checked() and self.view.page_mode_allowed()):
            self.view.set_page(None)
            return
        self.editor.page_info(lambda info: self.view.set_page(page_text(info)))

    def go_to_page(self) -> None:
        """Edit → Go to page (Ctrl+G): move the cursor to the requested sheet."""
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
        """On editor load: search tables and the fixed page, the same one the PDF uses."""
        self.editor.search_tables(conversion.search_tables())
        self.editor.configure_page(page.editor_metrics())


    def set_furigana_on_type(self, active: bool) -> None:
        self.editor.set_furigana_on_type(active)
        self.settings.write("furigana/auto", active)

    def add_furigana(self) -> None:
        """Ask the editor for the selection, add furigana in the background, and reinsert it."""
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
        """When opening another document: in-flight furigana belonged to the previous one and is dropped."""
        if self.jobs.discard_job("furigana"):
            self.view.end_wait(True)

    def on_furigana_requested(self, ident: int) -> None:
        """The IME just confirmed a kanji text: add furigana."""

        def on_pending(pending: Any) -> None:
            if not pending:
                return
            content = self._ime_furigana(pending["texto"], pending["kana"])
            if content:
                self.editor.set_pending_furigana(ident, content)

        self.editor.request_pending_text(ident, on_pending)

    def edit_reading(self) -> None:
        """Change the furigana reading next to the cursor (or under the right-click)."""

        def on_info(info: Any) -> None:
            if not info:
                self.view.show_notice(t("aviso.cursor_junto_a_furigana"))
                return
            base = info["base"]
            chosen = self.view.ask_reading(
                t("dialogo.lectura.titulo_editar"), base, self._candidate_readings(base, info["lectura"]), True
            )
            if chosen is None:
                return
            reading, remember = chosen
            self.editor.set_reading(base, reading)
            if remember:
                self.remember(base, reading)

        self.editor.word_reading(on_info)

    def manual_furigana(self) -> None:
        """Set the selected text's reading by hand."""

        def on_info(info: Any) -> None:
            if not info or not info["texto"].strip():
                self.view.show_notice(t("aviso.selecciona_para_furigana"))
                return
            if info["multilinea"]:
                self.view.show_notice(t("aviso.una_sola_linea"))
                return
            text = info["texto"].strip()
            title = t("dialogo.lectura.titulo_manual")
            chosen = self.view.ask_reading(title, text, self._candidate_readings(text), False)
            if chosen is None or not chosen[0]:
                return
            reading, remember = chosen
            self.editor.set_selection_reading(info["texto"], reading)
            if remember:
                self.remember(text, reading)

        self.editor.selected_text(on_info)

    def remove_furigana(self) -> None:
        """Remove furigana from the selection, or from the word next to the cursor."""

        def on_removed(removed: Any) -> None:
            if not removed:
                self.view.show_notice(t("aviso.nada_que_quitar"))

        self.editor.remove_furigana(on_removed)


    def remember(self, word: str, reading: str) -> None:
        """Save (or, with an empty reading, remove) a personal-dictionary reading."""
        entries = self.dictionary.entries()
        if reading.strip():
            entries[word] = kata_to_hira(reading.strip())
        else:
            entries.pop(word, None)
        self.save_dictionary(entries)

    def edit_dictionary(self) -> None:
        new_entries = self.view.ask_dictionary(self.dictionary.entries())
        if new_entries is not None:
            self.save_dictionary(new_entries)

    def save_dictionary(self, entries: dict[str, str]) -> None:
        try:
            self.dictionary.save(entries)
        except OSError as err:
            self.view.show_error(t("error.guardar_diccionario"), err)
            return
        self.view.show_notice(t("aviso.diccionario_guardado"), 3000)
