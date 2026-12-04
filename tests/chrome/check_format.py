"""Format bar in the editor: bold, underline, emphasis dots, font, size, highlights and paragraph styles."""
import sys

from common import Results, choose, cursor, html, open_chrome, prepare, state, undo, visible

TEXT = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
PLAIN_TEXT = "私は今日とても元気です。"

INICIO_RUBY = (
    "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、ひらがな、カタカナ、"
    "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>組<rt>く</rt></ruby>み"
    "<ruby>合<rt>あ</rt></ruby>わせて<ruby>構成<rt>こうせい</rt></ruby>されます。</div>"
)
START_TEXT = "日本語のテキストは、ひらがな、カタカナ、漢字を組み合わせて構成されます。"

RUBIES_JS = """(dentro) => Array.from(document.querySelectorAll('#editor ruby')).map((ruby) => ({
    base: Array.from(ruby.childNodes).filter((n) => n.nodeName !== 'RT').map((n) => n.textContent).join(''),
    lectura: ruby.querySelector('rt') ? ruby.querySelector('rt').textContent : '',
    dentro: !!ruby.closest(dentro),
    lecturaDentro: !!(ruby.querySelector('rt') && ruby.querySelector('rt').closest(dentro)),
    peso: getComputedStyle(ruby).fontWeight,
}))"""

TEXTS_JS = """(sel) => Array.from(document.querySelectorAll(sel)).map((e) => {
    const c = e.cloneNode(true);
    c.querySelectorAll('rt').forEach((n) => n.remove());
    return c.textContent;
})"""

LETRA_JS = """(i) => {
    const it = document.createTreeWalker(document.getElementById('editor'), NodeFilter.SHOW_TEXT);
    let n = 0;
    for (let t = it.nextNode(); t; t = it.nextNode()) {
        const el = t.parentElement;
        if (el.closest('rt') || t.textContent.length === 0) continue;
        if (i < n + t.textContent.length) return {b: !!el.closest('b'), span: !!el.closest('span')};
        n += t.textContent.length;
    }
    return null;
}"""

COPIAR_JS = """() => {
    const dt = new DataTransfer();
    document.getElementById('editor').dispatchEvent(
        new ClipboardEvent('copy', {clipboardData: dt, bubbles: true, cancelable: true}));
    return {html: dt.getData('text/html'), plano: dt.getData('text/plain')};
}"""


def redo(page) -> None:
    page.keyboard.press("Control+y")
    page.wait_for_timeout(30)


def styles(page) -> list[str]:
    """Return the style of each paragraph ("" means Normal)."""
    return page.evaluate("() => pruebas.estilos()")


def main() -> int:
    from furiganar.document import DEFAULT_DATA

    res = Results()
    with open_chrome() as page:
        print("== Negrita, subrayado y puntos de énfasis ==")
        prepare(page, TEXT)
        choose(page, 4, 7)
        r = page.evaluate("() => formatear('negrita', null)")
        res.check(
            "negrita sobre texto suelto",
            r == "ok" and "<b>とても</b>" in html(page) and visible(page) == PLAIN_TEXT,
            html(page),
        )

        r2 = page.evaluate("() => formatear('negrita', null)")
        res.check(
            "volver a pulsar quita la negrita",
            r2 == "ok" and "<b>" not in html(page) and visible(page) == PLAIN_TEXT,
            html(page),
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        sel = page.evaluate("() => pruebas.seleccion()")
        res.check("la selección sigue puesta tras dar formato", sel == [4, 7], repr(sel))
        page.evaluate("() => formatear('subrayado', null)")
        h = html(page)
        res.check(
            "negrita y subrayado a la vez",
            ("<u><b>とても</b></u>" in h or "<b><u>とても</u></b>" in h) and visible(page) == PLAIN_TEXT,
            h,
        )

        print("\n== La palabra con furigana entra entera ==")
        prepare(page, TEXT)
        choose(page, 3, 8)
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        intact = [
            {"base": r["base"], "lectura": r["lectura"], "negrita": r["dentro"], "peso": r["peso"]}
            for r in page.evaluate(RUBIES_JS, "b")
        ]
        res.check(
            "las dos palabras con furigana quedan enteras y en negrita",
            intact == [
                {"base": "今日", "lectura": "きょう", "negrita": True, "peso": "700"},
                {"base": "元気", "lectura": "げんき", "negrita": True, "peso": "700"},
            ],
            repr(intact),
        )
        res.check(
            "no se parte ningún <ruby> ni ninguna lectura",
            h.count("<ruby>") == 2 and h.count("<rt>") == 2 and visible(page) == PLAIN_TEXT,
            h,
        )
        res.check(
            "la negrita no se come las letras de fuera",
            "私は" in h.split("<b>")[0] and "です。" in h.split("</b>")[-1],
            h,
        )

        prepare(page, TEXT)
        choose(page, 2, 4)
        page.evaluate("() => formatear('negrita', null)")
        res.check(
            "la lectura de una palabra en negrita también está dentro",
            page.evaluate("() => !!document.querySelector('#editor rt').closest('b')"),
        )

        print("\n== Puntos de énfasis (傍点) ==")
        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => formatear('bouten', null)")
        emphasis = page.evaluate(
            """() => {
                const em = document.querySelector('#editor em.bouten');
                const rt = document.querySelector('#editor rt');
                const s = em ? getComputedStyle(em) : null;
                return {
                    hay: !!em,
                    estilo: s ? s.fontStyle : "",
                    marca: s ? (s.webkitTextEmphasis || s.textEmphasis || "") : "",
                    sitio: s ? (s.webkitTextEmphasisPosition || s.textEmphasisPosition) : "",
                    lectura: rt ? (getComputedStyle(rt).webkitTextEmphasisStyle
                                   || getComputedStyle(rt).textEmphasisStyle) : "",
                };
            }"""
        )
        res.check(
            '<em class="bouten"> con puntos sesame y sin cursiva',
            emphasis["hay"] and emphasis["estilo"] == "normal" and "sesame" in emphasis["marca"],
            repr(emphasis),
        )
        res.check(
            "en horizontal los puntos van debajo (no chocan con el furigana)",
            "under" in emphasis["sitio"],
            emphasis["sitio"],
        )
        res.check("la lectura no lleva puntos de énfasis", emphasis["lectura"] in ("none", ""), emphasis["lectura"])

        page.evaluate("() => aplicarVista(true)")
        page.wait_for_timeout(60)
        position = page.evaluate(
            "() => { const s = getComputedStyle(document.querySelector('#editor em.bouten'));"
            " return s.webkitTextEmphasisPosition || s.textEmphasisPosition; }"
        )
        res.check("en vertical los puntos van a la derecha (no a la izquierda)", "left" not in position, position)

        print("\n== Deshacer ==")
        prepare(page, TEXT)
        before = html(page)
        choose(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        page.wait_for_timeout(60)
        undo(page)
        res.check(
            "Ctrl+Z deshace la negrita de una vez",
            "<b>" not in html(page) and visible(page) == PLAIN_TEXT,
            f"antes={before!r} ahora={html(page)!r}",
        )

        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate(
            "() => pruebas.formatearVarios([['negrita', true], ['subrayado', true], ['bouten', true], ['tamano', '24pt']])"
        )
        page.wait_for_timeout(60)
        with_all = html(page)
        undo(page)
        res.check(
            "varios formatos de golpe se deshacen en un solo paso",
            all(t in with_all for t in ("<b>", "<u>", "bouten", "24pt"))
            and "<b>" not in html(page) and "24pt" not in html(page),
            html(page),
        )

        print("\n== Estado de la barra ==")
        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        choose(page, 4, 7)
        e1 = state(page)
        choose(page, 0, 12)
        e2 = state(page)
        choose(page, 9, 11)
        e3 = state(page)
        res.check("con todo en negrita el botón sale marcado", e1["negrita"] is True, repr(e1))
        res.check("con parte en negrita sale sin marcar", e2["negrita"] is False, repr(e2))
        res.check("sin negrita sale sin marcar", e3["negrita"] is False, repr(e3))
        res.check("el tamaño se devuelve en puntos", e3["tamano"] == 15, repr(e3["tamano"]))

        print("\n== Quitar el formato de una parte ==")
        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => formatear('negrita', null)")
        choose(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        parts = page.evaluate(TEXTS_JS, "#editor b")
        res.check(
            "quitar la negrita de en medio parte el <b> en dos",
            parts == ["私は今日", "元気です。"] and visible(page) == PLAIN_TEXT,
            repr(parts),
        )
        res.check(
            "y no se rompe ninguna palabra con furigana",
            h.count("<ruby>") == 2 and h.count("<rt>") == 2,
            h,
        )

        print("\n== Atajos de teclado ==")
        prepare(page, TEXT)
        choose(page, 4, 7)
        page.keyboard.press("Control+b")
        page.wait_for_timeout(80)
        res.check("Ctrl+B pone negrita", "<b>とても</b>" in html(page), html(page))
        choose(page, 4, 7)
        page.keyboard.press("Control+u")
        page.wait_for_timeout(80)
        res.check("Ctrl+U pone subrayado", "<u>" in html(page), html(page))
        choose(page, 4, 7)
        page.keyboard.press("Control+Shift+p")
        page.wait_for_timeout(80)
        res.check("Ctrl+Mayús+P pone los puntos de énfasis", "bouten" in html(page), html(page))
        choose(page, 4, 7)
        page.keyboard.press("Control+i")
        page.wait_for_timeout(80)
        res.check(
            "Ctrl+I no mete cursiva",
            "<i>" not in html(page) and "italic" not in html(page),
            html(page),
        )

        prepare(page, TEXT)
        cursor(page, 4)
        r = page.evaluate("() => formatear('negrita', null)")
        res.check("sin selección no se da formato", r == "sin-seleccion", r)

        print("\n== Fuente y tamaño de la selección ==")
        prepare(page, TEXT)
        choose(page, 2, 4)
        page.evaluate("() => formatear('tamano', '24pt')")
        page.evaluate("(v) => formatear('fuente', v)", '"Yu Mincho"')
        measurements = page.evaluate(
            """() => {
                const ruby = document.querySelector('#editor ruby'), rt = ruby.querySelector('rt');
                const s = getComputedStyle(ruby);
                return {
                    px: parseFloat(s.fontSize),
                    rt: parseFloat(getComputedStyle(rt).fontSize),
                    familia: s.fontFamily,
                    dentro: !!ruby.closest('span'),
                };
            }"""
        )
        res.check(
            "el tamaño en puntos llega al <ruby> entero",
            measurements["dentro"] and abs(measurements["px"] - 32) < 0.6,
            repr(measurements),
        )
        res.check(
            "el furigana escala solo con la palabra",
            abs(measurements["rt"] - measurements["px"] / 2) < 0.6,
            repr(measurements),
        )
        res.check("la fuente se aplica a la selección", "Yu Mincho" in measurements["familia"], measurements["familia"])
        choose(page, 2, 4)
        e = state(page)
        res.check("la barra lee el tamaño puesto (24 pt)", e["tamano"] == 24, repr(e["tamano"]))
        res.check("un solo <span> con las dos cosas", html(page).count("<span") == 1, html(page))

        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['negrita', true], ['tamano', '24pt']])")
        choose(page, 4, 7)
        page.evaluate("() => quitarFormato()")
        middle = page.evaluate(LETRA_JS, 5)
        outside = page.evaluate(LETRA_JS, 1)
        clean = {
            "medio": bool(middle["b"] or middle["span"]),
            "fuera": bool(outside["b"] and outside["span"]),
        }
        res.check(
            "«Quitar formato» deja limpia solo la selección",
            clean["medio"] is False and clean["fuera"] is True and visible(page) == PLAIN_TEXT,
            repr(clean),
        )

        print("\n== Highlights con nombre ==")
        yellow, green = DEFAULT_DATA["resaltados"][0], DEFAULT_DATA["resaltados"][1]
        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        highlight = page.evaluate(
            """() => {
                const m = document.querySelector('#editor mark');
                if (!m) return null;
                const s = getComputedStyle(m);
                return {id: m.dataset.r, texto: m.textContent,
                        fondo: s.backgroundColor, color: s.color};
            }"""
        )
        res.check(
            "resaltar guarda el id, no el color",
            highlight and highlight["id"] == "r1" and highlight["texto"] == "とても",
            repr(highlight),
        )
        res.check(
            "el color sale del CSS que genera document.data_css",
            highlight and highlight["fondo"] == "rgb(255, 233, 168)",
            f"{highlight['fondo'] if highlight else None} (esperado {yellow['color']})",
        )
        res.check(
            "el resaltado no cambia el color de la letra",
            highlight and highlight["color"] == "rgb(31, 31, 31)",
            highlight and highlight["color"],
        )

        choose(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        res.check(
            "el mismo color otra vez quita el resaltado",
            "<mark" not in html(page) and visible(page) == PLAIN_TEXT,
            html(page),
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        choose(page, 4, 7)
        page.evaluate("() => resaltar('r2')")
        h = html(page)
        res.check(
            "cambiar de color sustituye el <mark>, no lo anida",
            h.count("<mark") == 1 and 'data-r="r2"' in h and 'data-r="r1"' not in h,
            h,
        )
        res.check(
            "y el color nuevo es el del CSS",
            page.evaluate("() => getComputedStyle(document.querySelector('#editor mark')).backgroundColor")
            == "rgb(205, 235, 197)",
            green["color"],
        )

        prepare(page, TEXT)
        choose(page, 3, 8)
        page.evaluate("() => resaltar('r1')")
        h = html(page)
        intact = [
            {"base": r["base"], "dentro": r["dentro"], "lectura": r["lecturaDentro"]}
            for r in page.evaluate(RUBIES_JS, "mark")
        ]
        res.check(
            "el resaltado coge la palabra con furigana entera",
            intact == [
                {"base": "今日", "dentro": True, "lectura": True},
                {"base": "元気", "dentro": True, "lectura": True},
            ],
            repr(intact),
        )
        res.check(
            "no se parte ningún <ruby> al resaltar",
            h.count("<ruby>") == 2 and h.count("<rt>") == 2 and visible(page) == PLAIN_TEXT,
            h,
        )

        choose(page, 4, 7)
        page.evaluate("() => formatear('resaltado', '')")
        chunks = page.evaluate(TEXTS_JS, "#editor mark")
        res.check(
            "quitar el resaltado de en medio parte el <mark> en dos",
            chunks == ["今日", "元気"] and visible(page) == PLAIN_TEXT,
            repr(chunks),
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        choose(page, 4, 7)
        e1 = state(page)
        choose(page, 0, 12)
        e2 = state(page)
        res.check("formatoSeleccion dice qué resaltado hay", e1["resaltado"] == "r1", repr(e1["resaltado"]))
        res.check(
            "si no es el mismo en toda la selección, no hay ninguno",
            e2["resaltado"] == "",
            repr(e2["resaltado"]),
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => pruebas.formatearVarios([['negrita', true], ['resaltado', 'r1']])")
        page.wait_for_timeout(60)
        with_both = html(page)
        undo(page)
        res.check(
            "negrita y resaltado a la vez se deshacen en un paso",
            "<mark" in with_both and "<b>" in with_both
            and "<mark" not in html(page) and "<b>" not in html(page),
            html(page),
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        page.evaluate("() => aplicarTema('oscuro')")
        page.wait_for_timeout(60)
        dark = page.evaluate(
            """() => {
                const s = getComputedStyle(document.querySelector('#editor mark'));
                return {fondo: s.backgroundColor, color: s.color};
            }"""
        )
        res.check(
            "en tema oscuro el resaltado es translúcido",
            "/ 0." in dark["fondo"] or dark["fondo"].startswith("rgba("),
            repr(dark),
        )
        res.check(
            "y la letra sigue siendo la del tema oscuro",
            dark["color"] == "rgb(230, 227, 220)",
            dark["color"],
        )

        prepare(page, '<div><mark data-r="r2">色</mark><mark data-r="mal id">x</mark><mark>sin id</mark></div>')
        pasted = html(page)
        res.check(
            "al pegar se conserva el <mark data-r> válido y se tira el raro",
            pasted == '<div><mark data-r="r2">色</mark>xsin id</div>',
            repr(pasted),
        )

        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => resaltar('r1')")
        page.emulate_media(media="print")
        print_style = page.evaluate(
            """() => {
                const s = getComputedStyle(document.querySelector('#editor mark'));
                return {fondo: s.backgroundColor,
                        ajuste: s.printColorAdjust || s.webkitPrintColorAdjust};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.check(
            "PDF: el resaltado se imprime",
            print_style["ajuste"] == "exact" and print_style["fondo"] == "rgb(255, 233, 168)" and len(pdf) > 2000,
            f"{print_style} pdf={len(pdf)} bytes",
        )

        print("\n== Palabra con furigana al principio del párrafo ==")
        prepare(page, INICIO_RUBY)
        choose(page, 0, 8)
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        res.check(
            "negrita desde la primera letra no parte el párrafo",
            h.startswith("<div>") and h.count("<div>") == 1 and h.count("<b>") == 1,
            h[:150],
        )
        res.check(
            "y la palabra con furigana sigue entera",
            h.count("<ruby>") == 5 and h.count("<rt>") == 5 and visible(page) == START_TEXT,
            h[:150],
        )

        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        after_arrow = page.evaluate(
            """() => {
                const s = window.getSelection();
                const el = s.anchorNode && (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement);
                return {vacia: s.isCollapsed, enRuby: !!(el && el.closest('ruby')), letra: pruebas.cursor()};
            }"""
        )
        res.check(
            "tras dar formato, la flecha mueve el cursor",
            after_arrow["vacia"] and not after_arrow["enRuby"],
            repr(after_arrow),
        )
        letter_before = after_arrow["letra"]
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        letter_after = cursor(page)
        res.check(
            "y sigue moviéndose con cada pulsación",
            letter_before is not None and letter_after is not None and letter_after > letter_before,
            f"{letter_before} -> {letter_after}",
        )


        print("\n== Estilos de párrafo ==")
        prepare(page, TEXT)
        choose(page, 2, 4)
        r = page.evaluate("() => aplicarEstilo('titulo1')")
        heading = page.evaluate(
            """() => {
                const d = document.querySelector('#editor > div');
                const s = getComputedStyle(d);
                return {clase: d.className, px: parseFloat(s.fontSize),
                        peso: s.fontWeight, margen: s.marginBlockStart};
            }"""
        )
        res.check(
            "el estilo va en la clase del párrafo",
            r == "ok" and heading["clase"] == "e-titulo1" and visible(page) == PLAIN_TEXT,
            repr(heading),
        )
        res.check(
            "y el CSS que genera Python lo pinta (26 pt y negrita)",
            abs(heading["px"] - 26 * 4 / 3) < 0.6 and heading["peso"] == "700",
            repr(heading),
        )

        page.evaluate("() => aplicarEstilo('normal')")
        res.check("Normal quita la clase", html(page) == TEXT and visible(page) == PLAIN_TEXT, html(page))

        prepare(page, TEXT)
        cursor(page, 3)
        page.evaluate("() => aplicarEstilo('cita')")
        res.check("con el cursor suelto se aplica a su párrafo", 'class="e-cita"' in html(page), html(page))
        indent = page.evaluate(
            "() => getComputedStyle(document.querySelector('#editor > div')).paddingInlineStart"
        )
        res.check("la sangría de Cita se aplica", indent.startswith("40"), indent)

        prepare(page, "私は<ruby>元気<rt>げんき</rt></ruby>です。")
        cursor(page, 1)
        page.evaluate("() => aplicarEstilo('titulo2')")
        h = html(page)
        res.check(
            "el texto suelto se envuelve en un <div> con el estilo",
            h.startswith('<div class="e-titulo2">') and h.count("<div") == 1 and h.count("<ruby>") == 1,
            h,
        )

        prepare(page, "<div>一</div><div><br></div><div>三</div>")
        choose(page, 0, 2)
        page.evaluate("() => aplicarEstilo('nota')")
        classes = styles(page)
        res.check(
            "varias líneas seguidas cogen el estilo, también la vacía",
            classes == ["nota", "nota", "nota"],
            repr(classes),
        )

        prepare(page, '<div class="e-titulo1">題</div><div>本文</div>')
        cursor(page, 0)
        e1 = state(page)
        choose(page, 0, 3)
        e2 = state(page)
        res.check("el desplegable sabe el estilo del párrafo", e1["estilo"] == "titulo1", repr(e1["estilo"]))
        res.check("con estilos distintos se queda en blanco", e2["estilo"] == "", repr(e2["estilo"]))

        prepare(page, "")
        res.check(
            "en un documento vacío el estilo es Normal",
            page.evaluate("() => pruebas.estiloSeleccion()") == "normal",
            repr(page.evaluate("() => pruebas.estiloSeleccion()")),
        )
        prepare(page, TEXT)
        cursor(page, 1)
        res.check("un párrafo sin clase es Normal", state(page)["estilo"] == "normal", repr(state(page)["estilo"]))

        prepare(page, TEXT)
        cursor(page, 1)
        page.evaluate("() => { avisosPuente.length = 0; }")
        page.evaluate("() => aplicarEstilo('titulo1')")
        notices = page.evaluate("() => [...avisosPuente]")
        res.check(
            "aplicar un estilo avisa a Python de que hay cambios",
            any(a.startswith("mod:") for a in notices),
            f"avisos={notices!r}",
        )

        page.wait_for_timeout(60)
        undo(page)
        res.check(
            "Ctrl+Z deshace el cambio de estilo",
            visible(page) == PLAIN_TEXT and "e-titulo1" not in html(page),
            html(page),
        )
        redo(page)
        res.check(
            "Ctrl+Y lo rehace",
            visible(page) == PLAIN_TEXT and "e-titulo1" in html(page),
            html(page),
        )

        prepare(page, '<div class="e-titulo1">題名</div><div>本文</div>')
        cursor(page, 2)
        page.keyboard.press("Enter")
        page.wait_for_timeout(120)
        classes = styles(page)
        res.check(
            "Intro al final de un título deja el siguiente en Normal",
            classes[:2] == ["titulo1", ""],
            repr(classes),
        )

        prepare(page, '<div class="e-titulo1">題名</div>')
        cursor(page, 1)
        page.keyboard.press("Enter")
        page.wait_for_timeout(120)
        classes = styles(page)
        res.check(
            "partir un título por la mitad conserva el estilo en las dos partes",
            classes == ["titulo1", "titulo1"],
            repr(classes),
        )

        prepare(page, '<div class="e-titulo1">私は<ruby>元気<rt>げんき</rt></ruby>です。</div>')
        choose(page, 2, 4)
        page.evaluate("() => formatear('bouten', null)")
        inside = page.evaluate(
            """() => {
                const em = document.querySelector('#editor em.bouten');
                return {hay: !!em, ruby: !!(em && em.querySelector('ruby')),
                        clase: document.querySelector('#editor > div').className,
                        marca: em ? (getComputedStyle(em).webkitTextEmphasisStyle
                                     || getComputedStyle(em).textEmphasisStyle) : ""};
            }"""
        )
        res.check(
            "dentro de un título, los puntos de énfasis siguen ganando al estilo",
            inside["hay"] and inside["ruby"] and inside["clase"] == "e-titulo1" and "sesame" in inside["marca"],
            repr(inside),
        )

        print("\n== Pegar y export ==")
        prepare(
            page,
            '<div class="e-titulo1">題</div>'
            '<div class="otra">x</div>'
            '<span style="font-family: Yu Mincho; font-size: 18pt">a</span>'
            '<span style="color: red; background: yellow">b</span>'
            '<span style="font-size: 3000zz">c</span>'
            "<i>d</i><em>e</em>",
        )
        pasted = html(page)
        res.check(
            "al pegar se conserva la clase del estilo y se tira la clase rara",
            '<div class="e-titulo1">題</div>' in pasted and "otra" not in pasted,
            pasted,
        )
        res.check(
            "al pegar se conservan la fuente y el tamaño del <span>",
            '<span style="font-family: Yu Mincho; font-size: 18pt;">a</span>' in pasted,
            pasted,
        )
        res.check(
            "y se tiran el color, el fondo, los tamaños raros y la cursiva",
            "color" not in pasted and "3000zz" not in pasted
            and "<i>" not in pasted and "<em>" not in pasted
            and pasted.endswith("bcde</div>"),
            pasted,
        )

        prepare(page, '<div class="e-titulo1">題名</div><div>本文</div>')
        saved = page.evaluate("() => htmlDocumento()")
        res.check(
            "el HTML que se guarda lleva la clase del estilo",
            'class="e-titulo1"' in saved and "\u200b" not in saved,
            saved,
        )

        choose(page, 0, 4)
        plain = page.evaluate(COPIAR_JS)["plano"]
        res.check("en texto plano cada párrafo es una línea", plain == "題名\n本文", repr(plain))

        prepare(page, '<div class="e-titulo1">題名</div><div class="e-cita">引用</div>')
        page.emulate_media(media="print")
        print_style = page.evaluate(
            """() => {
                const t = getComputedStyle(document.querySelector('#editor .e-titulo1'));
                const c = getComputedStyle(document.querySelector('#editor .e-cita'));
                return {px: parseFloat(t.fontSize), peso: t.fontWeight,
                        sangria: c.paddingInlineStart};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.check(
            "PDF: los estilos de párrafo se imprimen",
            abs(print_style["px"] - 26 * 4 / 3) < 0.6 and print_style["peso"] == "700"
            and print_style["sangria"].startswith("40") and len(pdf) > 2000,
            f"{print_style} pdf={len(pdf)} bytes",
        )

        print("\n== Lo que no debe romperse ==")
        prepare(page, TEXT)
        choose(page, 2, 4)
        page.evaluate("() => formatear('negrita', null)")
        cursor(page, 4)
        res.check(
            "el cursor sigue parando junto a la palabra en negrita",
            cursor(page) == 4 and "<b><ruby>今日<rt>きょう</rt></ruby></b>" in html(page),
            f"cursor={cursor(page)!r} {html(page)}",
        )

        page.keyboard.press("Backspace")
        page.wait_for_timeout(100)
        res.check(
            "retroceso junto a la palabra en negrita",
            visible(page).startswith("私は今とても"),
            repr(visible(page)),
        )

        prepare(page, TEXT)
        choose(page, 2, 4)
        page.evaluate("() => formatear('negrita', null)")
        cdp = page.context.new_cdp_session(page)
        for letter, kana in ((4, "あ"), (2, "い")):
            cursor(page, letter)
            cdp.send("Input.imeSetComposition", {"text": kana, "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": kana})
            page.wait_for_timeout(80)
        inside = page.evaluate("() => document.querySelector('#editor ruby').textContent")
        res.check(
            "IME simulado: lo escrito no entra en el <ruby> en negrita",
            "あ" not in inside and "い" not in inside,
            repr(visible(page)),
        )

        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['negrita', true], ['bouten', true]])")
        copied = page.evaluate(COPIAR_JS)["html"]
        prepare(page, copied)
        pasted = html(page)
        res.check(
            "al pegar se conservan negrita y puntos de énfasis",
            "<b>" in pasted and 'class="bouten"' in pasted,
            pasted[:160],
        )
        res.check(
            "al pegar no se cuela la cursiva",
            "<i>" not in pasted and "<em>" not in pasted,
            pasted[:160],
        )

        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        found = page.evaluate("() => buscar('とても', false)")
        res.check("la búsqueda encuentra el texto en negrita", (found or {}).get("total") == 1, repr(found))

        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['negrita', true], ['bouten', true]])")
        page.emulate_media(media="print")
        print_style = page.evaluate(
            """() => {
                const em = document.querySelector('#editor em.bouten');
                const s = getComputedStyle(em);
                return {
                    peso: getComputedStyle(document.querySelector('#editor b')).fontWeight,
                    marca: s.webkitTextEmphasisStyle || s.textEmphasisStyle,
                    lectura: getComputedStyle(document.querySelector('#editor rt')).visibility,
                };
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.check(
            "PDF: negrita, puntos de énfasis y furigana se imprimen",
            print_style["peso"] == "700" and "sesame" in print_style["marca"]
            and print_style["lectura"] == "visible" and len(pdf) > 2000,
            f"{print_style} pdf={len(pdf)} bytes",
        )

        prepare(page, "<div>食べる</div>")
        choose(page, 1, 2)
        page.evaluate("() => formatear('negrita', null)")
        res.check(
            "media palabra en negrita parte el texto (riesgo documentado)",
            html(page) == "<div>食<b>べ</b>る</div>",
            html(page),
        )
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
