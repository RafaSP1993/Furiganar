"""Cambios que tocan párrafos: el motor «por copia» de la Fase 6e.

insertHTML de Chromium falla cuando el trozo toca los límites de los párrafos
(ver INSTRUCCIONES_UI_UX, 7.10). Desde la 6e el formato, los estilos, el
furigana de una selección, quitar furigana, pegar y reemplazar se hacen en una
copia del documento que se vuelca entera (volcarCopia). Aquí se comprueban los
cinco fallos que había, que deshacer y rehacer funcionan, que la vista no salta
y que el cursor no se va de un párrafo vacío.

Carga `editor.html` a pelo en Chrome (sin Qt), como las otras pruebas.
Uso:  python tests/prueba_parrafos.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

R = "<ruby>日本<rt>にほん</rt></ruby>"
RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, html):
    page.evaluate(
        """([html, css]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);
            document.title = "FuriEdit";
            editor.focus();
        }""",
        [html, css_de_datos(DATOS_POR_DEFECTO)],
    )


def html(page):
    return page.evaluate("() => sinAnclas(editor.innerHTML)")


def texto(page):
    """El texto que se lee, con un salto por párrafo (sin lecturas ni anclas)."""
    return page.evaluate("() => sinAnclas(textoPlano(editor)).replace(/\\n$/, '')")


def elegir(page, ini, fin):
    page.evaluate("([a, b]) => seleccionar(rangoLetras(editor, a, b))", [ini, fin])


def deshacer(page, tecla="Control+z"):
    page.keyboard.press(tecla)
    page.wait_for_timeout(120)


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 700})
        page.goto(url)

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
            anota(f"{nombre}: no se pierde texto ni se juntan párrafos",
                  r == "ok" and texto(page) == antes and h.count("<div") == doc.count("<div")
                  and h.count("<ruby>") == doc.count("<ruby>") and etiqueta in h, h)
            deshacer(page)
            anota(f"{nombre}: Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        print("\n== 2. Formato sobre una selección de varios párrafos ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文です。</div><div class="e-cita">引用文</div>'
        preparar(page, doc)
        antes = texto(page)
        elegir(page, 1, 10)  # 本の題 + 本文です。 + 引
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        clases = page.evaluate("() => Array.from(editor.children).map((d) => d.className)")
        anota("los tres párrafos siguen siendo tres, con su estilo",
              clases == ["e-titulo1", "", "e-cita"] and texto(page) == antes, f"{clases} {h}")
        anota("cada párrafo lleva su negrita y la palabra con furigana entra entera",
              h.count("<b>") == 3 and "<b><ruby>日本" in h and "<b>引</b>" in h, h)
        anota("la selección sigue puesta (se puede encadenar otro formato)",
              page.evaluate("() => sinAnclas(getSelection().toString())").replace("\n", "") == "日本の題本文です。引",
              repr(page.evaluate("() => getSelection().toString()")))
        r = page.evaluate("() => formatear('negrita', null)")
        anota("volver a pulsar la quita de los tres", r == "ok" and "<b>" not in html(page), html(page))
        deshacer(page)
        deshacer(page)
        anota("dos Ctrl+Z vuelven al principio", html(page) == doc, html(page))
        deshacer(page, "Control+y")
        anota("y Ctrl+Y rehace la negrita", html(page).count("<b>") == 3, html(page))

        print("\n== 3 y 4. Furigana en todo el documento o en varios párrafos ==")
        doc = '<div class="e-titulo1">日本の題</div><div>本文</div>'
        preparar(page, doc)
        page.evaluate("() => htmlSeleccion()")  # sin selección: selecciona todo
        nuevo = f'<div class="e-titulo1">{R}の<ruby>題<rt>だい</rt></ruby></div><div><ruby>本文<rt>ほんぶん</rt></ruby></div>'
        page.evaluate("(h) => reemplazarSeleccion(h)", nuevo)
        anota("a todo un documento que empieza por título: nada queda dentro del título",
              html(page) == nuevo, html(page))
        deshacer(page)
        anota("Ctrl+Z lo quita entero", html(page) == doc, html(page))

        doc = '<div>前の日本</div><div class="e-cita">本文です</div>'
        preparar(page, doc)
        elegir(page, 2, 6)  # 日本 | 本文
        sel = page.evaluate("() => htmlSeleccion()")
        nuevo = sel.replace("日本", R).replace("本文", "<ruby>本文<rt>ほんぶん</rt></ruby>")
        page.evaluate("(h) => reemplazarSeleccion(h)", nuevo)
        clases = page.evaluate("() => Array.from(editor.children).map((d) => d.className)")
        anota("a una selección de dos párrafos: siguen siendo dos, cada uno con su estilo",
              clases == ["", "e-cita"] and texto(page) == "前の日本\n本文です", f"{clases} {html(page)}")
        anota("y llevan su furigana", html(page).count("<ruby>") == 2, html(page))

        # Quitar el furigana de una selección de dos párrafos.
        doc = f'<div>前の{R}</div><div class="e-cita"><ruby>本文<rt>ほんぶん</rt></ruby>です</div>'
        preparar(page, doc)
        elegir(page, 2, 6)
        page.evaluate("() => quitarFurigana()")
        clases = page.evaluate("() => Array.from(editor.children).map((d) => d.className)")
        anota("quitar furigana de dos párrafos no los parte",
              clases == ["", "e-cita"] and "<ruby>" not in html(page), f"{clases} {html(page)}")

        print("\n== 5. Reemplazar todo con un título al principio ==")
        doc = '<div class="e-titulo1">題と題</div><div>本文の題</div>'
        preparar(page, doc)
        n = page.evaluate("() => reemplazarTodo('題', '話')")
        anota("reemplaza las tres y no mete nada dentro del título",
              n == 3 and html(page) == '<div class="e-titulo1">話と話</div><div>本文の話</div>', html(page))

        print("\n== Pegar párrafos dentro de un párrafo con estilo ==")
        doc = '<div class="e-cita">引用の文</div><div>後</div>'
        preparar(page, doc)
        page.evaluate("() => cursorEnLetra(2)")  # tras 引用
        page.evaluate(
            """() => {
                const dt = new DataTransfer();
                dt.setData('text/html', '<div>一</div><div class="e-titulo2">二</div><div>三</div>');
                editor.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
            }"""
        )
        clases = page.evaluate("() => Array.from(editor.children).map((d) => d.className)")
        anota("como en Word: el primero se une al párrafo, el último a su final, el de en medio entra",
              texto(page) == "引用一\n二\n三の文\n後" and clases == ["e-cita", "e-titulo2", "e-cita", ""],
              f"{texto(page)!r} {clases}")
        cursor = page.evaluate("() => seleccionEnLetras().ini")
        anota("el cursor queda detrás de lo pegado", cursor == 5, repr(cursor))
        deshacer(page)
        anota("Ctrl+Z lo quita", html(page) == doc, html(page))

        print("\n== La vista no salta y el cursor no se va ==")
        largo = "".join(f"<div>第{i}段落の文です。</div>" for i in range(300))
        preparar(page, largo)
        elegir(page, 1500, 1503)
        page.evaluate("() => { const r = window.getSelection().getRangeAt(0); r.startContainer.parentElement.scrollIntoView({block: 'center'}); }")
        y0 = page.evaluate("() => document.scrollingElement.scrollTop")
        page.evaluate("() => formatear('negrita', null)")
        y1 = page.evaluate("() => document.scrollingElement.scrollTop")
        anota("dar formato no mueve la vista", abs(y1 - y0) < 2, f"{y0} → {y1}")
        deshacer(page)
        y2 = page.evaluate("() => document.scrollingElement.scrollTop")
        sel = page.evaluate("() => seleccionEnLetras()")
        anota("Ctrl+Z tampoco (ni la selección se va al final)",
              abs(y2 - y0) < 2 and sel["ini"] == 1500, f"{y0} → {y2}, {sel}")
        deshacer(page, "Control+y")
        y3 = page.evaluate("() => document.scrollingElement.scrollTop")
        anota("ni Ctrl+Y", abs(y3 - y0) < 2, f"{y0} → {y3}")

        # Estilo con el cursor en un párrafo vacío: el cursor se queda en él.
        preparar(page, "<div>前</div><div><br></div><div>後</div>")
        page.evaluate("() => ponerCursor(editor.children[1], 0)")
        page.evaluate("() => aplicarEstilo('titulo1')")
        page.keyboard.type("題")
        page.wait_for_timeout(80)
        anota("estilo en un párrafo vacío: lo que se escribe después va en él",
              html(page) == '<div>前</div><div class="e-titulo1">題</div><div>後</div>', html(page))

        # Sin anclas sueltas entre párrafos tras deshacer (se verían como una línea).
        preparar(page, '<div class="e-titulo1">題</div><div><br></div>')
        elegir(page, 0, 1)
        page.evaluate("() => formatear('negrita', null)")
        deshacer(page)
        sueltas = page.evaluate(
            "() => Array.from(editor.childNodes).filter((n) => n.nodeType === 3).length")
        anota("tras deshacer no quedan anclas sueltas en la raíz", sueltas == 0,
              page.evaluate("() => editor.innerHTML.replaceAll('\\u200b', '·')"))

        print("\n== El análisis gramatical se conserva ==")
        preparar(page, "<div>今日は良い天気です。</div>")
        disponible = page.evaluate("() => analisisDisponible()")
        if disponible:
            d = page.evaluate("() => datosAnalisis()")
            page.evaluate("(v) => pintarAnalisis(v, [[0, 2, 'sustantivo'], [3, 5, 'adjetivo']])", d["version"])
            elegir(page, 0, 2)
            page.evaluate("() => formatear('negrita', null)")
            n = page.evaluate("() => CSS.highlights.has('g-sustantivo') ? [...CSS.highlights.get('g-sustantivo')].length : 0")
            anota("tras dar formato el análisis sigue pintado", n == 1, repr(n))
        else:
            anota("CSS.highlights disponible en este Chrome", False)

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
