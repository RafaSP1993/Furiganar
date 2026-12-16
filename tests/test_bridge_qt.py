"""The real `QWebChannel` bridge: `EditorView` with `editor.html`, hidden, without the window."""
import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

from qt_common import pause, wait_for, wait_until  # noqa: E402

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
    assert wait_for(lambda: _fire(view, "pruebas.pedir('enlace')"), senal=p.link_dialog_requested) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('abrir')"), senal=p.link_open_requested) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('imagen')"), senal=p.image_paste_requested) == ()
    assert wait_for(lambda: _fire(view, "pruebas.pedir('propImagen')"), senal=p.image_dialog_requested) == ()
    code = "pruebas.apuntar(0, 2, '')"
    (ident,) = wait_for(lambda: _fire(view, code), senal=p.furigana_requested)
    assert isinstance(ident, int) and ident >= 1
    assert wait_for(lambda done: p.call("textoPendiente", [ident], done)) == ({"texto": "日本", "kana": ""},)
    assert view.title() == "Furiganar"


def test_the_editor_page_never_navigates_or_opens_windows(view):
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    from furiganar.ui.editor_view import EDITOR_HTML_PATH_PATH

    def web_views():
        return sum(isinstance(w, QWebEngineView) for w in QApplication.allWidgets())

    url = view.url()
    views = web_views()
    _fire(view, "location.href = 'https://example.com/'")
    _fire(view, "window.open('https://example.com/')")
    _fire(view, "document.body.insertAdjacentHTML('beforeend', '<a id=salir href=\"https://example.com/\">x</a>');"
                " document.getElementById('salir').click()")
    wait_for(lambda done: view.bridge.call("htmlActual", (), done))
    assert view.url() == url and url.toLocalFile().endswith(EDITOR_HTML_PATH_PATH.name)
    assert web_views() == views
    assert _js(view, "typeof ponerContenido") == "function"
    # The blocked navigations started a load: the bridge must still answer once it has finished.
    pause(1000)
    assert view.bridge.is_ready and view.loaded
    assert wait_for(lambda done: view.bridge.call("htmlActual", (), done))[0] is not None


def test_ten_megabytes_of_images_cross_the_bridge_quickly(view):
    """Auto-recovery sends the whole document every 60 s: measure htmlActual with 10 MB of images."""
    import base64
    import os
    import time

    src = "data:image/jpeg;base64," + base64.b64encode(os.urandom(1_000_000)).decode()
    content = "".join(f'<div>日本語の文章</div><div class="imagen a-centro"><img class="w-50" src="{src}" alt=""></div>'
                      for _ in range(8)) + "<div>後</div>"
    wait_for(lambda done: view.bridge.call("ponerContenido", [content], done))
    start = time.perf_counter()
    (html,) = wait_for(lambda done: view.bridge.call("htmlActual", (), done))
    seconds = time.perf_counter() - start
    print(f"\nhtmlActual con {len(html) / 1e6:.1f} MB de imágenes: {seconds * 1000:.0f} ms")
    assert html == content
    assert seconds < 1.0
    (stats,) = wait_for(lambda done: view.bridge.call("datosEstadisticas", (), done))
    assert "<img" not in stats["documento"]


def test_the_table_functions_and_the_menu_state_cross_the_bridge(view):
    def call(name, *args):
        return wait_for(lambda done: view.bridge.call(name, list(args), done))[0]

    call("ponerContenido", "<div>前</div>")
    assert call("estadoMenu")["tabla"] is False
    assert call("editarTabla", "fila-despues") == "sin-tabla"
    _js(view, "pruebas.ponerCursor(1)")
    assert call("insertarTabla", 2, 3) == "ok"
    assert call("estadoMenu")["tabla"] is True
    assert call("insertarTabla", 2, 2) == "en-tabla"
    assert call("insertarSalto") == "en-tabla"
    assert call("editarTabla", "fila-despues") == "ok"
    assert _js(view, "JSON.stringify(pruebas.tablas())") == '[[["","",""],["","",""],["","",""]]]'
    assert call("editarTabla", "borrar-tabla") == "ok"
    assert call("estadoMenu")["tabla"] is False
    assert "<table>" not in call("htmlActual")
