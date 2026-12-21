"""The reading list of Edit Reading in the window (PySide6): its options, its position and what it changes."""
import re

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QInputMethodEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from qt_common import html, js, pause, set_html, wait_until  # noqa: E402

from furiganar.ui.reading_menu import COLORS, GAP, ReadingMenu  # noqa: E402

pytestmark = pytest.mark.qt

DOCUMENT = "<div>私は<ruby>中田<rt>なかた</rt></ruby>です。</div>"
CHANGED = DOCUMENT.replace("なかた", "なかだ")


@pytest.fixture(scope="module")
def window(bot, saved_settings):
    v = qt.open_window(tamano=(560, 700))
    yield v
    v.dirty = False
    v.close()


@pytest.fixture
def word(window):
    """Load the document with the cursor next to its furigana word."""
    set_html(window, DOCUMENT)
    js(window, "pruebas.ponerCursor(2)")
    window.dirty = False
    return window


def open_list(v, act):
    """Press F2, run `act(menu)` on the open list, and wait for it to close."""
    seen = []

    def poll():
        menu = next((m for m in v.findChildren(ReadingMenu) if m.isVisible()), None)
        if menu is not None:
            timer.stop()
            seen.append(([(o.text(), o.isChecked()) for o in menu.options], v.view.mapFromGlobal(menu.pos())))
            act(menu)

    timer = QTimer()
    timer.timeout.connect(poll)
    timer.start(20)
    v.edit_reading()
    wait_until(lambda: bool(seen) and not any(m.isVisible() for m in v.findChildren(ReadingMenu)))
    pause()
    return seen[0]


def press(*keys):
    def act(menu):
        for key in keys:
            QTest.keyClick(menu.focusWidget(), key)

    return act


def compose(menu, preedit, text):
    """Type with the IME in the box: first the preedit, then the confirmed text."""
    QApplication.sendEvent(menu.box, QInputMethodEvent(preedit, []))
    confirmed = QInputMethodEvent("", [])
    confirmed.setCommitString(text)
    QApplication.sendEvent(menu.box, confirmed)


def test_the_list_has_the_readings_and_a_box_to_type_another(word):
    boxes = []

    def act(menu):
        boxes.append((menu.box.accessibleName(), menu.box.text()))
        press(Qt.Key.Key_Escape)(menu)

    options, _pos = open_list(word, act)
    assert options == [("なかた", True), ("なかだ", False), ("ちゅうでん", False)]
    assert boxes == [("Escribir otra lectura…", "")]


def test_a_number_key_applies_that_reading_in_one_undo_step(word):
    open_list(word, press(Qt.Key.Key_2))
    wait_until(lambda: html(word) == CHANGED)
    assert js(word, "pruebas.deshacer()") is True
    assert html(word) == DOCUMENT


def test_arrow_and_enter_apply_the_next_reading(word):
    open_list(word, press(Qt.Key.Key_Down, Qt.Key.Key_Return))
    wait_until(lambda: html(word) == CHANGED)


def test_clicking_a_reading_applies_it(word):
    open_list(word, lambda menu: QTest.mouseClick(menu.options[1], Qt.MouseButton.LeftButton))
    wait_until(lambda: html(word) == CHANGED)


@pytest.mark.parametrize("key", [Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_1])
def test_closing_the_list_or_choosing_the_current_reading_changes_nothing(word, key):
    open_list(word, press(key))
    assert html(word) == DOCUMENT
    assert not word.dirty
    assert js(word, "pruebas.cursor()") == 2


def test_a_reading_typed_in_the_list_with_the_ime_is_applied_in_one_undo_step(word):
    def act(menu):
        press(Qt.Key.Key_Up)(menu)
        assert menu.focusWidget() is menu.box
        compose(menu, "なかｔ", "ちゅうた")
        press(Qt.Key.Key_Return)(menu)

    open_list(word, act)
    wait_until(lambda: html(word) == DOCUMENT.replace("なかた", "ちゅうた"))
    assert js(word, "pruebas.deshacer()") is True
    assert html(word) == DOCUMENT


def test_the_enter_arrow_accepts_the_typed_reading(word):
    def act(menu):
        accept = menu.box.actions()[0]
        assert not accept.isVisible()
        compose(menu, "な", "なかだ")
        assert accept.isVisible()
        accept.trigger()

    open_list(word, act)
    wait_until(lambda: html(word) == CHANGED)


def test_numbers_and_enter_in_the_empty_box_do_not_choose_a_reading(word):
    def act(menu):
        press(Qt.Key.Key_Up, Qt.Key.Key_Return)(menu)
        assert menu.isVisible()
        press(Qt.Key.Key_2)(menu)
        assert menu.box.text() == "2"
        press(Qt.Key.Key_Escape)(menu)

    open_list(word, act)
    assert html(word) == DOCUMENT


def test_the_list_closes_when_its_window_loses_the_focus(word):
    open_list(word, lambda menu: QApplication.sendEvent(menu, QEvent(QEvent.Type.WindowDeactivate)))
    assert html(word) == DOCUMENT
    assert not word.dirty


@pytest.mark.parametrize("view", ["normal", "zoom", "vertical", "page", "page_zoom", "table"])
def test_the_reading_list_opens_next_to_the_word(word, view):
    v = word
    if view == "table":
        set_html(v, f"<table><tbody><tr><td><div>あ</div></td><td>{DOCUMENT}</td></tr></tbody></table>")
        js(v, "pruebas.cursorEnCelda(0, 0, 1)")
        js(v, "pruebas.ponerCursor(3)")
    v.action_vertical.setChecked(view == "vertical")
    if view.startswith("page"):
        v.enable_page_mode()
    if view.endswith("zoom"):
        for _ in range(5):
            v._main.change_zoom(1)
    pause(400)
    try:
        box = js(v, "(r => ({x: r.x, bottom: r.bottom}))(document.querySelector('#editor ruby').getBoundingClientRect())")
        _options, pos = open_list(v, press(Qt.Key.Key_Escape))
        zoom = v.view.zoomFactor()
        assert (pos - QPoint(round(box["x"] * zoom), round(box["bottom"] * zoom) + GAP)).manhattanLength() <= 2
    finally:
        v._main.change_zoom(0)
        v.action_vertical.setChecked(False)
        if view.startswith("page"):
            v.action_page.setChecked(False)
        pause()


@pytest.mark.parametrize("theme", COLORS)
def test_the_reading_list_uses_the_paper_and_ink_of_the_theme(window, theme):
    css = (qt.ROOT / "frontend/src/editor.css").read_text(encoding="utf-8")
    paper, ink, soft, *_rest = COLORS[theme]
    assert re.search(rf"--papel: {paper};\s*--tinta: {ink};\s*--tinta-ruby: {soft};", css)
    menu = ReadingMenu(window, ["なかた", "なかだ"], "なかた", theme)
    image = menu.grab().toImage()
    assert image.pixelColor(image.width() // 2, 4).name() == paper
    menu.deleteLater()
