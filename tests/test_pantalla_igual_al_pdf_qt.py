"""Modo página (6h.1) con el Chromium de PySide6: lo que Playwright no puede probar.

El estudio de `estudio_modo_pagina.py` se hizo con Chrome (lo común, en `paginas_comun.py`). La app usa el Chromium
que trae PySide6 (otra versión) y exporta con `printToPdf` + `QPageLayout`,
que redondea el tamaño de página por otro camino. Esta prueba repite lo
importante dentro de Qt y escribe el resultado en `tests/datos/test_pantalla_igual_al_pdf_qt.md`:

1. Versiones: Qt, PySide6, Chromium y devicePixelRatio de la pantalla.
2. Alto útil de la página: el nominal (en mm) y el que da la sonda de un bloque
   vacío. En Chrome con Playwright cabía algo más que el nominal; en el Chromium
   de PySide6 el nominal es el que coincide con el PDF, y la sonda no sirve
   (redondea a píxeles enteros). Por eso el modo página usa el alto nominal,
   calculado desde los mm, sin constante medida.
3. Los cinco textos de prueba: enfoque B con el alto nominal (lo que se
   comprueba), con el de la sonda y plan de reserva (aquí solo informan), y la
   ventana de altos que dan las mismas páginas (margen de seguridad).
4. `@page` con cajas de margen: número de página, formatos, empezar en N, sin
   número en la portada, y si mandan los márgenes de `@page` o los de
   `QPageLayout`.

Uso (en el .venv, desde la carpeta del proyecto):
    pytest tests/test_pantalla_igual_al_pdf_qt.py -s
Marcador `qt` (pytest-qt): entra en `pytest -m "not lento"`; abre una ventana
oculta, genera unos cien PDF y tarda uno o dos minutos. Antes,
`prueba_paginas_qt.py` (6i.2, F3.5). Repetirla tras
cada actualización de PySide6: si B con el alto nominal deja de coincidir, avisa.
"""
import json
import re
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
pytest.importorskip("PySide6.QtPdf")

import paginas_comun as pp  # noqa: E402  (textos, script de B y comparación; H-15)
import qt_comun as qt  # noqa: E402
from PySide6 import __version__ as PYSIDE  # noqa: E402
from PySide6.QtCore import QMarginsF, QSizeF, Qt, QUrl, qVersion  # noqa: E402
from PySide6.QtGui import QPageLayout, QPageSize  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402

from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

pytestmark = pytest.mark.qt

LIMITE = 60000  # ms: unos cien PDF
INFORME = qt.Informe("test_pantalla_igual_al_pdf_qt")
SALIDA = INFORME.salida
_franjas = qt.franjas_pdf  # el texto de las franjas de arriba y abajo del PDF, con QtPdf


def _esperar(arrancar, senal=None, limite=LIMITE):
    return qt.esperar(arrancar, senal, limite)


def _pausa(ms):
    qt.pausa(ms)


@pytest.fixture(scope="module")
def vistas(bot):
    editor, sonda = Vista(), Vista()
    yield editor, sonda
    INFORME.escribir()


URL_EDITOR = QUrl.fromLocalFile(str(pp.POR_DEFECTO))
# Tamaños con nombre de QPageSize (como hará la 6g); si no existe, en mm.
IDS = {"A4": "A4", "A5": "A5", "B6 JIS": "JisB6"}


class Vista:
    """Un QWebEngineView oculto, con ayudas síncronas."""

    def __init__(self):
        self.v = QWebEngineView()
        self.v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.v.resize(1100, 800)
        self.v.show()
        self.v.setZoomFactor(1.0)

    def js(self, codigo):
        return _esperar(lambda fin: self.v.page().runJavaScript(codigo, 0, fin))[0]

    def cargar(self, url=None, html=None):
        pagina = self.v.page()
        if html is None:
            _esperar(lambda: pagina.load(url), pagina.loadFinished)
        else:
            _esperar(lambda: pagina.setHtml(html, QUrl("file:///")), pagina.loadFinished)
        for _ in range(50):  # las fuentes se cargan aparte
            if self.js("document.fonts.status") == "loaded":
                break
            _pausa(100)

    def pdf(self, ruta, ancho, alto, margen, nombre=None):
        tam = getattr(QPageSize.PageSizeId, IDS.get(nombre, ""), None)
        tamano = QPageSize(tam) if tam is not None else QPageSize(QSizeF(ancho, alto), QPageSize.Unit.Millimeter)
        layout = QPageLayout(tamano, QPageLayout.Orientation.Portrait,
                             QMarginsF(margen, margen, margen, margen), QPageLayout.Unit.Millimeter)
        pagina = self.v.page()
        ok = _esperar(lambda: pagina.printToPdf(str(ruta), layout), pagina.pdfPrintingFinished)[1]
        assert ok, f"printToPdf falló: {ruta}"
        return ruta


def _leer_pdf(ruta):
    doc = QPdfDocument()
    doc.load(str(ruta))
    return doc


def _textos_pdf(ruta):
    doc = _leer_pdf(ruta)
    textos = [doc.getAllText(i).text() for i in range(doc.pageCount())]
    doc.close()
    return textos


def _version_chromium(vista):
    try:
        from PySide6.QtWebEngineCore import qWebEngineChromiumVersion
        return qWebEngineChromiumVersion()
    except ImportError:
        ua = vista.js("navigator.userAgent")
        m = re.search(r"Chrome/([\d.]+)", ua or "")
        return m[1] if m else "desconocida"


def _preparar(vista, html, ancho, margen):
    vista.cargar(URL_EDITOR)
    args = json.dumps([html, css_de_datos(DATOS_POR_DEFECTO), pp.css_modo_pagina(ancho, margen)])
    vista.js(f"""(([html, css, modo]) => {{
        editor.innerHTML = html;
        anclarRubies();
        aplicarCSSDatos(css);
        aplicarTema("claro");
        const st = document.createElement("style");
        st.textContent = modo;
        document.head.append(st);
        editor.blur();
        return true;
    }})({args})""")


def _calcular(vista, alto, forzar=False):
    # Como en la app: el resultado vuelve como texto JSON (PySide6 no convierte
    # bien los objetos de runJavaScript) y un error de JS se devuelve como texto.
    texto = vista.js(f"""(() => {{
        try {{ return JSON.stringify(({pp.JS_PAGINAS})({json.dumps([alto, forzar])})); }}
        catch (e) {{ return JSON.stringify({{error: String(e && e.stack || e)}}); }}
    }})()""")
    r = json.loads(texto) if texto else {"error": "runJavaScript no devolvió nada"}
    assert "error" not in r, f"El script de páginas falló en este Chromium: {r['error']}"
    r["paginas"] = [int(k) for k in r["paginas"]]
    return r


def _alto_real(sonda, ancho, alto, margen, nombre, tmp):
    """Igual que pp.alto_real: el mayor bloque que cabe en una página, + 1 px."""
    def una_pagina(x):
        sonda.cargar(html=f"<body style='margin:0'><div style='height:{x}px'></div>"
                          "<div style='height:1px'><span style='display:inline-block;height:1px;"
                          "width:1px;vertical-align:top'></span></div></body>")
        doc = _leer_pdf(sonda.pdf(tmp / "sonda.pdf", ancho, alto, margen, nombre))
        n = doc.pageCount()
        doc.close()
        return n == 1

    nominal = (alto - 2 * margen) * pp.PX_POR_MM
    lo, hi = nominal - 10, nominal + 10
    while hi - lo > 1 / 32:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if una_pagina(m) else (lo, m)
    return lo + 1


def _ventana(editor, nominal, ancho, margen, pdfs, paso=0.25, hasta=4):
    """Altos alrededor del nominal con los que B da las mismas páginas que el PDF.

    Se recalcula con otros altos contra los mismos PDF (no hace falta generarlos
    otra vez). Cuanto más ancha la ventana, más margen hay si una versión de
    PySide6 redondea distinto.
    """
    pasos = [i * paso for i in range(-int(hasta / paso), int(hasta / paso) + 1)]
    vale = dict.fromkeys(pasos, True)
    for html, textos in pdfs.values():
        _preparar(editor, html, ancho, margen)  # una carga por texto: B no toca el DOM
        for d in pasos:
            if vale[d]:
                r = pp.comparar(_calcular(editor, nominal + d), textos)
                vale[d] = r["coincide"] and r["desvio_max"] == 0
    bien = [d for d in pasos if vale[d]]
    if not bien:
        return "Ventana de altos con las mismas páginas: ninguna."
    return (f"Ventana de altos con las mismas páginas en los seis textos: de {bien[0]:+.2f} a "
            f"{bien[-1]:+.2f} px sobre el nominal (probado de −{hasta} a +{hasta} en pasos de {paso}"
            + ("; hay huecos" if len(bien) != round((bien[-1] - bien[0]) / paso) + 1 else "") + ").")


def test_saltos_de_pagina(vistas, tmp_path):
    editor, sonda = vistas
    INFORME.append("# Modo página con el Chromium de PySide6 (test_pantalla_igual_al_pdf_qt.py)\n")
    INFORME.append(f"- Fecha: {time.strftime('%Y-%m-%d %H:%M')}")
    INFORME.append(f"- Qt {qVersion()}, PySide6 {PYSIDE}, Chromium {_version_chromium(editor)}")
    editor.cargar(URL_EDITOR)
    INFORME.append(f"- devicePixelRatio de la pantalla: {editor.js('window.devicePixelRatio')}")
    INFORME.append(f"- Fuente del editor: {editor.js('getComputedStyle(editor).fontFamily')}\n")

    b_a4 = False
    for nombre, ancho, alto, margen in pp.PAGINAS:
        real = _alto_real(sonda, ancho, alto, margen, nombre, tmp_path)
        nominal = (alto - 2 * margen) * pp.PX_POR_MM
        res, pdfs = {}, {}
        for texto, html in pp.textos().items():
            _preparar(editor, html, ancho, margen)
            calculo = _calcular(editor, nominal)
            calculo_real = _calcular(editor, real)
            editor.js("editor.classList.add('sin-furigana')")
            textos = _textos_pdf(editor.pdf(tmp_path / "natural.pdf", ancho, alto, margen, nombre))
            pdfs[texto] = (html, textos)
            r = pp.comparar(calculo, textos)
            r["real"] = pp.comparar(calculo_real, textos)
            r["ms"] = calculo["ms"]
            # Plan de reserva: la página es una copia desechable.
            _preparar(editor, html, ancho, margen)
            _calcular(editor, nominal, forzar=True)
            editor.js("editor.classList.add('sin-furigana')")
            textos_f = _textos_pdf(editor.pdf(tmp_path / "forzado.pdf", ancho, alto, margen, nombre))
            # Se compara con el cálculo hecho antes de forzar (mismo texto, mismo alto).
            r["reserva"] = pp.comparar(calculo, textos_f)
            res[texto] = r
        if nombre == "A4":
            b_a4 = all(r["coincide"] and r["desvio_max"] == 0 for r in res.values())
            INFORME.append(f"**Alto del modo página: el nominal, {nominal:.2f} px** (A4 vertical, 15 mm; "
                           f"enfoque B con este alto: "
                           f"{'todas las páginas iguales' if b_a4 else 'HAY DIFERENCIAS'})\n")
        INFORME.append(_ventana(editor, nominal, ancho, margen, pdfs) + "\n")
        titulo = (f"{nombre} ({ancho} × {alto} mm, márgenes de {margen} mm): alto útil nominal "
                  f"{nominal:.2f} px, sonda {real:.2f} px")
        INFORME.append(pp.tabla(res, titulo) + "\n")
        largo = res["largo (informativo)"]
        INFORME.append(f"Criterio del enfoque B: {'CUMPLE' if pp.criterio(res) else 'NO CUMPLE'}. "
                       f"Plan de reserva: {'todas iguales' if all(r['reserva']['coincide'] for r in res.values()) else 'HAY DIFERENCIAS'}. "
                       f"Cálculo del texto largo ({largo['paginas_calc']} págs.): {largo['ms']:.0f} ms.\n")
        for t, r in res.items():
            for clave, etiqueta in (("reserva", "reserva"), ("real", "B con el alto de la sonda")):
                malas = [d for d in r[clave]["detalle"] if d["desvio"]][:3]
                if malas:
                    INFORME.append(f"  - {t} ({etiqueta}): " + "; ".join(
                        f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})" for d in malas))
    assert b_a4, f"En A4 el enfoque B con el alto nominal no da las mismas páginas: ver {SALIDA}"


def test_page_css(vistas, tmp_path):
    editor, _ = vistas
    INFORME.append("\n## @page y cajas de margen (printToPdf con QPageLayout A4, 15 mm)\n")

    def pdf(css):
        editor.cargar(html=(
            "<html lang='ja'><style>body { margin: 0; font: 20px/2.3 serif }"
            f" {css}</style><body>{pp.CUERPO_PAGE}</body></html>"))
        return editor.pdf(tmp_path / "page.pdf", 210, 297, 15, "A4")

    basicos = False
    for nombre, css, ok in pp.CASOS_PAGE:
        r = _franjas(pdf(css))
        bien = bool(r) and len(r) > 10 and bool(ok(r))
        if nombre == pp.CASOS_PAGE[0][0]:
            basicos = bien  # lo mínimo: el número de página sale
        muestra = " · ".join(p["abajo"] or p["arriba"] or "∅" for p in r[:3])
        if not bien and r:
            muestra += f" (final del texto de la pág. 1: «{r[0]['bruto']}»)"
        INFORME.append(f"- {'OK' if bien else 'FALLO'}: {nombre} — {muestra} ({len(r)} págs.)")

    # ¿Mandan los márgenes de @page o los de QPageLayout? Y el tamaño de @page.
    n15 = len(_franjas(pdf("")))
    n30 = len(_franjas(pdf("@page { margin: 30mm }")))
    INFORME.append(f"- Márgenes: con QPageLayout de 15 mm salen {n15} págs.; añadiendo "
                   f"`@page {{ margin: 30mm }}`, {n30} → "
                   + ("mandan los de @page" if n30 > n15 else "mandan los de QPageLayout"))
    doc = _leer_pdf(pdf("@page { size: 148mm 210mm }"))
    tam = doc.pagePointSize(0)
    doc.close()
    INFORME.append(f"- `@page {{ size: 148mm 210mm }}` con QPageLayout A4: la página sale de "
                   f"{tam.width():.0f} × {tam.height():.0f} pt (A4 = 595 × 842, A5 = 420 × 595)")
    assert basicos, f"@page no numera las páginas en este Chromium: ver {SALIDA}"
