"""Translation in the window (PySide6): menu, panel, language change and closing, with a fake model."""
import threading

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QTextCursor  # noqa: E402
from qt_common import html, js, menu, menu_texts, pause, set_html, wait_until  # noqa: E402

from furiganar import texts  # noqa: E402

pytestmark = pytest.mark.qt

DOCUMENT = "<div><ruby>犬<rt>いぬ</rt></ruby>。<br>猫。</div><div>鳥。</div>"


@pytest.fixture(scope="module")
def window(bot, saved_settings):
    v = qt.open_window()
    yield v
    v.dirty = False
    v.close()


@pytest.fixture
def translated(window, monkeypatch):
    """The window with ``DOCUMENT`` and a model that writes the language in front of each paragraph."""
    monkeypatch.setattr(window._translation, "_translate", lambda language, text: f"{language}:{text}")
    set_html(window, DOCUMENT)
    return window


def translate(v, code):
    next(action for action, language in v.translate_actions if language == code).trigger()


def finished(v):
    return lambda: bool(v._translation._sources) and not v._translation._running


def test_the_translate_menu_is_between_format_and_view(window):
    names = [a.text().replace("&", "") for a in window.menuBar().actions()]
    assert names[names.index("Formato") + 1] == "Traducir" and names[names.index("Traducir") + 1] == "Ver"
    assert menu_texts(menu(window, "Traducir")) == [
        "Traducir al inglés", "Traducir al español", "", "Panel de traducción",
    ]


def test_the_panel_starts_closed_and_opens_with_the_translation(translated):
    v = translated
    assert v.translation_panel.isHidden()
    before = html(v)
    translate(v, "es")
    wait_until(finished(v))
    assert not v.translation_panel.isHidden()
    assert v.translation_panel.text.toPlainText() == "es:犬。\n猫。\n鳥。".replace("\n鳥", "\nes:鳥")
    assert v.translation_panel.text.document().blockCount() == 2
    assert v.translation_panel.status_label.text() == "Al español: 2 de 2 párrafos"
    assert v.translation_panel.cancel_button.isHidden()
    assert html(v) == before and not v.dirty


def test_the_copy_button_and_ctrl_c_copy_the_translation(translated, bot):
    v = translated
    translate(v, "en")
    wait_until(finished(v))
    v.translation_panel.copy_button.click()
    assert QGuiApplication.clipboard().text() == "en:犬。\n猫。\nen:鳥。"
    v.translation_panel.text.moveCursor(QTextCursor.MoveOperation.Start)
    v.translation_panel.text.moveCursor(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    v.translation_panel.text.setFocus()
    bot.keyClick(v.translation_panel.text, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QGuiApplication.clipboard().text() == "en:犬。\n猫。"
    v.view.setFocus()


def test_typing_marks_the_translation_outdated_and_a_new_document_empties_it(translated):
    v = translated
    translate(v, "es")
    wait_until(finished(v))
    assert v.translation_panel.outdated_label.isHidden()
    js(v, "(document.execCommand('insertText', false, 'あ'), true)")
    wait_until(lambda: not v.translation_panel.outdated_label.isHidden())
    v.dirty = False
    set_html(v, "<div>別</div>")
    assert v.translation_panel.text.toPlainText() == ""
    assert v.translation_panel.outdated_label.isHidden()
    assert v.translation_panel.status_label.text() == texts.t("traduccion.vacia")


def test_cancel_stops_and_the_window_keeps_responding_while_it_translates(translated, monkeypatch):
    v = translated
    release, started = threading.Event(), threading.Event()

    def slow(_language, _text):
        started.set()
        release.wait(10)
        return "tarde"

    monkeypatch.setattr(v._translation, "_translate", slow)
    try:
        translate(v, "es")
        wait_until(started.is_set)
        assert js(v, "1 + 1") == 2
        assert not v.translation_panel.cancel_button.isHidden()
        v.translation_panel.cancel_button.click()
    finally:
        release.set()
    pause(200)
    assert v.translation_panel.text.toPlainText() == ""
    assert v.translation_panel.cancel_button.isHidden()


def test_changing_the_interface_language_keeps_the_translation(translated):
    v = translated
    translate(v, "es")
    wait_until(finished(v))
    before = v.translation_panel.text.toPlainText()
    try:
        for code, title, status in [
            ("en", "Translation", "To Spanish: 2 of 2 paragraphs"),
            ("ja", "翻訳", "スペイン語: 2段落中2段落"),
        ]:
            v.change_language(code)
            assert v.translation_panel.windowTitle() == title
            assert v.translation_panel.status_label.text() == status
            assert v.translation_panel.text.toPlainText() == before
    finally:
        v.change_language("es")


def test_the_menu_opens_the_panel_in_front_of_the_analysis_one(translated):
    v = translated
    v.analysis_panel.show()
    v.translation_panel.hide()
    try:
        v.action_translation.trigger()
        wait_until(lambda: not v.translation_panel.visibleRegion().isEmpty())
        v.action_translation.trigger()
        assert v.translation_panel.isHidden()
    finally:
        v.analysis_panel.hide()


def test_focus_mode_hides_the_panel_and_brings_it_back(translated):
    v = translated
    translate(v, "es")
    wait_until(finished(v))
    v.action_focus.setChecked(True)
    pause()
    assert v.translation_panel.isHidden()
    v.action_focus.setChecked(False)
    pause()
    assert not v.translation_panel.isHidden()
