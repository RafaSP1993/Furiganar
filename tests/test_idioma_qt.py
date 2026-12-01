"""El cambio de idioma de la interfaz al momento, en la ventana de verdad (6j, RF-43; ADR-12).

Con `MainWindow` oculta y el editor cargado, Ver → Idioma pasa por español, inglés y japonés y comprueba que:
- cambian los menús (Ver → Idioma con cada idioma escrito en el suyo), las barras, los paneles, la barra de
  estado y el aviso del editor (por el puente, ADR-22), y el idioma se guarda en QSettings;
- no se pierde nada (criterio 4): el documento, el cursor, el historial de deshacer y el «sin cambios» siguen igual;
- un documento nuevo recibe los nombres por defecto en el idioma de la interfaz y uno abierto conserva los suyos
  (criterio 6).

Marcador `qt` (pytest-qt): entra en `pytest -m "not lento"`. Usa `ajustes_guardados` (un archivo temporal) y deja
la interfaz en español y Qt sin traducción (como lo dejan los demás tests de Qt, que no pasan por `main.py`).
"""
import json

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_comun as qt  # noqa: E402
from qt_comun import html, js, menu, pausa, textos  # noqa: E402

from furiedit import textos as tabla  # noqa: E402
from furiedit.presenters.textos import texto_recuento  # noqa: E402

pytestmark = pytest.mark.qt

DOCUMENTO = "<div>今日は<ruby>天気<rt>てんき</rt></ruby>がいい。</div><div>二行目</div>"


@pytest.fixture(scope="module")
def ventana(ajustes_guardados):
    v = qt.abrir_ventana()
    yield v
    from furiedit.ui import traduccion

    tabla.poner_idioma(tabla.IDIOMA_POR_DEFECTO)
    traduccion.instalar_traduccion_qt("en")  # sin traducción de Qt, como estaban los demás tests de Qt
    v.dirty = False  # que no pregunte por guardar
    v.close()


def _elegir_idioma(v, codigo):
    """Como al pulsar Ver → Idioma → «English»…: la acción de ese idioma."""
    accion = next(a for a, de in v.acciones_idioma if de == codigo)
    accion.trigger()
    pausa(200)


def _escribir(v, texto):
    """Un cambio de verdad, con su paso de deshacer."""
    js(v, f"(document.execCommand('insertText', false, {json.dumps(texto)}), true)")


def _rotulo_del_salto(v):
    return js(v, "getComputedStyle(document.documentElement).getPropertyValue('--texto-salto')")


def test_cambiar_de_idioma_traduce_la_interfaz_al_momento_sin_perder_el_documento(ventana, ajustes_guardados):
    v = ventana
    qt.poner(v, DOCUMENTO)
    js(v, "pruebas.cursorEnLinea(1, true)")
    _escribir(v, "です")
    pausa(400)  # el aviso «mod» y el recuento
    v.dirty = False  # como recién guardado: el cambio de idioma no debe marcarlo
    v._update_title()
    antes, cursor = html(v), js(v, "pruebas.cursor()")
    assert "二行目です" in antes

    for codigo, archivo, ver, buscar in [
        ("en", "File", "View", "Find"),
        ("ja", "ファイル(F)", "表示(V)", "検索"),
        ("es", "Archivo", "Ver", "Buscar"),
    ]:
        _elegir_idioma(v, codigo)
        assert tabla.idioma() == codigo
        assert ajustes_guardados.value("interfaz/idioma") == codigo
        nombres = [a.text().replace("&", "") for a in v.menuBar().actions()]
        assert nombres[0] == archivo and ver in nombres, nombres
        idiomas = next(m for m in (a.menu() for a in menu(v, ver).actions()) if m and len(m.actions()) == 3)
        assert textos(idiomas) == ["Español", "English", "日本語"]  # cada uno en su idioma (criterio 1)
        assert [a.isChecked() for a in idiomas.actions()] == [c == codigo for c in tabla.IDIOMAS]
        assert v.find_bar.buscar.placeholderText() == buscar
        assert v.panel_analisis.windowTitle() == tabla.t("panel.analisis")
        assert v.acc_analisis.text() == tabla.t("accion.analisis")  # la acción del panel, con su & (no el título)
        assert v.barra_formato.windowTitle() == tabla.t("barra.formato")
        assert v.lbl_guardado.text() == ""  # sin cambios y sin ruta: nada (ni «Sin guardar»)
        qt.esperar_hasta(lambda: v.lbl_recuento.text() == texto_recuento(v._caracteres))
        assert tabla.t("editor.saltoDePagina") in _rotulo_del_salto(v)
        # Nada se pierde (criterio 4).
        assert html(v) == antes
        assert js(v, "pruebas.cursor()") == cursor
        assert v.dirty is False

    assert js(v, "pruebas.deshacer()") is True  # el historial de deshacer sigue ahí
    assert "二行目です" not in html(v)


def test_un_documento_nuevo_tiene_los_nombres_en_el_idioma_de_la_interfaz_y_uno_abierto_conserva_los_suyos(ventana):
    v = ventana
    v.dirty = False
    _elegir_idioma(v, "en")
    v.new()
    pausa(200)
    assert [e["nombre"] for e in v.datos["estilos"][:3]] == ["Normal", "Heading 1", "Heading 2"]
    assert v.datos["resaltados"][0]["nombre"] == "Yellow"
    _elegir_idioma(v, "es")
    assert v.datos["estilos"][1]["nombre"] == "Heading 1"  # el documento abierto no cambia
    v.dirty = False
    v.new()
    pausa(200)
    assert v.datos["estilos"][1]["nombre"] == "Título 1"
