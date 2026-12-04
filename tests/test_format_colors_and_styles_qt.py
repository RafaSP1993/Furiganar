"""In-app checks (PySide6): what Playwright cannot test."""
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from PySide6.QtWidgets import QToolButton  # noqa: E402
from qt_common import (  # noqa: E402
    choose,
    html,
    js,
    pause,  # noqa: E402
    set_html,
)

pytestmark = pytest.mark.qt

R = "<ruby>今日<rt>きょう</rt></ruby>"
REPORT_PATH = qt.Report("test_format_colors_and_styles_qt")
OUTPUT = REPORT_PATH.output
check = REPORT_PATH.check


@pytest.fixture(scope="module")
def window(bot, saved_settings):
    v = qt.open_window()
    yield v
    v.dirty = False
    REPORT_PATH.write()


def test_toolbar_and_menus(window):
    v = window
    REPORT_PATH.append(f"# Format, colors and styles in the app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    labels = [b.text() for b in v.format_toolbar.findChildren(QToolButton) if b.text() in "NSPT" and b.text()]
    strike = next((b for b in v.format_toolbar.findChildren(QToolButton) if b.text() == "T"), None)
    ok = check("la barra tiene N S P T y la T sale tachada",
               {"N", "S", "P", "T"} <= set(labels) and strike is not None and strike.font().strikeOut(),
               repr(labels))
    ok &= check("hay botón de color del texto con su menú",
                v.color_button.menu() is not None and len(v.colors_menu.actions()) >= 6)
    ok &= check("el menú Espaciado tiene cinco opciones", len(v.spacing_actions) == 5)
    format_menu = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == "Formato")
    texts = [a.text().replace("&", "") for a in format_menu.actions()]
    ok &= check("Formato tiene Actualizar estilo y Quitar formato con Ctrl+Espacio",
                any("Actualizar estilo" in t for t in texts) and any("Ctrl+Espacio" in t for t in texts),
                repr(texts))
    assert ok, f"ver {OUTPUT}"


def test_new_formats(window):
    v = window
    set_html(v, f"<div>私は{R}とても元気です。</div>")
    choose(v, 4, 7)
    v.apply_format("tachado")
    pause()
    ok = check("Formato → Tachado", "<s>とても</s>" in html(v), html(v))
    v.set_text_color("c1")
    pause()
    ok &= check("color del texto con nombre", 'data-c="c1"' in html(v), html(v))
    dark = js(v, "document.documentElement.classList.contains('tema-oscuro')")
    color = js(v, "getComputedStyle(editor.querySelector('[data-c]')).color")
    expected = "rgb(255, 138, 128)" if dark else "rgb(198, 40, 40)"
    ok &= check(f"el color sale del CSS de los datos (tema {'oscuro' if dark else 'claro'})",
                color == expected, color)
    v.set_spacing(0.1)
    pause()
    ok &= check("espaciado entre caracteres", "letter-spacing: 0.1em" in html(v), html(v))
    checked = next(a.isChecked() for a, value in v.spacing_actions if value == 0.1)
    ok &= check("el menú marca el espaciado de la selección", checked)
    v.clear_format()
    pause()
    ok &= check("Quitar formato lo quita todo", html(v) == f"<div>私は{R}とても元気です。</div>", html(v))
    assert ok, f"ver {OUTPUT}"


def test_styles_and_undo(window):
    v = window
    set_html(v, f'<div>{R}の題</div><div>本文</div>')
    js(v, "(pruebas.ponerCursor(1), true)")
    v.set_paragraph_style("titulo1")
    pause()
    ok = check("estilo de párrafo", 'class="e-titulo1"' in html(v), html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    pause()
    ok &= check("Editar → Deshacer quita el estilo (motor por copia)", "e-titulo1" not in html(v), html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Redo)
    pause()
    ok &= check("y Rehacer lo vuelve a poner", "e-titulo1" in html(v), html(v))
    choose(v, 0, 2)
    v.apply_format("negrita")
    pause()
    ok &= check("negrita en la palabra con furigana que abre un título: no se pierde nada",
                html(v).startswith('<div class="e-titulo1"><b><ruby>今日') and html(v).count("<div") == 2,
                html(v))
    assert ok, f"ver {OUTPUT}"


def test_update_style(window):
    v = window
    set_html(v, '<div class="e-cita">引用の文</div>')
    choose(v, 0, 4)
    js(v, "pruebas.formatearVarios([['tamano', '18pt'], ['subrayado', true]])")
    v.update_style_from_selection()
    pause(300)
    citation = next(e for e in v.data["estilos"] if e["id"] == "cita")
    ok = check("Actualizar estilo según la selección", citation["tamano"] == 18 and citation["subrayado"],
               f"tamano={citation['tamano']} subrayado={citation['subrayado']}")
    assert ok, f"ver {OUTPUT}"


def test_remove_highlight(window):
    v = window
    set_html(v, '<div><mark data-r="r2">緑</mark>と<mark data-r="r1">黄</mark></div>')
    without_r2 = [r for r in v.data["resaltados"] if r["id"] != "r2"]
    v._change_table("resaltados", without_r2)
    pause(300)
    ok = check("quitar un resaltado de la tabla se lo quita al texto",
               'data-r="r2"' not in html(v) and 'data-r="r1"' in html(v)
               and all(r["id"] != "r2" for r in v.data["resaltados"]), html(v))
    assert ok, f"ver {OUTPUT}"


def test_dialogs(window):
    from furiganar import document
    from furiganar.ui.dialogs import StylesDialog, TextColorsDialog

    d = StylesDialog(window, document.styles(document.DEFAULT_DATA), {}, {})
    row = [e["id"] for e in d.styles].index("titulo1")
    d.list_widget.setCurrentRow(row)
    d.first_line_spin.setValue(1.5)
    d.line_height_spin.setValue(2.6)
    d.spacing_spin.setValue(0.05)
    d.list_widget.setCurrentRow(0)
    t1 = d.result()[row]
    ok = check("diálogo de estilos: 字下げ, interlineado y espaciado",
               (t1["primera"], t1["interlineado"], t1["espaciado"]) == (1.5, 2.6, 0.05), repr(t1))
    d.list_widget.setCurrentRow([e["id"] for e in d.styles].index("nota"))
    d._delete()
    ok &= check("Eliminar estilo (sin usos, sin preguntar)", "nota" not in [e["id"] for e in d.result()])
    d.list_widget.setCurrentRow(0)
    ok &= check("Normal no se puede eliminar", not d.delete_button.isEnabled())
    c = TextColorsDialog(window, document.colors(document.DEFAULT_DATA), {})
    c._add()
    new_color = c.result()[-1]
    ok &= check("diálogo de colores: añadir uno con sus dos tonos",
                new_color["id"] == "c5" and new_color["claro"] != new_color["oscuro"], repr(new_color))
    assert ok, f"ver {OUTPUT}"
