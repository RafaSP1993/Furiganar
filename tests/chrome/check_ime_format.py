"""Automatic furigana inside formatted text (Playwright + Chrome, no Qt)."""
import re
import sys

from common import Results, cursor, html, open_chrome, prepare, undo

RUBY = "<ruby>辛<rt>から</rt></ruby>い"
CURSOR = "⁣"
FORMATS = [
    ("negrita", "<b>{}</b>", "b"),
    ("subrayado", "<u>{}</u>", "u"),
    ("傍点", '<em class="bouten">{}</em>', "em"),
    ("tachado", "<s>{}</s>", "s"),
    ("color", '<span data-c="c1">{}</span>', "[data-c]"),
    ("tamaño", '<span style="font-size: 20pt;">{}</span>', "span[style]"),
    ("resaltado", '<mark data-r="r1">{}</mark>', "mark"),
]
CASOS = [
    ("en medio", "<div>私は{F}です。</div>", f"とて{CURSOR}も"),
    ("al final del formato", "<div>私は{F}です。</div>", f"とても{CURSOR}"),
    ("al final del párrafo", "<div>私は{F}</div><div>次</div>", f"とても{CURSOR}"),
    ("párrafo entero con formato", "<div>{F}</div><div>次</div>", f"とても{CURSOR}"),
]

WAIT_FURIGANA_JS = """() => new Promise((listo) => {
    const t0 = performance.now();
    const mirar = () => {
        const a = avisosPuente.filter((x) => x.startsWith('furi:'));
        if (a.length) listo(Number(a[a.length - 1].slice(5)));
        else if (performance.now() - t0 > 2000) listo(null);
        else setTimeout(mirar, 20);
    };
    mirar();
})"""


def plain_text(fragment: str) -> str:
    """Return the text read from an HTML fragment, without tags or readings."""
    return re.sub(r"<rt>.*?</rt>|<[^>]+>", "", fragment)


def place(page, doc: str, letter: int | None = None) -> None:
    """Load the document and place the cursor."""
    if CURSOR in doc:
        letter = len(plain_text(doc.split(CURSOR)[0]))
        doc = doc.replace(CURSOR, "")
    prepare(page, doc)
    if letter is None:
        return
    at_end, accumulated = False, 0
    for paragraph in doc.split("</div>"):
        accumulated += len(plain_text(paragraph))
        if plain_text(paragraph) and accumulated == letter:
            at_end = True
    if at_end and letter > 0:
        cursor(page, letter - 1)
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(30)
    else:
        cursor(page, letter)


def redo(page) -> None:
    """Press Ctrl+Y."""
    page.keyboard.press("Control+y")
    page.wait_for_timeout(30)


def main() -> int:
    res = Results()
    with open_chrome() as page:
        page.evaluate("() => activarAutoFurigana(true)")
        cdp = page.context.new_cdp_session(page)

        def write(text: str) -> None:
            cdp.send("Input.insertText", {"text": text})
            page.wait_for_timeout(30)

        def ime(apply: bool = True):
            """Turn からい into 辛い with the IME; when `apply`, the Python reading arrives."""
            cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
            write("辛い")
            ident = page.evaluate(WAIT_FURIGANA_JS)
            if apply and ident:
                page.evaluate("([i, h]) => aplicarPendiente(i, h)", [ident, RUBY])
            return ident

        print("== 1. La palabra convertida se queda dentro del formato ==")
        for format_name, template, selector in FORMATS:
            for case_name, doc, content in CASOS:
                place(page, doc.replace("{F}", template.format(content)))
                request_id = ime()
                expected = doc.replace("{F}", template.format(content.replace(CURSOR, RUBY)))
                res.check(f"{format_name}, {case_name}", bool(request_id) and html(page) == expected, html(page))

        print("\n== 2. Después de la conversión ==")
        place(page, "<div>私は<b>とても</b>です。</div>", 5)
        ime()
        write("ね")
        res.check(
            "se sigue escribiendo en negrita",
            html(page) == f"<div>私は<b>とても{RUBY}ね</b>です。</div>",
            html(page),
        )
        place(page, "<div>私は<b>とても</b>です。</div>", 5)
        request_id = ime(apply=False)
        write("ね")
        page.evaluate("([i, h]) => aplicarPendiente(i, h)", [request_id, RUBY])
        write("よ")
        res.check(
            "si ya se ha seguido escribiendo, el cursor no se mueve",
            html(page) == f"<div>私は<b>とても{RUBY}ねよ</b>です。</div>",
            html(page),
        )
        place(page, "<div>私は<b>とても</b>です。</div>", 5)
        ime()
        undo(page)
        a = html(page)
        undo(page)
        b = html(page)
        redo(page)
        redo(page)
        c = html(page)
        res.check(
            "Ctrl+Z quita el furigana y luego el texto; Ctrl+Y lo devuelve",
            a == "<div>私は<b>とても辛い</b>です。</div>"
            and b == "<div>私は<b>とても</b>です。</div>"
            and c == f"<div>私は<b>とても{RUBY}</b>です。</div>",
            f"{a} | {b} | {c}",
        )

        print("\n== 3. F2 y retroceso dentro de un formato ==")
        place(page, f"<div>私は<b>とても{RUBY}</b>です。</div>", 5)
        page.evaluate("() => { infoRuby(); reemplazarRuby('<ruby>辛<rt>つら</rt></ruby>'); }")
        res.check(
            "F2: la palabra sigue en negrita",
            html(page) == "<div>私は<b>とても<ruby>辛<rt>つら</rt></ruby>い</b>です。</div>",
            html(page),
        )
        place(page, "<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 7)
        page.keyboard.press("Backspace")
        h = html(page)
        res.check(
            "retroceso tras la palabra: lo que queda sigue en negrita",
            h.startswith("<div>私は<b>とても") and "日" in h.split("</b>")[0] and "本" not in plain_text(h),
            h,
        )
        place(page, "<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 5)
        page.keyboard.press("Delete")
        h = html(page)
        res.check(
            "Supr ante la palabra: lo que queda sigue en negrita",
            h.startswith("<div>私は<b>とても") and "本" in h.split("</b>")[0] and "日" not in plain_text(h),
            h,
        )

        print("\n== 4. Lo que ya funcionaba ==")
        place(page, "<div>私はとても</div><div>次</div>", 5)
        ime()
        res.check(
            "sin formato, al final del párrafo",
            html(page) == f"<div>私はとても{RUBY}</div><div>次</div>",
            html(page),
        )
        place(page, "<div><b>とても</b>私は</div><div>次</div>", 5)
        ime()
        res.check(
            "texto normal al final de un párrafo con negrita delante",
            html(page) == f"<div><b>とても</b>私は{RUBY}</div><div>次</div>",
            html(page),
        )
        place(page, '<div class="e-titulo1">私は<b>とても</b></div><div>次</div>', 5)
        ime()
        res.check(
            "negrita al final de un título",
            html(page) == f'<div class="e-titulo1">私は<b>とても{RUBY}</b></div><div>次</div>',
            html(page),
        )
        place(page, '<div>私は<b><span data-c="c1">とても</span></b>です。</div>', 5)
        ime()
        res.check(
            "formato anidado (negrita y color)",
            html(page) == f'<div>私は<b><span data-c="c1">とても{RUBY}</span></b>です。</div>',
            html(page),
        )
        place(page, f"<div>私は<b>{CURSOR}とても</b>です。</div>")
        ime()
        res.check(
            "al principio del formato: fuera, como al write sin furigana",
            html(page) == f"<div>私は{RUBY}<b>とても</b>です。</div>",
            html(page),
        )

        print("\n== 5. Tiempo en un documento largo ==")
        long_doc = "".join(f"<div>私は<b>とても</b>元気です。{'あ' * 300}</div>" for _ in range(120))
        place(page, long_doc, 5)
        cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
        write("辛い")
        request_id = page.evaluate(WAIT_FURIGANA_JS)
        ms = page.evaluate(
            "([i, h]) => { const t = performance.now(); aplicarPendiente(i, h); return performance.now() - t; }",
            [request_id, RUBY],
        )
        res.check(
            f"conversión dentro de negrita en ~40.000 caracteres: {ms:.0f} ms (< 150)",
            request_id is not None and ms < 150,
            f"{ms:.0f} ms, pedido={request_id}",
        )
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
