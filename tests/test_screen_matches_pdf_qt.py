"""Page mode on PySide6's Chromium: what Playwright cannot test."""
import json
import re
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
pytest.importorskip("PySide6.QtPdf")

import pages_common as pp  # noqa: E402
import qt_common as qt  # noqa: E402
from PySide6 import __version__ as PYSIDE  # noqa: E402
from PySide6.QtCore import QMarginsF, QSizeF, Qt, QUrl, qVersion  # noqa: E402
from PySide6.QtGui import QPageLayout, QPageSize  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402

from furiganar.document import DEFAULT_DATA, data_css  # noqa: E402

pytestmark = pytest.mark.qt

LIMITE = 60000
REPORT_PATH = qt.Report("test_screen_matches_pdf_qt")
OUTPUT = REPORT_PATH.output
_pdf_bands = qt.pdf_bands


def _wait(starter, signal=None, limit=LIMITE):
    return qt.wait_for(starter, signal, limit)


def _pause(ms):
    qt.pause(ms)


@pytest.fixture(scope="module")
def vistas(bot):
    editor, probe = View(), View()
    yield editor, probe
    REPORT_PATH.write()


URL_EDITOR = QUrl.fromLocalFile(str(pp.POR_DEFECTO))
IDS = {"A4": "A4", "A5": "A5", "B6 JIS": "JisB6"}


class View:
    """A hidden QWebEngineView with synchronous helpers."""

    def __init__(self):
        self.v = QWebEngineView()
        self.v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.v.resize(1100, 800)
        self.v.show()
        self.v.setZoomFactor(1.0)

    def js(self, code):
        return _wait(lambda done: self.v.page().runJavaScript(code, 0, done))[0]

    def load(self, url=None, html=None):
        page = self.v.page()
        if html is None:
            _wait(lambda: page.load(url), page.loadFinished)
        else:
            _wait(lambda: page.setHtml(html, QUrl("file:///")), page.loadFinished)
        for _ in range(50):
            if self.js("document.fonts.status") == "loaded":
                break
            _pause(100)

    def pdf(self, path, width, height, margin, name=None):
        size_id = getattr(QPageSize.PageSizeId, IDS.get(name, ""), None)
        page_size = QPageSize(size_id) if size_id is not None else QPageSize(QSizeF(width, height), QPageSize.Unit.Millimeter)
        layout = QPageLayout(page_size, QPageLayout.Orientation.Portrait,
                             QMarginsF(margin, margin, margin, margin), QPageLayout.Unit.Millimeter)
        page = self.v.page()
        ok = _wait(lambda: page.printToPdf(str(path), layout), page.pdfPrintingFinished)[1]
        assert ok, f"printToPdf falló: {path}"
        return path


def _read_pdf(path):
    doc = QPdfDocument()
    doc.load(str(path))
    return doc


def _pdf_texts(path):
    doc = _read_pdf(path)
    texts = [doc.getAllText(i).text() for i in range(doc.pageCount())]
    doc.close()
    return texts


def _chromium_version(view):
    try:
        from PySide6.QtWebEngineCore import qWebEngineChromiumVersion
        return qWebEngineChromiumVersion()
    except ImportError:
        ua = view.js("navigator.userAgent")
        m = re.search(r"Chrome/([\d.]+)", ua or "")
        return m[1] if m else "desconocida"


def _prepare(view, html, width, margin):
    view.load(URL_EDITOR)
    args = json.dumps([html, data_css(DEFAULT_DATA), pp.css_page_mode(width, margin)])
    view.js(f"""(([html, css, modo]) => {{
        ponerContenido(html);
        aplicarCSSDatos(css);
        aplicarTema("claro");
        const st = document.createElement("style");
        st.textContent = modo;
        document.head.append(st);
        editor.blur();
        return true;
    }})({args})""")


def _calculate(view, height, force=False):
    text = view.js(f"""(() => {{
        try {{ return JSON.stringify(({pp.JS_PAGINAS})({json.dumps([height, force])})); }}
        catch (e) {{ return JSON.stringify({{error: String(e && e.stack || e)}}); }}
    }})()""")
    r = json.loads(text) if text else {"error": "runJavaScript no devolvió nada"}
    assert "error" not in r, f"El script de páginas falló en este Chromium: {r['error']}"
    r["paginas"] = [int(k) for k in r["paginas"]]
    return r


def _real_height(probe, width, height, margin, name, tmp):
    """Measure the real usable height like pp.alto_real: tallest block fitting one page, + 1 px."""
    def one_page(x):
        probe.load(html=f"<body style='margin:0'><div style='height:{x}px'></div>"
                          "<div style='height:1px'><span style='display:inline-block;height:1px;"
                          "width:1px;vertical-align:top'></span></div></body>")
        doc = _read_pdf(probe.pdf(tmp / "sonda.pdf", width, height, margin, name))
        n = doc.pageCount()
        doc.close()
        return n == 1

    nominal = (height - 2 * margin) * pp.PX_POR_MM
    lo, hi = nominal - 10, nominal + 10
    while hi - lo > 1 / 32:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if one_page(m) else (lo, m)
    return lo + 1


def _height_window(editor, nominal, width, margin, pdfs, step=0.25, reach=4):
    """Heights around nominal where B yields the same pages as the PDF."""
    steps = [i * step for i in range(-int(reach / step), int(reach / step) + 1)]
    valid = dict.fromkeys(steps, True)
    for html, texts in pdfs.values():
        _prepare(editor, html, width, margin)
        for d in steps:
            if valid[d]:
                r = pp.compare(_calculate(editor, nominal + d), texts)
                valid[d] = r["coincide"] and r["desvio_max"] == 0
    good = [d for d in steps if valid[d]]
    if not good:
        return "Ventana de altos con las mismas páginas: ninguna."
    return (f"Ventana de altos con las mismas páginas en los seis textos: de {good[0]:+.2f} a "
            f"{good[-1]:+.2f} px sobre el nominal (probado de −{reach} a +{reach} en pasos de {step}"
            + ("; hay huecos" if len(good) != round((good[-1] - good[0]) / step) + 1 else "") + ").")


def test_page_breaks(vistas, tmp_path):
    editor, probe = vistas
    REPORT_PATH.append("# Modo página con el Chromium de PySide6 (test_screen_matches_pdf_qt.py)\n")
    REPORT_PATH.append(f"- Fecha: {time.strftime('%Y-%m-%d %H:%M')}")
    REPORT_PATH.append(f"- Qt {qVersion()}, PySide6 {PYSIDE}, Chromium {_chromium_version(editor)}")
    editor.load(URL_EDITOR)
    REPORT_PATH.append(f"- devicePixelRatio de la pantalla: {editor.js('window.devicePixelRatio')}")
    REPORT_PATH.append(f"- Fuente del editor: {editor.js('getComputedStyle(editor).fontFamily')}\n")

    b_a4 = False
    for name, width, height, margin in pp.PAGINAS:
        probe_height = _real_height(probe, width, height, margin, name, tmp_path)
        nominal = (height - 2 * margin) * pp.PX_POR_MM
        res, pdfs = {}, {}
        for text_id, html in pp.texts().items():
            _prepare(editor, html, width, margin)
            calc = _calculate(editor, nominal)
            calc_probe = _calculate(editor, probe_height)
            editor.js("mostrarFurigana(false)")
            texts = _pdf_texts(editor.pdf(tmp_path / "natural.pdf", width, height, margin, name))
            pdfs[text_id] = (html, texts)
            r = pp.compare(calc, texts)
            r["real"] = pp.compare(calc_probe, texts)
            r["ms"] = calc["ms"]
            _prepare(editor, html, width, margin)
            _calculate(editor, nominal, force=True)
            editor.js("mostrarFurigana(false)")
            texts_forced = _pdf_texts(editor.pdf(tmp_path / "forzado.pdf", width, height, margin, name))
            r["reserva"] = pp.compare(calc, texts_forced)
            res[text_id] = r
        if name == "A4":
            b_a4 = all(r["coincide"] and r["desvio_max"] == 0 for r in res.values())
            REPORT_PATH.append(f"**Alto del modo página: el nominal, {nominal:.2f} px** (A4 vertical, 15 mm; "
                           f"enfoque B con este alto: "
                           f"{'todas las páginas iguales' if b_a4 else 'HAY DIFERENCIAS'})\n")
        REPORT_PATH.append(_height_window(editor, nominal, width, margin, pdfs) + "\n")
        title = (f"{name} ({width} × {height} mm, márgenes de {margin} mm): alto útil nominal "
                 f"{nominal:.2f} px, sonda {probe_height:.2f} px")
        REPORT_PATH.append(pp.table(res, title) + "\n")
        long_text = res["largo (informativo)"]
        REPORT_PATH.append(f"Criterio del enfoque B: {'CUMPLE' if pp.criterion(res) else 'NO CUMPLE'}. "
                       f"Plan de reserva: {'todas iguales' if all(r['reserva']['coincide'] for r in res.values()) else 'HAY DIFERENCIAS'}. "
                       f"Cálculo del texto largo ({long_text['paginas_calc']} págs.): {long_text['ms']:.0f} ms.\n")
        for text_id, r in res.items():
            for key, tag_name in (("reserva", "reserva"), ("real", "B con el alto de la sonda")):
                bad = [d for d in r[key]["detalle"] if d["desvio"]][:3]
                if bad:
                    REPORT_PATH.append(f"  - {text_id} ({tag_name}): " + "; ".join(
                        f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})" for d in bad))
    assert b_a4, f"En A4 el enfoque B con el alto nominal no da las mismas páginas: ver {OUTPUT}"


def test_page_css(vistas, tmp_path):
    editor, _ = vistas
    REPORT_PATH.append("\n## @page y cajas de margen (printToPdf con QPageLayout A4, 15 mm)\n")

    def pdf(css):
        editor.load(html=(
            "<html lang='ja'><style>body { margin: 0; font: 20px/2.3 serif }"
            f" {css}</style><body>{pp.CUERPO_PAGE}</body></html>"))
        return editor.pdf(tmp_path / "page.pdf", 210, 297, 15, "A4")

    basics = False
    for name, css, ok in pp.CASOS_PAGE:
        r = _pdf_bands(pdf(css))
        good = bool(r) and len(r) > 10 and bool(ok(r))
        if name == pp.CASOS_PAGE[0][0]:
            basics = good
        sample = " · ".join(p["abajo"] or p["arriba"] or "∅" for p in r[:3])
        if not good and r:
            sample += f" (final del texto de la pág. 1: «{r[0]['bruto']}»)"
        REPORT_PATH.append(f"- {'OK' if good else 'FALLO'}: {name} — {sample} ({len(r)} págs.)")

    n15 = len(_pdf_bands(pdf("")))
    n30 = len(_pdf_bands(pdf("@page { margin: 30mm }")))
    REPORT_PATH.append(f"- Márgenes: con QPageLayout de 15 mm salen {n15} págs.; añadiendo "
                   f"`@page {{ margin: 30mm }}`, {n30} → "
                   + ("mandan los de @page" if n30 > n15 else "mandan los de QPageLayout"))
    doc = _read_pdf(pdf("@page { size: 148mm 210mm }"))
    point_size = doc.pagePointSize(0)
    doc.close()
    REPORT_PATH.append(f"- `@page {{ size: 148mm 210mm }}` con QPageLayout A4: la página sale de "
                   f"{point_size.width():.0f} × {point_size.height():.0f} pt (A4 = 595 × 842, A5 = 420 × 595)")
    assert basics, f"@page no numera las páginas en este Chromium: ver {OUTPUT}"
