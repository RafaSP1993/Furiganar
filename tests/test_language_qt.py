"""Real-time UI language switching in the actual window."""
import json

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from qt_common import html, js, menu, menu_texts, pause  # noqa: E402

from furiganar import texts  # noqa: E402
from furiganar.presenters.texts import count_text  # noqa: E402

pytestmark = pytest.mark.qt

DOCUMENTO = "<div>今日は<ruby>天気<rt>てんき</rt></ruby>がいい。</div><div>二行目</div>"


@pytest.fixture(scope="module")
def window(saved_settings):
    v = qt.open_window()
    yield v
    from furiganar.ui import translations

    texts.set_language(texts.DEFAULT_LANGUAGE)
    translations.install_qt_translation("en")
    v.dirty = False
    v.close()


def _choose_language(v, code):
    """Trigger the menu action for one language code."""
    action = next(a for a, lang in v.language_actions if lang == code)
    action.trigger()
    pause(200)


def _write(v, text):
    """Insert real text, recording an undo step."""
    js(v, f"(document.execCommand('insertText', false, {json.dumps(text)}), true)")


def _page_break_label(v):
    """Return the computed `--texto-salto` CSS variable."""
    return js(v, "getComputedStyle(document.documentElement).getPropertyValue('--texto-salto')")


def test_switching_language_updates_ui_immediately_without_losing_document(window, saved_settings):
    v = window
    qt.set_html(v, DOCUMENTO)
    js(v, "pruebas.cursorEnLinea(1, true)")
    _write(v, "です")
    pause(400)
    v.dirty = False
    v._update_title()
    before, cursor = html(v), js(v, "pruebas.cursor()")
    assert "二行目です" in before

    for code, file_label, view_label, find_label in [
        ("en", "File", "View", "Find"),
        ("ja", "ファイル(F)", "表示(V)", "検索"),
        ("es", "Archivo", "Ver", "Buscar"),
    ]:
        _choose_language(v, code)
        assert texts.language() == code
        assert saved_settings.value("interfaz/idioma") == code
        names = [a.text().replace("&", "") for a in v.menuBar().actions()]
        assert names[0] == file_label and view_label in names, names
        languages = next(m for m in (a.menu() for a in menu(v, view_label).actions()) if m and len(m.actions()) == 3)
        assert menu_texts(languages) == ["Español", "English", "日本語"]
        assert [a.isChecked() for a in languages.actions()] == [c == code for c in texts.LANGUAGES]
        assert v.find_bar.search_input.placeholderText() == find_label
        assert v.analysis_panel.windowTitle() == texts.t("panel.analisis")
        assert v.action_analysis.text() == texts.t("accion.analisis")
        assert v.format_toolbar.windowTitle() == texts.t("barra.formato")
        assert v.saved_label.text() == ""
        qt.wait_until(lambda: v.count_label.text() == count_text(v._characters))
        assert texts.t("editor.saltoDePagina") in _page_break_label(v)
        assert html(v) == before
        assert js(v, "pruebas.cursor()") == cursor
        assert v.dirty is False

    assert js(v, "pruebas.deshacer()") is True
    assert "二行目です" not in html(v)


def test_new_document_uses_ui_language_default_names_and_open_document_keeps_its_own(window):
    v = window
    v.dirty = False
    _choose_language(v, "en")
    v.new()
    pause(200)
    assert [e["nombre"] for e in v.data["estilos"][:3]] == ["Normal", "Heading 1", "Heading 2"]
    assert v.data["resaltados"][0]["nombre"] == "Yellow"
    _choose_language(v, "es")
    assert v.data["estilos"][1]["nombre"] == "Heading 1"
    v.dirty = False
    v.new()
    pause(200)
    assert v.data["estilos"][1]["nombre"] == "Título 1"
