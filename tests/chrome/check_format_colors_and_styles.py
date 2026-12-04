"""Tests character formatting in the editor."""
import sys

from common import Results, choose, cursor, html, open_chrome, prepare, state, undo, visible

R = "<ruby>今日<rt>きょう</rt></ruby>"
TEXT = f"<div>私は{R}とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
PLAIN_TEXT = "私は今日とても元気です。"


def computed_style(page, selector, css_property, n=0):
    return page.evaluate(
        "([s, p, n]) => getComputedStyle(document.querySelectorAll(s)[n])[p]", [selector, css_property, n]
    )


def main() -> int:
    from furiganar.document import DEFAULT_DATA, data_css, normalize

    results = Results()
    with open_chrome() as page:
        print("== 1. Quitar formato (Ctrl+Espacio) y corrector desactivado ==")
        results.check(
            "el editor no subraya en rojo (spellcheck=false)",
            page.evaluate("() => document.getElementById('editor').spellcheck") is False,
        )
        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate(
            """() => pruebas.formatearVarios([['negrita', true], ['tachado', true], ['color', 'c1'],
                          ['espaciado', '0.1em'], ['resaltado', 'r1'], ['tamano', '18pt']])"""
        )
        results.check(
            "hay de todo puesto",
            all(t in html(page) for t in ("<b>", "<s>", "data-c", "letter-spacing", "<mark")),
            html(page),
        )
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        results.check("Ctrl+Espacio lo quita todo y deja el texto", html(page) == TEXT, html(page))
        undo(page)
        results.check("Ctrl+Z lo devuelve", "<s>" in html(page) and visible(page) == PLAIN_TEXT, html(page))
        prepare(page, TEXT)
        cursor(page, 3)
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        results.check(
            "Ctrl+Espacio sin selección no cambia nada (avisa)",
            html(page) == TEXT
            and page.evaluate("() => document.getElementById('aviso').classList.contains('visible')"),
            html(page),
        )

        print("\n== 2. Tachado ==")
        prepare(page, TEXT)
        choose(page, 4, 7)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        results.check("Ctrl+Mayús+X tacha la selección", "<s>とても</s>" in html(page), html(page))
        results.check("la barra lo ve", state(page)["tachado"] is True)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        results.check("otra vez lo quita", "<s>" not in html(page), html(page))
        prepare(page, TEXT)
        choose(page, 3, 5)
        page.evaluate("() => formatear('tachado', null)")
        results.check("la palabra con furigana entra entera", f"<s>{R}と</s>" in html(page), html(page))
        results.check("se dibuja tachado", "line-through" in computed_style(page, "s", "textDecorationLine"))
        prepare(page, "<s>a</s><strike>b</strike><del>c</del>")
        clean_html = html(page)
        results.check(
            "al pegar se conserva (también <strike> y <del>)",
            clean_html == "<div><s>abc</s></div>",
            clean_html,
        )

        print("\n== 3. Espaciado entre caracteres ==")
        prepare(page, TEXT)
        choose(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['espaciado', '0.25em'], ['tamano', '18pt']])")
        h = html(page)
        results.check(
            "espaciado y tamaño van en el mismo <span>",
            h.count("<span") == 1 and "letter-spacing: 0.25em" in h and "font-size: 18pt" in h,
            h,
        )
        results.check("la barra lo ve en em", state(page)["espaciado"] == 0.25)
        results.check(
            "la lectura no se separa (letter-spacing normal en <rt>)",
            computed_style(page, "rt", "letterSpacing") in ("normal", "0px"),
        )
        page.evaluate("() => formatear('espaciado', '')")
        results.check(
            "«Normal» lo quita y el <span> se queda con el tamaño",
            "letter-spacing" not in html(page) and "font-size: 18pt" in html(page),
            html(page),
        )
        prepare(
            page,
            '<span style="letter-spacing: 0.1em">a</span><span style="letter-spacing: 3pt">b</span>',
        )
        clean_html = html(page)
        results.check(
            "al pegar se conserva el espaciado en em (y no otras unidades)",
            clean_html == '<div><span style="letter-spacing: 0.1em;">a</span>b</div>',
            clean_html,
        )

        print("\n== 4. Colores del texto con nombre ==")
        prepare(page, TEXT)
        choose(page, 4, 7)
        page.evaluate("() => colorear('c1')")
        results.check(
            "en el texto va el id, no el color",
            '<span data-c="c1">とても</span>' in html(page),
            html(page),
        )
        results.check(
            "se pinta con el tono claro",
            computed_style(page, "[data-c]", "color") == "rgb(198, 40, 40)",
            computed_style(page, "[data-c]", "color"),
        )
        page.evaluate("() => aplicarTema('oscuro')")
        results.check(
            "con el tema oscuro, con el tono oscuro",
            computed_style(page, "[data-c]", "color") == "rgb(255, 138, 128)",
            computed_style(page, "[data-c]", "color"),
        )
        page.emulate_media(media="print")
        results.check(
            "al imprimir con el tema oscuro, el tono claro (papel blanco)",
            computed_style(page, "[data-c]", "color") == "rgb(198, 40, 40)",
            computed_style(page, "[data-c]", "color"),
        )
        page.emulate_media(media=None)
        page.evaluate("() => aplicarTema('claro')")
        results.check("la barra lo ve", state(page)["color"] == "c1")
        page.evaluate("() => colorear('c1')")
        results.check("el mismo color otra vez lo quita", "data-c" not in html(page), html(page))
        prepare(page, TEXT)
        choose(page, 2, 4)
        page.evaluate("() => colorear('c2')")
        results.check(
            "la lectura va del mismo color que su palabra",
            computed_style(page, "[data-c] rt", "color") == computed_style(page, "[data-c]", "color"),
            computed_style(page, "[data-c] rt", "color"),
        )
        page.evaluate("() => colorear('c3')")
        results.check(
            "cambiar de color no anida <span>",
            html(page).count("data-c") == 1 and 'data-c="c3"' in html(page),
            html(page),
        )
        prepare(
            page,
            '<span data-c="c2">a</span><span data-c="x y">b</span><span style="color:red">c</span>',
        )
        clean_html = html(page)
        results.check(
            "al pegar se conserva el color con nombre (no el suelto ni el id raro)",
            clean_html == '<div><span data-c="c2">a</span>bc</div>',
            clean_html,
        )
        prepare(page, '<div><mark data-r="r9">x</mark></div>')
        results.check(
            "un resaltado que no está en la tabla no pinta fondo",
            computed_style(page, "mark", "backgroundColor") == "rgba(0, 0, 0, 0)",
            computed_style(page, "mark", "backgroundColor"),
        )

        print("\n== 5. Estilos nuevos y propiedades nuevas ==")
        prepare(
            page,
            '<div class="e-jisage">字下げの段落です。</div><div class="e-centrado">中</div>'
            '<div class="e-derecha">右</div><div class="e-titulo1">題</div>',
        )
        results.check(
            "Párrafo con 字下げ: la primera línea entra un carácter",
            computed_style(page, ".e-jisage", "textIndent") == "20px",
            computed_style(page, ".e-jisage", "textIndent"),
        )
        results.check(
            "Centrado y Derecha",
            computed_style(page, ".e-centrado", "textAlign") == "center"
            and computed_style(page, ".e-derecha", "textAlign") == "end",
        )
        results.check("un título no hereda el 字下げ", computed_style(page, ".e-titulo1", "textIndent") == "0px")
        data = normalize(
            {
                **DEFAULT_DATA,
                "estilos": DEFAULT_DATA["estilos"]
                + [{"id": "apretado", "nombre": "A", "interlineado": 1.0, "espaciado": 0.1}],
            }
        )
        prepare(page, '<div class="e-apretado">あいう</div>', css=data_css(data))
        line_height = page.evaluate(
            "() => parseFloat(getComputedStyle(document.querySelector('.e-apretado')).lineHeight)"
        )
        results.check(
            "el interlineado no baja del mínimo para el furigana (1,8)",
            abs(line_height - 1.8 * 20) < 0.5,
            repr(line_height),
        )
        results.check(
            "el espaciado del estilo",
            computed_style(page, ".e-apretado", "letterSpacing") == "2px",
            computed_style(page, ".e-apretado", "letterSpacing"),
        )

        print("\n== 6. Actualizar estilo según la selección ==")
        prepare(page, f'<div class="e-titulo1">{R}の題</div><div>本文</div>')
        choose(page, 0, 4)
        page.evaluate("() => pruebas.formatearVarios([['tamano', '30pt'], ['subrayado', true]])")
        info = page.evaluate("() => formatoParaEstilo()")
        results.check(
            "da el estilo del párrafo y solo lo distinto (tamaño y subrayado)",
            info["estilo"] == "titulo1" and info["cambios"] == {"tamano": 30, "subrayado": True},
            repr(info),
        )
        prepare(page, '<div class="e-titulo1">題名</div>')
        choose(page, 0, 2)
        info = page.evaluate("() => formatoParaEstilo()")
        results.check(
            "un título sin formato propio no cambia nada (la negrita es del estilo)",
            info["cambios"] == {},
            repr(info),
        )
        prepare(page, '<div class="e-titulo1">題</div><div>文</div>')
        choose(page, 0, 2)
        results.check(
            "con párrafos de estilos distintos no hay estilo que actualizar",
            page.evaluate("() => formatoParaEstilo()")["estilo"] == "",
        )

        print("\n== 7. Borrar resaltados, colores y estilos ==")
        doc = (
            '<div class="e-cita"><mark data-r="r2">緑</mark><span style="font-size: 18pt;" data-c="c1">赤</span>'
            '<span data-c="c1">赤</span></div><div class="e-cita">二</div><div class="e-nota">注</div>'
        )
        prepare(page, doc)
        usages = page.evaluate("() => usagesDatos()")
        results.check(
            "cuenta cuántas veces se usa cada uno",
            usages == {"resaltados": {"r2": 1}, "colores": {"c1": 2}, "estilos": {"cita": 2, "nota": 1}},
            repr(usages),
        )
        n = page.evaluate("() => olvidarDatos(['r2'], ['c1'], ['cita'])")
        h = html(page)
        results.check(
            "se lo quita al texto: sin resaltado, sin color (la fuente se queda), párrafos a Normal",
            n == 5 and "mark" not in h and "data-c" not in h and "font-size: 18pt" in h
            and 'class="e-cita"' not in h and 'class="e-nota"' in h,
            f"{n} {h}",
        )
        undo(page)
        results.check("Ctrl+Z lo devuelve todo", html(page) == doc, html(page))

        print("\n== 8. Lo que no debe romperse ==")
        for kind, value, tag_name in (
            ("tachado", "true", "s"),
            ("color", "'c2'", "span[data-c]"),
            ("espaciado", "'0.1em'", "span[style]"),
        ):
            prepare(page, "<div>あいうえお</div>")
            choose(page, 1, 4)
            page.evaluate(f"() => formatear('{kind}', {value})")
            cursor(page, 2)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Input.imeSetComposition", {"text": "か", "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": "漢"})
            page.wait_for_timeout(80)
            inside_text = page.evaluate(f"() => document.querySelector('#editor {tag_name}').textContent")
            results.check(
                f"IME simulado dentro del formato «{kind}»: lo confirmado se queda dentro",
                visible(page) == "あい漢うえお" and "漢" in inside_text,
                f"{visible(page)!r} {inside_text!r}",
            )
        prepare(page, TEXT, tema="oscuro")
        choose(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['tachado', true], ['color', 'c1'], ['espaciado', '0.1em']])")
        page.emulate_media(media="print")
        print_styles = page.evaluate(
            """() => ({ linea: getComputedStyle(document.querySelector('#editor s')).textDecorationLine,
                        color: getComputedStyle(document.querySelector('#editor [data-c]')).color,
                        espacio: getComputedStyle(document.querySelector('#editor span[style]')).letterSpacing })"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        results.check(
            "PDF: tachado, color en tono claro y espaciado",
            "line-through" in print_styles["linea"] and print_styles["color"] == "rgb(198, 40, 40)"
            and print_styles["espacio"] == "2px" and len(pdf) > 2000,
            f"{print_styles} pdf={len(pdf)} bytes",
        )
        plain_text = visible(page)
        results.check("el texto plano no lleva nada del formato nuevo", plain_text.strip() == PLAIN_TEXT, repr(plain_text))
    return results.output()


if __name__ == "__main__":
    sys.exit(main())
