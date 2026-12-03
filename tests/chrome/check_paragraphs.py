"""Paragraph-touching changes in the editor: formatting, styles, paste and undo without breaking paragraphs."""
import sys

from common import Results, box, choose, cursor, html, open_chrome, prepare, undo

R = "<ruby>日本<rt>にほん</rt></ruby>"

LINEAS_JS = """() => Array.from(document.querySelectorAll('#editor > div')).map((d) => {
    const c = d.cloneNode(true);
    c.querySelectorAll('rt').forEach((n) => n.remove());
    return c.textContent;
}).join('\\n')"""


def text(page) -> str:
    return page.evaluate(LINEAS_JS)


def styles(page) -> list[str]:
    """Return each paragraph's style ("" means Normal)."""
    return page.evaluate("() => pruebas.estilos()")


def redo(page) -> None:
    page.keyboard.press("Control+y")
    page.wait_for_timeout(30)


def main() -> int:
    results = Results()
    with open_chrome() as page:
        print("== 1. Formato al principio de un párrafo que empieza con furigana ==")
        cases = {
            "primer párrafo, sin estilo": (f"<div>{R}の題</div><div>後</div>", 0),
            "primer párrafo, título": (f'<div class="e-titulo1">{R}の題</div><div>後</div>', 0),
            "párrafo de en medio, título": (f'<div>前</div><div class="e-titulo1">{R}の題</div><div>後</div>', 1),
            "último párrafo, título": (f'<div>前</div><div class="e-titulo1">{R}の題</div>', 1),
            "ya en negrita, se subraya": (f'<div>前</div><div class="e-cita"><b>{R}</b>の題</div><div>後</div>', 1),
            "resaltado al principio": (f'<div>前</div><div><mark data-r="r1">{R}</mark>の題</div><div>後</div>', 1),
        }
        for name, (doc, start) in cases.items():
            prepare(page, doc)
            before = text(page)
            choose(page, start, start + 2)
            kind = "subrayado" if "ya en negrita" in name else "negrita"
            r = page.evaluate("(t) => formatear(t, null)", kind)
            h = html(page)
            tag_name = "<u>" if kind == "subrayado" else "<b>"
            results.check(
                f"{name}: no se pierde texto ni se juntan párrafos",
                r == "ok" and text(page) == before and h.count("<div") == doc.count("<div")
                and h.count("<ruby>") == doc.count("<ruby>") and tag_name in h,
                h,
            )
            undo(page)
            results.check(f"{name}: Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        print("\n== 2. Formato sobre una selección de varios párrafos ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文です。</div><div class="e-cita">引用文</div>'
        prepare(page, doc)
        before = text(page)
        choose(page, 1, 10)
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        classes = styles(page)
        results.check(
            "los tres párrafos siguen siendo tres, con su estilo",
            classes == ["titulo1", "", "cita"] and text(page) == before,
            f"{classes} {h}",
        )
        results.check(
            "cada párrafo lleva su negrita y la palabra con furigana entra entera",
            h.count("<b>") == 3 and "<b><ruby>日本" in h and "<b>引</b>" in h,
            h,
        )
        sel = page.evaluate("() => pruebas.seleccion()")
        results.check(
            "la selección sigue puesta (se puede encadenar otro formato)",
            sel in ([1, 10], [0, 10]),
            repr(sel),
        )
        r = page.evaluate("() => formatear('negrita', null)")
        results.check("volver a pulsar la quita de los tres", r == "ok" and "<b>" not in html(page), html(page))
        undo(page, 2)
        results.check("dos Ctrl+Z vuelven al principio", html(page) == doc, html(page))
        redo(page)
        results.check("y Ctrl+Y rehace la negrita", html(page).count("<b>") == 3, html(page))

        print("\n== 3 y 4. Furigana en todo el documento o en varios párrafos ==")
        doc = '<div class="e-titulo1">日本の題</div><div>本文</div>'
        prepare(page, doc)
        page.evaluate("() => pruebas.htmlSeleccion()")
        new = (
            f'<div class="e-titulo1">{R}の<ruby>題<rt>だい</rt></ruby></div>'
            "<div><ruby>本文<rt>ほんぶん</rt></ruby></div>"
        )
        page.evaluate("(h) => reemplazarSeleccion(h)", new)
        results.check("a todo un documento que empieza por título: nada queda dentro del título",
                      html(page) == new, html(page))
        undo(page)
        results.check("Ctrl+Z lo quita entero", html(page) == doc, html(page))

        doc = '<div>前の日本</div><div class="e-cita">本文です</div>'
        prepare(page, doc)
        choose(page, 2, 6)
        sel = page.evaluate("() => pruebas.htmlSeleccion()")
        new = sel.replace("日本", R).replace("本文", "<ruby>本文<rt>ほんぶん</rt></ruby>")
        page.evaluate("(h) => reemplazarSeleccion(h)", new)
        classes = styles(page)
        results.check("a una selección de dos párrafos: siguen siendo dos, cada uno con su estilo",
                      classes == ["", "cita"] and text(page) == "前の日本\n本文です", f"{classes} {html(page)}")
        results.check("y llevan su furigana", html(page).count("<ruby>") == 2, html(page))

        doc = f'<div>前の{R}</div><div class="e-cita"><ruby>本文<rt>ほんぶん</rt></ruby>です</div>'
        prepare(page, doc)
        choose(page, 2, 6)
        page.evaluate("() => quitarFurigana()")
        classes = styles(page)
        results.check("quitar furigana de dos párrafos no los parte",
                      classes == ["", "cita"] and "<ruby>" not in html(page), f"{classes} {html(page)}")

        print("\n== 5. Reemplazar todo con un título al principio ==")
        doc = '<div class="e-titulo1">題と題</div><div>本文の題</div>'
        prepare(page, doc)
        n = page.evaluate("() => reemplazarTodo('題', '話')")
        results.check("reemplaza las tres y no mete nada dentro del título",
                      n == 3 and html(page) == '<div class="e-titulo1">話と話</div><div>本文の話</div>', html(page))

        print("\n== Pegar párrafos dentro de un párrafo con estilo ==")
        doc = '<div class="e-cita">引用の文</div><div>後</div>'
        prepare(page, doc)
        cursor(page, 2)
        page.evaluate(
            """() => {
                const dt = new DataTransfer();
                dt.setData('text/html', '<div>一</div><div class="e-titulo2">二</div><div>三</div>');
                document.getElementById('editor').dispatchEvent(
                    new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
            }"""
        )
        page.wait_for_timeout(80)
        classes = styles(page)
        results.check(
            "como en Word: el primero se une al párrafo, el último a su final, el de en medio entra",
            text(page) == "引用一\n二\n三の文\n後" and classes == ["cita", "titulo2", "cita", ""],
            f"{text(page)!r} {classes}",
        )
        pos = page.evaluate("() => pruebas.seleccion()[0]")
        results.check("el cursor queda detrás de lo pegado", pos == 5, repr(pos))
        undo(page)
        results.check("Ctrl+Z lo quita", html(page) == doc, html(page))

        print("\n== La vista no salta y el cursor no se va ==")
        long_document = "".join(f"<div>第{i}段落の文です。</div>" for i in range(300))
        prepare(page, long_document)
        choose(page, 1500, 1503)
        page.evaluate(
            "() => { const r = window.getSelection().getRangeAt(0);"
            " r.startContainer.parentElement.scrollIntoView({block: 'center'}); }"
        )
        y0 = page.evaluate("() => document.scrollingElement.scrollTop")
        page.evaluate("() => formatear('negrita', null)")
        y1 = page.evaluate("() => document.scrollingElement.scrollTop")
        results.check("dar formato no mueve la vista", abs(y1 - y0) < 2, f"{y0} → {y1}")
        undo(page)
        y2 = page.evaluate("() => document.scrollingElement.scrollTop")
        sel = page.evaluate("() => pruebas.seleccion()")
        results.check(
            "Ctrl+Z tampoco (ni la selección se va al final)",
            abs(y2 - y0) < 2 and sel[0] == 1500,
            f"{y0} → {y2}, {sel}",
        )
        redo(page)
        y3 = page.evaluate("() => document.scrollingElement.scrollTop")
        results.check("ni Ctrl+Y", abs(y3 - y0) < 2, f"{y0} → {y3}")

        prepare(page, "<div>前</div><div><br></div><div>後</div>")
        empty = box(page, "#editor > div", 1)
        page.mouse.click(empty["x"], empty["y"])
        page.evaluate("() => aplicarEstilo('titulo1')")
        page.keyboard.type("題")
        page.wait_for_timeout(80)
        results.check(
            "estilo en un párrafo vacío: lo que se escribe después va en él",
            html(page) == '<div>前</div><div class="e-titulo1">題</div><div>後</div>',
            html(page),
        )

        prepare(page, '<div class="e-titulo1">題</div><div><br></div>')
        choose(page, 0, 1)
        page.evaluate("() => formatear('negrita', null)")
        undo(page)
        loose = page.evaluate(
            "() => Array.from(document.getElementById('editor').childNodes).filter((n) => n.nodeType === 3).length"
        )
        results.check(
            "tras deshacer no quedan anclas sueltas en la raíz",
            loose == 0 and "\u200b" not in html(page),
            f"{loose} {html(page)!r}",
        )

        print("\n== El análisis gramatical se conserva ==")
        prepare(page, "<div>今日は良い天気です。</div>")
        available = page.evaluate("() => analisisDisponible()")
        if available:
            d = page.evaluate("() => datosAnalisis()")
            page.evaluate("(v) => pintarAnalisis(v, [[0, 2, 'sustantivo'], [3, 5, 'adjetivo']])", d["version"])
            choose(page, 0, 2)
            page.evaluate("() => formatear('negrita', null)")
            n = page.evaluate(
                "() => CSS.highlights.has('g-sustantivo') ? [...CSS.highlights.get('g-sustantivo')].length : 0"
            )
            results.check("tras dar formato el análisis sigue pintado", n == 1, repr(n))
        else:
            results.check(
                "CSS.highlights disponible en este Chrome",
                False,
                "analisisDisponible() dice que no",
            )
    return results.output()


if __name__ == "__main__":
    sys.exit(main())
