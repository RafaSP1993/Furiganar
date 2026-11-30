"""Fase 6f dentro de la app (PySide6): lo que Playwright no puede probar.

Construye la ventana de verdad (oculta) y comprueba con el Chromium de PySide6
los menús y las herramientas nuevas: Formato → Tipo de carácter (con
conversion.py, saltando las palabras con furigana y con un Ctrl+Z), Cifras en
horizontal (縦中横) en vertical, 禁則処理 (line-break: strict) en horizontal y en
vertical, la barra de búsqueda con «Ignorar 全角/半角» e «Ignorar ひらがな/カタカナ»,
Ver → Estadísticas y el recuento de la selección en la barra de estado, y el
menú Insertar. Además deja dos PDF (horizontal y vertical) para mirarlos.

Escribe el resultado en `tests/datos/test_escritura_japonesa_qt.md` y los PDF en
`tests/datos/prueba_6f_horizontal.pdf` y `tests/datos/prueba_6f_vertical.pdf`.

Uso (en el .venv, desde la carpeta del proyecto):
    pytest tests/test_escritura_japonesa_qt.py -s
Marcador `qt` (pytest-qt): entra en `pytest -m "not lento"`; abre una ventana
oculta y tarda unos segundos. Deja la vista (vertical u horizontal) como
estaba. Antes, `prueba_6f_qt.py` (6i.2, F3.5).
"""
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_comun as qt  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox  # noqa: E402
from qt_comun import elegir, html, js, menu, poner, textos, todo  # noqa: E402
from qt_comun import esperar as _esperar  # noqa: E402
from qt_comun import pausa as _pausa  # noqa: E402

pytestmark = pytest.mark.qt

DATOS = qt.DATOS
INFORME = qt.Informe("test_escritura_japonesa_qt")
SALIDA = INFORME.salida
anota = INFORME.anota


@pytest.fixture(scope="module")
def ventana(bot):
    v = qt.abrir_ventana()
    vertical_antes = v.acc_vertical.isChecked()
    INFORME.append(f"# Fase 6f en la app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    yield v
    v.acc_vertical.setChecked(vertical_antes)  # la vista se queda como estaba
    v.dirty = False  # que no pregunte por guardar
    INFORME.escribir()


R = "<ruby>今日<rt>きょう</rt></ruby>"

# El mismo texto y la misma medida que tests/prueba_escritura_japonesa.py (copiados: aquí no
# hace falta Playwright).
TEXTO_KINSOKU = "".join(f"{'あ' * (i % 7)}きっぷとコーヒーをちょっとだけ" for i in range(40))
PROHIBIDAS = "ーっゃゅょぁぃぅぇぉッャュョァィゥェォ、。」』）"
JS_INICIOS = """(() => {
    const p = editor.querySelector('div');
    const vertical = getComputedStyle(p).writingMode.startsWith('vertical');
    const out = [];
    let linea = null;
    for (const n of (() => { const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT, {acceptNode: (t) => t.parentElement.closest('rt') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT}); const a = []; while (w.nextNode()) a.push(w.currentNode); return a; })()) {
        for (let k = 0; k < n.length; k++) {
            const r = document.createRange();
            r.setStart(n, k); r.setEnd(n, k + 1);
            const b = r.getClientRects()[0];
            if (!b) continue;
            const pos = vertical ? Math.round(b.right) : Math.round(b.top);
            if (linea === null || Math.abs(pos - linea) > 4) { out.push(n.data[k]); linea = pos; }
        }
    }
    return out;
})()"""


def test_menus(ventana):
    v = ventana
    nombres = [a.text().replace("&", "") for a in v.menuBar().actions()]
    ok = anota("menú Insertar entre Furigana y Formato",
               nombres.index("Insertar") == nombres.index("Furigana") + 1
               and nombres.index("Formato") == nombres.index("Insertar") + 1, repr(nombres))
    formato = menu(v, "Formato")
    tipo = next(a.menu() for a in formato.actions() if a.menu() and "Tipo" in a.text())
    ok &= anota("Formato → Tipo de carácter con cuatro opciones", len(tipo.actions()) == 4, repr(textos(tipo)))
    ok &= anota("Formato → Cifras en horizontal (縦中横), marcable",
                v.acc_tcy in formato.actions() and v.acc_tcy.isCheckable())
    insertar = menu(v, "Insertar")
    subs = [a.menu() for a in insertar.actions() if a.menu()]
    ok &= anota("Insertar: símbolos, números en círculo (20) y flechas",
                any(t.startswith("「」") for t in textos(insertar)) and len(subs) == 2
                and len(subs[0].actions()) == 20, repr(textos(insertar)))
    ok &= anota("Ver → Estadísticas", any("Estadísticas" in t for t in textos(menu(v, "Ver"))))
    casillas = [c.text() for c in v.find_bar.findChildren(QCheckBox)]
    ok &= anota("la barra de búsqueda tiene las dos casillas", len(casillas) == 2, repr(casillas))
    assert ok, f"ver {SALIDA}"


def test_tipo_de_caracter(ventana):
    v = ventana
    doc = f'<div class="e-titulo1">{R}のﾃｽﾄ</div><div>ｶﾞｲｺｸｺﾞと<b>ﾊﾟﾝ</b></div><div>ABC</div>'
    poner(v, doc)
    todo(v)
    v.convert_chars("completo")
    _pausa(300)
    esperado = f'<div class="e-titulo1">{R}のテスト</div><div>ガイコクゴと<b>パン</b></div><div>ＡＢＣ</div>'
    ok = anota("Formato → Tipo de carácter → Ancho completo (tres párrafos, furigana, negrita)",
               html(v) == esperado, html(v))
    mensaje = v.statusBar().currentMessage()
    ok &= anota("avisa de la palabra con furigana que se ha saltado", "1 palabra con furigana" in mensaje, mensaje)
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    _pausa()
    ok &= anota("Editar → Deshacer lo deja como estaba (un paso)", html(v) == doc, html(v))
    poner(v, "<div>ひらがな</div>")
    todo(v)
    v.convert_chars("katakana")
    _pausa(300)
    ok &= anota("ひらがな → カタカナ", html(v) == "<div>ヒラガナ</div>", html(v))
    js(v, "(pruebas.ponerCursor(1), true)")
    v.convert_chars("hiragana")
    _pausa(300)
    ok &= anota("sin selección, avisa y no cambia nada",
                html(v) == "<div>ヒラガナ</div>" and "Selecciona" in v.statusBar().currentMessage(),
                v.statusBar().currentMessage())
    assert ok, f"ver {SALIDA}"


def test_tcy(ventana):
    v = ventana
    v.acc_vertical.setChecked(True)
    _pausa()
    poner(v, "<div>平成12年3月</div><div>二つ目</div>")
    elegir(v, 2, 4)
    v.set_tcy()
    _pausa(300)
    ok = anota("Formato → Cifras en horizontal", '<span class="tcy">12</span>' in html(v), html(v))
    alto = js(v, "(() => { const s = editor.querySelector('.tcy');"
                 " return s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).fontSize); })()")
    ok &= anota("en vertical ocupan una casilla (alto en em)", abs(alto - 1) < 0.1, f"{alto:.2f}")
    ok &= anota("el menú sale marcado", v.acc_tcy.isChecked())
    elegir(v, 0, 2)
    v.set_tcy()
    _pausa(300)
    ok &= anota("con letras avisa y no hace nada",
                "2 a 4 cifras" in v.statusBar().currentMessage() and html(v).count("tcy") == 1,
                v.statusBar().currentMessage())
    assert ok, f"ver {SALIDA}"


def test_kinsoku(ventana):
    v = ventana
    ok = anota("el editor usa line-break: strict", js(v, "getComputedStyle(editor).lineBreak") == "strict")
    for vertical in (False, True):
        v.acc_vertical.setChecked(vertical)
        _pausa()
        poner(v, f"<div>{TEXTO_KINSOKU}</div>")
        inicios = js(v, JS_INICIOS)
        malos = [c for c in inicios[1:] if c in PROHIBIDAS]
        js(v, "(editor.style.lineBreak = 'normal', true)")
        sin = [c for c in js(v, JS_INICIOS)[1:] if c in PROHIBIDAS]
        js(v, "(editor.style.lineBreak = '', true)")
        nombre = "vertical" if vertical else "horizontal"
        ok &= anota(f"{nombre}: ninguna línea empieza por kana pequeña, ー o puntuación ({len(inicios)} líneas)",
                    not malos and len(inicios) > 5, repr(malos))
        ok &= anota(f"{nombre}: sin strict sí pasaría (la prueba mide algo)", len(sin) > 0, repr(sin[:6]))
    assert ok, f"ver {SALIDA}"


def test_pdf(ventana):
    """Deja dos PDF con 禁則 y 縦中横 para mirarlos (y comprueba que se crean)."""
    v = ventana
    ok = True
    for vertical in (False, True):
        v.acc_vertical.setChecked(vertical)
        _pausa()
        poner(v, f'<div class="e-titulo1">平成<span class="tcy">12</span>年の話</div><div>{TEXTO_KINSOKU}</div>')
        ruta = DATOS / f"prueba_6f_{'vertical' if vertical else 'horizontal'}.pdf"
        resultado = _esperar(lambda r=ruta: v._exportar_pdf(r), v.view.page().pdfPrintingFinished)
        _pausa(200)
        ok &= anota(f"PDF {ruta.name}", bool(resultado[1]) and ruta.stat().st_size > 2000,
                    f"{ruta.stat().st_size} bytes")
    assert ok, f"ver {SALIDA}"


def test_estadisticas(ventana):
    v = ventana
    v.acc_vertical.setChecked(False)
    poner(v, f'<div class="e-titulo1">{R}の題</div><div>本文　です。</div><div><br></div><div>終</div>')
    elegir(v, 1, 6)
    _pausa(700)  # el aviso de la selección (100 ms) y el recuento (300 ms)
    ok = anota("la barra de estado da el recuento de la selección y el del documento",
               v.lbl_recuento.text() == "6 de 10 caracteres", v.lbl_recuento.text())
    vistos = []

    def leer_y_cerrar():
        caja = QApplication.activeModalWidget()
        if isinstance(caja, QMessageBox):
            vistos.append(caja.text())
            caja.accept()

    QTimer.singleShot(600, leer_y_cerrar)
    v.show_statistics()
    _pausa(1000)
    texto = vistos[0] if vistos else ""
    ok &= anota("Ver → Estadísticas: documento y selección",
                "Selección" in texto and "400字詰め" in texto and ">10<" in texto and ">6<" in texto,
                texto[:200])
    js(v, "(pruebas.ponerCursor(0), true)")
    _pausa(700)
    ok &= anota("sin selección, solo el del documento", v.lbl_recuento.text() == "10 caracteres", v.lbl_recuento.text())
    assert ok, f"ver {SALIDA}"


def test_busqueda(ventana):
    v = ventana
    doc = '<div class="e-titulo1">ガイコクゴ</div><div>と<b>ｶﾞｲｺｸｺﾞ</b>とがいこくご</div>'
    poner(v, doc)
    js(v, "(pruebas.ponerCursor(0), true)")
    fb = v.find_bar
    fb.mostrar(False)
    fb.buscar.setText("ガイコクゴ")
    fb.siguiente()
    _pausa()
    ok = anota("sin casillas, exacta", fb.estado.text() == "1 de 1", fb.estado.text())
    fb.ignorar_ancho.setChecked(True)
    fb.siguiente()
    _pausa()
    ok &= anota("Ignorar 全角/半角", fb.estado.text().endswith("de 2"), fb.estado.text())
    fb.ignorar_kana.setChecked(True)
    fb.siguiente()
    _pausa()
    ok &= anota("y además Ignorar ひらがな/カタカナ", fb.estado.text().endswith("de 3"), fb.estado.text())
    fb.reemplazo.setText("外国語")
    fb.reemplazar_todo()
    _pausa(300)
    ok &= anota("Reemplazar todo con las dos casillas", html(v).count("外国語") == 3, html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    _pausa()
    ok &= anota("y se deshace de un paso", html(v) == doc, html(v))
    fb.ignorar_ancho.setChecked(False)
    fb.ignorar_kana.setChecked(False)
    fb.hide()
    assert ok, f"ver {SALIDA}"


def test_simbolos(ventana):
    v = ventana
    poner(v, "<div>あい</div>")
    js(v, "(pruebas.ponerCursor(1), true)")
    insertar = menu(v, "Insertar")
    comillas = next(a for a in insertar.actions() if a.text().startswith("「」"))
    comillas.trigger()
    _pausa()
    ok = anota("Insertar → 「」 escribe la pareja", html(v) == "<div>あ「」い</div>", html(v))
    poner(v, f"<div>{R}の題</div><div>本文</div>")
    elegir(v, 0, 6)
    comillas.trigger()
    _pausa(300)
    ok &= anota("con selección de dos párrafos, la envuelve",
                html(v) == f"<div>「{R}の題</div><div>本文」</div>", html(v))
    circulos = next(a.menu() for a in insertar.actions() if a.menu() and "círculo" in a.text())
    js(v, "(pruebas.ponerCursor(0), true)")
    circulos.actions()[0].trigger()
    _pausa()
    ok &= anota("Insertar → Números en círculo → ①", html(v).startswith("<div>①"), html(v))
    assert ok, f"ver {SALIDA}"
