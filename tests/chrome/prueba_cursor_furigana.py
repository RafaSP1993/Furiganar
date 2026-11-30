"""El furigana nunca se selecciona ni recibe el cursor (RF-03), en el editor nuevo (6i.4).

Antes carga `editor.html` a pelo en Chrome; ahora, el editor nuevo (ProseMirror). Comprueba que el ratón y el
teclado no meten la selección en la lectura, que el cursor queda junto a la palabra (no dentro), que una palabra
con furigana que abre el párrafo se puede seleccionar y que no se ha roto nada alrededor (hover, doble clic → F2,
copiar, retroceso, IME, vertical y PDF).

Uso:  python tests/chrome/prueba_cursor_furigana.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import sys

from comun import Resultados, abrir_chrome, avisos, caja, cursor, deshacer, elegir, preparar, visible

# Letras visibles (sin las lecturas):  私 は 今 日 と て も 元 気 で す 。
#                                      0  1  2  3  4  5  6  7  8  9  10 11
TEXTO = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
KYOU = "きょう"
# Las palabras con furigana de TEXTO, por sus letras [ini, fin): sirven para saber junto a cuál está el cursor.
PALABRAS = {(2, 4): "今日", (7, 9): "元気"}
# Párrafo que EMPIEZA por una palabra con furigana: delante de ella no hay ninguna posición de texto, así que
# la selección no la alcanzaba.
INICIO_RUBY = (
    "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、ひらがな、カタカナ、"
    "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>組<rt>く</rt></ruby>み"
    "<ruby>合<rt>あ</rt></ruby>わせて<ruby>構成<rt>こうせい</rt></ruby>されます。</div>"
)

# Copia lo seleccionado como lo haría Ctrl+C: da el text/plain y el text/html.
COPIAR_JS = """() => {
    const dt = new DataTransfer();
    document.getElementById('editor').dispatchEvent(
        new ClipboardEvent('copy', {clipboardData: dt, bubbles: true, cancelable: true}));
    return {plano: dt.getData('text/plain'), html: dt.getData('text/html')};
}"""

# La selección del DOM (lo que ve el usuario) y, en letras, la de ProseMirror.
SELECCION_JS = """() => {
    const s = window.getSelection();
    if (!s.rangeCount) return {texto: "", enRt: false, vacia: true, letras: pruebas.seleccion()};
    const enRt = (n) => {
        for (; n && n.id !== "editor"; n = n.parentNode)
            if (n.nodeName === "RT") return true;
        return false;
    };
    return {
        texto: s.toString(),
        enRt: enRt(s.anchorNode) || enRt(s.focusNode),
        vacia: s.isCollapsed,
        letras: pruebas.seleccion(),
    };
}"""


def seleccion(page) -> dict:
    """La selección: texto, si toca un <rt>, si está vacía y en qué palabra con furigana está el cursor (junto a ella)."""
    s = page.evaluate(SELECCION_JS)
    extremos = set(s["letras"])
    s["enPalabra"] = next((p for (ini, fin), p in PALABRAS.items() if ini in extremos or fin in extremos), None)
    return s


def main() -> int:
    res = Resultados()
    with abrir_chrome() as page:
        print("== Los dos fallos corregidos ==")
        # 1) Arrastrar desde el principio del texto hasta encima de la lectura.
        preparar(page, TEXTO)
        linea, rt = caja(page, "#editor div"), caja(page, "rt", 0)
        page.mouse.move(linea["left"] + 2, linea["y"])
        page.mouse.down()
        page.mouse.move(rt["x"], rt["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        res.anota("arrastrar hasta la lectura: la selección no entra en <rt>", not s["enRt"], repr(s["texto"]))
        res.anota("arrastrar hasta la lectura: no se selecciona la lectura", KYOU not in s["texto"])

        # 2) Empezar a arrastrar encima de la lectura: no se selecciona, pero el cursor queda en esa palabra.
        preparar(page, TEXTO)
        rt, linea = caja(page, "rt", 0), caja(page, "#editor div")
        page.mouse.move(rt["x"], rt["y"])
        page.mouse.down()
        page.mouse.move(linea["right"] - 4, linea["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        res.anota("arrastrar desde la lectura: la selección no entra en <rt>", not s["enRt"])
        res.anota(
            "arrastrar desde la lectura: el cursor queda en la palabra",
            s["enPalabra"] == "今日",
            f"palabra={s['enPalabra']!r} texto={s['texto']!r} letras={s['letras']}",
        )

        # 3) Un clic sobre la lectura cuenta como un clic sobre la palabra.
        preparar(page, TEXTO)
        rt = caja(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(50)
        s = seleccion(page)
        res.anota(
            "clic sobre la lectura: el cursor va a la palabra",
            s["enPalabra"] == "今日",
            f"palabra={s['enPalabra']!r} letras={s['letras']}",
        )

        # 4) Mayús+flechas tampoco entra en la lectura.
        preparar(page, TEXTO)
        cursor(page, 0)
        for _ in range(6):
            page.keyboard.press("Shift+ArrowRight")
        s = seleccion(page)
        res.anota("Mayús+flechas: no entra en <rt>", not s["enRt"], repr(s["texto"]))
        res.anota("Mayús+flechas: no selecciona la lectura", KYOU not in s["texto"])

        # 5) Palabra con furigana al principio del párrafo. Antes no se podía seleccionar: delante de ella no había
        #    ninguna posición de texto, así que arrastrando de derecha a izquierda no llegaba a cogerla, y
        #    arrastrando desde ella la selección se quedaba en la propia palabra.
        preparar(page, INICIO_RUBY)
        elegir(page, 12, 13)
        punto = page.evaluate(
            "() => { const c = window.getSelection().getRangeAt(0).getBoundingClientRect();"
            " return {x: c.x, y: c.y + c.height / 2}; }"
        )
        ruby = caja(page, "ruby", 0)
        page.mouse.move(punto["x"], punto["y"])
        page.mouse.down()
        page.mouse.move(ruby["left"] - 30, ruby["y"], steps=8)
        page.mouse.up()
        s = seleccion(page)
        res.anota(
            "de derecha a izquierda se coge la palabra que abre el párrafo",
            s["texto"].startswith("日本語") and not s["enRt"],
            repr(s["texto"]),
        )

        preparar(page, INICIO_RUBY)
        ruby, linea = caja(page, "ruby", 0), caja(page, "#editor div")
        page.mouse.move(ruby["left"] + 2, ruby["y"])
        page.mouse.down()
        page.mouse.move(linea["left"] + (linea["right"] - linea["left"]) * 0.5, ruby["y"], steps=8)
        page.mouse.up()
        elegido = seleccion(page)["texto"]
        res.anota(
            "arrastrando desde ella, la selección sigue creciendo",
            elegido.startswith("日本語") and len(elegido) > len("日本語"),
            repr(elegido),
        )

        print("\n== Lo que no debe romperse ==")
        # La lectura tiene que seguir recibiendo el ratón: de ahí salen el resalte al pasar por encima y el
        # doble clic -> F2 (pointer-events: none los rompía, porque el clic lo recogía el <div> del párrafo).
        preparar(page, TEXTO)
        rt = caja(page, "rt", 0)
        destino = page.evaluate(
            "([x, y]) => { const e = document.elementFromPoint(x, y); return e ? e.nodeName : null; }",
            [rt["x"], rt["y"]],
        )
        res.anota("la lectura sigue recibiendo el ratón", destino == "RT", f"elementFromPoint={destino}")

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
        res.anota("ruby:hover con el ratón sobre la lectura", h["hover"], f"fondo={h['fondo']}")
        res.anota("pista «Doble clic o F2» sobre la lectura", h["aviso"])

        page.mouse.dblclick(rt["x"], rt["y"])
        page.wait_for_timeout(80)
        res.anota(
            "doble clic sobre la lectura -> F2",
            any(a.startswith("f2:") for a in avisos(page)),
            f"avisos={avisos(page)!r}",
        )

        # Copiar: texto plano sin lecturas, HTML con el <ruby> entero. Se selecciona todo con la selección de
        # ProseMirror (la que lee el evento «copy»), no con la del DOM, que llega un momento después.
        preparar(page, TEXTO)
        elegir(page, 0, 12)
        c = page.evaluate(COPIAR_JS)
        res.anota("copiar texto plano sin lecturas", KYOU not in c["plano"] and "今日" in c["plano"], repr(c["plano"]))
        res.anota(
            "copiar HTML con el <ruby> entero",
            c["html"].count("<ruby>") == 2 and c["html"].count(KYOU) == 1,
            repr(c["html"]),
        )

        # Retroceso junto a una palabra con furigana y deshacer.
        preparar(page, TEXTO)
        cursor(page, 4)  # detrás de 今日
        page.keyboard.press("Backspace")
        page.wait_for_timeout(80)
        borrado = visible(page)
        deshacer(page)
        page.wait_for_timeout(90)
        deshecho = visible(page)
        res.anota("retroceso junto a la palabra con furigana", borrado.startswith("私は今とても"), repr(borrado))
        res.anota("deshacer lo restaura", "今日" in deshecho, repr(deshecho))

        # IME: escribir justo delante y justo detrás de la palabra.
        preparar(page, TEXTO)
        cdp = page.context.new_cdp_session(page)
        for letra, kana in ((4, "あ"), (2, "い")):  # detrás de la palabra y, luego, delante
            cursor(page, letra)
            cdp.send("Input.imeSetComposition", {"text": kana, "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": kana})
            page.wait_for_timeout(80)
        dentro = page.evaluate("() => document.querySelector('ruby').textContent")
        res.anota(
            "IME simulado: lo escrito no entra en el <ruby>",
            "あ" not in dentro and "い" not in dentro,
            visible(page),
        )

        # Vertical: lo mismo con la página en vertical.
        preparar(page, TEXTO)
        page.evaluate("() => aplicarVista(true)")
        page.wait_for_timeout(80)
        rt = caja(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(60)
        res.anota("vertical: clic sobre la lectura va a la palabra", seleccion(page)["enPalabra"] == "今日")

        # PDF: la lectura se sigue imprimiendo.
        preparar(page, TEXTO)
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => {
                const rt = document.querySelector("rt"), s = getComputedStyle(rt);
                return {visible: s.visibility, alto: rt.getBoundingClientRect().height, color: s.color};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.anota(
            "PDF: la lectura se imprime",
            impr["visible"] == "visible" and impr["alto"] > 0 and len(pdf) > 2000,
            f"alto={impr['alto']:.1f} color={impr['color']} pdf={len(pdf)} bytes",
        )
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
