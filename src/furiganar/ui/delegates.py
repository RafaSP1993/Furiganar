"""Delegates: the window names that the menus and the Qt tests call."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import texts
from ..presenters.texts import count_text
from . import actions, appearance, help, translations

if TYPE_CHECKING:
    from ..presenters import (
        AnalysisPresenter,
        DocumentState,
        FilePresenter,
        ImagePresenter,
        MainPresenter,
        StylePresenter,
        TablePresenter,
        TranslationPresenter,
    )
    from ..services.autorecovery import AutoRecoveryService
    from .adapters import EditorAdapter
    from .editor_view import EditorView


def _state_property(name: str) -> property:
    """A ``DocumentState`` field exposed under the window's established name."""
    return property(
        lambda self: getattr(self._state, name),
        lambda self, value: setattr(self._state, name, value),
    )


class Delegates:
    """``MainWindow`` mixin: only delegations, no state of its own (the window sets attributes)."""

    _state: "DocumentState"
    _main: "MainPresenter"
    _style: "StylePresenter"
    _image: "ImagePresenter"
    _table: "TablePresenter"
    _translation: "TranslationPresenter"
    _analysis: "AnalysisPresenter"
    _file: "FilePresenter"
    _copies: "AutoRecoveryService"
    _editor: "EditorAdapter"
    view: "EditorView"
    theme: str
    find_bar: Any
    font_combo: Any
    size_combo: Any
    action_auto: Any

    path = _state_property("path")
    dirty = _state_property("dirty")
    data = _state_property("data")
    current_highlight = _state_property("current_highlight")
    current_color = _state_property("current_color")
    _characters = _state_property("characters")

    @property
    def zoom(self) -> float:
        return self._main.zoom

    @zoom.setter
    def zoom(self, value: float) -> None:
        self._main.zoom = value

    @property
    def recovery_id(self) -> str:
        return self._copies.ident

    @property
    def analysis_count(self) -> dict[str, int] | None:
        return self._analysis.analysis_count

    @analysis_count.setter
    def analysis_count(self, value: dict[str, int] | None) -> None:
        self._analysis.analysis_count = value

    @property
    def _loaded(self) -> bool:
        return self.view.loaded

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self._apply_theme()

    def _apply_theme(self) -> None:
        appearance.apply_theme(self)

    def _concentration_mode(self, active: bool) -> None:
        appearance.concentration_mode(self, active)

    def show_shortcuts(self) -> None:
        help.show_shortcuts(self)

    def show_about(self) -> None:
        help.show_about(self)

    def show_find(self, with_replace: bool) -> None:
        """Show the search bar with the selected text (if any)."""
        self._editor.selected_text(
            lambda info: self.find_bar.show_bar(with_replace, (info or {}).get("texto", ""))
        )

    def _context_menu(self, pos) -> None:
        actions.show_context_menu(self, pos)

    def _fill_style_combo(self) -> None:
        actions.fill_style_combo(self)

    def _fill_recent(self) -> None:
        actions.fill_recent(self)

    def _highlight_by_id(self, ident: str) -> dict | None:
        return next((row for row in self.data["resaltados"] if row["id"] == ident), None)

    def _set_count(self, total: int, selected: int | None = None) -> None:
        self.set_count(count_text(total, selected))

    def _connect_notices(self) -> None:
        """Editor notices as bridge signals go to ``MainPresenter``."""
        bridge, main = self.view.bridge, self._main
        bridge.document_changed.connect(main.on_document_changed)
        bridge.document_changed.connect(self._translation.on_document_changed)
        bridge.furigana_requested.connect(main.on_furigana_requested)
        bridge.reading_requested.connect(main.on_read_requested)
        bridge.selection_moved.connect(main.on_selection_moved)
        bridge.pages_changed.connect(main.update_page)
        bridge.marks_requested.connect(main.on_marks_requested)
        # The dialog and the browser open outside the bridge call, as with F2.
        bridge.link_dialog_requested.connect(lambda: main.schedule(0, self._style.edit_link))
        bridge.link_open_requested.connect(lambda: main.schedule(0, self._style.open_link))
        bridge.image_paste_requested.connect(lambda: main.schedule(0, self._image.paste_from_clipboard))
        bridge.image_dialog_requested.connect(lambda: main.schedule(0, self._image.edit_image))

    def _update_title(self) -> None:
        self._main.update_title()

    def _mark_modified(self) -> None:
        self._main.mark_modified()

    def _count(self) -> None:
        self._main.count()

    def show_statistics(self) -> None:
        self._main.show_statistics()

    def _apply_auto(self) -> None:
        self._main.set_furigana_on_type(self.action_auto.isChecked())

    def _apply_view(self) -> None:
        self._main.apply_view()

    def _apply_page(self) -> None:
        self._main.apply_page()

    def go_to_page(self) -> None:
        self._main.go_to_page()

    def _apply_marks(self, visible: bool) -> None:
        self._main.apply_marks(visible)

    def change_zoom(self, step: int) -> None:
        self._main.change_zoom(step)

    def _apply_zoom(self) -> None:
        self._main.apply_zoom()

    def add_furigana(self) -> None:
        self._main.add_furigana()

    def edit_reading(self) -> None:
        self._main.edit_reading()

    def edit_link(self) -> None:
        self._style.edit_link()

    def remove_link(self) -> None:
        self._style.remove_link()

    def insert_image(self) -> None:
        self._image.insert_from_file()

    def edit_image(self) -> None:
        self._image.edit_image()

    def insert_table(self) -> None:
        self._table.insert_table()

    def edit_table(self, action: str) -> None:
        self._table.edit_table(action)

    def manual_furigana(self) -> None:
        self._main.manual_furigana()

    def remove_furigana(self) -> None:
        self._main.remove_furigana()

    def apply_format(self, key: str) -> None:
        self._style.apply_format(key)

    def clear_format(self) -> None:
        self._style.remove_format()

    def align(self, value: str) -> None:
        self._style.align(value)

    def indent(self, step: int) -> None:
        self._style.indent(step)

    def toggle_first_line(self) -> None:
        self._style.toggle_first_line()

    def set_line_spacing(self, value: str) -> None:
        self._style.set_line_spacing(value)

    def set_list(self, value: str) -> None:
        self._style.set_list(value)

    def toggle_bullets(self) -> None:
        self._style.toggle_bullets()

    def toggle_numbering(self) -> None:
        self._style.toggle_numbering()

    def set_border(self, value: str) -> None:
        self._style.set_border(value)

    def set_shading(self, ident: str) -> None:
        self._style.set_shading(ident)

    def highlight(self, ident: str) -> None:
        self._style.highlight(ident)

    def set_text_color(self, ident: str) -> None:
        self._style.color_text(ident)

    def set_spacing(self, em: float) -> None:
        self._style.set_spacing(em)

    def set_font_selection(self) -> None:
        self._style.set_font(self.font_combo.currentFont().family())

    def set_size_selection(self) -> None:
        self._style.set_size(self.size_combo.currentText())

    def _request_format(self) -> None:
        self._style.request_format()

    def set_paragraph_style(self, ident: str) -> None:
        self._style.apply_style(ident)

    def update_style_from_selection(self) -> None:
        self._style.update_style_from_selection()

    def edit_styles(self) -> None:
        self._style.edit_styles()

    def edit_highlights(self) -> None:
        self._style.edit_highlights()

    def edit_colors(self) -> None:
        self._style.edit_colors()

    def _change_table(self, key: str, rows: list[dict]) -> None:
        self._style.change_table(key, rows)

    def _apply_data(self) -> None:
        self._style.apply_data()

    def convert_chars(self, character_type: str) -> None:
        self._style.convert_characters(character_type)

    def set_tcy(self) -> None:
        self._style.horizontal_digits()

    def insert_symbol(self, opening: str, closing: str = "") -> None:
        self._style.insert_symbol(opening, closing)

    def insert_page_break(self) -> None:
        self._style.insert_page_break()

    def set_furigana_size(self, percent: int) -> None:
        self._style.set_furigana_size(percent)

    def edit_page_numbers(self) -> None:
        self._style.edit_numbering()

    def _prepare_analysis(self) -> None:
        self._analysis.prepare()

    def analyze_grammar(self) -> None:
        self._analysis.analyze()

    def clear_analysis(self) -> None:
        self._analysis.clear()

    def _analysis_categories(self, visible: list[str]) -> None:
        self._analysis.categories_changed(visible)

    def _on_analysis_mode(self, mode: str) -> None:
        self._analysis.mode_changed(mode)

    def _on_endings(self, include: bool) -> None:
        self._analysis.endings_changed(include)

    def update_outline(self) -> None:
        self._analysis.update_outline()

    def go_to_heading(self, line: int, text: str) -> None:
        self._analysis.go_to_heading(line, text)

    def _update_panels(self) -> None:
        self._analysis.update_panels()

    def translate_to(self, language: str) -> None:
        self._translation.translate(language)

    def cancel_translation(self) -> None:
        self._translation.cancel()

    def copy_translation(self) -> None:
        self._translation.copy()

    def new(self) -> None:
        self._file.new()

    def open(self) -> None:
        self._file.open()

    def _open_path(self, path: Path) -> bool:
        return self._file.open_path(path)

    def open_recent(self, path: str) -> None:
        self._file.open_recent(path)

    def _recent_items(self) -> list[str]:
        return self._file.recent_items()

    def import_text(self) -> None:
        self._file.import_text()

    def _import_path(self, path: Path) -> None:
        self._file.import_path(path)

    def _set_content(self, html: str, path: Path | None, data: dict | None = None) -> None:
        self._file.set_content(html, path, data)

    def save(self, then=None) -> None:
        self._file.save(then)

    def save_as(self, then=None) -> None:
        self._file.save_as(then)

    def _write(self, path: Path, then) -> None:
        self._file.write(path, then)

    def export_html(self) -> None:
        self._file.export_html()

    def export_text(self) -> None:
        self._file.export_text()

    def export_pdf(self) -> None:
        self._file.export_pdf()

    def _export_pdf_to(self, path: Path) -> None:
        self._file.export_pdf_to(path)

    def _pdf_finished(self, path: str, ok: bool) -> None:
        self._file.pdf_finished(path, ok)

    def _autosave(self) -> None:
        self._file.autosave()

    def _is_window_open(self, ident: str) -> bool:
        return self._file.is_window_open(ident)

    def change_language(self, code: str) -> None:
        """View → Language: switch language immediately and remember it (QSettings), without restarting."""
        if code != texts.language():
            translations.change_language(self.settings, code)
            self.retranslate()
        for action, language in self.language_actions:
            action.setChecked(language == code)

    def retranslate(self) -> None:
        """Reapply every window text in the current language (in the view)."""
        self.analysis_panel.retranslate()
        self.translation_panel.retranslate()
        self.navigation_panel.retranslate()
        self.find_bar.retranslate()
        self.labels.retranslate()
        self.fill_highlight_menu()
        self.fill_color_menu()
        self.allow_page_mode(self.action_page.isEnabled())
        self._update_title()
        self._main.update_page()
        if self._loaded:
            self._count()
            self._editor.set_texts(texts.editor_texts())
