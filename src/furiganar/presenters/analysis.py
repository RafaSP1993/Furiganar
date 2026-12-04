"""Presenter for grammar analysis and the outline; no Qt, only the latest request is painted."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import grammar
from ..texts import t
from .ports import AnalysisView, EditorAnalysis, JobsPort, Scheduler, Settings
from .state import DocumentState

PANEL_LIMIT = 20_000
ANALYSIS_RETRIES = 3
RETRY_DELAY_MS = 200


class AnalysisPresenter:
    def __init__(
        self,
        editor: EditorAnalysis,
        view: AnalysisView,
        state: DocumentState,
        settings: Settings,
        jobs: JobsPort,
        schedule: Scheduler,
        *,
        analyze_document: Callable[..., list[Any]] = grammar.analyze_document,
        count: Callable[[list[Any]], dict[str, int]] = grammar.count,
        analysis_css: Callable[[], str] = grammar.analysis_css,
    ) -> None:
        self.editor, self.view, self.state = editor, view, state
        self.settings, self.jobs, self.schedule = settings, jobs, schedule
        self._analyze_document, self._count, self._analysis_css = analyze_document, count, analysis_css
        self.analysis_count: dict[str, int] | None = None
        self._retries = 0


    def prepare(self) -> None:
        """On editor load: colors, mode, and categories; and whether the engine supports CSS.highlights."""
        self.editor.apply_analysis_css(self._analysis_css())
        self.editor.analysis_mode(self.view.analysis_mode())
        self.editor.show_categories(self.view.visible_categories())

        def check(available: Any) -> None:
            if not available:
                self.view.disable_analysis(t("analisis.no_disponible"))

        self.editor.analysis_available(check)

    def analyze(self) -> None:
        """Request text from the editor, analyze it, and paint the result."""
        if self.view.editor_loaded() and self.view.analysis_enabled():
            self.editor.analysis_data(self._on_text)

    def _on_text(self, data: Any) -> None:
        """Analyze in the background; only the latest request is painted and only if the text has not changed."""
        if not data:
            return
        text, breaks, version = data["texto"], data["cortes"], int(data["version"])
        endings = self.view.endings()

        def run() -> tuple[list[Any], dict[str, int]]:
            spans = self._analyze_document(text, breaks, endings)
            return spans, self._count(spans)

        def on_done(result: tuple[list[Any], dict[str, int]]) -> None:
            spans, count = result

            def on_paint(ok: Any) -> None:
                if ok:
                    self._retries = 0
                    self.analysis_count = count
                    self.view.set_analysis_count(count)
                elif self._retries < ANALYSIS_RETRIES:
                    self._retries += 1
                    self.schedule(RETRY_DELAY_MS, self.analyze)

            self.editor.paint_analysis(version, spans, on_paint)

        def on_error(error: Exception) -> None:
            self.view.show_error(t("error.analizar"), error)

        self.jobs.run_job("analisis", run, on_done, on_error)

    def clear(self) -> None:
        self.jobs.discard_job("analisis")
        self.editor.clear_analysis()
        self.analysis_count = None
        self.view.set_analysis_count(None)

    def categories_changed(self, visible: list[str]) -> None:
        self.editor.show_categories(visible)
        self.settings.write("analisis/visibles", visible)

    def mode_changed(self, mode: str) -> None:
        self.editor.analysis_mode(mode)
        self.settings.write("analisis/modo", mode)

    def endings_changed(self, include: bool) -> None:
        self.settings.write("analisis/endings", include)
        if self.analysis_count is not None:
            self.analyze()

    def on_analysis_panel_opened(self, open_: bool) -> None:
        """When the panel opens, analyze if there is no analysis: that is what is expected."""
        if open_ and self.analysis_count is None:
            self.analyze()

    def on_document_loaded(self) -> None:
        """With another document in the editor: analyze if the panel is open, and refresh the outline."""
        if self.view.analysis_open():
            self.analyze()
        if self.view.navigation_open():
            self.update_outline()


    def update_outline(self) -> None:
        if self.view.editor_loaded():
            self.editor.outline(lambda headings: self.view.set_outline(headings or []))

    def on_navigation_panel_opened(self, open_: bool) -> None:
        if open_:
            self.update_outline()

    def go_to_heading(self, line: int, text: str) -> None:
        def after(found: Any) -> None:
            if not found:
                self.view.show_notice(t("aviso.titulo_no_esta"))
                self.update_outline()

        self.view.focus_editor()
        self.editor.go_to_heading(int(line), text, after)


    def panels_up_to_date(self) -> bool:
        """Return whether any open panel rebuilds itself while typing."""
        analysis = self.view.analysis_open() and self.analysis_count is not None
        return analysis or self.view.navigation_open()

    def update_panels(self) -> None:
        """After a typing pause: redo grammar analysis (if any) and the outline."""
        if self.state.characters > PANEL_LIMIT:
            return
        if self.view.navigation_open():
            self.update_outline()
        if self.view.analysis_open() and self.analysis_count is not None:
            self.analyze()
