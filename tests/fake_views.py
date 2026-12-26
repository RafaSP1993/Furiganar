"""Fake views, editor, and services for testing the presenters without Qt."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from furiganar.presenters import ports


def _methods(*protocols: type) -> set[str]:
    return {n for p in protocols for n in dir(p) if not n.startswith("_")}


EDITOR_METHODS = _methods(ports.Editor)
MAIN_VIEW_METHODS = _methods(ports.MainView)
STYLE_VIEW_METHODS = _methods(ports.StyleView)
ANALYSIS_VIEW_METHODS = _methods(ports.AnalysisView)
FILE_VIEW_METHODS = _methods(ports.FileView)
IMAGE_VIEW_METHODS = _methods(ports.ImageView)
TABLE_VIEW_METHODS = _methods(ports.TableView)


class FakeEditor:
    """Implements `ports.Editor`: records calls and answers those that request a response."""

    def __init__(self, **responses: Any) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.responses: dict[str, Any] = dict(responses)
        self.pending: dict[str, Callable[[Any], None]] = {}

    def __getattr__(self, name: str) -> Callable[..., None]:
        if name not in EDITOR_METHODS:
            raise AttributeError(f"El puerto del editor no tiene «{name}»")
        wants_response = "response" in inspect.signature(getattr(ports.Editor, name)).parameters

        def call(*args: Any) -> None:
            if wants_response:
                *args_without, response = args
                self.calls.append((name, tuple(args_without)))
                if name in self.responses:
                    response(self.responses[name])
                else:
                    self.pending[name] = response
            else:
                self.calls.append((name, args))

        return call

    def answer(self, name: str, value: Any) -> None:
        self.pending.pop(name)(value)

    def names(self) -> list[str]:
        return [n for n, _a in self.calls]

    def arguments(self, name: str) -> list[tuple[Any, ...]]:
        return [a for n, a in self.calls if n == name]


class FakeView:
    """A single fake view for all three presenters (the real window is also a single one)."""

    def __init__(self) -> None:
        self.events: list[tuple[str, tuple[Any, ...]]] = []
        self.vertical = False
        self.page_marked = False
        self.page_allowed = True
        self.loaded = True
        self.analysis_on = True
        self.panel_analysis_open = False
        self.navigation_panel_open = False
        self.mode = "fondo"
        self.categories = ["a", "b"]
        self.with_endings = True
        self.reading: str | None = None
        self.listed_reading: str | None = None
        self.page: int | None = None
        self.styles: list[dict[str, Any]] | None = None
        self.highlights: list[dict[str, Any]] | None = None
        self.colors: list[dict[str, Any]] | None = None
        self.numbering: dict[str, Any] | None = None
        self.open_path: str | None = None
        self.save_path: str | None = None
        self.save_changes: str | None = None
        self.recoveries: list[str | None] = []
        self.dialogs: list[tuple[str, tuple[Any, ...]]] = []
        self.link: tuple[str, str] | None = None
        self.image_file: str | None = None
        self.image: tuple[str, str, str] | None = None
        self.table: tuple[int, int] | None = None

    def _record(self, name: str, *args: Any) -> None:
        self.events.append((name, args))

    def names(self) -> list[str]:
        return [n for n, _a in self.events]

    def arguments(self, name: str) -> list[tuple[Any, ...]]:
        return [a for n, a in self.events if n == name]

    def notices(self) -> list[str]:
        return [a[0] for n, a in self.events if n == "show_notice"]

    def focus_editor(self) -> None:
        self._record("focus_editor")

    def editor_loaded(self) -> bool:
        return self.loaded

    def show_notice(self, text: str, ms: int = 4000) -> None:
        self._record("show_notice", text, ms)

    def show_error(self, title: str, error: Exception | str) -> None:
        self._record("show_error", title, error)

    def is_vertical(self) -> bool:
        return self.vertical

    def page_mode_checked(self) -> bool:
        return self.page_marked

    def page_mode_allowed(self) -> bool:
        return self.page_allowed

    def set_title(self, title: str, saved: str) -> None:
        self._record("set_title", title, saved)

    def set_count(self, text: str) -> None:
        self._record("set_count", text)

    def display_statistics(self, table: str) -> None:
        self._record("show_statistics", table)

    def set_page(self, text: str | None) -> None:
        self._record("set_page", text)

    def ask_page(self, total: int, current: int) -> int | None:
        self._record("ask_page", total, current)
        return self.page

    def enable_page_mode(self) -> None:
        self.page_marked = True
        self._record("enable_page_mode")

    def allow_page_mode(self, allowed: bool) -> None:
        self.page_allowed = allowed
        self._record("allow_page_mode", allowed)

    def toggle_marks(self) -> None:
        self._record("toggle_marks")

    def set_qt_zoom(self, factor: float) -> None:
        self._record("set_qt_zoom", factor)

    def start_wait(self, message: str) -> None:
        self._record("start_wait", message)

    def end_wait(self, had_wait: bool) -> None:
        self._record("end_wait", had_wait)

    def restart_count(self) -> None:
        self._record("restart_count")

    def restart_panels(self) -> None:
        self._record("restart_panels")

    def choose_reading(self, readings: list[str], current: str, box: dict[str, float]) -> str | None:
        self.dialogs.append(("lista", (readings, current, box)))
        return self.listed_reading

    def ask_reading(self, title: str, word: str, candidates: list[str]) -> str | None:
        self.dialogs.append(("lectura", (title, word, candidates)))
        return self.reading

    def fill_highlight_menu(self) -> None:
        self._record("fill_highlight_menu")

    def fill_color_menu(self) -> None:
        self._record("fill_color_menu")

    def refresh_data(self) -> None:
        self._record("refresh_data")

    def show_format(self, format: Any) -> None:
        self._record("show_format", format)

    def ask_styles(self, styles: list[dict[str, Any]], state: dict[str, Any], uses: dict[str, int]):
        self.dialogs.append(("estilos", (styles, state, uses)))
        return self.styles

    def ask_highlights(self, rows: list[dict[str, Any]], uses: dict[str, int] | None):
        self.dialogs.append(("resaltados", (rows, uses)))
        return self.highlights

    def ask_colors(self, rows: list[dict[str, Any]], uses: dict[str, int] | None):
        self.dialogs.append(("colores", (rows, uses)))
        return self.colors

    def ask_numbering(self, numbering: dict[str, Any]) -> dict[str, Any] | None:
        self.dialogs.append(("numeracion", (numbering,)))
        return self.numbering

    def ask_link(self, text: str, address: str, text_editable: bool) -> tuple[str, str] | None:
        self.dialogs.append(("enlace", (text, address, text_editable)))
        return self.link

    def open_link(self, address: str) -> None:
        self._record("open_link", address)

    def ask_image_file(self) -> str | None:
        self.dialogs.append(("abrir_imagen", ()))
        return self.image_file

    def ask_image(self, width: str, alignment: str, alt: str) -> tuple[str, str, str] | None:
        self.dialogs.append(("imagen", (width, alignment, alt)))
        return self.image

    def ask_table(self) -> tuple[int, int] | None:
        self.dialogs.append(("tabla", ()))
        return self.table

    def analysis_enabled(self) -> bool:
        return self.analysis_on

    def analysis_open(self) -> bool:
        return self.panel_analysis_open

    def navigation_open(self) -> bool:
        return self.navigation_panel_open

    def analysis_mode(self) -> str:
        return self.mode

    def visible_categories(self) -> list[str]:
        return self.categories

    def endings(self) -> bool:
        return self.with_endings

    def set_analysis_count(self, count: dict[str, int] | None) -> None:
        self._record("set_analysis_count", count)

    def disable_analysis(self, reason: str) -> None:
        self._record("disable_analysis", reason)

    def set_outline(self, titles: list[Any]) -> None:
        self._record("set_outline", titles)

    def ask_open_path(self, title: str, file_filter: str) -> str | None:
        self.dialogs.append(("abrir", (title, file_filter)))
        return self.open_path

    def ask_save_path(self, title: str, proposal: str, file_filter: str) -> str | None:
        self.dialogs.append(("guardar", (title, proposal, file_filter)))
        return self.save_path

    def ask_save_changes(self) -> str | None:
        self.dialogs.append(("cambios", ()))
        return self.save_changes

    def ask_recovery(self, name: str, date: str) -> str | None:
        self.dialogs.append(("recuperar", (name, date)))
        return self.recoveries.pop(0) if self.recoveries else None

    def show_warning(self, title: str, text: str) -> None:
        self._record("show_warning", title, text)

    def prepare_pdf(self) -> None:
        self._record("prepare_pdf")

    def print_pdf(self, path: str) -> None:
        self._record("print_pdf", path)

    def restore_after_pdf(self) -> None:
        self._record("restore_after_pdf")


class FakeTranslationPanel:
    """Implements `ports.TranslationView`: what the panel shows."""

    def __init__(self) -> None:
        self.language: str | None = None
        self.total = 0
        self.paragraphs: list[str] = []
        self.translating = False
        self.outdated = False
        self.copied: str | None = None

    def start(self, language: str, total: int) -> None:
        self.language, self.total = language, total
        self.paragraphs, self.translating, self.outdated = [], True, False

    def add_paragraph(self, text: str) -> None:
        self.paragraphs.append(text)

    def finish(self) -> None:
        self.translating = False

    def mark_outdated(self) -> None:
        self.outdated = True

    def clear(self) -> None:
        self.language, self.paragraphs, self.outdated = None, [], False

    def copy_text(self, text: str) -> None:
        self.copied = text


class FakeCodec:
    """Implements `ports.ImageCodec`: files and clipboard are set by the test; encoding returns marked bytes."""

    def __init__(self) -> None:
        from furiganar.images import LoadedImage

        self.files: dict[str, LoadedImage] = {}
        self.clipboard: LoadedImage | None = None
        self.encoded: list[tuple[tuple[int, int], str, int]] = []

    def read_file(self, path: str):
        return self.files.get(path)

    def read_clipboard(self):
        return self.clipboard

    def encode(self, image, size: tuple[int, int], image_format: str, quality: int) -> bytes:
        self.encoded.append((size, image_format, quality))
        return f"{image_format}:{size[0]}x{size[1]}".encode()


class FakeSettings:
    def __init__(self) -> None:
        self.values: dict[str, object] = {}

    def read(self, key: str) -> object:
        return self.values.get(key)

    def write(self, key: str, value: object) -> None:
        self.values[key] = value


class FakeScheduler:
    """Implements `ports.Scheduler`: stores what is scheduled and runs it when the test asks."""

    def __init__(self) -> None:
        self.pending: list[tuple[int, Callable[[], None]]] = []

    def __call__(self, ms: int, function: Callable[[], None]) -> None:
        self.pending.append((ms, function))

    def run(self) -> None:
        pending, self.pending = self.pending, []
        for _ms, f in pending:
            f()


class FakeJobs:
    """Implements `ports.JobsPort`: the job runs when `finish` is called (on the test thread)."""

    def __init__(self) -> None:
        self.launched: dict[str, tuple[Callable[[], Any], Callable[[Any], None], Callable[[Exception], None]]] = {}
        self.discarded: list[str] = []

    def run_job(self, key, function, on_finish, on_error) -> int:
        self.launched[key] = (function, on_finish, on_error)
        return len(self.launched)

    def discard_job(self, key: str) -> bool:
        self.discarded.append(key)
        return self.launched.pop(key, None) is not None

    def finish(self, key: str) -> None:
        function, on_finish, on_error = self.launched.pop(key)
        try:
            result = function()
        except Exception as e:  # noqa: BLE001
            on_error(e)
        else:
            on_finish(result)


class FakeLocks:
    """Stands in for `QLockFile` (`services.autorecovery.Lock`): `busy` are the paths of open windows (from another Furiganar). Records every lock that is taken or released."""

    def __init__(self, busy: set[str] | None = None) -> None:
        self.busy = set(busy or ())
        self.events: list[tuple[str, str]] = []

    def __call__(self, path: Any) -> FakeLock:
        return FakeLock(self, str(path))


class FakeLock:
    def __init__(self, locks: FakeLocks, path: str) -> None:
        self.locks, self.path = locks, path

    def acquire(self) -> bool:
        self.locks.events.append(("tomar", self.path))
        if self.path in self.locks.busy:
            return False
        self.locks.busy.add(self.path)
        return True

    def release(self) -> None:
        self.locks.events.append(("soltar", self.path))
        self.locks.busy.discard(self.path)


class Setup:
    """The three presenters wired as in `MainWindow.__init__`, with everything faked."""

    def __init__(self, **responses: Any) -> None:
        from furiganar.presenters import AnalysisPresenter, DocumentState, MainPresenter, StylePresenter

        self.editor = FakeEditor(**responses)
        self.view = FakeView()
        self.state = DocumentState()
        self.settings = FakeSettings()
        self.jobs = FakeJobs()
        self.scheduler = FakeScheduler()
        self.analysis = AnalysisPresenter(
            self.editor, self.view, self.state, self.settings, self.jobs, self.scheduler,
            analyze_document=lambda text, cortes, endings: [(0, len(text), "sustantivo")],
            count=lambda tramos: {"sustantivo": len(tramos)},
            analysis_css=lambda: "/* css */",
        )
        self.main = MainPresenter(
            self.editor, self.view, self.state, self.settings, self.jobs, self.scheduler,
            request_format=lambda: self.style.request_format(),
            panels_up_to_date=lambda: self.analysis.panels_up_to_date(),
            furiganize=lambda html: html.replace("日", "<ruby>日<rt>ひ</rt></ruby>"),
            ime_furigana=lambda text, kana: f"<ruby>{text}<rt>{kana}</rt></ruby>" if kana else None,
            candidate_readings=lambda base, current=None: ["から", "つら"],
        )
        self.style = StylePresenter(self.editor, self.view, self.state, self.main.mark_modified)
        from furiganar.presenters import ImagePresenter

        self.codec = FakeCodec()
        self.image = ImagePresenter(self.editor, self.view, self.codec, self.jobs, self.style.request_format)
        from furiganar.presenters import TablePresenter

        self.table = TablePresenter(self.editor, self.view, self.style.request_format)
        from furiganar.presenters import TranslationPresenter

        self.panel = FakeTranslationPanel()
        self.translation = TranslationPresenter(
            self.editor, self.view, self.panel, self.jobs, lambda language, text: f"{language}:{text}"
        )

    def with_file(self, folder: Any, busy: set[str] | None = None) -> Setup:
        """Add `FilePresenter` wired as in `MainWindow.__init__`, with copies in `folder`."""
        from furiganar.presenters import FilePresenter
        from furiganar.services.autorecovery import AutoRecoveryService
        from furiganar.services.recent_files import RecentFilesService

        self.locks = FakeLocks(busy)
        self.copies = AutoRecoveryService(folder, self.locks, ident="estaventana")
        self.copies.acquire_lock()
        self.recent_files = RecentFilesService(self.settings)
        self.file = FilePresenter(
            self.editor, self.view, self.state, self.recent_files, self.copies, self.scheduler,
            apply_data=self.style.apply_data,
            on_document_change=lambda: (self.analysis.clear(), self.main.discard_furigana(), self.translation.clear()),
            after_load=lambda: (self.main.count(), self.analysis.on_document_loaded()),
            update_title=self.main.update_title,
            mark_modified=self.main.mark_modified,
        )
        return self
