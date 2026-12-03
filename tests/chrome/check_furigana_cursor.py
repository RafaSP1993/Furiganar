"""Check that furigana is never selected and never takes the cursor in the editor."""
import sys

from common import Results, box, choose, cursor, notices, open_chrome, prepare, undo, visible

TEXT = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
KYOU = "きょう"
WORDS = {(2, 4): "今日", (7, 9): "元気"}
RUBY_START = (
    "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、ひらがな、カタカナ、"
    "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>組<rt>く</rt></ruby>み"
    "<ruby>合<rt>あ</rt></ruby>わせて<ruby>構成<rt>こうせい</rt></ruby>されます。</div>"
)

COPY_JS = """() => {
    const dt = new DataTransfer();
    document.getElementById('editor').dispatchEvent(
        new ClipboardEvent('copy', {clipboardData: dt, bubbles: true, cancelable: true}));
    return {plano: dt.getData('text/plain'), html: dt.getData('text/html')};
}"""

SELECTION_JS = """() => {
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


def selection(page) -> dict:
    """Read the current selection."""
    s = page.evaluate(SELECTION_JS)
    ends = set(s["letras"])
    s["enPalabra"] = next((p for (start, end), p in WORDS.items() if start in ends or end in ends), None)
    return s


def main() -> int:
    res = Results()
    with open_chrome() as page:
        print("== Los dos fallos corregidos ==")
        prepare(page, TEXT)
        line, rt = box(page, "#editor div"), box(page, "rt", 0)
        page.mouse.move(line["left"] + 2, line["y"])
        page.mouse.down()
        page.mouse.move(rt["x"], rt["y"], steps=8)
        page.mouse.up()
        s = selection(page)
        res.check("arrastrar hasta la lectura: la selección no entra en <rt>", not s["enRt"], repr(s["texto"]))
        res.check("arrastrar hasta la lectura: no se selecciona la lectura", KYOU not in s["texto"])

        prepare(page, TEXT)
        rt, line = box(page, "rt", 0), box(page, "#editor div")
        page.mouse.move(rt["x"], rt["y"])
        page.mouse.down()
        page.mouse.move(line["right"] - 4, line["y"], steps=8)
        page.mouse.up()
        s = selection(page)
        res.check("arrastrar desde la lectura: la selección no entra en <rt>", not s["enRt"])
        res.check(
            "arrastrar desde la lectura: el cursor queda en la palabra",
            s["enPalabra"] == "今日",
            f"palabra={s['enPalabra']!r} texto={s['texto']!r} letras={s['letras']}",
        )

        prepare(page, TEXT)
        rt = box(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(50)
        s = selection(page)
        res.check(
            "clic sobre la lectura: el cursor va a la palabra",
            s["enPalabra"] == "今日",
            f"palabra={s['enPalabra']!r} letras={s['letras']}",
        )

        prepare(page, TEXT)
        cursor(page, 0)
        for _ in range(6):
            page.keyboard.press("Shift+ArrowRight")
        s = selection(page)
        res.check("Mayús+flechas: no entra en <rt>", not s["enRt"], repr(s["texto"]))
        res.check("Mayús+flechas: no selecciona la lectura", KYOU not in s["texto"])

        prepare(page, RUBY_START)
        choose(page, 12, 13)
        point = page.evaluate(
            "() => { const c = window.getSelection().getRangeAt(0).getBoundingClientRect();"
            " return {x: c.x, y: c.y + c.height / 2}; }"
        )
        ruby = box(page, "ruby", 0)
        page.mouse.move(point["x"], point["y"])
        page.mouse.down()
        page.mouse.move(ruby["left"] - 30, ruby["y"], steps=8)
        page.mouse.up()
        s = selection(page)
        res.check(
            "de derecha a izquierda se coge la palabra que abre el párrafo",
            s["texto"].startswith("日本語") and not s["enRt"],
            repr(s["texto"]),
        )

        prepare(page, RUBY_START)
        ruby, line = box(page, "ruby", 0), box(page, "#editor div")
        page.mouse.move(ruby["left"] + 2, ruby["y"])
        page.mouse.down()
        page.mouse.move(line["left"] + (line["right"] - line["left"]) * 0.5, ruby["y"], steps=8)
        page.mouse.up()
        chosen = selection(page)["texto"]
        res.check(
            "arrastrando desde ella, la selección sigue creciendo",
            chosen.startswith("日本語") and len(chosen) > len("日本語"),
            repr(chosen),
        )

        print("\n== Lo que no debe romperse ==")
        prepare(page, TEXT)
        rt = box(page, "rt", 0)
        target = page.evaluate(
            "([x, y]) => { const e = document.elementFromPoint(x, y); return e ? e.nodeName : null; }",
            [rt["x"], rt["y"]],
        )
        res.check("la lectura sigue recibiendo el ratón", target == "RT", f"elementFromPoint={target}")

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
        res.check("ruby:hover con el ratón sobre la lectura", h["hover"], f"fondo={h['fondo']}")
        res.check("pista «Doble clic o F2» sobre la lectura", h["aviso"])

        page.mouse.dblclick(rt["x"], rt["y"])
        page.wait_for_timeout(80)
        res.check(
            "doble clic sobre la lectura -> F2",
            any(a.startswith("f2:") for a in notices(page)),
            f"avisos={notices(page)!r}",
        )

        prepare(page, TEXT)
        choose(page, 0, 12)
        c = page.evaluate(COPY_JS)
        res.check("copiar texto plano sin lecturas", KYOU not in c["plano"] and "今日" in c["plano"], repr(c["plano"]))
        res.check(
            "copiar HTML con el <ruby> entero",
            c["html"].count("<ruby>") == 2 and c["html"].count(KYOU) == 1,
            repr(c["html"]),
        )

        prepare(page, TEXT)
        cursor(page, 4)
        page.keyboard.press("Backspace")
        page.wait_for_timeout(80)
        deleted = visible(page)
        undo(page)
        page.wait_for_timeout(90)
        undone = visible(page)
        res.check("retroceso junto a la palabra con furigana", deleted.startswith("私は今とても"), repr(deleted))
        res.check("deshacer lo restaura", "今日" in undone, repr(undone))

        prepare(page, TEXT)
        cdp = page.context.new_cdp_session(page)
        for index, kana in ((4, "あ"), (2, "い")):
            cursor(page, index)
            cdp.send("Input.imeSetComposition", {"text": kana, "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": kana})
            page.wait_for_timeout(80)
        inside = page.evaluate("() => document.querySelector('ruby').textContent")
        res.check(
            "IME simulado: lo escrito no entra en el <ruby>",
            "あ" not in inside and "い" not in inside,
            visible(page),
        )

        prepare(page, TEXT)
        page.evaluate("() => aplicarVista(true)")
        page.wait_for_timeout(80)
        rt = box(page, "rt", 0)
        page.mouse.click(rt["x"], rt["y"])
        page.wait_for_timeout(60)
        res.check("vertical: clic sobre la lectura va a la palabra", selection(page)["enPalabra"] == "今日")

        prepare(page, TEXT)
        page.emulate_media(media="print")
        printed = page.evaluate(
            """() => {
                const rt = document.querySelector("rt"), s = getComputedStyle(rt);
                return {visible: s.visibility, alto: rt.getBoundingClientRect().height, color: s.color};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.check(
            "PDF: la lectura se imprime",
            printed["visible"] == "visible" and printed["alto"] > 0 and len(pdf) > 2000,
            f"alto={printed['alto']:.1f} color={printed['color']} pdf={len(pdf)} bytes",
        )
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
