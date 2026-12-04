"""The real `QWebChannel` bridge: `EditorView` with `editor.html`, hidden, without the window."""
import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

from qt_common import wait_for, wait_until  # noqa: E402

pytestmark = pytest.mark.qt

BEFORE = []


@pytest.fixture(scope="module")
def view(bot):
    from PySide6.QtCore import Qt

    from furiganar.ui.editor_view import EditorView

    view = EditorView()
    view.bridge.call("htmlActual", (), BEFORE.append)
    view.bridge.call("aplicarTema", ("oscuro",))
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    view.resize(600, 400)
    view.show()
    view.load_editor()
    wait_until(lambda: view.loaded)
    yield view
    view.close()
    view.deleteLater()


def _js(v, code):
    """Evaluate code in the page via `runJavaScript` and return the result."""
    return wait_for(lambda done: v.page().runJavaScript(code, 0, done))[0]


def _fire(v, code):
    """Run code in the page without waiting."""
    v.page().runJavaScript(code)


def test_query_requested_before_connect_is_answered_on_connect_and_reply_less_command_is_skipped(view):
    wait_until(lambda: len(BEFORE) > 0)
    assert len(BEFORE) == 1 and isinstance(BEFORE[0], str)
    assert _js(view, "document.documentElement.classList.contains('tema-oscuro')") is False


def test_bridge_sends_a_command_to_the_editor_and_answers_a_query(view):
    put = wait_for(lambda done: view.bridge.call("ponerContenido", ["<div>日本<b>語</b></div>"], done))
    assert put == (None,)
    assert wait_for(lambda done: view.bridge.call("htmlActual", (), done)) == ("<div>日本<b>語</b></div>",)
    state = wait_for(lambda done: view.bridge.call("estadoYUsos", (), done))[0]
    assert set(state) == {"estado", "usos"}
    view.bridge.call("aplicarTema", ["sepia"])
    wait_until(lambda: _js(view, "document.documentElement.classList.contains('tema-sepia')") is True)


def test_editor_notices_arrive_as_bridge_signals_and_the_title_does_not_change(view):
    p = view.bridge
    assert wait_for(lambda: _fire(view, "pruebas.avisarCambio()"), senal=p.document_changed) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('sel')"), senal=p.selection_moved) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('pag')"), senal=p.pages_changed) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('marcas')"), senal=p.marks_requested) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('f2')"), senal=p.reading_requested) == ()
    code = "pruebas.apuntar(0, 2, '')"
    (ident,) = wait_for(lambda: _fire(view, code), senal=p.furigana_requested)
    assert isinstance(ident, int) and ident >= 1
    assert wait_for(lambda done: p.call("textoPendiente", [ident], done)) == ({"texto": "日本", "kana": ""},)
    assert view.title() == "Furiganar"
