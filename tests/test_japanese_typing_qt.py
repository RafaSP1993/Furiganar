"""In-app (PySide6) checks: what Playwright cannot cover."""
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox  # noqa: E402
from qt_common import (  # noqa: E402
    all_text,
    choose,
    html,
    js,
    menu,
    menu_texts,
    pause,  # noqa: E402
    set_html,
    wait_for,  # noqa: E402
)

pytestmark = pytest.mark.qt

DATA = qt.DATA
REPORT_PATH = qt.Report("test_japanese_typing_qt")
OUTPUT = REPORT_PATH.output
check = REPORT_PATH.check


@pytest.fixture(scope="module")
def window(bot, saved_settings):
    v = qt.open_window()
    vertical_before = v.action_vertical.isChecked()
    REPORT_PATH.append(f"# Japanese typing in the app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    yield v
    v.action_vertical.setChecked(vertical_before)
    v.dirty = False
    REPORT_PATH.write()


R = "<ruby>今日<rt>きょう</rt></ruby>"

KINSOKU_TEXT = "".join(f"{'あ' * (i % 7)}きっぷとコーヒーをちょっとだけ" for i in range(40))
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


def test_menus(window):
    v = window
    names = [a.text().replace("&", "") for a in v.menuBar().actions()]
    ok = check("menú Insertar entre Furigana y Formato",
               names.index("Insertar") == names.index("Furigana") + 1
               and names.index("Formato") == names.index("Insertar") + 1, repr(names))
    format_menu = menu(v, "Formato")
    type_menu = next(a.menu() for a in format_menu.actions() if a.menu() and "Tipo" in a.text())
    ok &= check("Formato → Tipo de carácter con cuatro opciones", len(type_menu.actions()) == 4, repr(menu_texts(type_menu)))
    ok &= check("Formato → Cifras en horizontal (縦中横), marcable",
                v.action_tcy in format_menu.actions() and v.action_tcy.isCheckable())
    insert_menu = menu(v, "Insertar")
    submenus = {a.text().replace("&", ""): a.menu() for a in insert_menu.actions() if a.menu()}
    ok &= check("Insertar: símbolos, números en círculo (20) y flechas",
                any(t.startswith("「」") for t in menu_texts(insert_menu)) and "Flechas y figuras" in submenus
                and len(submenus["Números en círculo"].actions()) == 20, repr(menu_texts(insert_menu)))
    ok &= check("Ver → Estadísticas", any("Estadísticas" in t for t in menu_texts(menu(v, "Ver"))))
    checkboxes = [c.text() for c in v.find_bar.findChildren(QCheckBox)]
    ok &= check("la barra de búsqueda tiene las dos casillas", len(checkboxes) == 2, repr(checkboxes))
    assert ok, f"ver {OUTPUT}"


def test_character_type(window):
    v = window
    doc = f'<div class="e-titulo1">{R}のﾃｽﾄ</div><div>ｶﾞｲｺｸｺﾞと<b>ﾊﾟﾝ</b></div><div>ABC</div>'
    set_html(v, doc)
    all_text(v)
    v.convert_chars("completo")
    pause(300)
    expected = f'<div class="e-titulo1">{R}のテスト</div><div>ガイコクゴと<b>パン</b></div><div>ＡＢＣ</div>'
    ok = check("Formato → Tipo de carácter → Ancho completo (tres párrafos, furigana, negrita)",
               html(v) == expected, html(v))
    message = v.statusBar().currentMessage()
    ok &= check("avisa de la palabra con furigana que se ha saltado", "1 palabra con furigana" in message, message)
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    pause()
    ok &= check("Editar → Deshacer lo deja como estaba (un paso)", html(v) == doc, html(v))
    set_html(v, "<div>ひらがな</div>")
    all_text(v)
    v.convert_chars("katakana")
    pause(300)
    ok &= check("ひらがな → カタカナ", html(v) == "<div>ヒラガナ</div>", html(v))
    js(v, "(pruebas.ponerCursor(1), true)")
    v.convert_chars("hiragana")
    pause(300)
    ok &= check("sin selección, avisa y no cambia nada",
                html(v) == "<div>ヒラガナ</div>" and "Selecciona" in v.statusBar().currentMessage(),
                v.statusBar().currentMessage())
    assert ok, f"ver {OUTPUT}"


def test_tcy(window):
    v = window
    v.action_vertical.setChecked(True)
    pause()
    set_html(v, "<div>平成12年3月</div><div>二つ目</div>")
    choose(v, 2, 4)
    v.set_tcy()
    pause(300)
    ok = check("Formato → Cifras en horizontal", '<span class="tcy">12</span>' in html(v), html(v))
    height = js(v, "(() => { const s = editor.querySelector('.tcy');"
                   " return s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).fontSize); })()")
    ok &= check("en vertical ocupan una casilla (alto en em)", abs(height - 1) < 0.1, f"{height:.2f}")
    ok &= check("el menú sale marcado", v.action_tcy.isChecked())
    choose(v, 0, 2)
    v.set_tcy()
    pause(300)
    ok &= check("con letras avisa y no hace nada",
                "2 a 4 cifras" in v.statusBar().currentMessage() and html(v).count("tcy") == 1,
                v.statusBar().currentMessage())
    assert ok, f"ver {OUTPUT}"


def test_kinsoku(window):
    v = window
    ok = check("el editor usa line-break: strict", js(v, "getComputedStyle(editor).lineBreak") == "strict")
    for vertical in (False, True):
        v.action_vertical.setChecked(vertical)
        pause()
        starts, offenders, without_strict = [], [], []
        # The line ends depend on the width and the font. Each shift moves them to other characters.
        for shift in range(7):
            set_html(v, f"<div>{'い' * shift}{KINSOKU_TEXT}</div>")
            starts = js(v, JS_INICIOS)
            offenders += [c for c in starts[1:] if c in PROHIBIDAS]
            js(v, "(editor.style.lineBreak = 'normal', true)")
            without_strict += [c for c in js(v, JS_INICIOS)[1:] if c in PROHIBIDAS]
            js(v, "(editor.style.lineBreak = '', true)")
        orientation = "vertical" if vertical else "horizontal"
        ok &= check(f"{orientation}: ninguna línea empieza por kana pequeña, ー o puntuación ({len(starts)} líneas)",
                    not offenders and len(starts) > 5, repr(offenders))
        ok &= check(f"{orientation}: sin strict sí pasaría (la prueba mide algo)", len(without_strict) > 0,
                    repr(without_strict[:6]))
    assert ok, f"ver {OUTPUT}"


def test_pdf(window):
    """Write two PDFs with 禁則 and 縦中横 for inspection and check they exist."""
    v = window
    ok = True
    for vertical in (False, True):
        v.action_vertical.setChecked(vertical)
        pause()
        set_html(v, f'<div class="e-titulo1">平成<span class="tcy">12</span>年の話</div><div>{KINSOKU_TEXT}</div>')
        path = DATA / f"test_6f_{'vertical' if vertical else 'horizontal'}.pdf"
        result = wait_for(lambda r=path: v._export_pdf_to(r), v.view.page().pdfPrintingFinished)
        pause(200)
        ok &= check(f"PDF {path.name}", bool(result[1]) and path.stat().st_size > 2000,
                    f"{path.stat().st_size} bytes")
    assert ok, f"ver {OUTPUT}"


def test_statistics(window):
    v = window
    v.action_vertical.setChecked(False)
    set_html(v, f'<div class="e-titulo1">{R}の題</div><div>本文　です。</div><div><br></div><div>終</div>')
    choose(v, 1, 6)
    pause(700)
    ok = check("la barra de estado da el recuento de la selección y el del documento",
               v.count_label.text() == "6 de 10 caracteres", v.count_label.text())
    seen = []

    def read_and_close():
        box = QApplication.activeModalWidget()
        if isinstance(box, QMessageBox):
            seen.append(box.text())
            box.accept()

    QTimer.singleShot(600, read_and_close)
    v.show_statistics()
    pause(1000)
    text = seen[0] if seen else ""
    ok &= check("Ver → Estadísticas: documento y selección",
                "Selección" in text and "400字詰め" in text and ">10<" in text and ">6<" in text,
                text[:200])
    js(v, "(pruebas.ponerCursor(0), true)")
    pause(700)
    ok &= check("sin selección, solo el del documento", v.count_label.text() == "10 caracteres",
                v.count_label.text())
    assert ok, f"ver {OUTPUT}"


def test_search(window):
    v = window
    doc = '<div class="e-titulo1">ガイコクゴ</div><div>と<b>ｶﾞｲｺｸｺﾞ</b>とがいこくご</div>'
    set_html(v, doc)
    js(v, "(pruebas.ponerCursor(0), true)")
    fb = v.find_bar
    fb.show_bar(False)
    fb.search_input.setText("ガイコクゴ")
    fb.next_match()
    pause()
    ok = check("sin casillas, exacta", fb.status.text() == "1 de 1", fb.status.text())
    fb.ignore_width.setChecked(True)
    fb.next_match()
    pause()
    ok &= check("Ignorar 全角/半角", fb.status.text().endswith("de 2"), fb.status.text())
    fb.ignore_kana.setChecked(True)
    fb.next_match()
    pause()
    ok &= check("y además Ignorar ひらがな/カタカナ", fb.status.text().endswith("de 3"), fb.status.text())
    fb.replace_input.setText("外国語")
    fb.replace_all()
    pause(300)
    ok &= check("Reemplazar todo con las dos casillas", html(v).count("外国語") == 3, html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    pause()
    ok &= check("y se deshace de un paso", html(v) == doc, html(v))
    fb.ignore_width.setChecked(False)
    fb.ignore_kana.setChecked(False)
    fb.hide()
    assert ok, f"ver {OUTPUT}"


def test_symbols(window):
    v = window
    set_html(v, "<div>あい</div>")
    js(v, "(pruebas.ponerCursor(1), true)")
    insert_menu = menu(v, "Insertar")
    quotes = next(a for a in insert_menu.actions() if a.text().startswith("「」"))
    quotes.trigger()
    pause()
    ok = check("Insertar → 「」 escribe la pareja", html(v) == "<div>あ「」い</div>", html(v))
    set_html(v, f"<div>{R}の題</div><div>本文</div>")
    choose(v, 0, 6)
    quotes.trigger()
    pause(300)
    ok &= check("con selección de dos párrafos, la envuelve",
                html(v) == f"<div>「{R}の題</div><div>本文」</div>", html(v))
    circles = next(a.menu() for a in insert_menu.actions() if a.menu() and "círculo" in a.text())
    js(v, "(pruebas.ponerCursor(0), true)")
    circles.actions()[0].trigger()
    pause()
    ok &= check("Insertar → Números en círculo → ①", html(v).startswith("<div>①"), html(v))
    assert ok, f"ver {OUTPUT}"
