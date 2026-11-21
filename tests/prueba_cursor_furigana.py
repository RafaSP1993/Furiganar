"""El furigana nunca se selecciona ni recibe el cursor (sección 9 de las instrucciones).

Carga `editor.html` a pelo en Chrome (sin Qt ni el Python de la app) y comprueba
los dos fallos corregidos y que no se ha roto nada alrededor.

Uso:  python tests/prueba_cursor_furigana.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

POR_DEFECTO = pathlib.Path(__file__).resolve().parents[1] / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

TEXTO = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
KYOU = "きょう"
# Párrafo que EMPIEZA por una palabra con furigana: delante de ella no hay
# ninguna posición de texto, así que sin ancla la selección no la alcanzaba.
INICIO_RUBY = (
    "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、ひらがな、カタカナ、"
    "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>組<rt>く</rt></ruby>み"
    "<ruby>合<rt>あ</rt></ruby>わせて<ruby>構成<rt>こうせい</rt></ruby>されます。</div>"
)

RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, url, html=TEXTO):
    page.goto(url)
    page.evaluate(
        """(html) => {
            editor.innerHTML = html;
            anclarRubies();
            document.title = "FuriEdit";
            editor.focus();
        }""",
        html,
    )
    page.wait_for_timeout(50)


def caja(page, selector, n=0):
    return page.evaluate(
        """([sel, n]) => {
            const r = document.querySelectorAll(sel)[n].getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2,
                    top: r.top, bottom: r.bottom, left: r.left, right: r.right};
        }""",
        [selector, n],
    )


def seleccion(page):
    return page.evaluate(
        """() => {
            const s = window.getSelection();
            if (!s.rangeCount) return {texto: "", enRt: false, vacia: true, enPalabra: null};
            const enRt = (n) => {
                for (; n && n !== editor; n = n.parentNode)
                    if (n.nodeName === "RT") return true;
                return false;
            };
            const a = rubyAntes(), d = rubyDespues();
            return {
                texto: s.toString(),
                enRt: enRt(s.anchorNode) || enRt(s.focusNode),
                vacia: s.isCollapsed,
                enPalabra: (a || d) ? baseDe(a || d) : null,
            };
        }"""
    )


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})

        print("== Los dos fallos corregidos ==")
        # 1) Arrastrar desde el principio del texto hasta encima de la lectura.
        preparar(page, url)
        linea, rt = caja(page, "#editor div"), caja(page, "rt", 0)
        page.mouse.move(linea["left"] + 2, linea["y"])
        page.mouse.down()
        page.mouse.move(rt["x"], rt["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        anota("arrastrar hasta la lectura: la selección no entra en <rt>", not s["enRt"], repr(s["texto"]))
        anota("arrastrar hasta la lectura: no se selecciona la lectura", KYOU not in s["texto"])

        # 2) Empezar a arrastrar encima de la lectura: antes se perdía el cursor;
        #    ahora no se selecciona, pero el cursor queda en esa palabra.
        preparar(page, url)
        rt, linea = caja(page, "rt", 0), caja(page, "#editor div")
        page.mouse.move(rt["x"], rt["y"])
        page.mouse.down()
        page.mouse.move(linea["right"] - 4, linea["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        anota("arrastrar desde la lectura: la selección no entra en <rt>", not s["enRt"])
        anota("arrastrar desde la lectura: el cursor queda en la palabra",
              s["enPalabra"] == "今日", f"palabra={s['enPalabra']!r} texto={s['texto']!r}")

        # 3) Un clic sobre la lectura cuenta como un clic sobre la palabra.
        preparar(page, url)
        rt = caja(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(50)
        s = seleccion(page)
        anota("clic sobre la lectura: el cursor va a la palabra",
              s["enPalabra"] == "今日", f"palabra={s['enPalabra']!r}")

        # 4) Mayús+flechas tampoco entra en la lectura.
        preparar(page, url)
        page.evaluate("() => ponerCursor(editor.firstChild.firstChild, 0)")
        for _ in range(6):
            page.keyboard.press("Shift+ArrowRight")
        s = seleccion(page)
        anota("Mayús+flechas: no entra en <rt>", not s["enRt"], repr(s["texto"]))
        anota("Mayús+flechas: no selecciona la lectura", KYOU not in s["texto"])

        # 5) Palabra con furigana al principio del párrafo. Antes no se podía
        #    seleccionar: delante de ella no había ninguna posición de texto, así
        #    que arrastrando de derecha a izquierda no llegaba a cogerla, y
        #    arrastrando desde ella la selección se quedaba en la propia palabra.
        preparar(page, url, INICIO_RUBY)
        punto = page.evaluate(
            "() => { const c = rangoLetras(editor, 12, 13).getBoundingClientRect();"
            " return {x: c.x, y: c.y + c.height / 2}; }"
        )
        ruby = caja(page, "ruby", 0)
        page.mouse.move(punto["x"], punto["y"])
        page.mouse.down()
        page.mouse.move(ruby["left"] - 30, ruby["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        anota("de derecha a izquierda se coge la palabra que abre el párrafo",
              s["texto"].replace("​", "").startswith("日本語") and not s["enRt"],
              repr(s["texto"]))

        preparar(page, url, INICIO_RUBY)
        ruby, linea = caja(page, "ruby", 0), caja(page, "#editor div")
        page.mouse.move(ruby["left"] + 2, ruby["y"])
        page.mouse.down()
        page.mouse.move(linea["left"] + (linea["right"] - linea["left"]) * 0.5, ruby["y"], steps=8)
        page.mouse.up()
        elegido = seleccion(page)["texto"].replace("​", "")
        anota("arrastrando desde ella, la selección sigue creciendo",
              elegido.startswith("日本語") and len(elegido) > len("日本語"), repr(elegido))

        print("\n== Lo que no debe romperse ==")
        # La lectura tiene que seguir recibiendo el ratón: de ahí salen el
        # resalte al pasar por encima y el doble clic -> F2 (pointer-events: none
        # los rompía, porque el clic lo recogía el <div> del párrafo).
        preparar(page, url)
        rt = caja(page, "rt", 0)
        destino = page.evaluate(
            "([x, y]) => { const e = document.elementFromPoint(x, y); return e ? e.nodeName : null; }",
            [rt["x"], rt["y"]],
        )
        anota("la lectura sigue recibiendo el ratón", destino == "RT", f"elementFromPoint={destino}")

        page.mouse.move(rt["x"] - 30, rt["y"] + 30)
        page.mouse.move(rt["x"], rt["y"], steps=4)
        page.wait_for_timeout(900)
        h = page.evaluate(
            """() => ({
                hover: document.querySelector("ruby").matches(":hover"),
                fondo: getComputedStyle(document.querySelector("ruby")).backgroundColor,
                aviso: document.getElementById("aviso").classList.contains("visible"),
            })"""
        )
        anota("ruby:hover con el ratón sobre la lectura", h["hover"], f"fondo={h['fondo']}")
        anota("pista «Doble clic o F2» sobre la lectura", h["aviso"])

        page.mouse.dblclick(rt["x"], rt["y"])
        page.wait_for_timeout(80)
        anota("doble clic sobre la lectura -> F2", page.title().startswith("f2:"),
              f"title={page.title()!r}")

        # Copiar: texto plano sin lecturas, HTML con el <ruby> entero.
        preparar(page, url)
        c = page.evaluate(
            """() => {
                const r = document.createRange();
                r.selectNodeContents(editor);
                const s = window.getSelection();
                s.removeAllRanges(); s.addRange(r);
                const dt = new DataTransfer();
                editor.dispatchEvent(new ClipboardEvent("copy",
                    {clipboardData: dt, bubbles: true, cancelable: true}));
                return {plano: dt.getData("text/plain"), html: dt.getData("text/html")};
            }"""
        )
        anota("copiar texto plano sin lecturas",
              KYOU not in c["plano"] and "今日" in c["plano"], repr(c["plano"]))
        anota("copiar HTML con el <ruby> entero",
              c["html"].count("<ruby>") == 2 and c["html"].count(KYOU) == 1)

        # Retroceso junto a una palabra con furigana y deshacer.
        preparar(page, url)
        page.evaluate("() => cursorDetras(document.querySelector('ruby'))")
        page.keyboard.press("Backspace")
        page.wait_for_timeout(80)
        borrado = page.evaluate("() => editor.textContent.replaceAll('\\u200b','')")
        page.keyboard.press("Control+z")
        page.wait_for_timeout(120)
        deshecho = page.evaluate("() => editor.textContent.replaceAll('\\u200b','')")
        anota("retroceso junto a la palabra con furigana",
              borrado.startswith("私は今とても"), repr(borrado))
        anota("deshacer lo restaura", "今日" in deshecho, repr(deshecho))

        # IME: escribir justo delante y justo detrás de la palabra.
        preparar(page, url)
        cdp = page.context.new_cdp_session(page)
        for js, kana in (("cursorDetras", "あ"), ("cursorDelante", "い")):
            page.evaluate(f"() => {js}(document.querySelector('ruby'))")
            cdp.send("Input.imeSetComposition", {"text": kana, "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": kana})
            page.wait_for_timeout(80)
        dentro = page.evaluate("() => document.querySelector('ruby').textContent")
        anota("IME simulado: lo escrito no entra en el <ruby>",
              "あ" not in dentro and "い" not in dentro,
              page.evaluate("() => editor.textContent.replaceAll('\\u200b','')"))

        # Vertical: lo mismo con la página en vertical.
        preparar(page, url)
        page.evaluate("() => aplicarVista(true)")
        page.wait_for_timeout(80)
        rt = caja(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(60)
        anota("vertical: clic sobre la lectura va a la palabra",
              seleccion(page)["enPalabra"] == "今日")

        # PDF: la lectura se sigue imprimiendo.
        preparar(page, url)
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => {
                const rt = document.querySelector("rt"), s = getComputedStyle(rt);
                return {visible: s.visibility, alto: rt.getBoundingClientRect().height, color: s.color};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        anota("PDF: la lectura se imprime",
              impr["visible"] == "visible" and impr["alto"] > 0 and len(pdf) > 2000,
              f"alto={impr['alto']:.1f} color={impr['color']} pdf={len(pdf)} bytes")

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
