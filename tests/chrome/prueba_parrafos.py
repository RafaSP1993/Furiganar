"""Cambios que tocan párrafos en el editor nuevo (6i.4): formato, estilos, pegar y deshacer sin romper párrafos.

En el editor viejo (Fase 6e) esto se hacía «por copia» (volcarCopia) porque insertHTML de Chromium fallaba en los
límites de los párrafos. En ProseMirror cada herramienta es una transacción, pero siguen valiendo los mismos casos:
el formato al principio de un párrafo que empieza con furigana, sobre varios párrafos, pegar párrafos dentro de uno
con estilo, que deshacer y rehacer funcionan, que la vista no salta y que el cursor no se va de un párrafo vacío.

Uso:  python tests/chrome/prueba_parrafos.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import sys

from comun import Resultados, abrir_chrome, caja, cursor, deshacer, elegir, html, preparar

R = "<ruby>日本<rt>にほん</rt></ruby>"

# El texto que se lee, con un salto por párrafo y sin lecturas (el editor viejo tenía textoPlano(editor)).
LINEAS_JS = """() => Array.from(document.querySelectorAll('#editor > div')).map((d) => {
    const c = d.cloneNode(true);
    c.querySelectorAll('rt').forEach((n) => n.remove());
    return c.textContent;
}).join('\\n')"""


def texto(page) -> str:
    return page.evaluate(LINEAS_JS)


def estilos(page) -> list[str]:
    """El estilo de cada párrafo ("" = Normal)."""
    return page.evaluate("() => pruebas.estilos()")


def rehacer(page) -> None:
    page.keyboard.press("Control+y")
    page.wait_for_timeout(30)


def main() -> int:
    res = Resultados()
    with abrir_chrome() as page:
        print("== 1. Formato al principio de un párrafo que empieza con furigana ==")
        casos = {
            "primer párrafo, sin estilo": (f"<div>{R}の題</div><div>後</div>", 0),
            "primer párrafo, título": (f'<div class="e-titulo1">{R}の題</div><div>後</div>', 0),
            "párrafo de en medio, título": (f'<div>前</div><div class="e-titulo1">{R}の題</div><div>後</div>', 1),
            "último párrafo, título": (f'<div>前</div><div class="e-titulo1">{R}の題</div>', 1),
            "ya en negrita, se subraya": (f'<div>前</div><div class="e-cita"><b>{R}</b>の題</div><div>後</div>', 1),
            "resaltado al principio": (f'<div>前</div><div><mark data-r="r1">{R}</mark>の題</div><div>後</div>', 1),
        }
        for nombre, (doc, ini) in casos.items():
            preparar(page, doc)
            antes = texto(page)
            elegir(page, ini, ini + 2)
            tipo = "subrayado" if "ya en negrita" in nombre else "negrita"
            r = page.evaluate("(t) => formatear(t, null)", tipo)
            h = html(page)
            etiqueta = "<u>" if tipo == "subrayado" else "<b>"
            res.anota(
                f"{nombre}: no se pierde texto ni se juntan párrafos",
                r == "ok" and texto(page) == antes and h.count("<div") == doc.count("<div")
                and h.count("<ruby>") == doc.count("<ruby>") and etiqueta in h,
                h,
            )
            deshacer(page)
            res.anota(f"{nombre}: Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        print("\n== 2. Formato sobre una selección de varios párrafos ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文です。</div><div class="e-cita">引用文</div>'
        preparar(page, doc)
        antes = texto(page)
        elegir(page, 1, 10)  # 本の題 + 本文です。 + 引
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        clases = estilos(page)
        res.anota(
            "los tres párrafos siguen siendo tres, con su estilo",
            clases == ["titulo1", "", "cita"] and texto(page) == antes,
            f"{clases} {h}",
        )
        res.anota(
            "cada párrafo lleva su negrita y la palabra con furigana entra entera",
            h.count("<b>") == 3 and "<b><ruby>日本" in h and "<b>引</b>" in h,
            h,
        )
        # El editor nuevo no mueve la selección: se queda en las letras elegidas o, si la amplía a la palabra con
        # furigana, empieza en la primera letra de 日本.
        sel = page.evaluate("() => pruebas.seleccion()")
        res.anota(
            "la selección sigue puesta (se puede encadenar otro formato)",
            sel in ([1, 10], [0, 10]),
            repr(sel),
        )
        r = page.evaluate("() => formatear('negrita', null)")
        res.anota("volver a pulsar la quita de los tres", r == "ok" and "<b>" not in html(page), html(page))
        deshacer(page, 2)
        res.anota("dos Ctrl+Z vuelven al principio", html(page) == doc, html(page))
        rehacer(page)
        res.anota("y Ctrl+Y rehace la negrita", html(page).count("<b>") == 3, html(page))

        print("\n== 3 y 4. Furigana en todo el documento o en varios párrafos ==")
        doc = '<div class="e-titulo1">日本の題</div><div>本文</div>'
        preparar(page, doc)
        page.evaluate("() => pruebas.htmlSeleccion()")  # sin selección: selecciona todo
        nuevo = (
            f'<div class="e-titulo1">{R}の<ruby>題<rt>だい</rt></ruby></div>'
            "<div><ruby>本文<rt>ほんぶん</rt></ruby></div>"
        )
        page.evaluate("(h) => reemplazarSeleccion(h)", nuevo)
        res.anota("a todo un documento que empieza por título: nada queda dentro del título",
                  html(page) == nuevo, html(page))
        deshacer(page)
        res.anota("Ctrl+Z lo quita entero", html(page) == doc, html(page))

        doc = '<div>前の日本</div><div class="e-cita">本文です</div>'
        preparar(page, doc)
        elegir(page, 2, 6)  # 日本 | 本文
        sel = page.evaluate("() => pruebas.htmlSeleccion()")
        nuevo = sel.replace("日本", R).replace("本文", "<ruby>本文<rt>ほんぶん</rt></ruby>")
        page.evaluate("(h) => reemplazarSeleccion(h)", nuevo)
        clases = estilos(page)
        res.anota("a una selección de dos párrafos: siguen siendo dos, cada uno con su estilo",
                  clases == ["", "cita"] and texto(page) == "前の日本\n本文です", f"{clases} {html(page)}")
        res.anota("y llevan su furigana", html(page).count("<ruby>") == 2, html(page))

        # Quitar el furigana de una selección de dos párrafos.
        doc = f'<div>前の{R}</div><div class="e-cita"><ruby>本文<rt>ほんぶん</rt></ruby>です</div>'
        preparar(page, doc)
        elegir(page, 2, 6)
        page.evaluate("() => quitarFurigana()")
        clases = estilos(page)
        res.anota("quitar furigana de dos párrafos no los parte",
                  clases == ["", "cita"] and "<ruby>" not in html(page), f"{clases} {html(page)}")

        print("\n== 5. Reemplazar todo con un título al principio ==")
        doc = '<div class="e-titulo1">題と題</div><div>本文の題</div>'
        preparar(page, doc)
        n = page.evaluate("() => reemplazarTodo('題', '話')")
        res.anota("reemplaza las tres y no mete nada dentro del título",
                  n == 3 and html(page) == '<div class="e-titulo1">話と話</div><div>本文の話</div>', html(page))

        print("\n== Pegar párrafos dentro de un párrafo con estilo ==")
        doc = '<div class="e-cita">引用の文</div><div>後</div>'
        preparar(page, doc)
        cursor(page, 2)  # tras 引用
        page.evaluate(
            """() => {
                const dt = new DataTransfer();
                dt.setData('text/html', '<div>一</div><div class="e-titulo2">二</div><div>三</div>');
                document.getElementById('editor').dispatchEvent(
                    new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
            }"""
        )
        page.wait_for_timeout(80)
        clases = estilos(page)
        res.anota(
            "como en Word: el primero se une al párrafo, el último a su final, el de en medio entra",
            texto(page) == "引用一\n二\n三の文\n後" and clases == ["cita", "titulo2", "cita", ""],
            f"{texto(page)!r} {clases}",
        )
        pos = page.evaluate("() => pruebas.seleccion()[0]")
        res.anota("el cursor queda detrás de lo pegado", pos == 5, repr(pos))
        deshacer(page)
        res.anota("Ctrl+Z lo quita", html(page) == doc, html(page))

        print("\n== La vista no salta y el cursor no se va ==")
        largo = "".join(f"<div>第{i}段落の文です。</div>" for i in range(300))
        preparar(page, largo)
        elegir(page, 1500, 1503)
        page.evaluate(
            "() => { const r = window.getSelection().getRangeAt(0);"
            " r.startContainer.parentElement.scrollIntoView({block: 'center'}); }"
        )
        y0 = page.evaluate("() => document.scrollingElement.scrollTop")
        page.evaluate("() => formatear('negrita', null)")
        y1 = page.evaluate("() => document.scrollingElement.scrollTop")
        res.anota("dar formato no mueve la vista", abs(y1 - y0) < 2, f"{y0} → {y1}")
        deshacer(page)
        y2 = page.evaluate("() => document.scrollingElement.scrollTop")
        sel = page.evaluate("() => pruebas.seleccion()")
        res.anota(
            "Ctrl+Z tampoco (ni la selección se va al final)",
            abs(y2 - y0) < 2 and sel[0] == 1500,
            f"{y0} → {y2}, {sel}",
        )
        rehacer(page)
        y3 = page.evaluate("() => document.scrollingElement.scrollTop")
        res.anota("ni Ctrl+Y", abs(y3 - y0) < 2, f"{y0} → {y3}")

        # Estilo con el cursor en un párrafo vacío: el cursor se queda en él. Las letras no cuentan los párrafos
        # vacíos (la letra 1 ya es el 後), así que el cursor se pone con un clic en la línea vacía.
        preparar(page, "<div>前</div><div><br></div><div>後</div>")
        vacio = caja(page, "#editor > div", 1)
        page.mouse.click(vacio["x"], vacio["y"])
        page.evaluate("() => aplicarEstilo('titulo1')")
        page.keyboard.type("題")
        page.wait_for_timeout(80)
        res.anota(
            "estilo en un párrafo vacío: lo que se escribe después va en él",
            html(page) == '<div>前</div><div class="e-titulo1">題</div><div>後</div>',
            html(page),
        )

        # Sin restos entre párrafos tras deshacer (las anclas de antes ya no existen).
        preparar(page, '<div class="e-titulo1">題</div><div><br></div>')
        elegir(page, 0, 1)
        page.evaluate("() => formatear('negrita', null)")
        deshacer(page)
        sueltas = page.evaluate(
            "() => Array.from(document.getElementById('editor').childNodes).filter((n) => n.nodeType === 3).length"
        )
        res.anota(
            "tras deshacer no quedan anclas sueltas en la raíz",
            sueltas == 0 and "\u200b" not in html(page),
            f"{sueltas} {html(page)!r}",
        )

        print("\n== El análisis gramatical se conserva ==")
        preparar(page, "<div>今日は良い天気です。</div>")
        disponible = page.evaluate("() => analisisDisponible()")
        if disponible:
            d = page.evaluate("() => datosAnalisis()")
            page.evaluate("(v) => pintarAnalisis(v, [[0, 2, 'sustantivo'], [3, 5, 'adjetivo']])", d["version"])
            elegir(page, 0, 2)
            page.evaluate("() => formatear('negrita', null)")
            n = page.evaluate(
                "() => CSS.highlights.has('g-sustantivo') ? [...CSS.highlights.get('g-sustantivo')].length : 0"
            )
            res.anota("tras dar formato el análisis sigue pintado", n == 1, repr(n))
        else:
            res.anota(
                "CSS.highlights disponible en este Chrome",
                False,
                "analisisDisponible() dice que no",
            )
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
