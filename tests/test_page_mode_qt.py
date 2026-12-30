"""In-app checks (PySide6): page mode with PySide6's Chromium."""
import json
import pathlib
import random
import re
import shutil
import tempfile
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
pytest.importorskip("PySide6.QtPdf")

import pages_common as pp  # noqa: E402
import qt_common as qt  # noqa: E402
from PySide6 import __version__ as PYSIDE  # noqa: E402
from PySide6.QtCore import Qt, QTimer, qVersion  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furiganar import document  # noqa: E402

pytestmark = pytest.mark.qt

LIMITE = 60000
REPORT_PATH = qt.Report("test_page_mode_qt")
OUTPUT = REPORT_PATH.output
check = REPORT_PATH.check


def _wait(start, signal=None, limit=LIMITE):
    """Run `start` and wait for its response."""
    return qt.wait_for(start, signal, limit)


def _pause(ms=150):
    """Pause for `ms` milliseconds."""
    qt.pause(ms)


def js(v, code):
    """Evaluate `code` in the editor and return the parsed result."""
    return qt.js(v, code, limite=LIMITE, atrapar=True)


@pytest.fixture(scope="module")
def window(saved_settings):
    v = qt.open_window(TEMPORAL / "recuperacion", limite=LIMITE, tamano=(1100, 800))
    v.change_zoom(0)
    if v.action_vertical.isChecked():
        v.action_vertical.setChecked(False)
    REPORT_PATH.append(f"# Page mode in the app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    chromium = "desconocida"
    try:
        from PySide6.QtWebEngineCore import qWebEngineChromiumVersion
        chromium = qWebEngineChromiumVersion()
    except ImportError:
        pass
    REPORT_PATH.append(f"- Qt {qVersion()}, PySide6 {PYSIDE}, Chromium {chromium}\n")
    yield v
    v.dirty = False
    v.close()
    shutil.rmtree(TEMPORAL, ignore_errors=True)
    REPORT_PATH.write()


def set_html(v, html, data=None):
    qt.set_html(v, html, data, ms=250)
    _wait_pages(v)


TEMPORAL = pathlib.Path(tempfile.mkdtemp(prefix="furiganar_pagemode_"))


def _wait_pages(v):
    """Wait until page mode has finished computing pages."""
    _pause(420)
    for _ in range(50):
        if js(v, "!pruebas.paginas.pendiente"):
            return
        _pause(100)


def page_mode(v, active):
    """Turn page mode on or off."""
    if v.action_page.isChecked() != active:
        v.action_page.trigger()
    _pause(200)


def calculo(v):
    """Return page mode's calculation: pages, milliseconds and lines."""
    return js(v, """(() => { const c = resultadoPaginas; return c && {paginas: c.paginas, ms: c.ms,
        lineas: c.lineas.map((l) => ({texto: l.texto, bloque: l.bloque}))}; })()""")


def pdf_texts(v, name):
    """Return the page texts of the app's PDF (A4, 15 mm), with no readings."""
    path = TEMPORAL / name
    js(v, "(mostrarFurigana(false), true)")
    ok = _wait(lambda: v._export_pdf_to(path), v.view.page().pdfPrintingFinished)[1]
    js(v, "(mostrarFurigana(true), true)")
    assert ok, f"printToPdf falló: {path}"
    doc = QPdfDocument()
    doc.load(str(path))
    texts = [doc.getAllText(i).text() for i in range(doc.pageCount())]
    doc.close()
    return texts


def _pdf_lines(page_texts):
    """Return the text lines of a PDF's first page (spaces stripped)."""
    return [pp.normalize(x) for x in page_texts[0].splitlines() if pp.normalize(x)]


def _diagnostics(v):
    """Collect data to understand a screen/PDF mismatch."""
    REPORT_PATH.append("\n## Diagnóstico\n")
    page_mode(v, False)
    set_html(v, pp.texts()["solo párrafos"])
    d = js(v, """({dpr: devicePixelRatio, ancho: innerWidth, fuente: getComputedStyle(editor).fontFamily,
                  tamano: getComputedStyle(editor).fontSize, interlineado: getComputedStyle(editor).lineHeight})""")
    REPORT_PATH.append(f"- devicePixelRatio {d['dpr']}, zoom de Qt {v.view.zoomFactor()}, ventana {d['ancho']} px, "
                   f"letra {d['tamano']} / {d['interlineado']}, fuente {d['fuente']}")
    pdf = pdf_texts(v, "diag.pdf")
    pdf_lines = _pdf_lines(pdf)
    doc = QPdfDocument()
    doc.load(str(TEMPORAL / "diag.pdf"))
    size = doc.pagePointSize(0)
    boxes = []
    for j in range(60):
        sel = doc.getSelectionAtIndex(0, j, 1)
        if sel.text().strip():
            b = sel.boundingRectangle()
            boxes.append((sel.text(), b.left(), b.right(), b.top()))
    doc.close()
    first = [c for c in boxes if abs(c[3] - boxes[0][3]) < 2]
    REPORT_PATH.append(f"- PDF: hoja {size.width():.2f} × {size.height():.2f} pt; primera letra en x = {first[0][1]:.2f} pt; "
                   f"última de la primera línea ({len(first)} letras) acaba en x = {first[-1][2]:.2f} pt; "
                   f"ancho de una letra {first[0][2] - first[0][1]:.3f} pt; "
                   f"paso medio {(first[-1][1] - first[0][1]) / max(1, len(first) - 1):.3f} pt "
                   f"(20 px = 15 pt; 180 mm = 510,24 pt)")
    screen = js(v, """(() => { const t = editor.querySelector('div').firstChild; const r = document.createRange();
        const x = (i) => { r.setStart(t, i); r.setEnd(t, i + 1); return r.getBoundingClientRect(); };
        const a = x(0), b = x(10); return {ancho: a.width, paso: (b.left - a.left) / 10,
        editor: editor.getBoundingClientRect().width}; })()""")
    REPORT_PATH.append(f"- Pantalla: ancho de una letra {screen['ancho']:.3f} px, paso medio {screen['paso']:.3f} px, "
                   f"editor {screen['editor']:.3f} px")
    js(v, f"""(() => {{ const st = document.createElement('style'); st.id = 'referencia';
        st.textContent = {json.dumps(pp.css_page_mode(210, 15))}; document.head.append(st); editor.blur(); return true; }})()""")
    reference = js(v, f"({pp.JS_PAGINAS})([{(297 - 30) * pp.PX_POR_MM}, false])")
    reference_width = js(v, "editor.getBoundingClientRect().width")
    js(v, "(document.getElementById('referencia').remove(), true)")
    r = pp.compare(reference, pdf)
    REPORT_PATH.append(f"- Método de referencia en esta vista: {r['paginas_calc']} / {r['paginas_pdf']} páginas, "
                   f"desvío {r['desvio_max']}; ancho del editor {reference_width:.3f} px")
    page_mode(v, True)
    _wait_pages(v)
    c = calculo(v)
    r2 = pp.compare(c, pdf)
    mode_width = js(v, "editor.getBoundingClientRect().width")
    REPORT_PATH.append(f"- Modo página: {r2['paginas_calc']} / {r2['paginas_pdf']} páginas, desvío {r2['desvio_max']}; "
                   f"ancho del editor {mode_width:.3f} px")
    screen_lines = [pp.normalize(l["texto"]) for l in c["lineas"][:12]]
    reference_lines = [pp.normalize(l["texto"]) for l in reference["lineas"][:12]]
    REPORT_PATH.append("\n| # | Pantalla (modo página) | Referencia | PDF |\n|---|---|---|---|")
    for i in range(12):
        f = lambda xs: (f"{len(xs[i])}: {xs[i][:6]}…{xs[i][-4:]}" if i < len(xs) else "—")  # noqa: E731
        REPORT_PATH.append(f"| {i + 1} | {f(screen_lines)} | {f(reference_lines)} | {f(pdf_lines)} |")
    REPORT_PATH.append("")
    page_mode(v, False)


def test_menu_and_button(window, saved_settings):
    v = window
    view_menu = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == "Ver")
    action = next((a for a in view_menu.actions() if a.text().replace("&", "") == "Modo página"), None)
    ok = check("Ver → Modo página, marcable, con Ctrl+Alt+P", action is v.action_page and action.isCheckable()
               and action.shortcut().toString() == "Ctrl+Alt+P", action and action.shortcut().toString())
    set_html(v, pp.texts()["con títulos"])
    page_mode(v, False)
    ok &= check("botón de la barra de estado: «Continuo»", v.page_button.text() == "Continuo", v.page_button.text())
    v.page_button.click()
    _pause(300)
    info = js(v, "infoPaginas()")
    ok &= check("pulsar el botón pone el modo página: «Página», hojas en el editor",
                v.action_page.isChecked() and v.page_button.text() == "Página" and info["activo"] and info["paginas"] == 8,
                repr(info))
    ok &= check("se recuerda en QSettings (vista/pagina)",
                saved_settings.value("vista/pagina", False, type=bool) is True)
    ok &= check("cambiar de modo no marca el documento como cambiado", not v.dirty)
    before = js(v, "htmlDocumento()")
    page_mode(v, False)
    ok &= check("volver a continuo: el documento es el mismo, sin hojas ni reglas",
                js(v, "htmlDocumento()") == before and js(v, "pruebas.paginas.reglas().length") == 0
                and not js(v, "infoPaginas()")["activo"] and not v.dirty)
    assert ok


def test_vertical(window):
    v = window
    set_html(v, pp.texts()["con títulos"])
    page_mode(v, True)
    v.action_vertical.setChecked(True)
    _pause(300)
    info = js(v, "infoPaginas()")
    ok = check("en vertical: menú y botón desactivados, el editor se ve continuo",
               not v.action_page.isEnabled() and not v.page_button.isEnabled() and not info["activo"]
               and v.action_page.isChecked(), repr(info))
    ok &= check("en vertical, la pista del botón lo explica", "solo" in v.page_button.toolTip(), v.page_button.toolTip())
    v.action_vertical.setChecked(False)
    _pause(300)
    info = js(v, "infoPaginas()")
    ok &= check("al volver a horizontal: activados y otra vez en modo página",
                v.action_page.isEnabled() and v.page_button.isEnabled() and info["activo"] and info["paginas"] == 8,
                repr(info))
    assert ok


def test_pages_match_pdf(window):
    """The decisive check: the screen pages are the app's PDF pages."""
    v = window
    _diagnostics(v)
    REPORT_PATH.append("\n## Pantalla frente al PDF (printToPdf, A4, 15 mm)\n")
    REPORT_PATH.append("| Texto | Hojas en pantalla | Páginas del PDF | Desvío máximo | Coincide | Cálculo |")
    REPORT_PATH.append("|---|---|---|---|---|---|")
    cases = [(name, pp.texts()[name], None) for name in ("largo (informativo)", "con furigana", "con salto manual", "con títulos")]
    cases.append(("largo con furigana al 60 %", pp.texts()["largo (informativo)"],
                  dict(document.DEFAULT_DATA, furigana=60)))
    ok = True
    for name, html, data in cases:
        page_mode(v, True)
        set_html(v, html, data)
        c = calculo(v)
        r = pp.compare(c, pdf_texts(v, "natural.pdf"))
        _wait_pages(v)
        REPORT_PATH.append(f"| {name} | {r['paginas_calc']} | {r['paginas_pdf']} | {r['desvio_max']} | "
                       f"{'sí' if r['coincide'] else 'NO'} | {c['ms']:.0f} ms |")
        ok &= r["coincide"] and r["integro"]
        if not r["coincide"]:
            bad = [d for d in r["detalle"] if d["desvio"]][:3]
            REPORT_PATH.append("  - " + "; ".join(f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})"
                                              for d in bad))
        view = js(v, f"({pp.JS_VIEW})()")
        ok &= check(f"{name}: cada línea en la caja de su hoja", view["malas"] == 0 and view["huecos"],
                    f"{view['hojas']} hojas, {view['malas']} fuera")
    REPORT_PATH.append("")
    ok &= check("las hojas de la pantalla son las páginas del PDF en todos los textos (desvío 0)", ok)
    set_html(v, pp.texts()["con salto manual"])
    with_mode = pdf_texts(v, "con_modo.pdf")
    page_mode(v, False)
    without_mode = pdf_texts(v, "sin_modo.pdf")
    ok &= check("el PDF sale igual con el modo página que sin él", with_mode == without_mode, f"{len(with_mode)} y {len(without_mode)} páginas")
    assert ok


def test_table_rows_match_pdf(window):
    """A 50-row table that crosses sheets: each sheet starts with the same row as its page of the app's PDF."""
    v = window
    REPORT_PATH.append("\n## Tabla de 50 filas: pantalla frente al PDF (printToPdf)\n")
    REPORT_PATH.append("| Párrafos delante | Hojas | Páginas | Fila que empieza cada hoja | Primera fila de cada página | Coincide |")
    REPORT_PATH.append("|---|---|---|---|---|---|")
    rows = "".join(f"<tr><td><div>R{r}</div></td><td><div>{r}-1</div></td>"
                   f"<td><div>{'二行<br>目' if r % 13 == 5 else r}</div></td></tr>" for r in range(50))
    paragraph = "<div>" + "日本語の文章をここに書きます。" * 6 + "</div>"
    page_mode(v, True)
    ok = True
    for n in (0, 3, 7, 14):
        set_html(v, paragraph * n + f"<table><tbody>{rows}</tbody></table><div>後</div>")
        screen = js(v, """(() => { const c = resultadoPaginas; return c.paginas.map((k) => {
            const u = c.unidades[c.lineas[k].bloque]; return u.tabla ? u.fila : null; }); })()""")
        pdf = pdf_texts(v, f"tabla_{n}.pdf")
        first = [int(m.group(1)) if (m := re.search(r"R(\d+)", t)) else None for t in pdf]
        same = len(screen) == len(pdf) and all(f is None or f == p for f, p in zip(screen, first, strict=False))
        REPORT_PATH.append(f"| {n} | {len(screen)} | {len(pdf)} | {screen} | {first} | {'sí' if same else 'NO'} |")
        ok &= same
        view = js(v, f"({pp.JS_VIEW})()")
        ok &= check(f"tabla tras {n} párrafos: cada línea en la caja de su hoja", view["malas"] == 0 and view["huecos"],
                    f"{view['hojas']} hojas, {view['malas']} fuera")
    REPORT_PATH.append("")
    ok &= check("una tabla que cruza hojas: cada hoja empieza con la misma fila que su página del PDF", ok)
    page_mode(v, False)
    assert ok


def test_zoom(window):
    v = window
    set_html(v, pp.texts()["largo (informativo)"])
    page_mode(v, True)
    _wait_pages(v)
    base = calculo(v)["paginas"]
    REPORT_PATH.append(f"- (zoom 100 %: letras de las primeras líneas "
                   f"{js(v, 'resultadoPaginas.lineas.slice(0, 6).map((l) => l.texto.length)')})")
    ok = True
    for step, name in ((-1, "90 %"), (3, "125 %")):
        v.change_zoom(0)
        v.change_zoom(step)
        _wait_pages(v)
        other = calculo(v)["paginas"]
        letters = js(v, "resultadoPaginas.lineas.slice(0, 6).map((l) => l.texto.length)")
        REPORT_PATH.append(f"- (zoom {round(v.zoom * 100)} %: letras de las primeras líneas {letters})")
        view = js(v, f"({pp.JS_VIEW})()")
        ok &= check(f"zoom {name} ({round(v.zoom * 100)} %): las mismas hojas que al 100 %",
                    other == base and view["malas"] == 0, f"{len(other)} y {len(base)} hojas, {view['malas']} líneas fuera")
    ok &= check("en modo página Qt se queda al 100 % y el editor amplía la vista",
                v.view.zoomFactor() == 1.0 and js(v, "zoomEfectivo()") == v.zoom, f"{v.view.zoomFactor()} / {v.zoom}")
    page_mode(v, False)
    ok &= check("en modo continuo el zoom vuelve a ser el de Qt",
                abs(v.view.zoomFactor() - v.zoom) < 1e-6 and js(v, "zoomEfectivo()") == 1, f"{v.view.zoomFactor()}")
    page_mode(v, True)
    v.change_zoom(0)
    _wait_pages(v)
    assert ok


def test_write(window):
    v = window
    set_html(v, pp.texts()["largo (informativo)"])
    page_mode(v, True)
    _wait_pages(v)
    ok = True
    steps = [
        ("una letra al principio de la hoja 5", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[4]];"
         " pruebas.cursorEnDom(l.nodo, l.ini);"
         " document.execCommand('insertText', false, 'あ'); return true; })()"),
        ("una línea más en la hoja 3", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[2] + 2];"
         " pruebas.cursorEnDom(l.nodo, l.ini);"
         " document.execCommand('insertText', false, 'か'.repeat(40)); return true; })()"),
        ("Intro en la hoja 2", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[1] + 1];"
         " pruebas.cursorEnDom(l.nodo, l.ini);"
         " pruebas.tecla('Enter'); return true; })()"),
        ("deshacer", "(pruebas.deshacer(), true)"),
    ]
    for name, code in steps:
        js(v, code)
        _wait_pages(v)
        r = js(v, """(() => { const a = resultadoPaginas.paginas.slice(); pruebas.paginas.invalidarPaginas(); const b = pruebas.paginas.paginar();
            return {igual: a.length === b.paginas.length && a.every((x, i) => x === b.paginas[i]), n: a.length}; })()""")
        view = js(v, f"({pp.JS_VIEW})()")
        ok &= check(f"{name}: el cálculo por partes es igual que uno entero y todo cae en su hoja",
                    r["igual"] and view["malas"] == 0, f"{r['n']} hojas, {view['malas']} líneas fuera")
    ok &= check("write sí marca el documento como cambiado (como siempre)", v.dirty)
    assert ok


def test_timings(window):
    v = window
    rng = random.Random(3)
    page_mode(v, False)
    set_html(v, "".join(pp._length(rng) for _ in range(3)))
    page_mode(v, True)
    _wait_pages(v)
    enter, n = js(v, """(() => { modoPagina(false); const t0 = performance.now(); const r = modoPagina(true);
        return [performance.now() - t0, r.paginas]; })()""")
    total = {"paginas": n}
    measurements = {"entrar en modo página": enter}
    for name, code in [
        ("una letra en la hoja 51", "document.execCommand('insertText', false, 'あ')"),
        ("una línea más en la hoja 50", "document.execCommand('insertText', false, 'か'.repeat(40))"),
    ]:
        js(v, "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[50]];"
              " pruebas.cursorEnDom(l.nodo, l.ini);"
              f" {code}; return true; }})()")
        before = js(v, "pruebas.paginas.invalidaciones")
        _wait_pages(v)
        measurements[f"recalcular tras {name}"] = calculo(v)["ms"]
        parts = js(v, "Object.assign({}, resultadoPaginas.partes, resultadoPaginas.partesDibujar)")
        REPORT_PATH.append(f"- ({name}: {js(v, 'resultadoPaginas.medidos')} párrafos medidos, "
                       f"{js(v, 'pruebas.paginas.invalidaciones') - before} veces se olvidó todo; por partes: "
                       + ", ".join(f"{k} {ms:.0f} ms" for k, ms in parts.items()) + ")")
    REPORT_PATH.append(f"\n## Tiempos con {total['paginas']} hojas\n")
    for k, ms in measurements.items():
        REPORT_PATH.append(f"- {k}: {ms:.0f} ms")
    ok = check("más de 100 hojas", total["paginas"] > 100, str(total["paginas"]))
    ok &= check("recalcular tras una letra: menos de 300 ms", measurements["recalcular tras una letra en la hoja 51"] < 300)
    ok &= check("recalcular cuando se mueven todas las hojas de detrás: menos de 300 ms",
                measurements["recalcular tras una línea más en la hoja 50"] < 300)

    keystrokes = ("(() => { const t0 = performance.now();"
                  " for (let i = 0; i < 40; i++) { document.execCommand('insertText', false, 'あ'); editor.getBoundingClientRect(); }"
                  " return (performance.now() - t0) / 40; })()")
    go = ("(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[50] + 1];"
          " pruebas.cursorEnDom(l.nodo, l.ini);"
          " return true; })()")
    in_page_mode = []
    for _ in range(3):
        js(v, go)
        in_page_mode.append(js(v, keystrokes))
        _wait_pages(v)
    js(v, go)
    page_mode(v, False)
    in_continuous = min(js(v, keystrokes) for _ in range(3))
    in_page_mode = min(in_page_mode)
    REPORT_PATH.append(f"- write: {in_page_mode:.1f} ms por tecla en modo página y {in_continuous:.1f} ms en continuo")
    ok &= check("write en modo página: menos de 50 ms por tecla", in_page_mode < 50, f"{in_page_mode:.1f} ms")
    ok &= check("write en modo continuo: menos de 50 ms por tecla", in_continuous < 50, f"{in_continuous:.1f} ms")
    v.dirty = False
    assert ok


def _action(v, menu, text):
    """Return the action called `text` of the top-level menu `menu`."""
    menu_obj = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == menu)
    return next((a for a in menu_obj.actions() if a.text().replace("&", "") == text), None)


def test_numbering(window, monkeypatch):
    """Check the numbering dialog and the `numeracion` key of the data."""
    v = window
    from furiganar.ui import main_window as mw

    action = _action(v, "Formato", "Numeración de páginas…")
    ok = check("Formato → Numeración de páginas…", action is not None)
    set_html(v, pp.texts()["con títulos"])
    page_mode(v, True)
    v.dirty = False
    seen = []

    class Dialog(mw.NumberingDialog):
        answer = None

        def exec(self):
            seen.append({"activa": self.active_check.isChecked(), "previa": self.preview.text(),
                         "posicion": self.position_combo.currentData(), "formato": self.format_combo.currentData(),
                         "inicio": self.start_spin.value()})
            if Dialog.answer is None:
                return 0
            answer = Dialog.answer
            self.position_combo.setCurrentIndex(self.position_combo.findData(answer["posicion"]))
            self.format_combo.setCurrentIndex(self.format_combo.findData(answer["formato"]))
            self.start_spin.setValue(answer["inicio"])
            self.first_line_spin.setChecked(answer["primera"])
            self.prefix.setText(answer["prefijo"])
            self.suffix.setText(answer["sufijo"])
            self.total_check.setChecked(answer["total"])
            seen[-1]["previa_despues"] = self.preview.text()
            return 1

    monkeypatch.setattr(mw, "NumberingDialog", Dialog)
    before = js(v, "htmlDocumento()")
    action.trigger()
    ok &= check("en un documento sin numeración el diálogo abre con la casilla marcada, abajo al centro, 1 2 3",
                seen[-1]["activa"] and seen[-1]["posicion"] == "abajo-centro" and seen[-1]["formato"] == "arabe"
                and seen[-1]["inicio"] == 1, repr(seen[-1]))
    ok &= check("Cancelar no cambia nada", not v.data["numeracion"]["activa"] and not v.dirty)

    Dialog.answer = {"posicion": "abajo-derecha", "formato": "kanji", "inicio": 9, "primera": False,
                     "prefijo": "- ", "sufijo": " -", "total": True}
    action.trigger()
    _pause(200)
    expected = {"activa": True, **Dialog.answer}
    ok &= check("la vista previa del diálogo usa las opciones elegidas",
                seen[-1]["previa_despues"].startswith("—") and "- 十 / 十二 -" in seen[-1]["previa_despues"],
                seen[-1]["previa_despues"])
    ok &= check("Aceptar pone la numeración en los datos del documento", v.data["numeracion"] == expected,
                repr(v.data["numeracion"]))
    ok &= check("cambiar la numeración marca el documento como cambiado", v.dirty)
    ok &= check("cambiar la numeración no toca el texto", js(v, "htmlDocumento()") == before)
    total = js(v, "resultadoPaginas.p0.length")
    numbers = js(v, "[...document.querySelectorAll('#numeros .hoja')].map((h) => h.textContent)")
    ok &= check("las hojas llevan los números de los datos",
                numbers == [document.number_text(expected, k, total) for k in range(total)], f"{numbers[:3]} …")
    css_class = js(v, "document.querySelector('#numeros .numero').className")
    ok &= check("en la posición elegida", css_class == "numero abajo derecha", css_class)

    path = TEMPORAL / "numerado.html"
    _wait(lambda fin: v._write(path, fin))
    html, data = document.load(str(path))
    ok &= check("se guarda en el archivo (clave numeracion)", data["numeracion"] == expected)
    v._set_content("", None)
    _pause(300)
    ok &= check("un documento nuevo no tiene numeración",
                not v.data["numeracion"]["activa"] and js(v, "document.querySelectorAll('#numeros .numero').length") == 0)
    v._set_content(html, path, data)
    _pause(300)
    _wait_pages(v)
    numbers = js(v, "[...document.querySelectorAll('#numeros .hoja')].map((h) => h.textContent)")
    ok &= check("al abrirlo, las hojas vuelven a llevar sus números",
                numbers == [document.number_text(expected, k, total) for k in range(total)], f"{numbers[:3]} …")
    Dialog.answer = None
    monkeypatch.setattr(Dialog, "exec", lambda self: (self.active_check.setChecked(False), 1)[1])
    v.dirty = False
    action.trigger()
    _pause(200)
    ok &= check("desmarcar la casilla quita los números (y marca el documento como cambiado)",
                not v.data["numeracion"]["activa"] and v.dirty
                and js(v, "document.querySelectorAll('#numeros .numero').length") == 0)
    v.dirty = False
    page_mode(v, False)
    assert ok


def test_numbers_in_pdf(window):
    """Check that the app's PDF carries the same numbers as the screen."""

    v = window
    REPORT_PATH.append("\n## Números de página: pantalla frente al PDF\n")
    REPORT_PATH.append("| Texto | Numeración | Hojas | Páginas | Primeros números del PDF | Desvío en x |")
    REPORT_PATH.append("|---|---|---|---|---|---|")
    cases = [
        ("largo (informativo)", {"activa": True, "formato": "kanji", "inicio": 9, "primera": False,
                                 "prefijo": "- ", "sufijo": " -", "total": True}),
        ("con títulos", {"activa": True}),
        ("con títulos", {"activa": True, "posicion": "arriba-derecha", "formato": "ancho", "total": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-izquierda", "prefijo": "p. "}),
    ]
    page_mode(v, True)
    ok = True
    for i, (name, raw) in enumerate(cases):
        data = document.normalize({"numeracion": raw})
        set_html(v, pp.texts()[name], data)
        on_screen = js(v, f"({pp.JS_NUMEROS})()")
        path = TEMPORAL / f"numeros_{i}.pdf"
        js(v, "(mostrarFurigana(false), true)")
        done = _wait(lambda: v._export_pdf_to(path), v.view.page().pdfPrintingFinished)[1]
        js(v, "(mostrarFurigana(true), true)")
        pdf = qt.pdf_bands(path)
        side = data["numeracion"]["posicion"].split("-")[0]
        a = [x["texto"].replace(" ", "") for x in on_screen]
        b = [q[side] for q in pdf]
        deviations = [q["x"][0] * 25.4 / 72 - x["x"] for x, q in zip(on_screen, pdf) if x["texto"] and q["x"]]
        deviation = max(deviations, key=abs, default=0)
        REPORT_PATH.append(f"| {name} | {raw} | {len(on_screen)} | {len(pdf)} | {' · '.join(b[:3])} | {deviation:+.2f} mm |")
        ok &= check(f"{name}: cada página del PDF lleva el número de su hoja",
                    done and a == b, f"{a[:3]} / {b[:3]}")
        ok &= check(f"{name}: en el mismo sitio que en pantalla (desvío < 1,5 mm)", abs(deviation) < 1.5,
                    f"{deviation:+.2f} mm")
    set_html(v, pp.texts()["con títulos"])
    page_mode(v, False)
    assert ok


def _read_statistics(v):
    """Open View → Statistics, return the table text and close it."""
    from PySide6.QtWidgets import QMessageBox

    seen = []

    def read_and_close():
        box = QApplication.activeModalWidget()
        if isinstance(box, QMessageBox):
            seen.append(box.text())
            box.accept()

    QTimer.singleShot(600, read_and_close)
    v.show_statistics()
    _pause(1000)
    return seen[0] if seen else ""


def test_go_to_page(window, monkeypatch):
    """Check Page X of Y, Go to page and the pages in Statistics."""
    from PySide6.QtTest import QTest

    from furiganar.ui import main_window as mw

    v = window
    action = _action(v, "Editar", "Ir a página…")
    ok = check("Editar → Ir a página…, con Ctrl+G",
               action is not None and action.shortcut().toString() == "Ctrl+G",
               action and action.shortcut().toString())
    set_html(v, pp.texts()["largo (informativo)"])
    page_mode(v, False)
    _pause(300)
    ok &= check("en modo continuo no se ve «Página X de Y»", v.page_label.isHidden())

    requests = []

    def get_int(_parent, _title, tag_name, value, minimum, maximum, *rest):
        requests.append((tag_name, value, minimum, maximum))
        return 5, True

    monkeypatch.setattr(mw.QInputDialog, "getInt", get_int)
    action.trigger()
    _pause(500)
    total = js(v, "resultadoPaginas.p0.length")
    ok &= check("Ctrl+G en modo continuo pasa a modo página y pregunta de 1 a Y",
                v.action_page.isChecked() and requests and requests[-1][2:] == (1, total), repr(requests[-1:]))
    ok &= check("Ir a página lleva el cursor a la hoja pedida y la barra dice «Página 5 de Y»",
                js(v, "infoPaginas().actual") == 5 and v.page_label.text() == f"Página 5 de {total}"
                and not v.page_label.isHidden(), v.page_label.text())
    ok &= check("Ir a página no marca el documento como cambiado", not v.dirty)

    v.activateWindow()
    v.raise_()
    v.view.setFocus()
    _pause(300)
    if QApplication.activeWindow() is v:
        QTest.keyClick(v.view.focusProxy() or v.view, Qt.Key.Key_G, Qt.KeyboardModifier.ControlModifier)
        _pause(500)
        ok &= check("Ctrl+G pulsado en el editor abre Ir a página", len(requests) == 2, f"{len(requests)} veces")
    else:
        REPORT_PATH.append("- (Ctrl+G pulsado en el editor: sin comprobar, la ventana de la prueba no está "
                       "activa; se comprueba a mano)")
    del requests[1:]

    js(v, "(irAPagina(12), true)")
    _pause(500)
    ok &= check("«Página X de Y» sigue al cursor", v.page_label.text() == f"Página 12 de {total}",
                v.page_label.text())
    js(v, "(() => { for (let i = 0; i < 30; i++) pruebas.tecla('Enter'); return true; })()")
    _wait_pages(v)
    _pause(300)
    total2 = js(v, "resultadoPaginas.p0.length")
    ok &= check("al cambiar el número de hojas, Y se pone al día", total2 > total
                and v.page_label.text().endswith(f" de {total2}"), v.page_label.text())
    js(v, "(pruebas.deshacer(), true)")
    _wait_pages(v)

    text = _read_statistics(v)
    total = js(v, "resultadoPaginas.p0.length")
    ok &= check("Estadísticas da las páginas A4 del modo página",
                "Páginas A4 (modo página)" in text and f">{total}<" in text, text[-300:])
    page_mode(v, False)
    text = _read_statistics(v)
    ok &= check("fuera del modo página, Estadísticas lo dice en vez de dar un número",
                "activa el modo página" in text, text[-200:])

    v.action_vertical.setChecked(True)
    _pause(300)
    before = len(requests)
    action.trigger()
    _pause(300)
    ok &= check("en vertical, Ir a página avisa (el modo página es solo horizontal)",
                len(requests) == before and "horizontal" in v.statusBar().currentMessage()
                and v.page_label.isHidden(), v.statusBar().currentMessage())
    v.action_vertical.setChecked(False)
    _pause(300)
    page_mode(v, False)
    v.dirty = False
    assert ok
