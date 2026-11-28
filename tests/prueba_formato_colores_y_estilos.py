"""Fase 6e: tachado, espaciado entre caracteres, colores con nombre, Ctrl+Espacio,
estilos nuevos, actualizar un estilo según la selección y borrar resaltados,
colores y estilos.

Carga `editor.html` a pelo en Chrome (sin Qt), con el CSS que genera
`document.css_de_datos`, igual que en la app. Lo de Qt (menús, diálogos) lo
prueba `tests/prueba_6e_qt.py` en el PC.

Uso:  python tests/prueba_formato_colores_y_estilos.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from furiedit.document import DATOS_POR_DEFECTO, css_de_datos, normalizar  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

R = "<ruby>今日<rt>きょう</rt></ruby>"
# Letras:  私 は 今 日 と て も 元 気 で す 。
TEXTO = f"<div>私は{R}とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
TODO = "私は今日とても元気です。"
RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, html=TEXTO, datos=None, tema="claro"):
    page.evaluate(
        """([html, css, tema]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);
            aplicarTema(tema);
            document.title = "FuriEdit";
            editor.focus();
        }""",
        [html, css_de_datos(datos or DATOS_POR_DEFECTO), tema],
    )


def html(page):
    return page.evaluate("() => sinAnclas(editor.innerHTML)")


def visible(page):
    return page.evaluate("() => sinAnclas(textoPlano(editor)).replace(/\\n$/, '')")


def elegir(page, ini, fin):
    page.evaluate("([a, b]) => seleccionar(rangoLetras(editor, a, b))", [ini, fin])


def estilo(page, selector, propiedad, n=0):
    return page.evaluate(
        "([s, p, n]) => getComputedStyle(document.querySelectorAll(s)[n])[p]", [selector, propiedad, n])


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})
        page.goto(url)

        print("== 1. Quitar formato (Ctrl+Espacio) y corrector desactivado ==")
        anota("el editor no subraya en rojo (spellcheck=false)",
              page.evaluate("() => editor.spellcheck") is False)
        preparar(page)
        elegir(page, 0, 12)
        page.evaluate("""() => formatearVarios([['negrita', true], ['tachado', true], ['color', 'c1'],
                          ['espaciado', '0.1em'], ['resaltado', 'r1'], ['tamano', '18pt']])""")
        anota("hay de todo puesto", all(t in html(page) for t in ("<b>", "<s>", "data-c", "letter-spacing", "<mark")),
              html(page))
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        anota("Ctrl+Espacio lo quita todo y deja el texto", html(page) == TEXTO, html(page))
        page.keyboard.press("Control+z")
        page.wait_for_timeout(120)
        anota("Ctrl+Z lo devuelve", "<s>" in html(page) and visible(page) == TODO, html(page))
        preparar(page)
        page.evaluate("() => cursorEnLetra(3)")
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        anota("Ctrl+Espacio sin selección no cambia nada (avisa)",
              html(page) == TEXTO and page.evaluate("() => aviso.classList.contains('visible')"), html(page))

        print("\n== 2. Tachado ==")
        preparar(page)
        elegir(page, 4, 7)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        anota("Ctrl+Mayús+X tacha la selección", "<s>とても</s>" in html(page), html(page))
        anota("la barra lo ve", page.evaluate("() => formatoSeleccion().tachado") is True)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        anota("otra vez lo quita", "<s>" not in html(page), html(page))
        preparar(page)
        elegir(page, 3, 5)  # dentro de 今日 -> la palabra entera
        page.evaluate("() => formatear('tachado', null)")
        anota("la palabra con furigana entra entera", f"<s>{R}と</s>" in html(page), html(page))
        anota("se dibuja tachado", "line-through" in estilo(page, "s", "textDecorationLine"))
        limpio = page.evaluate(
            """() => { const t = document.createElement('template');
                       t.innerHTML = '<s>a</s><strike>b</strike><del>c</del>'; return htmlLimpio(t.content); }""")
        anota("al pegar se conserva (también <strike> y <del>)", limpio == "<s>a</s><s>b</s><s>c</s>", limpio)

        print("\n== 3. Espaciado entre caracteres ==")
        preparar(page)
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['espaciado', '0.25em'], ['tamano', '18pt']])")
        h = html(page)
        anota("espaciado y tamaño van en el mismo <span>",
              h.count("<span") == 1 and "letter-spacing: 0.25em" in h and "font-size: 18pt" in h, h)
        anota("la barra lo ve en em", page.evaluate("() => formatoSeleccion().espaciado") == 0.25)
        anota("la lectura no se separa (letter-spacing normal en <rt>)",
              estilo(page, "rt", "letterSpacing") in ("normal", "0px"))
        page.evaluate("() => formatear('espaciado', '')")
        anota("«Normal» lo quita y el <span> se queda con el tamaño",
              "letter-spacing" not in html(page) and "font-size: 18pt" in html(page), html(page))
        limpio = page.evaluate(
            """() => { const t = document.createElement('template');
                       t.innerHTML = '<span style="letter-spacing: 0.1em">a</span><span style="letter-spacing: 3pt">b</span>';
                       return htmlLimpio(t.content); }""")
        anota("al pegar se conserva el espaciado en em (y no otras unidades)",
              limpio == '<span style="letter-spacing: 0.1em">a</span>b', limpio)

        print("\n== 4. Colores del texto con nombre ==")
        preparar(page)
        elegir(page, 4, 7)
        page.evaluate("() => colorear('c1')")
        anota("en el texto va el id, no el color", '<span data-c="c1">とても</span>' in html(page), html(page))
        anota("se pinta con el tono claro", estilo(page, "[data-c]", "color") == "rgb(198, 40, 40)",
              estilo(page, "[data-c]", "color"))
        page.evaluate("() => aplicarTema('oscuro')")
        anota("con el tema oscuro, con el tono oscuro", estilo(page, "[data-c]", "color") == "rgb(255, 138, 128)",
              estilo(page, "[data-c]", "color"))
        page.emulate_media(media="print")
        anota("al imprimir con el tema oscuro, el tono claro (papel blanco)",
              estilo(page, "[data-c]", "color") == "rgb(198, 40, 40)", estilo(page, "[data-c]", "color"))
        page.emulate_media(media=None)
        page.evaluate("() => aplicarTema('claro')")
        anota("la barra lo ve", page.evaluate("() => formatoSeleccion().color") == "c1")
        page.evaluate("() => colorear('c1')")
        anota("el mismo color otra vez lo quita", "data-c" not in html(page), html(page))
        preparar(page)
        elegir(page, 2, 4)
        page.evaluate("() => colorear('c2')")
        anota("la lectura va del mismo color que su palabra",
              estilo(page, "[data-c] rt", "color") == estilo(page, "[data-c]", "color"),
              estilo(page, "[data-c] rt", "color"))
        page.evaluate("() => colorear('c3')")
        anota("cambiar de color no anida <span>", html(page).count("data-c") == 1 and 'data-c="c3"' in html(page),
              html(page))
        limpio = page.evaluate(
            """() => { const t = document.createElement('template');
                       t.innerHTML = '<span data-c="c2">a</span><span data-c="x y">b</span><span style="color:red">c</span>';
                       return htmlLimpio(t.content); }""")
        anota("al pegar se conserva el color con nombre (no el suelto ni el id raro)",
              limpio == '<span data-c="c2">a</span>bc', limpio)
        # Un resaltado borrado que vuelve con Ctrl+Z no sale amarillo.
        preparar(page, '<div><mark data-r="r9">x</mark></div>')
        anota("un resaltado que no está en la tabla no pinta fondo",
              estilo(page, "mark", "backgroundColor") == "rgba(0, 0, 0, 0)", estilo(page, "mark", "backgroundColor"))

        print("\n== 5. Estilos nuevos y propiedades nuevas ==")
        preparar(page, '<div class="e-jisage">字下げの段落です。</div><div class="e-centrado">中</div>'
                       '<div class="e-derecha">右</div><div class="e-titulo1">題</div>')
        anota("Párrafo con 字下げ: la primera línea entra un carácter",
              estilo(page, ".e-jisage", "textIndent") == "20px", estilo(page, ".e-jisage", "textIndent"))
        anota("Centrado y Derecha", estilo(page, ".e-centrado", "textAlign") == "center"
              and estilo(page, ".e-derecha", "textAlign") == "end")
        anota("un título no hereda el 字下げ", estilo(page, ".e-titulo1", "textIndent") == "0px")
        datos = normalizar({**DATOS_POR_DEFECTO, "estilos": DATOS_POR_DEFECTO["estilos"] + [
            {"id": "apretado", "nombre": "A", "interlineado": 1.0, "espaciado": 0.1}]})
        preparar(page, '<div class="e-apretado">あいう</div>', datos)
        alto = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.e-apretado')).lineHeight)")
        anota("el interlineado no baja del mínimo para el furigana (1,8)", abs(alto - 1.8 * 20) < 0.5, repr(alto))
        anota("el espaciado del estilo", estilo(page, ".e-apretado", "letterSpacing") == "2px",
              estilo(page, ".e-apretado", "letterSpacing"))

        print("\n== 6. Actualizar estilo según la selección ==")
        preparar(page, f'<div class="e-titulo1">{R}の題</div><div>本文</div>')
        elegir(page, 0, 4)
        page.evaluate("() => formatearVarios([['tamano', '30pt'], ['subrayado', true]])")
        info = page.evaluate("() => formatoParaEstilo()")
        anota("da el estilo del párrafo y solo lo distinto (tamaño y subrayado)",
              info["estilo"] == "titulo1" and info["cambios"] == {"tamano": 30, "subrayado": True}, repr(info))
        preparar(page, '<div class="e-titulo1">題名</div>')
        elegir(page, 0, 2)
        info = page.evaluate("() => formatoParaEstilo()")
        anota("un título sin formato propio no cambia nada (la negrita es del estilo)",
              info["cambios"] == {}, repr(info))
        preparar(page, '<div class="e-titulo1">題</div><div>文</div>')
        elegir(page, 0, 2)
        anota("con párrafos de estilos distintos no hay estilo que actualizar",
              page.evaluate("() => formatoParaEstilo()")["estilo"] == "")

        print("\n== 7. Borrar resaltados, colores y estilos ==")
        doc = ('<div class="e-cita"><mark data-r="r2">緑</mark><span data-c="c1" style="font-size: 18pt">赤</span>'
               '<span data-c="c1">赤</span></div><div class="e-cita">二</div><div class="e-nota">注</div>')
        preparar(page, doc)
        usos = page.evaluate("() => usosDatos()")
        anota("cuenta cuántas veces se usa cada uno",
              usos == {"resaltados": {"r2": 1}, "colores": {"c1": 2}, "estilos": {"cita": 2, "nota": 1}}, repr(usos))
        n = page.evaluate("() => olvidarDatos(['r2'], ['c1'], ['cita'])")
        h = html(page)
        anota("se lo quita al texto: sin resaltado, sin color (la fuente se queda), párrafos a Normal",
              n == 5 and "mark" not in h and "data-c" not in h and "font-size: 18pt" in h
              and 'class="e-cita"' not in h and 'class="e-nota"' in h, f"{n} {h}")
        page.keyboard.press("Control+z")
        page.wait_for_timeout(120)
        anota("Ctrl+Z lo devuelve todo", html(page) == doc, html(page))

        print("\n== 8. Lo que no debe romperse ==")
        # IME simulado dentro de texto tachado, coloreado y con espaciado.
        for tipo, valor, etiqueta in (("tachado", "true", "s"), ("color", "'c2'", "span[data-c]"),
                                      ("espaciado", "'0.1em'", "span[style]")):
            preparar(page, "<div>あいうえお</div>")
            elegir(page, 1, 4)
            page.evaluate(f"() => formatear('{tipo}', {valor})")
            page.evaluate("() => cursorEnLetra(2)")
            cdp = page.context.new_cdp_session(page)
            cdp.send("Input.imeSetComposition", {"text": "か", "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": "漢"})
            page.wait_for_timeout(80)
            dentro = page.evaluate(f"() => document.querySelector('{etiqueta}').textContent")
            anota(f"IME simulado dentro del formato «{tipo}»: lo confirmado se queda dentro",
                  visible(page) == "あい漢うえお" and "漢" in dentro, f"{visible(page)!r} {dentro!r}")
        # PDF: tachado, color (tono claro) y espaciado se imprimen.
        preparar(page, tema="oscuro")
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['tachado', true], ['color', 'c1'], ['espaciado', '0.1em']])")
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => ({ linea: getComputedStyle(editor.querySelector('s')).textDecorationLine,
                        color: getComputedStyle(editor.querySelector('[data-c]')).color,
                        espacio: getComputedStyle(editor.querySelector('[style]')).letterSpacing })""")
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        anota("PDF: tachado, color en tono claro y espaciado",
              "line-through" in impr["linea"] and impr["color"] == "rgb(198, 40, 40)"
              and impr["espacio"] == "2px" and len(pdf) > 2000, f"{impr} pdf={len(pdf)} bytes")
        # Texto plano y recuento: lo nuevo no cuenta.
        plano = page.evaluate("() => sinAnclas(textoPlano(editor))")
        anota("el texto plano no lleva nada del formato nuevo", plano.strip() == TODO, repr(plano))

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
