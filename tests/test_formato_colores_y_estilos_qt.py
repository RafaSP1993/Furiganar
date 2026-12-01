"""Fase 6e dentro de la app (PySide6): lo que Playwright no puede probar.

Construye la ventana de verdad (oculta) y comprueba que los menús, los botones
y los diálogos nuevos funcionan con el Chromium de PySide6: tachado, color del
texto, espaciado, actualizar un estilo según la selección, borrar un resaltado
(y que se le quita al texto), los campos nuevos del diálogo de estilos y el
motor de cambios por copia (Ctrl+Z de un estilo). Escribe el resultado en
`tests/datos/test_formato_colores_y_estilos_qt.md`.

Uso (en el .venv, desde la carpeta del proyecto):
    pytest tests/test_formato_colores_y_estilos_qt.py -s
Marcador `qt` (pytest-qt): entra en `pytest -m "not lento"`; abre una ventana
oculta y tarda unos segundos. Antes, `prueba_6e_qt.py` (6i.2, F3.5).
"""
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_comun as qt  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from PySide6.QtWidgets import QToolButton  # noqa: E402
from qt_comun import elegir, html, js, poner  # noqa: E402
from qt_comun import pausa as _pausa  # noqa: E402

pytestmark = pytest.mark.qt

R = "<ruby>今日<rt>きょう</rt></ruby>"
INFORME = qt.Informe("test_formato_colores_y_estilos_qt")
SALIDA = INFORME.salida
anota = INFORME.anota


@pytest.fixture(scope="module")
def ventana(bot):
    v = qt.abrir_ventana()
    yield v
    v.dirty = False  # que no pregunte por guardar
    INFORME.escribir()


def test_barra_y_menus(ventana):
    v = ventana
    INFORME.append(f"# Fase 6e en la app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    letras = [b.text() for b in v.barra_formato.findChildren(QToolButton) if b.text() in "NSPT" and b.text()]
    tachado = next((b for b in v.barra_formato.findChildren(QToolButton) if b.text() == "T"), None)
    ok = anota("la barra tiene N S P T y la T sale tachada",
               {"N", "S", "P", "T"} <= set(letras) and tachado is not None and tachado.font().strikeOut(),
               repr(letras))
    ok &= anota("hay botón de color del texto con su menú",
                v.boton_color.menu() is not None and len(v.menu_colores.actions()) >= 6)
    ok &= anota("el menú Espaciado tiene cinco opciones", len(v.acciones_espaciado) == 5)
    formato = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == "Formato")
    textos = [a.text().replace("&", "") for a in formato.actions()]
    ok &= anota("Formato tiene Actualizar estilo y Quitar formato con Ctrl+Espacio",
                any("Actualizar estilo" in t for t in textos) and any("Ctrl+Espacio" in t for t in textos),
                repr(textos))
    assert ok, f"ver {SALIDA}"


def test_formatos_nuevos(ventana):
    v = ventana
    poner(v, f"<div>私は{R}とても元気です。</div>")
    elegir(v, 4, 7)
    v.apply_format("tachado")
    _pausa()
    ok = anota("Formato → Tachado", "<s>とても</s>" in html(v), html(v))
    v.set_text_color("c1")
    _pausa()
    ok &= anota("color del texto con nombre", 'data-c="c1"' in html(v), html(v))
    # El tono depende del tema en uso (con «Según el sistema» puede ser el oscuro).
    oscuro = js(v, "document.documentElement.classList.contains('tema-oscuro')")
    color = js(v, "getComputedStyle(editor.querySelector('[data-c]')).color")
    esperado = "rgb(255, 138, 128)" if oscuro else "rgb(198, 40, 40)"
    ok &= anota(f"el color sale del CSS de los datos (tema {'oscuro' if oscuro else 'claro'})",
                color == esperado, color)
    v.set_spacing(0.1)
    _pausa()
    ok &= anota("espaciado entre caracteres", "letter-spacing: 0.1em" in html(v), html(v))
    marcado = next(a.isChecked() for a, valor in v.acciones_espaciado if valor == 0.1)
    ok &= anota("el menú marca el espaciado de la selección", marcado)
    v.clear_format()
    _pausa()
    ok &= anota("Quitar formato lo quita todo", html(v) == f"<div>私は{R}とても元気です。</div>", html(v))
    assert ok, f"ver {SALIDA}"


def test_estilos_y_deshacer(ventana):
    v = ventana
    poner(v, f'<div>{R}の題</div><div>本文</div>')
    js(v, "(pruebas.ponerCursor(1), true)")
    v.set_paragraph_style("titulo1")
    _pausa()
    ok = anota("estilo de párrafo", 'class="e-titulo1"' in html(v), html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    _pausa()
    ok &= anota("Editar → Deshacer quita el estilo (motor por copia)", "e-titulo1" not in html(v), html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Redo)
    _pausa()
    ok &= anota("y Rehacer lo vuelve a poner", "e-titulo1" in html(v), html(v))
    elegir(v, 0, 2)
    v.apply_format("negrita")
    _pausa()
    ok &= anota("negrita en la palabra con furigana que abre un título: no se pierde nada",
                html(v).startswith('<div class="e-titulo1"><b><ruby>今日') and html(v).count("<div") == 2,
                html(v))
    assert ok, f"ver {SALIDA}"


def test_actualizar_estilo(ventana):
    v = ventana
    poner(v, '<div class="e-cita">引用の文</div>')
    elegir(v, 0, 4)
    js(v, "pruebas.formatearVarios([['tamano', '18pt'], ['subrayado', true]])")
    v.update_style_from_selection()
    _pausa(300)
    cita = next(e for e in v.datos["estilos"] if e["id"] == "cita")
    ok = anota("Actualizar estilo según la selección", cita["tamano"] == 18 and cita["subrayado"],
               f"tamano={cita['tamano']} subrayado={cita['subrayado']}")
    assert ok, f"ver {SALIDA}"


def test_borrar_resaltado(ventana):
    v = ventana
    poner(v, '<div><mark data-r="r2">緑</mark>と<mark data-r="r1">黄</mark></div>')
    sin_r2 = [r for r in v.datos["resaltados"] if r["id"] != "r2"]
    v._cambiar_tabla("resaltados", sin_r2)
    _pausa(300)
    ok = anota("quitar un resaltado de la tabla se lo quita al texto",
               'data-r="r2"' not in html(v) and 'data-r="r1"' in html(v)
               and all(r["id"] != "r2" for r in v.datos["resaltados"]), html(v))
    assert ok, f"ver {SALIDA}"


def test_dialogos(ventana):
    from furiedit import document
    from furiedit.ui.dialogos import DialogoColoresTexto, DialogoEstilos

    d = DialogoEstilos(ventana, document.estilos(document.DATOS_POR_DEFECTO), {}, {})
    fila = [e["id"] for e in d.estilos].index("titulo1")
    d.lista.setCurrentRow(fila)
    d.primera.setValue(1.5)
    d.interlineado.setValue(2.6)
    d.espaciado.setValue(0.05)
    d.lista.setCurrentRow(0)  # al cambiar de estilo se guarda el anterior
    t1 = d.resultado()[fila]
    ok = anota("diálogo de estilos: 字下げ, interlineado y espaciado",
               (t1["primera"], t1["interlineado"], t1["espaciado"]) == (1.5, 2.6, 0.05), repr(t1))
    d.lista.setCurrentRow([e["id"] for e in d.estilos].index("nota"))
    d._eliminar()
    ok &= anota("Eliminar estilo (sin usos, sin preguntar)", "nota" not in [e["id"] for e in d.resultado()])
    d.lista.setCurrentRow(0)
    ok &= anota("Normal no se puede eliminar", not d.eliminar.isEnabled())
    c = DialogoColoresTexto(ventana, document.colores(document.DATOS_POR_DEFECTO), {})
    c._anadir()
    nuevo = c.resultado()[-1]
    ok &= anota("diálogo de colores: añadir uno con sus dos tonos",
                nuevo["id"] == "c5" and nuevo["claro"] != nuevo["oscuro"], repr(nuevo))
    assert ok, f"ver {SALIDA}"
