"""Translation presenter: translates the document paragraph by paragraph into its panel. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..log import get_logger
from ..texts import t
from ..translation import MissingModelError
from .ports import BaseView, EditorTranslation, JobsPort, TranslationView

logger = get_logger(__name__)

JOB = "traduccion"


class TranslationPresenter:
    """Runs one background job for each paragraph. To cancel is to drop the job and not start the next one."""

    def __init__(
        self,
        editor: EditorTranslation,
        view: BaseView,
        panel: TranslationView,
        jobs: JobsPort,
        translate: Callable[[str, str], str],
    ) -> None:
        """``translate(language, paragraph)`` runs in the background."""
        self.editor, self.view, self.panel, self.jobs = editor, view, panel, jobs
        self._translate = translate
        self._request = 0
        self._language = ""
        self._sources: list[str] = []
        self._translated: list[str] = []
        self._running = False
        self._outdated = False

    def translate(self, language: str) -> None:
        """Translate the selected paragraphs, or the whole document. A new request cancels the previous one."""
        if not self.view.editor_loaded():
            return
        self.cancel()
        request = self._request

        def on_texts(texts: Any) -> None:
            if request == self._request:
                self._start(language, list(texts or []))

        self.editor.texts_to_translate(on_texts)

    def _start(self, language: str, sources: list[str]) -> None:
        if not sources:
            self.view.show_notice(t("aviso.nada_que_traducir"))
            return
        self._language, self._sources, self._translated = language, sources, []
        self._running, self._outdated = True, False
        self.panel.start(language, len(sources))
        self._next()

    def _next(self) -> None:
        """Translate the first paragraph without a translation, or finish."""
        if len(self._translated) == len(self._sources):
            self._finish()
            return
        language, source = self._language, self._sources[len(self._translated)]
        self.jobs.run_job(JOB, lambda: self._translate(language, source), self._on_done, self._on_error)

    def _on_done(self, translation: str) -> None:
        self._translated.append(translation)
        self.panel.add_paragraph(translation)
        self._next()

    def _on_error(self, error: Exception) -> None:
        self._finish()
        missing = isinstance(error, MissingModelError)
        if not missing:
            logger.error("Could not translate: %s", error)
        self.view.show_error(t("error.traducir"), t("error.falta_modelo" if missing else "error.traducir_detalle"))

    def _finish(self) -> None:
        self._running = False
        self.panel.finish()

    def cancel(self) -> None:
        """Stop translating. The paragraphs already translated stay in the panel."""
        self._request += 1
        self.jobs.discard_job(JOB)
        if self._running:
            self._finish()

    def clear(self) -> None:
        """Another document is in the editor: its translation starts empty."""
        self.cancel()
        self._sources, self._translated = [], []
        self.panel.clear()

    def copy(self) -> None:
        """Copy the translation as plain text, one line for each paragraph."""
        if self._translated:
            self.panel.copy_text("\n".join(self._translated))
            self.view.show_notice(t("aviso.traduccion_copiada"))

    def on_document_changed(self) -> None:
        if self._sources and not self._outdated:
            self._outdated = True
            self.panel.mark_outdated()
