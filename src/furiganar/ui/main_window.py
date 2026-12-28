"""Main window: it builds the editor, the menus, the bars, the panels and the presenters."""

from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMainWindow, QMessageBox

from .. import recovery, texts
from ..presenters import (
    PANEL_LIMIT,  # noqa: F401
    WAIT_LIMIT,  # noqa: F401
    ZOOM_MAX,  # noqa: F401
    ZOOM_MIN,  # noqa: F401
    ZOOM_STEP,  # noqa: F401
    AnalysisPresenter,
    DocumentState,
    FilePresenter,
    FormatState,
    ImagePresenter,
    MainPresenter,
    StylePresenter,
    TablePresenter,
    TranslationPresenter,
)
from ..schemas import BULLETS, NUMBERINGS
from ..services.autorecovery import AutoRecoveryService
from ..services.recent_files import RecentFilesService
from ..translation import TranslatorProvider
from . import actions, message_boxes, panels, reading_menu, translations
from .actions import FORMATS
from .adapters import EditorAdapter, QtSettings
from .delegates import Delegates
from .dialogs import (
    HighlightsDialog,
    ImageDialog,
    LinkDialog,
    NumberingDialog,
    ReadingDialog,
    StylesDialog,
    TableDialog,
    TextColorsDialog,
)
from .editor_view import EditorView
from .find_bar import FindBar
from .images import QtImageCodec
from .jobs import Jobs
from .lock import QtLock

AUTOSAVE_MS = 60_000
PANELS_PAUSE_MS = 600


class MainWindow(QMainWindow, Delegates):
    """The window of a document. It is the view of all the presenters."""

    def __init__(self, recovery_folder: Path | None = None) -> None:
        """Build the window. Without ``recovery_folder``, the recovery copies go to the app data folder."""
        super().__init__()
        self.labels = translations.Labels()
        self._state = DocumentState()
        self._jobs = Jobs(self)
        self._wait_active = False

        self.view = EditorView(self)
        self._editor = EditorAdapter(self.view.bridge.call)
        self.view.load_editor()
        self.view.menu_requested.connect(self._context_menu)
        self.view.page().pdfPrintingFinished.connect(self._pdf_finished)
        self.setCentralWidget(self.view)

        self.find_bar = FindBar(self, self._editor)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.find_bar)

        self.settings = QSettings("Furiganar", "Furiganar")
        initial_zoom = float(self.settings.value("vista/zoom", 1.0))
        self.theme = str(self.settings.value("vista/tema", "sistema"))
        self.view.editor_ready.connect(self._on_editor_loaded)
        geometry = self.settings.value("ventana/geometria")
        if geometry is None or not self.restoreGeometry(geometry):
            self.resize(900, 650)
        self._previous_geometry: bytes | None = None

        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        copies_folder = Path(recovery_folder or Path(folder) / recovery.RECOVERY_DIR)
        self._copies = AutoRecoveryService(copies_folder, QtLock)
        self._copies.acquire_lock()
        self._copy_timer = self._timer(AUTOSAVE_MS, self._autosave, repeat=True)
        self._copy_timer.start()
        self._panels_timer = self._timer(PANELS_PAUSE_MS, self._update_panels)
        self._count_timer = self._timer(300, self._count)

        editor, settings = self._editor, QtSettings(self.settings)
        schedule = QTimer.singleShot
        self._analysis = AnalysisPresenter(editor, self, self._state, settings, self._jobs, schedule)
        self._main = MainPresenter(
            editor, self, self._state, settings, self._jobs,
            schedule, zoom=initial_zoom,
            request_format=lambda: self._style.request_format(),
            panels_up_to_date=lambda: self._analysis.panels_up_to_date(),
        )
        self._style = StylePresenter(editor, self, self._state, self._main.mark_modified)
        self._image = ImagePresenter(editor, self, QtImageCodec(), self._jobs, lambda: self._style.request_format())
        self._table = TablePresenter(editor, self, lambda: self._style.request_format())
        self._file = FilePresenter(
            editor, self, self._state, RecentFilesService(settings), self._copies, schedule,
            apply_data=self._apply_data, on_document_change=self._on_document_change,
            after_load=self._after_load, update_title=self._update_title,
            mark_modified=self._mark_modified,
        )

        panels.build_analysis_panel(self)
        panels.build_translation_panel(self)
        panels.build_navigation_panel(self)
        translate = TranslatorProvider().translate
        self._translation = TranslationPresenter(editor, self, self.translation_panel, self._jobs, translate)
        self._connect_notices()
        actions.build_menus(self)
        actions.build_toolbar(self)
        actions.build_paragraph_toolbar(self)
        actions.build_status_bar(self)
        actions.register_shortcuts(self, self.menuBar())
        QApplication.styleHints().colorSchemeChanged.connect(
            lambda _outline: self.theme == "sistema" and self._apply_theme()
        )
        self._apply_theme()
        self._update_title()

    def _timer(self, ms: int, on_timeout, repeat: bool = False) -> QTimer:
        timer = QTimer(self)
        if not repeat:
            timer.setSingleShot(True)
        timer.setInterval(ms)
        timer.timeout.connect(on_timeout)
        return timer

    def _on_editor_loaded(self) -> None:
        self._editor.set_texts(texts.editor_texts())
        self._apply_view()
        self._apply_auto()
        self._apply_theme()
        self._apply_data()
        self._main.prepare_editor()
        self._apply_page()
        self._apply_marks(self.action_marks.isChecked())
        self._count()
        self._request_format()
        self._prepare_analysis()
        if panels.is_open(self.navigation_panel):
            self.update_outline()
        self._file.on_editor_loaded()

    def closeEvent(self, event) -> None:
        if self.dirty:
            event.ignore()
            self._file.confirm_discard(self._close_now)
            return
        self.settings.setValue("ventana/geometria", self._previous_geometry or self.saveGeometry())
        self._copy_timer.stop()
        self._file.on_close()
        self._translation.cancel()
        self._jobs.wait_for_done()
        event.accept()

    def _close_now(self) -> None:
        self.dirty = False
        self.close()

    def _on_document_change(self) -> None:
        self.clear_analysis()
        self._main.discard_furigana()
        self._translation.clear()

    def _after_load(self) -> None:
        self._count()
        self._analysis.on_document_loaded()

    def focus_editor(self) -> None:
        self.view.setFocus()

    def editor_loaded(self) -> bool:
        return self._loaded

    def show_notice(self, text: str, ms: int = 4000) -> None:
        self.statusBar().showMessage(text, ms)

    def show_error(self, title: str, error: Exception) -> None:
        QMessageBox.warning(self, title, str(error))

    def is_vertical(self) -> bool:
        return self.action_vertical.isChecked()

    def page_mode_checked(self) -> bool:
        return self.action_page.isChecked()

    def page_mode_allowed(self) -> bool:
        return self.action_page.isEnabled()

    def enable_page_mode(self) -> None:
        self.action_page.setChecked(True)

    def allow_page_mode(self, allowed: bool) -> None:
        self.action_page.setEnabled(allowed)
        self.page_button.setToolTip(
            texts.t("pista.interruptor_pagina") if allowed else texts.t("pista.pagina_solo_horizontal")
        )

    def toggle_marks(self) -> None:
        self.action_marks.toggle()

    def set_qt_zoom(self, factor: float) -> None:
        self.view.setZoomFactor(factor)

    def set_title(self, title: str, saved: str) -> None:
        self.setWindowTitle(title)
        self.saved_label.setText(saved)

    def set_count(self, text: str) -> None:
        self.count_label.setText(text)

    def set_page(self, text: str | None) -> None:
        if text is not None:
            self.page_label.setText(text)
        self.page_label.setVisible(text is not None)

    def ask_page(self, total: int, current: int) -> int | None:
        title = texts.t("dialogo.go_to_page.titulo")
        message = texts.t("dialogo.go_to_page.texto", total=texts.format_number(total))
        number, accepted = QInputDialog.getInt(self, title, message, current, 1, total)
        self.view.setFocus()
        return number if accepted else None

    def display_statistics(self, table: str) -> None:
        message_boxes.show_text(self, texts.t("dialogo.statistics.titulo"), table)

    def start_wait(self, message: str) -> None:
        if not self._wait_active:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            self._wait_active = True
        self.statusBar().showMessage(message)

    def end_wait(self, was_waiting: bool) -> None:
        if was_waiting and self._wait_active:
            QApplication.restoreOverrideCursor()
            self._wait_active = False
            self.statusBar().clearMessage()

    def restart_count(self) -> None:
        self._count_timer.start()

    def restart_panels(self) -> None:
        self._panels_timer.start()

    def choose_reading(self, readings: list[str], current: str, box: dict[str, float]) -> str | None:
        return reading_menu.choose_reading(self, readings, current, box)

    def ask_reading(self, title: str, word: str, candidates: list[str]) -> str | None:
        dialog = ReadingDialog(self, title, word, candidates)
        return dialog.reading() if dialog.exec() else None

    def fill_highlight_menu(self) -> None:
        actions.fill_highlight_menu(self)

    def fill_color_menu(self) -> None:
        actions.fill_color_menu(self)

    def refresh_data(self) -> None:
        self.fill_highlight_menu()
        self.fill_color_menu()
        self._fill_style_combo()
        for action, percent in self.furigana_actions:
            action.setChecked(percent == self.data.get("furigana"))

    def show_format(self, state: FormatState) -> None:
        """Show the selection format in the menus and toolbars."""
        for action, key in zip(self.format_actions, FORMATS, strict=True):
            action.setChecked(state.is_marked(key))
        self.action_tcy.setChecked(state.tcy)
        for action, value in self.spacing_actions:
            action.setChecked(state.has_spacing(value))
        family = state.font
        if family and family != self.font_combo.currentFont().family():
            self.font_combo.blockSignals(True)
            self.font_combo.setCurrentFont(QFont(family))
            self.font_combo.blockSignals(False)
        text = state.size
        if text != self.size_combo.currentText():
            self.size_combo.blockSignals(True)
            self.size_combo.setCurrentText(text)
            self.size_combo.blockSignals(False)
        for action, value in self.alignment_actions:
            action.setChecked(state.alignment == value)
        self.action_first_line.setChecked(state.first_line)
        for action, suffix in self.line_spacing_actions:
            action.setChecked(state.line_spacing == suffix)
        for action, value in self.list_actions:
            action.setChecked(state.list_kind == value)
        self.action_bullets.setChecked(state.list_kind in BULLETS)
        self.action_numbering.setChecked(state.list_kind in NUMBERINGS)
        for action, value in self.border_actions:
            action.setChecked(state.border == value)
        for action, ident in self.shading_actions:
            action.setChecked(state.shading == ident)
        row = self.style_combo.findData(state.style)
        if row != self.style_combo.currentIndex():
            self.style_combo.blockSignals(True)
            self.style_combo.setCurrentIndex(row)
            self.style_combo.blockSignals(False)

    def ask_styles(self, styles: list[dict], base: dict, uses: dict) -> list[dict] | None:
        dialog = StylesDialog(self, styles, base, uses)
        return dialog.result() if dialog.exec() else None

    def ask_highlights(self, rows: list[dict], uses: dict | None) -> list[dict] | None:
        dialog = HighlightsDialog(self, rows, uses)
        return dialog.result() if dialog.exec() else None

    def ask_colors(self, rows: list[dict], uses: dict | None) -> list[dict] | None:
        dialog = TextColorsDialog(self, rows, uses)
        return dialog.result() if dialog.exec() else None

    def ask_link(self, text: str, address: str, text_editable: bool) -> tuple[str, str] | None:
        dialog = LinkDialog(self, text, address, text_editable)
        return dialog.link() if dialog.exec() else None

    def open_link(self, address: str) -> None:
        QDesktopServices.openUrl(QUrl(address))

    def ask_image_file(self) -> str | None:
        title, filter_text = texts.t("dialogo.imagen.abrir"), texts.t("archivo.filtro_imagenes")
        return QFileDialog.getOpenFileName(self, title, "", filter_text)[0] or None

    def ask_image(self, width: str, alignment: str, alt: str) -> tuple[str, str, str] | None:
        dialog = ImageDialog(self, width, alignment, alt, self.is_vertical())
        return dialog.image() if dialog.exec() else None

    def ask_table(self) -> tuple[int, int] | None:
        dialog = TableDialog(self)
        return dialog.table() if dialog.exec() else None

    def ask_numbering(self, numbering: dict) -> dict | None:
        dialog = NumberingDialog(self, numbering)
        accepted = dialog.exec()
        self.view.setFocus()
        return dialog.numbering() if accepted else None

    def analysis_enabled(self) -> bool:
        return self.analysis_panel.widget().isEnabled()

    def analysis_open(self) -> bool:
        return panels.is_open(self.analysis_panel)

    def navigation_open(self) -> bool:
        return panels.is_open(self.navigation_panel)

    def analysis_mode(self) -> str:
        return self.analysis_panel.mode()

    def visible_categories(self) -> list[str]:
        return self.analysis_panel.visible_categories()

    def endings(self) -> bool:
        return self.analysis_panel.endings()

    def set_analysis_count(self, count: dict[str, int] | None) -> None:
        self.analysis_panel.set_count(count)

    def disable_analysis(self, reason: str) -> None:
        self.analysis_panel.disable(reason)

    def set_outline(self, headings: list) -> None:
        self.navigation_panel.set_headings(headings)

    def ask_open_path(self, title: str, filter_text: str) -> str | None:
        return QFileDialog.getOpenFileName(self, title, "", filter_text)[0] or None

    def ask_save_path(self, title: str, proposal: str, filter_text: str) -> str | None:
        return QFileDialog.getSaveFileName(self, title, proposal, filter_text)[0] or None

    def ask_save_changes(self) -> str | None:
        return message_boxes.ask_save_changes(self)

    def ask_recovery(self, name: str, date: str) -> str | None:
        return message_boxes.ask_recovery(self, name, date)

    def show_warning(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def prepare_pdf(self) -> None:
        self.view.page().setBackgroundColor(QColor("white"))
        self.view.setZoomFactor(1.0)

    def print_pdf(self, path: str) -> None:
        page_layout = message_boxes.pdf_page()
        self.view.page().printToPdf(path, page_layout)

    def restore_after_pdf(self) -> None:
        self._apply_theme()
        self._apply_zoom()
