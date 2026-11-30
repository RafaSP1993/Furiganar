"""El puente `QWebChannel` de verdad (6i.3, ADR-22): `EditorView` con `editor.html`, oculto, sin la ventana.

Comprueba lo que no se puede ver sin Qt (`test_puente_editor.py` prueba el adaptador y las listas de funciones):
- una consulta pedida antes de que el editor conecte espera y se contesta al conectar; un comando sin respuesta
  pedido antes se omite (como `js()` antes de cargar);
- un comando llega al editor y una consulta vuelve con lo que devuelve la función (también un objeto);
- los avisos del editor llegan como señales del puente, con su tipo, y el título de la página ya no cambia.

Marcador `qt` (pytest-qt): entra en `pytest -m "not lento"`; tarda unos segundos.
"""
import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

from qt_comun import esperar, esperar_hasta  # noqa: E402

pytestmark = pytest.mark.qt

ANTES = []  # lo que contestó la consulta pedida antes de conectar


@pytest.fixture(scope="module")
def vista(bot):
    from PySide6.QtCore import Qt

    from furiedit.ui.editor_view import EditorView

    v = EditorView()
    v.puente.llamar("htmlActual", (), ANTES.append)  # antes de cargar: espera su turno
    v.puente.llamar("aplicarTema", ("oscuro",))  # sin respuesta y antes de cargar: se omite
    v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    v.resize(600, 400)
    v.show()
    v.cargar_editor()
    esperar_hasta(lambda: v.cargado)
    yield v
    v.close()
    v.deleteLater()


def _js(v, codigo):
    """Evalúa en la página por `runJavaScript` (solo la prueba, para mirar) y devuelve el resultado."""
    return esperar(lambda fin: v.page().runJavaScript(codigo, 0, fin))[0]


def _lanzar(v, codigo):
    """Ejecuta en la página sin esperar (la prueba provoca así un aviso del editor)."""
    v.page().runJavaScript(codigo)


def test_una_consulta_de_antes_de_conectar_se_contesta_al_conectar_y_un_comando_sin_respuesta_se_omite(vista):
    esperar_hasta(lambda: len(ANTES) > 0)  # waitUntil solo admite True, False o None
    assert len(ANTES) == 1 and isinstance(ANTES[0], str)  # el HTML del editor recién cargado
    assert _js(vista, "document.documentElement.classList.contains('tema-oscuro')") is False


def test_el_puente_manda_un_comando_al_editor_y_contesta_una_consulta(vista):
    puesto = esperar(lambda fin: vista.puente.llamar("ponerContenido", ["<div>日本<b>語</b></div>"], fin))
    assert puesto == (None,)
    assert esperar(lambda fin: vista.puente.llamar("htmlActual", (), fin)) == ("<div>日本<b>語</b></div>",)
    estado = esperar(lambda fin: vista.puente.llamar("estadoYUsos", (), fin))[0]
    assert set(estado) == {"estado", "usos"}
    vista.puente.llamar("aplicarTema", ["sepia"])
    esperar_hasta(lambda: _js(vista, "document.documentElement.classList.contains('tema-sepia')") is True)


def test_los_avisos_del_editor_llegan_como_senales_del_puente_y_el_titulo_no_cambia(vista):
    p = vista.puente
    assert esperar(lambda: _lanzar(vista, "avisarCambio()"), senal=p.documento_cambiado) == ()
    assert esperar(lambda: _lanzar(vista, "pedir('sel')"), senal=p.seleccion_movida) == ()
    assert esperar(lambda: _lanzar(vista, "pedir('pag')"), senal=p.paginas_cambiadas) == ()
    assert esperar(lambda: _lanzar(vista, "pedir('marcas')"), senal=p.marcas_pedidas) == ()
    assert esperar(lambda: _lanzar(vista, "pedir('f2')"), senal=p.lectura_pedida) == ()
    codigo = ("(() => { const r = document.createRange(); r.selectNodeContents(editor.firstChild.firstChild);"
              " apuntarRango(r, r.toString(), ''); })()")
    (ident,) = esperar(lambda: _lanzar(vista, codigo), senal=p.furigana_pedido)
    assert isinstance(ident, int) and ident >= 1
    assert esperar(lambda fin: p.llamar("textoPendiente", [ident], fin)) == ({"texto": "日本", "kana": ""},)
    assert vista.title() == "FuriEdit"  # el título de editor.html: los avisos ya no van por él
