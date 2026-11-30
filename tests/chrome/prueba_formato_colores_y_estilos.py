"""Tachado, espaciado entre caracteres, colores con nombre, Ctrl+Espacio, estilos nuevos, actualizar un estilo según
la selección y borrar resaltados, colores y estilos, en el editor nuevo (6i.4).

Carga el editor nuevo a pelo en Chrome (sin Qt), con el CSS que genera `document.css_de_datos`, igual que en la app.
Lo de Qt (menús, diálogos) lo prueba `tests/prueba_6e_qt.py` en el PC. El HTML que se mira es el que se guarda: las
marcas van siempre en el mismo orden y los <span> de fuente, tamaño, espaciado y color salen en uno solo
(`<span style="font-size: 18pt;" data-c="c1">`).

Uso:  python tests/chrome/prueba_formato_colores_y_estilos.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import sys

from comun import Resultados, abrir_chrome, cursor, deshacer, elegir, estado, html, preparar, visible

R = "<ruby>今日<rt>きょう</rt></ruby>"
# Letras:  私 は 今 日 と て も 元 気 で す 。
TEXTO = f"<div>私は{R}とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
TODO = "私は今日とても元気です。"


def estilo(page, selector, propiedad, n=0):
    return page.evaluate(
        "([s, p, n]) => getComputedStyle(document.querySelectorAll(s)[n])[p]", [selector, propiedad, n]
    )


def main() -> int:
    from furiedit.document import DATOS_POR_DEFECTO, css_de_datos, normalizar

    res = Resultados()
    with abrir_chrome() as page:
        print("== 1. Quitar formato (Ctrl+Espacio) y corrector desactivado ==")
        res.anota(
            "el editor no subraya en rojo (spellcheck=false)",
            page.evaluate("() => document.getElementById('editor').spellcheck") is False,
        )
        preparar(page, TEXTO)
        elegir(page, 0, 12)
        page.evaluate(
            """() => pruebas.formatearVarios([['negrita', true], ['tachado', true], ['color', 'c1'],
                          ['espaciado', '0.1em'], ['resaltado', 'r1'], ['tamano', '18pt']])"""
        )
        res.anota(
            "hay de todo puesto",
            all(t in html(page) for t in ("<b>", "<s>", "data-c", "letter-spacing", "<mark")),
            html(page),
        )
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        res.anota("Ctrl+Espacio lo quita todo y deja el texto", html(page) == TEXTO, html(page))
        deshacer(page)
        res.anota("Ctrl+Z lo devuelve", "<s>" in html(page) and visible(page) == TODO, html(page))
        preparar(page, TEXTO)
        cursor(page, 3)
        page.keyboard.press("Control+Space")
        page.wait_for_timeout(80)
        res.anota(
            "Ctrl+Espacio sin selección no cambia nada (avisa)",
            html(page) == TEXTO
            and page.evaluate("() => document.getElementById('aviso').classList.contains('visible')"),
            html(page),
        )

        print("\n== 2. Tachado ==")
        preparar(page, TEXTO)
        elegir(page, 4, 7)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        res.anota("Ctrl+Mayús+X tacha la selección", "<s>とても</s>" in html(page), html(page))
        res.anota("la barra lo ve", estado(page)["tachado"] is True)
        page.keyboard.press("Control+Shift+X")
        page.wait_for_timeout(80)
        res.anota("otra vez lo quita", "<s>" not in html(page), html(page))
        preparar(page, TEXTO)
        elegir(page, 3, 5)  # dentro de 今日 -> la palabra entera
        page.evaluate("() => formatear('tachado', null)")
        res.anota("la palabra con furigana entra entera", f"<s>{R}と</s>" in html(page), html(page))
        res.anota("se dibuja tachado", "line-through" in estilo(page, "s", "textDecorationLine"))
        # htmlLimpio ya no existe: se abre el mismo HTML (ponerContenido usa el mismo lector que pegar) y se mira lo
        # que se guarda. Las tres etiquetas dan la misma marca y se juntan en un solo <s>.
        preparar(page, "<s>a</s><strike>b</strike><del>c</del>")
        limpio = html(page)
        res.anota(
            "al pegar se conserva (también <strike> y <del>)",
            limpio == "<div><s>abc</s></div>",
            limpio,
        )

        print("\n== 3. Espaciado entre caracteres ==")
        preparar(page, TEXTO)
        elegir(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['espaciado', '0.25em'], ['tamano', '18pt']])")
        h = html(page)
        res.anota(
            "espaciado y tamaño van en el mismo <span>",
            h.count("<span") == 1 and "letter-spacing: 0.25em" in h and "font-size: 18pt" in h,
            h,
        )
        res.anota("la barra lo ve en em", estado(page)["espaciado"] == 0.25)
        res.anota(
            "la lectura no se separa (letter-spacing normal en <rt>)",
            estilo(page, "rt", "letterSpacing") in ("normal", "0px"),
        )
        page.evaluate("() => formatear('espaciado', '')")
        res.anota(
            "«Normal» lo quita y el <span> se queda con el tamaño",
            "letter-spacing" not in html(page) and "font-size: 18pt" in html(page),
            html(page),
        )
        preparar(
            page,
            '<span style="letter-spacing: 0.1em">a</span><span style="letter-spacing: 3pt">b</span>',
        )
        limpio = html(page)
        res.anota(
            "al pegar se conserva el espaciado en em (y no otras unidades)",
            limpio == '<div><span style="letter-spacing: 0.1em;">a</span>b</div>',
            limpio,
        )

        print("\n== 4. Colores del texto con nombre ==")
        preparar(page, TEXTO)
        elegir(page, 4, 7)
        page.evaluate("() => colorear('c1')")
        res.anota(
            "en el texto va el id, no el color",
            '<span data-c="c1">とても</span>' in html(page),
            html(page),
        )
        res.anota(
            "se pinta con el tono claro",
            estilo(page, "[data-c]", "color") == "rgb(198, 40, 40)",
            estilo(page, "[data-c]", "color"),
        )
        page.evaluate("() => aplicarTema('oscuro')")
        res.anota(
            "con el tema oscuro, con el tono oscuro",
            estilo(page, "[data-c]", "color") == "rgb(255, 138, 128)",
            estilo(page, "[data-c]", "color"),
        )
        page.emulate_media(media="print")
        res.anota(
            "al imprimir con el tema oscuro, el tono claro (papel blanco)",
            estilo(page, "[data-c]", "color") == "rgb(198, 40, 40)",
            estilo(page, "[data-c]", "color"),
        )
        page.emulate_media(media=None)
        page.evaluate("() => aplicarTema('claro')")
        res.anota("la barra lo ve", estado(page)["color"] == "c1")
        page.evaluate("() => colorear('c1')")
        res.anota("el mismo color otra vez lo quita", "data-c" not in html(page), html(page))
        preparar(page, TEXTO)
        elegir(page, 2, 4)
        page.evaluate("() => colorear('c2')")
        res.anota(
            "la lectura va del mismo color que su palabra",
            estilo(page, "[data-c] rt", "color") == estilo(page, "[data-c]", "color"),
            estilo(page, "[data-c] rt", "color"),
        )
        page.evaluate("() => colorear('c3')")
        res.anota(
            "cambiar de color no anida <span>",
            html(page).count("data-c") == 1 and 'data-c="c3"' in html(page),
            html(page),
        )
        # htmlLimpio ya no existe: se abre el mismo HTML y se mira lo que se guarda.
        preparar(
            page,
            '<span data-c="c2">a</span><span data-c="x y">b</span><span style="color:red">c</span>',
        )
        limpio = html(page)
        res.anota(
            "al pegar se conserva el color con nombre (no el suelto ni el id raro)",
            limpio == '<div><span data-c="c2">a</span>bc</div>',
            limpio,
        )
        # Un resaltado borrado que vuelve con Ctrl+Z no sale amarillo.
        preparar(page, '<div><mark data-r="r9">x</mark></div>')
        res.anota(
            "un resaltado que no está en la tabla no pinta fondo",
            estilo(page, "mark", "backgroundColor") == "rgba(0, 0, 0, 0)",
            estilo(page, "mark", "backgroundColor"),
        )

        print("\n== 5. Estilos nuevos y propiedades nuevas ==")
        preparar(
            page,
            '<div class="e-jisage">字下げの段落です。</div><div class="e-centrado">中</div>'
            '<div class="e-derecha">右</div><div class="e-titulo1">題</div>',
        )
        res.anota(
            "Párrafo con 字下げ: la primera línea entra un carácter",
            estilo(page, ".e-jisage", "textIndent") == "20px",
            estilo(page, ".e-jisage", "textIndent"),
        )
        res.anota(
            "Centrado y Derecha",
            estilo(page, ".e-centrado", "textAlign") == "center" and estilo(page, ".e-derecha", "textAlign") == "end",
        )
        res.anota("un título no hereda el 字下げ", estilo(page, ".e-titulo1", "textIndent") == "0px")
        datos = normalizar(
            {
                **DATOS_POR_DEFECTO,
                "estilos": DATOS_POR_DEFECTO["estilos"]
                + [{"id": "apretado", "nombre": "A", "interlineado": 1.0, "espaciado": 0.1}],
            }
        )
        preparar(page, '<div class="e-apretado">あいう</div>', css=css_de_datos(datos))
        alto = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.e-apretado')).lineHeight)")
        res.anota(
            "el interlineado no baja del mínimo para el furigana (1,8)",
            abs(alto - 1.8 * 20) < 0.5,
            repr(alto),
        )
        res.anota(
            "el espaciado del estilo",
            estilo(page, ".e-apretado", "letterSpacing") == "2px",
            estilo(page, ".e-apretado", "letterSpacing"),
        )

        print("\n== 6. Actualizar estilo según la selección ==")
        preparar(page, f'<div class="e-titulo1">{R}の題</div><div>本文</div>')
        elegir(page, 0, 4)
        page.evaluate("() => pruebas.formatearVarios([['tamano', '30pt'], ['subrayado', true]])")
        info = page.evaluate("() => formatoParaEstilo()")
        res.anota(
            "da el estilo del párrafo y solo lo distinto (tamaño y subrayado)",
            info["estilo"] == "titulo1" and info["cambios"] == {"tamano": 30, "subrayado": True},
            repr(info),
        )
        preparar(page, '<div class="e-titulo1">題名</div>')
        elegir(page, 0, 2)
        info = page.evaluate("() => formatoParaEstilo()")
        res.anota(
            "un título sin formato propio no cambia nada (la negrita es del estilo)",
            info["cambios"] == {},
            repr(info),
        )
        preparar(page, '<div class="e-titulo1">題</div><div>文</div>')
        elegir(page, 0, 2)
        res.anota(
            "con párrafos de estilos distintos no hay estilo que actualizar",
            page.evaluate("() => formatoParaEstilo()")["estilo"] == "",
        )

        print("\n== 7. Borrar resaltados, colores y estilos ==")
        # 6i.4: orden fijo de las marcas y un solo <span> con style y data-c (con «;» tras el style).
        doc = (
            '<div class="e-cita"><mark data-r="r2">緑</mark><span style="font-size: 18pt;" data-c="c1">赤</span>'
            '<span data-c="c1">赤</span></div><div class="e-cita">二</div><div class="e-nota">注</div>'
        )
        preparar(page, doc)
        usos = page.evaluate("() => usosDatos()")
        res.anota(
            "cuenta cuántas veces se usa cada uno",
            usos == {"resaltados": {"r2": 1}, "colores": {"c1": 2}, "estilos": {"cita": 2, "nota": 1}},
            repr(usos),
        )
        n = page.evaluate("() => olvidarDatos(['r2'], ['c1'], ['cita'])")
        h = html(page)
        res.anota(
            "se lo quita al texto: sin resaltado, sin color (la fuente se queda), párrafos a Normal",
            n == 5 and "mark" not in h and "data-c" not in h and "font-size: 18pt" in h
            and 'class="e-cita"' not in h and 'class="e-nota"' in h,
            f"{n} {h}",
        )
        deshacer(page)
        res.anota("Ctrl+Z lo devuelve todo", html(page) == doc, html(page))

        print("\n== 8. Lo que no debe romperse ==")
        # IME simulado dentro de texto tachado, coloreado y con espaciado.
        for tipo, valor, etiqueta in (
            ("tachado", "true", "s"),
            ("color", "'c2'", "span[data-c]"),
            ("espaciado", "'0.1em'", "span[style]"),
        ):
            preparar(page, "<div>あいうえお</div>")
            elegir(page, 1, 4)
            page.evaluate(f"() => formatear('{tipo}', {valor})")
            cursor(page, 2)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Input.imeSetComposition", {"text": "か", "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": "漢"})
            page.wait_for_timeout(80)
            dentro = page.evaluate(f"() => document.querySelector('#editor {etiqueta}').textContent")
            res.anota(
                f"IME simulado dentro del formato «{tipo}»: lo confirmado se queda dentro",
                visible(page) == "あい漢うえお" and "漢" in dentro,
                f"{visible(page)!r} {dentro!r}",
            )
        # PDF: tachado, color (tono claro) y espaciado se imprimen.
        preparar(page, TEXTO, tema="oscuro")
        elegir(page, 0, 12)
        page.evaluate("() => pruebas.formatearVarios([['tachado', true], ['color', 'c1'], ['espaciado', '0.1em']])")
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => ({ linea: getComputedStyle(document.querySelector('#editor s')).textDecorationLine,
                        color: getComputedStyle(document.querySelector('#editor [data-c]')).color,
                        espacio: getComputedStyle(document.querySelector('#editor span[style]')).letterSpacing })"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        res.anota(
            "PDF: tachado, color en tono claro y espaciado",
            "line-through" in impr["linea"] and impr["color"] == "rgb(198, 40, 40)"
            and impr["espacio"] == "2px" and len(pdf) > 2000,
            f"{impr} pdf={len(pdf)} bytes",
        )
        # Texto plano y recuento: lo nuevo no cuenta. El texto sin lecturas es lo que se lee (visible).
        plano = visible(page)
        res.anota("el texto plano no lleva nada del formato nuevo", plano.strip() == TODO, repr(plano))
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
