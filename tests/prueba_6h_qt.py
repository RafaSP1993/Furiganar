"""Fase 6h dentro de la app (PySide6): el modo página con el Chromium de PySide6.

Construye la ventana de verdad (oculta) y comprueba lo que Playwright no puede:

1. Ver → Modo página (Ctrl+Alt+P) y su botón en la barra de estado; se
   recuerda en QSettings (vista/pagina) y no marca el documento como cambiado.
2. En vertical, el menú y el botón se desactivan y el editor se ve continuo;
   al volver a horizontal, vuelve el modo página.
3. Lo importante: con el Chromium de PySide6 y `printToPdf` + `QPageLayout`
   (A4, 15 mm), las páginas que calcula el modo página son las del PDF
   (pp.comparar: las mismas páginas y desvío 0), con el texto largo de 44
   páginas, con furigana, con saltos manuales y con el furigana al 60 %. Y el
   PDF sale igual con el modo página que sin él.
4. Con zoom (90 % y 125 %) salen las mismas páginas que al 100 %.
5. Escribir: tras la pausa, el cálculo por partes es igual que uno entero y
   cada línea cae en su hoja.
6. Tiempos con más de 100 páginas: el recálculo y, desde la 6h.6, lo que cuesta
   cada tecla en los dos modos (RNF-02).
7. Numeración (RF-41, tarea 3): Formato → Numeración de páginas…, el diálogo
   (con la casilla marcada en un documento sin numeración), los datos del
   documento, que se guardan, marcan el documento como cambiado y numeran las
   hojas sin tocar el texto.
8. Números en el PDF (RF-41, tarea 4): con printToPdf, cada página lleva el
   número de su hoja, en el mismo sitio, también en el texto de 44 páginas.
9. Navegar (RF-42, tarea 5): Editar → Ir a página (Ctrl+G, también pulsada en
   el editor), «Página X de Y» en la barra de estado, Ctrl+G desde el modo
   continuo y en vertical, y las páginas en Estadísticas.

Escribe el resultado en `tests/datos/prueba_6h_qt.md`.

Uso (en el .venv, desde la carpeta del proyecto):
    pytest tests/prueba_6h_qt.py -s
No entra en un `pytest` a secas (el nombre no empieza por test_). Lo deja todo
como estaba: QSettings se copia al empezar y se devuelve al acabar, y las copias
de autorrecuperación van a una carpeta temporal (no se toca %APPDATA%).
"""
import json
import pathlib
import random
import shutil
import sys
import tempfile
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
pytest.importorskip("PySide6.QtPdf")

from PySide6 import __version__ as PYSIDE  # noqa: E402
from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer, qVersion  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prueba_modo_pagina as p6  # noqa: E402  (JS_VISTA)
import estudio_modo_pagina as pp  # noqa: E402  (textos y comparación)

from furiedit import document  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DATOS = RAIZ / "tests/datos"
SALIDA = DATOS / "prueba_6h_qt.md"
INFORME = []
TEMPORAL = pathlib.Path(tempfile.mkdtemp(prefix="furiedit_6h_"))


def _esperar(arrancar, senal=None, limite=60000):
    bucle = QEventLoop()
    caja = []

    def fin(*args):
        caja.append(args)
        bucle.quit()

    if senal is not None:
        senal.connect(fin)
        arrancar()
    else:
        arrancar(fin)
    QTimer.singleShot(limite, bucle.quit)
    bucle.exec()
    if senal is not None:
        senal.disconnect(fin)
    if not caja:
        raise TimeoutError("Qt no respondió a tiempo")
    return caja[0]


def _pausa(ms=150):
    _esperar(lambda fin: QTimer.singleShot(ms, fin))


@pytest.fixture(scope="module")
def ventana():
    app = QApplication.instance() or QApplication([])  # noqa: F841
    ajustes = QSettings("FuriEdit", "FuriEdit")
    copia_ajustes = {k: ajustes.value(k) for k in ajustes.allKeys()}
    from furiedit.ui.main_window import MainWindow

    v = MainWindow(carpeta_recuperacion=TEMPORAL / "recuperacion")
    v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    v.resize(1100, 800)
    v.show()
    if not v._cargado:
        _esperar(lambda: None, v.view.loadFinished)
    _pausa(300)
    v.change_zoom(0)  # al 100 %, sea cual sea el guardado
    if v.acc_vertical.isChecked():
        v.acc_vertical.setChecked(False)
    INFORME.append(f"# Fase 6h en la app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    chromium = "desconocida"
    try:
        from PySide6.QtWebEngineCore import qWebEngineChromiumVersion
        chromium = qWebEngineChromiumVersion()
    except ImportError:
        pass
    INFORME.append(f"- Qt {qVersion()}, PySide6 {PYSIDE}, Chromium {chromium}\n")
    yield v
    v.dirty = False  # que no pregunte por guardar
    v.close()
    for k in ajustes.allKeys():
        if k not in copia_ajustes:
            ajustes.remove(k)
    for k, valor in copia_ajustes.items():
        ajustes.setValue(k, valor)
    ajustes.sync()
    shutil.rmtree(TEMPORAL, ignore_errors=True)
    DATOS.mkdir(exist_ok=True)
    SALIDA.write_text("\n".join(INFORME) + "\n", encoding="utf-8")
    print(f"\nResultado escrito en {SALIDA}")


def js(v, codigo):
    """Evalúa en el editor y devuelve el resultado (como texto JSON, igual que la app)."""
    texto = _esperar(lambda fin: v.view.page().runJavaScript(
        f"(() => {{ try {{ return JSON.stringify({codigo}); }} catch (e) {{ return JSON.stringify({{error: String(e)}}); }} }})()",
        0, fin))[0]
    r = json.loads(texto) if texto else None
    if isinstance(r, dict) and set(r) == {"error"}:
        raise RuntimeError(r["error"])
    return r


def anota(nombre, ok, detalle=""):
    INFORME.append(f"- {'OK' if ok else 'FALLO'}: {nombre}" + (f" — {detalle}" if detalle else ""))
    return ok


def poner(v, html, datos=None):
    v._set_content(html, None, datos)
    _pausa(250)
    _esperar_paginas(v)


def _esperar_paginas(v):
    _pausa(420)
    for _ in range(50):
        if js(v, "!temporizadorPaginas && !fotogramaPaginas"):
            return
        _pausa(100)


def modo_pagina(v, activo):
    if v.acc_pagina.isChecked() != activo:
        v.acc_pagina.trigger()
    _pausa(200)


def calculo(v):
    return js(v, """(() => { const c = resultadoPaginas; return c && {paginas: c.paginas, ms: c.ms,
        lineas: c.lineas.map((l) => ({texto: l.texto, bloque: l.bloque}))}; })()""")


def textos_pdf(v, nombre):
    """El PDF de la app (A4, 15 mm) sin lecturas: el texto de cada página."""
    ruta = TEMPORAL / nombre
    js(v, "(editor.classList.add('sin-furigana'), true)")
    ok = _esperar(lambda: v._exportar_pdf(ruta), v.view.page().pdfPrintingFinished)[1]
    js(v, "(editor.classList.remove('sin-furigana'), true)")
    assert ok, f"printToPdf falló: {ruta}"
    doc = QPdfDocument()
    doc.load(str(ruta))
    textos = [doc.getAllText(i).text() for i in range(doc.pageCount())]
    doc.close()
    return textos


def _lineas_pdf(ruta_o_textos):
    """Las líneas de texto de la primera página de un PDF (sin espacios)."""
    return [pp.normaliza(x) for x in ruta_o_textos[0].splitlines() if pp.normaliza(x)]


def test_diagnostico(ventana):
    """Datos para entender una diferencia entre la pantalla y el PDF: escala de la
    pantalla, zoom, anchos, y las primeras líneas de la pantalla frente a las del
    PDF, con el modo página y con el método del estudio (prueba_paginas_qt.py)."""
    v = ventana
    INFORME.append("\n## Diagnóstico\n")
    modo_pagina(v, False)
    poner(v, pp.textos()["solo párrafos"])
    d = js(v, """({dpr: devicePixelRatio, ancho: innerWidth, fuente: getComputedStyle(editor).fontFamily,
                  tamano: getComputedStyle(editor).fontSize, interlineado: getComputedStyle(editor).lineHeight})""")
    INFORME.append(f"- devicePixelRatio {d['dpr']}, zoom de Qt {v.view.zoomFactor()}, ventana {d['ancho']} px, "
                   f"letra {d['tamano']} / {d['interlineado']}, fuente {d['fuente']}")
    pdf = textos_pdf(v, "diag.pdf")
    lin_pdf = _lineas_pdf(pdf)
    # Medidas del PDF: tamaño de la hoja, dónde empieza la primera letra y cuánto
    # ocupa cada letra (en pt; 1 pt = 4/3 px). Y lo mismo en pantalla.
    doc = QPdfDocument()
    doc.load(str(TEMPORAL / "diag.pdf"))
    tam = doc.pagePointSize(0)
    cajas = []
    for j in range(60):
        sel = doc.getSelectionAtIndex(0, j, 1)
        if sel.text().strip():
            b = sel.boundingRectangle()
            cajas.append((sel.text(), b.left(), b.right(), b.top()))
    doc.close()
    primera = [c for c in cajas if abs(c[3] - cajas[0][3]) < 2]
    INFORME.append(f"- PDF: hoja {tam.width():.2f} × {tam.height():.2f} pt; primera letra en x = {primera[0][1]:.2f} pt; "
                   f"última de la primera línea ({len(primera)} letras) acaba en x = {primera[-1][2]:.2f} pt; "
                   f"ancho de una letra {primera[0][2] - primera[0][1]:.3f} pt; "
                   f"paso medio {(primera[-1][1] - primera[0][1]) / max(1, len(primera) - 1):.3f} pt "
                   f"(20 px = 15 pt; 180 mm = 510,24 pt)")
    pant = js(v, """(() => { const t = editor.querySelector('div').firstChild; const r = document.createRange();
        const x = (i) => { r.setStart(t, i); r.setEnd(t, i + 1); return r.getBoundingClientRect(); };
        const a = x(0), b = x(10); return {ancho: a.width, paso: (b.left - a.left) / 10,
        editor: editor.getBoundingClientRect().width}; })()""")
    INFORME.append(f"- Pantalla: ancho de una letra {pant['ancho']:.3f} px, paso medio {pant['paso']:.3f} px, "
                   f"editor {pant['editor']:.3f} px")
    # A) El método del estudio en esta misma vista: el CSS de la prueba y JS_PAGINAS.
    js(v, f"""(() => {{ const st = document.createElement('style'); st.id = 'estudio';
        st.textContent = {json.dumps(pp.css_modo_pagina(210, 15))}; document.head.append(st); editor.blur(); return true; }})()""")
    estudio = js(v, f"({pp.JS_PAGINAS})([{(297 - 30) * pp.PX_POR_MM}, false])")
    ancho_estudio = js(v, "editor.getBoundingClientRect().width")
    js(v, "(document.getElementById('estudio').remove(), true)")
    r = pp.comparar(estudio, pdf)
    INFORME.append(f"- Método del estudio en esta vista: {r['paginas_calc']} / {r['paginas_pdf']} páginas, "
                   f"desvío {r['desvio_max']}; ancho del editor {ancho_estudio:.3f} px")
    # B) El modo página.
    modo_pagina(v, True)
    _esperar_paginas(v)
    c = calculo(v)
    r2 = pp.comparar(c, pdf)
    ancho_modo = js(v, "editor.getBoundingClientRect().width")
    INFORME.append(f"- Modo página: {r2['paginas_calc']} / {r2['paginas_pdf']} páginas, desvío {r2['desvio_max']}; "
                   f"ancho del editor {ancho_modo:.3f} px")
    # C) Línea a línea: pantalla (modo página) frente a la primera página del PDF.
    pantalla = [pp.normaliza(l["texto"]) for l in c["lineas"][:12]]
    estudio_l = [pp.normaliza(l["texto"]) for l in estudio["lineas"][:12]]
    INFORME.append("\n| # | Pantalla (modo página) | Estudio | PDF |\n|---|---|---|---|")
    for i in range(12):
        f = lambda xs: (f"{len(xs[i])}: {xs[i][:6]}…{xs[i][-4:]}" if i < len(xs) else "—")  # noqa: E731
        INFORME.append(f"| {i + 1} | {f(pantalla)} | {f(estudio_l)} | {f(lin_pdf)} |")
    INFORME.append("")
    modo_pagina(v, False)


def test_menu_y_boton(ventana):
    v = ventana
    ver = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == "Ver")
    accion = next((a for a in ver.actions() if a.text().replace("&", "") == "Modo página"), None)
    ok = anota("Ver → Modo página, marcable, con Ctrl+Alt+P", accion is v.acc_pagina and accion.isCheckable()
               and accion.shortcut().toString() == "Ctrl+Alt+P", accion and accion.shortcut().toString())
    poner(v, pp.textos()["con títulos"])
    modo_pagina(v, False)
    ok &= anota("botón de la barra de estado: «Continuo»", v.boton_pagina.text() == "Continuo", v.boton_pagina.text())
    v.boton_pagina.click()
    _pausa(300)
    info = js(v, "infoPaginas()")
    ok &= anota("pulsar el botón pone el modo página: «Página», hojas en el editor",
                v.acc_pagina.isChecked() and v.boton_pagina.text() == "Página" and info["activo"] and info["paginas"] == 8,
                repr(info))
    ok &= anota("se recuerda en QSettings (vista/pagina)",
                QSettings("FuriEdit", "FuriEdit").value("vista/pagina", False, type=bool) is True)
    ok &= anota("cambiar de modo no marca el documento como cambiado", not v.dirty)
    antes = js(v, "htmlDocumento()")
    modo_pagina(v, False)
    ok &= anota("volver a continuo: el documento es el mismo, sin hojas ni reglas",
                js(v, "htmlDocumento()") == antes and js(v, "estiloFranjas.sheet.cssRules.length") == 0
                and not js(v, "infoPaginas()")["activo"] and not v.dirty)
    assert ok


def test_vertical(ventana):
    v = ventana
    poner(v, pp.textos()["con títulos"])
    modo_pagina(v, True)
    v.acc_vertical.setChecked(True)
    _pausa(300)
    info = js(v, "infoPaginas()")
    ok = anota("en vertical: menú y botón desactivados, el editor se ve continuo",
               not v.acc_pagina.isEnabled() and not v.boton_pagina.isEnabled() and not info["activo"]
               and v.acc_pagina.isChecked(), repr(info))
    ok &= anota("en vertical, la pista del botón lo explica", "solo" in v.boton_pagina.toolTip(), v.boton_pagina.toolTip())
    v.acc_vertical.setChecked(False)
    _pausa(300)
    info = js(v, "infoPaginas()")
    ok &= anota("al volver a horizontal: activados y otra vez en modo página",
                v.acc_pagina.isEnabled() and v.boton_pagina.isEnabled() and info["activo"] and info["paginas"] == 8,
                repr(info))
    assert ok


def test_paginas_igual_que_el_pdf(ventana):
    """Lo que decide: las páginas de la pantalla son las del PDF de la app."""
    v = ventana
    INFORME.append("\n## Pantalla frente al PDF (printToPdf, A4, 15 mm)\n")
    INFORME.append("| Texto | Hojas en pantalla | Páginas del PDF | Desvío máximo | Coincide | Cálculo |")
    INFORME.append("|---|---|---|---|---|---|")
    casos = [(n, pp.textos()[n], None) for n in ("largo (informativo)", "con furigana", "con salto manual", "con títulos")]
    casos.append(("largo con furigana al 60 %", pp.textos()["largo (informativo)"],
                  dict(document.DATOS_POR_DEFECTO, furigana=60)))
    ok = True
    for nombre, html, datos in casos:
        modo_pagina(v, True)
        poner(v, html, datos)
        c = calculo(v)
        r = pp.comparar(c, textos_pdf(v, "natural.pdf"))
        _esperar_paginas(v)
        INFORME.append(f"| {nombre} | {r['paginas_calc']} | {r['paginas_pdf']} | {r['desvio_max']} | "
                       f"{'sí' if r['coincide'] else 'NO'} | {c['ms']:.0f} ms |")
        ok &= r["coincide"] and r["integro"]
        if not r["coincide"]:
            malas = [d for d in r["detalle"] if d["desvio"]][:3]
            INFORME.append("  - " + "; ".join(f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})"
                                              for d in malas))
        vista = js(v, f"({p6.JS_VISTA})()")
        ok &= anota(f"{nombre}: cada línea en la caja de su hoja", vista["malas"] == 0 and vista["huecos"],
                    f"{vista['hojas']} hojas, {vista['malas']} fuera")
    INFORME.append("")
    ok &= anota("las hojas de la pantalla son las páginas del PDF en todos los textos (desvío 0)", ok)
    # El PDF no cambia con el modo página.
    poner(v, pp.textos()["con salto manual"])
    con = textos_pdf(v, "con.pdf")
    modo_pagina(v, False)
    sin = textos_pdf(v, "sin.pdf")
    ok &= anota("el PDF sale igual con el modo página que sin él", con == sin, f"{len(con)} y {len(sin)} páginas")
    assert ok


def test_zoom(ventana):
    v = ventana
    poner(v, pp.textos()["largo (informativo)"])
    modo_pagina(v, True)
    _esperar_paginas(v)
    base = calculo(v)["paginas"]
    INFORME.append(f"- (zoom 100 %: letras de las primeras líneas "
                   f"{js(v, 'resultadoPaginas.lineas.slice(0, 6).map((l) => l.texto.length)')})")
    ok = True
    for paso, nombre in ((-1, "90 %"), (3, "125 %")):
        v.change_zoom(0)
        v.change_zoom(paso)
        _esperar_paginas(v)
        otra = calculo(v)["paginas"]
        letras = js(v, "resultadoPaginas.lineas.slice(0, 6).map((l) => l.texto.length)")
        INFORME.append(f"- (zoom {round(v.zoom * 100)} %: letras de las primeras líneas {letras})")
        vista = js(v, f"({p6.JS_VISTA})()")
        ok &= anota(f"zoom {nombre} ({round(v.zoom * 100)} %): las mismas hojas que al 100 %",
                    otra == base and vista["malas"] == 0, f"{len(otra)} y {len(base)} hojas, {vista['malas']} líneas fuera")
    # En modo página el zoom lo hace el editor (Qt se queda al 100 %); en continuo, Qt.
    ok &= anota("en modo página Qt se queda al 100 % y el editor amplía la vista",
                v.view.zoomFactor() == 1.0 and js(v, "zoomEfectivo()") == v.zoom, f"{v.view.zoomFactor()} / {v.zoom}")
    modo_pagina(v, False)
    ok &= anota("en modo continuo el zoom vuelve a ser el de Qt",
                abs(v.view.zoomFactor() - v.zoom) < 1e-6 and js(v, "zoomEfectivo()") == 1, f"{v.view.zoomFactor()}")
    modo_pagina(v, True)
    v.change_zoom(0)
    _esperar_paginas(v)
    assert ok


def test_escribir(ventana):
    v = ventana
    poner(v, pp.textos()["largo (informativo)"])
    modo_pagina(v, True)
    _esperar_paginas(v)
    ok = True
    pasos = [
        ("una letra al principio de la hoja 5", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[4]];"
         " const r = document.createRange(); r.setStart(l.nodo, l.ini); getSelection().removeAllRanges();"
         " getSelection().addRange(r); document.execCommand('insertText', false, 'あ'); return true; })()"),
        ("una línea más en la hoja 3", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[2] + 2];"
         " const r = document.createRange(); r.setStart(l.nodo, l.ini); getSelection().removeAllRanges();"
         " getSelection().addRange(r); document.execCommand('insertText', false, 'か'.repeat(40)); return true; })()"),
        ("Intro en la hoja 2", "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[1] + 1];"
         " const r = document.createRange(); r.setStart(l.nodo, l.ini); getSelection().removeAllRanges();"
         " getSelection().addRange(r); document.execCommand('insertParagraph'); return true; })()"),
        ("deshacer", "(document.execCommand('undo'), true)"),
    ]
    for nombre, codigo in pasos:
        js(v, codigo)
        _esperar_paginas(v)
        r = js(v, """(() => { const a = resultadoPaginas.paginas.slice(); invalidarPaginas(); const b = paginar();
            return {igual: a.length === b.paginas.length && a.every((x, i) => x === b.paginas[i]), n: a.length}; })()""")
        vista = js(v, f"({p6.JS_VISTA})()")
        ok &= anota(f"{nombre}: el cálculo por partes es igual que uno entero y todo cae en su hoja",
                    r["igual"] and vista["malas"] == 0, f"{r['n']} hojas, {vista['malas']} líneas fuera")
    ok &= anota("escribir sí marca el documento como cambiado (como siempre)", v.dirty)
    assert ok


def test_tiempos(ventana):
    v = ventana
    azar = random.Random(3)
    modo_pagina(v, False)
    poner(v, "".join(pp._largo(azar) for _ in range(3)))
    modo_pagina(v, True)
    _esperar_paginas(v)
    entrar, n = js(v, """(() => { modoPagina(false); const t0 = performance.now(); const r = modoPagina(true);
        return [performance.now() - t0, r.paginas]; })()""")
    total = {"paginas": n}
    medidas = {"entrar en modo página": entrar}
    for nombre, codigo in [
        ("una letra en la hoja 51", "document.execCommand('insertText', false, 'あ')"),
        ("una línea más en la hoja 50", "document.execCommand('insertText', false, 'か'.repeat(40))"),
    ]:
        js(v, "(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[50]];"
              " const r = document.createRange(); r.setStart(l.nodo, l.ini); getSelection().removeAllRanges();"
              f" getSelection().addRange(r); {codigo}; return true; }})()")
        antes = js(v, "invalidaciones")
        _esperar_paginas(v)
        medidas[f"recalcular tras {nombre}"] = calculo(v)["ms"]
        partes = js(v, "Object.assign({}, resultadoPaginas.partes, resultadoPaginas.partesDibujar)")
        INFORME.append(f"- ({nombre}: {js(v, 'resultadoPaginas.medidos')} párrafos medidos, "
                       f"{js(v, 'invalidaciones') - antes} veces se olvidó todo; por partes: "
                       + ", ".join(f"{k} {ms:.0f} ms" for k, ms in partes.items()) + ")")
    INFORME.append(f"\n## Tiempos con {total['paginas']} hojas\n")
    for k, ms in medidas.items():
        INFORME.append(f"- {k}: {ms:.0f} ms")
    ok = anota("más de 100 hojas", total["paginas"] > 100, str(total["paginas"]))
    ok &= anota("RNF-02: recalcular tras una letra: menos de 300 ms", medidas["recalcular tras una letra en la hoja 51"] < 300)
    ok &= anota("RNF-02: recalcular cuando se mueven todas las hojas de detrás: menos de 300 ms",
                medidas["recalcular tras una línea más en la hoja 50"] < 300)

    # RNF-02, criterio 1: cada tecla, con su maquetación, en los dos modos (lo
    # mejor de tres: la máquina hace otras cosas a la vez). Como en prueba_modo_pagina.py.
    teclas = ("(() => { const t0 = performance.now();"
              " for (let i = 0; i < 40; i++) { document.execCommand('insertText', false, 'あ'); editor.getBoundingClientRect(); }"
              " return (performance.now() - t0) / 40; })()")
    ir = ("(() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[50] + 1];"
          " const r = document.createRange(); r.setStart(l.nodo, l.ini); getSelection().removeAllRanges();"
          " getSelection().addRange(r); return true; })()")
    con = []
    for _ in range(3):
        js(v, ir)
        con.append(js(v, teclas))
        _esperar_paginas(v)
    js(v, ir)
    modo_pagina(v, False)
    sin = min(js(v, teclas) for _ in range(3))
    con = min(con)
    INFORME.append(f"- escribir: {con:.1f} ms por tecla en modo página y {sin:.1f} ms en continuo")
    ok &= anota("RNF-02: escribir en modo página: menos de 50 ms por tecla", con < 50, f"{con:.1f} ms")
    ok &= anota("RNF-02: escribir en modo continuo: menos de 50 ms por tecla", sin < 50, f"{sin:.1f} ms")
    v.dirty = False
    assert ok


def _accion(v, menu, texto):
    m = next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == menu)
    return next((a for a in m.actions() if a.text().replace("&", "") == texto), None)


def test_numeracion(ventana, monkeypatch):
    """RF-41 (tarea 3): el diálogo y la clave numeracion de los datos."""
    v = ventana
    from furiedit.ui import main_window as mw

    accion = _accion(v, "Formato", "Numeración de páginas…")
    ok = anota("RF-41: Formato → Numeración de páginas…", accion is not None)
    poner(v, pp.textos()["con títulos"])
    modo_pagina(v, True)
    v.dirty = False
    vistos = []

    class Dialogo(mw.DialogoNumeracion):
        respuesta = None  # None = Cancelar; si no, lo que se elige

        def exec(self):
            vistos.append({"activa": self.activa.isChecked(), "previa": self.previa.text(),
                           "posicion": self.posicion.currentData(), "formato": self.formato.currentData(),
                           "inicio": self.inicio.value()})
            if Dialogo.respuesta is None:
                return 0
            r = Dialogo.respuesta
            self.posicion.setCurrentIndex(self.posicion.findData(r["posicion"]))
            self.formato.setCurrentIndex(self.formato.findData(r["formato"]))
            self.inicio.setValue(r["inicio"])
            self.primera.setChecked(r["primera"])
            self.prefijo.setText(r["prefijo"])
            self.sufijo.setText(r["sufijo"])
            self.total.setChecked(r["total"])
            vistos[-1]["previa_despues"] = self.previa.text()
            return 1

    monkeypatch.setattr(mw, "DialogoNumeracion", Dialogo)
    antes = js(v, "htmlDocumento()")
    accion.trigger()
    ok &= anota("RF-41: en un documento sin numeración el diálogo abre con la casilla marcada, abajo al centro, 1 2 3",
                vistos[-1]["activa"] and vistos[-1]["posicion"] == "abajo-centro" and vistos[-1]["formato"] == "arabe"
                and vistos[-1]["inicio"] == 1, repr(vistos[-1]))
    ok &= anota("RF-41: Cancelar no cambia nada", not v.datos["numeracion"]["activa"] and not v.dirty)

    Dialogo.respuesta = {"posicion": "abajo-derecha", "formato": "kanji", "inicio": 9, "primera": False,
                         "prefijo": "- ", "sufijo": " -", "total": True}
    accion.trigger()
    _pausa(200)
    esperado = {"activa": True, **Dialogo.respuesta}
    ok &= anota("RF-41: la vista previa del diálogo usa las opciones elegidas",
                vistos[-1]["previa_despues"].startswith("—") and "- 十 / 十二 -" in vistos[-1]["previa_despues"],
                vistos[-1]["previa_despues"])
    ok &= anota("RF-41: Aceptar pone la numeración en los datos del documento", v.datos["numeracion"] == esperado,
                repr(v.datos["numeracion"]))
    ok &= anota("RF-41: cambiar la numeración marca el documento como cambiado", v.dirty)
    ok &= anota("RF-41: cambiar la numeración no toca el texto", js(v, "htmlDocumento()") == antes)
    total = js(v, "resultadoPaginas.p0.length")
    numeros = js(v, "[...document.querySelectorAll('#hojas .hoja')].map((h) => h.textContent)")
    ok &= anota("RF-41: las hojas llevan los números de los datos",
                numeros == [document.texto_numero(esperado, k, total) for k in range(total)], f"{numeros[:3]} …")
    clase = js(v, "document.querySelector('#hojas .numero').className")
    ok &= anota("RF-41: en la posición elegida", clase == "numero abajo derecha", clase)

    # Se guarda con el documento y vuelve al abrirlo.
    ruta = TEMPORAL / "numerado.html"
    _esperar(lambda fin: v._write(ruta, fin))
    html, datos = document.load(str(ruta))
    ok &= anota("RF-41: se guarda en el archivo (clave numeracion)", datos["numeracion"] == esperado)
    v._set_content("", None)
    _pausa(300)
    ok &= anota("RF-41: un documento nuevo no tiene numeración",
                not v.datos["numeracion"]["activa"] and js(v, "document.querySelectorAll('#hojas .numero').length") == 0)
    v._set_content(html, ruta, datos)
    _pausa(300)
    _esperar_paginas(v)
    numeros = js(v, "[...document.querySelectorAll('#hojas .hoja')].map((h) => h.textContent)")
    ok &= anota("RF-41: al abrirlo, las hojas vuelven a llevar sus números",
                numeros == [document.texto_numero(esperado, k, total) for k in range(total)], f"{numeros[:3]} …")
    # Quitarla.
    Dialogo.respuesta = None
    monkeypatch.setattr(Dialogo, "exec", lambda self: (self.activa.setChecked(False), 1)[1])
    v.dirty = False
    accion.trigger()
    _pausa(200)
    ok &= anota("RF-41: desmarcar la casilla quita los números (y marca el documento como cambiado)",
                not v.datos["numeracion"]["activa"] and v.dirty
                and js(v, "document.querySelectorAll('#hojas .numero').length") == 0)
    v.dirty = False
    modo_pagina(v, False)
    assert ok


def test_numeros_en_el_pdf(ventana):
    """RF-41 (tarea 4): el PDF de la app lleva los mismos números que la pantalla."""
    import prueba_paginas_qt as ppq  # _franjas: el texto de las franjas de arriba y abajo con QtPdf

    v = ventana
    INFORME.append("\n## Números de página: pantalla frente al PDF (RF-41)\n")
    INFORME.append("| Texto | Numeración | Hojas | Páginas | Primeros números del PDF | Desvío en x |")
    INFORME.append("|---|---|---|---|---|---|")
    casos = [
        ("largo (informativo)", {"activa": True, "formato": "kanji", "inicio": 9, "primera": False,
                                 "prefijo": "- ", "sufijo": " -", "total": True}),
        ("con títulos", {"activa": True}),
        ("con títulos", {"activa": True, "posicion": "arriba-derecha", "formato": "ancho", "total": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-izquierda", "prefijo": "p. "}),
    ]
    modo_pagina(v, True)
    ok = True
    for i, (nombre, crudo) in enumerate(casos):
        datos = document.normalizar({"numeracion": crudo})
        poner(v, pp.textos()[nombre], datos)
        pantalla = js(v, f"({p6.JS_NUMEROS})()")
        ruta = TEMPORAL / f"numeros_{i}.pdf"
        js(v, "(editor.classList.add('sin-furigana'), true)")  # el furigana de arriba no cae en la franja
        hecho = _esperar(lambda: v._exportar_pdf(ruta), v.view.page().pdfPrintingFinished)[1]
        js(v, "(editor.classList.remove('sin-furigana'), true)")
        pdf = ppq._franjas(ruta)
        lado = datos["numeracion"]["posicion"].split("-")[0]
        a = [x["texto"].replace(" ", "") for x in pantalla]
        b = [q[lado] for q in pdf]
        # Desvío con signo (PDF − pantalla, en mm): QPageLayout redondea la página a puntos enteros y el
        # número se mueve un poco, siempre lo mismo (1,06 mm a la derecha el 2026-11-21). Límite: 1,5 mm.
        desvios = [q["x"][0] * 25.4 / 72 - x["x"] for x, q in zip(pantalla, pdf) if x["texto"] and q["x"]]
        desvio = max(desvios, key=abs, default=0)
        INFORME.append(f"| {nombre} | {crudo} | {len(pantalla)} | {len(pdf)} | {' · '.join(b[:3])} | {desvio:+.2f} mm |")
        ok &= anota(f"RF-41: {nombre}: cada página del PDF lleva el número de su hoja",
                    hecho and a == b, f"{a[:3]} / {b[:3]}")
        ok &= anota(f"RF-41: {nombre}: en el mismo sitio que en pantalla (desvío < 1,5 mm)", abs(desvio) < 1.5,
                    f"{desvio:+.2f} mm")
    poner(v, pp.textos()["con títulos"])
    modo_pagina(v, False)
    assert ok


def _leer_estadisticas(v):
    """Abre Ver → Estadísticas y devuelve el texto de la tabla (y la cierra)."""
    from PySide6.QtWidgets import QMessageBox

    vistos = []

    def leer_y_cerrar():
        caja = QApplication.activeModalWidget()
        if isinstance(caja, QMessageBox):
            vistos.append(caja.text())
            caja.accept()

    QTimer.singleShot(600, leer_y_cerrar)
    v.show_statistics()
    _pausa(1000)
    return vistos[0] if vistos else ""


def test_ir_a_pagina(ventana, monkeypatch):
    """RF-42 (tarea 5): Página X de Y, Ir a página y las páginas en Estadísticas."""
    from PySide6.QtTest import QTest

    from furiedit.ui import main_window as mw

    v = ventana
    accion = _accion(v, "Editar", "Ir a página…")
    ok = anota("RF-42: Editar → Ir a página…, con Ctrl+G",
               accion is not None and accion.shortcut().toString() == "Ctrl+G",
               accion and accion.shortcut().toString())
    poner(v, pp.textos()["largo (informativo)"])
    modo_pagina(v, False)
    _pausa(300)
    ok &= anota("RF-42: en modo continuo no se ve «Página X de Y»", v.lbl_pagina.isHidden())

    pedidos = []

    def get_int(_padre, _titulo, etiqueta, valor, minimo, maximo, *resto):
        pedidos.append((etiqueta, valor, minimo, maximo))
        return 5, True

    monkeypatch.setattr(mw.QInputDialog, "getInt", get_int)
    accion.trigger()
    _pausa(500)
    total = js(v, "resultadoPaginas.p0.length")
    ok &= anota("RF-42: Ctrl+G en modo continuo pasa a modo página y pregunta de 1 a Y",
                v.acc_pagina.isChecked() and pedidos and pedidos[-1][2:] == (1, total), repr(pedidos[-1:]))
    ok &= anota("RF-42: Ir a página lleva el cursor a la hoja pedida y la barra dice «Página 5 de Y»",
                js(v, "infoPaginas().actual") == 5 and v.lbl_pagina.text() == f"Página 5 de {total}"
                and not v.lbl_pagina.isHidden(), v.lbl_pagina.text())
    ok &= anota("RF-42: Ir a página no marca el documento como cambiado", not v.dirty)

    # Ctrl+G pulsado con el foco en el editor: que Chromium no se lo quede (como
    # Ctrl+B). Los atajos de Qt solo saltan con la ventana activa: si la de la
    # prueba no lo está, se queda para la comprobación a mano.
    v.activateWindow()
    v.raise_()
    v.view.setFocus()
    _pausa(300)
    if QApplication.activeWindow() is v:
        QTest.keyClick(v.view.focusProxy() or v.view, Qt.Key.Key_G, Qt.KeyboardModifier.ControlModifier)
        _pausa(500)
        ok &= anota("RF-42: Ctrl+G pulsado en el editor abre Ir a página", len(pedidos) == 2, f"{len(pedidos)} veces")
    else:
        INFORME.append("- (RF-42: Ctrl+G pulsado en el editor: sin comprobar, la ventana de la prueba no está "
                       "activa; se comprueba a mano)")
    del pedidos[1:]

    # La barra sigue al cursor.
    js(v, "(irAPagina(12), true)")
    _pausa(500)
    ok &= anota("RF-42: «Página X de Y» sigue al cursor", v.lbl_pagina.text() == f"Página 12 de {total}",
                v.lbl_pagina.text())
    # Y al número de hojas («pag:»).
    js(v, "(() => { for (let i = 0; i < 30; i++) document.execCommand('insertParagraph'); return true; })()")
    _esperar_paginas(v)
    _pausa(300)
    total2 = js(v, "resultadoPaginas.p0.length")
    ok &= anota("RF-42: al cambiar el número de hojas, Y se pone al día", total2 > total
                and v.lbl_pagina.text().endswith(f" de {total2}"), v.lbl_pagina.text())
    js(v, "(document.execCommand('undo'), true)")
    _esperar_paginas(v)

    # Estadísticas: en modo página, las hojas; en continuo, el aviso.
    texto = _leer_estadisticas(v)
    total = js(v, "resultadoPaginas.p0.length")
    ok &= anota("RF-42: Estadísticas da las páginas A4 del modo página",
                "Páginas A4 (modo página)" in texto and f">{total}<" in texto, texto[-300:])
    modo_pagina(v, False)
    texto = _leer_estadisticas(v)
    ok &= anota("RF-42: fuera del modo página, Estadísticas lo dice en vez de dar un número",
                "activa el modo página" in texto, texto[-200:])

    # En vertical, Ctrl+G avisa y no hace nada.
    v.acc_vertical.setChecked(True)
    _pausa(300)
    antes = len(pedidos)
    accion.trigger()
    _pausa(300)
    ok &= anota("RF-42: en vertical, Ir a página avisa (el modo página es solo horizontal)",
                len(pedidos) == antes and "horizontal" in v.statusBar().currentMessage()
                and v.lbl_pagina.isHidden(), v.statusBar().currentMessage())
    v.acc_vertical.setChecked(False)
    _pausa(300)
    modo_pagina(v, False)
    v.dirty = False
    assert ok
