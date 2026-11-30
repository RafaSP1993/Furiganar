"""Salto de página, marcas de formato, panel de navegación y tamaño del furigana en el editor nuevo (6i.4, T10).

Es la prueba vieja `tests/prueba_marcas_navegacion_y_furigana.py` pasada al editor nuevo, con los mismos casos, en
el mismo orden y con el mismo texto en cada comprobación.

Salto de página (Ctrl+Intro: por copia, un paso de deshacer; con Intro, el IME, las flechas, Retroceso y Supr,
copiar y pegar, el ruby, el estilo y el formato; el recuento y el texto plano no lo ven; en el PDF la hoja acaba
ahí), marcas de formato (¶ y 　 sin tocar el documento ni mover las líneas), el esquema del panel de navegación, el
tamaño del furigana (con su interlineado mínimo) y las medidas de la página. Todo lo que cambia el documento se
prueba con varios párrafos, con estilo y sin él, con una palabra con furigana al principio de un párrafo y dentro de
texto con formato.

Carga el editor nuevo a pelo en Chrome (sin Qt). Lo de Qt (menús, QSettings, autorrecuperación, importar, panel) lo
prueba `tests/prueba_6g_qt.py` en el PC. El HTML que se mira es el que se guarda (htmlDocumento). Lo que ya no
existe se resuelve como en `prueba_formato.py`: sin anclas, y `htmlLimpio` se sustituye por abrir ese mismo HTML con
ponerContenido (el mismo lector que pegar).

Uso:  python tests/chrome/prueba_marcas_navegacion_y_furigana.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import io
import sys
import unicodedata

from comun import Resultados, abrir_chrome, cursor, deshacer, elegir, html, preparar

R = "<ruby>今日<rt>きょう</rt></ruby>"
S = '<div class="salto"></div>'

# Dónde está cada letra visible (sin las lecturas): [izquierda, arriba] redondeados.
POSICIONES_JS = """() => {
    const out = [];
    const it = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT, {
        acceptNode: (n) => (n.parentElement && n.parentElement.closest('rt')
            ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) });
    for (let n = it.nextNode(); n; n = it.nextNode()) for (let k = 0; k < n.length; k++) {
        const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + 1);
        const b = r.getBoundingClientRect(); out.push([Math.round(b.left), Math.round(b.top)]); }
    return out; }"""

# Copia lo seleccionado como lo haría Ctrl+C: da el text/html y el text/plain.
COPIAR_JS = """() => {
    const dt = new DataTransfer();
    editor.dispatchEvent(new ClipboardEvent('copy', {clipboardData: dt, bubbles: true, cancelable: true}));
    return {html: dt.getData('text/html'), texto: dt.getData('text/plain')};
}"""


def preparar_vista(page, contenido, vertical=False, css=None):
    """Un documento nuevo, en horizontal o en vertical, con el foco en el editor."""
    page.evaluate("() => mostrarMarcas(false)")
    preparar(page, contenido, css)
    page.evaluate("(v) => { aplicarVista(v); editor.focus(); }", vertical)
    page.wait_for_timeout(30)


def en_linea(page, i, al_final=False):
    """Cursor al principio (o al final) de la línea i (cursor(letra), en el borde entre dos párrafos, deja el cursor
    al final del de antes). Cada línea es un hijo de #editor, también el salto."""
    page.evaluate(
        "([i, f]) => { const el = editor.children[i]; pruebas.cursorEnDom(el, f ? el.childNodes.length : 0); }",
        [i, al_final],
    )


def ctrl_intro(page):
    page.keyboard.press("Control+Enter")
    page.wait_for_timeout(60)


def prueba_salto(page, cdp, res, export):
    print("== 1. Salto de página (Ctrl+Intro) ==")
    doc = "<div>あいう</div><div>次</div>"
    preparar_vista(page, doc)
    cursor(page, 1)
    ctrl_intro(page)
    res.anota("en medio de un párrafo: lo parte y el salto va en medio",
              html(page) == f"<div>あ</div>{S}<div>いう</div><div>次</div>", html(page))
    page.keyboard.type("x")
    res.anota("el cursor queda al principio del párrafo de después",
              html(page) == f"<div>あ</div>{S}<div>xいう</div><div>次</div>", html(page))
    deshacer(page)
    deshacer(page)
    res.anota("un Ctrl+Z quita el salto (y la x, otro)", html(page) == doc, html(page))

    doc = f'<div class="e-titulo1">題</div><div>{R}の本文</div>'
    preparar_vista(page, doc)
    cursor(page, 1)
    ctrl_intro(page)
    res.anota("al final de un título: detrás queda un párrafo vacío y Normal",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div><br></div><div>{R}の本文</div>', html(page))
    page.keyboard.type("y")
    res.anota("y se escribe en él",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div>y</div><div>{R}の本文</div>', html(page))

    preparar_vista(page, doc)
    cursor(page, 1)
    page.keyboard.press("ArrowRight")  # delante de 今日 (al principio del segundo párrafo)
    ctrl_intro(page)
    res.anota("al principio de un párrafo que empieza con furigana: sin párrafo vacío delante, el ruby entero",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div>{R}の本文</div>', html(page))
    preparar_vista(page, f'<div class="e-titulo1">{R}の題</div><div>本文</div>')
    cursor(page, 0)
    ctrl_intro(page)
    res.anota("al principio de un título: el título pasa detrás del salto con su estilo",
              html(page) == f'{S}<div class="e-titulo1">{R}の題</div><div>本文</div>', html(page))

    preparar_vista(page, f"<div>本{R}</div><div>次</div>")
    cursor(page, 3)
    ctrl_intro(page)
    res.anota("detrás de una palabra con furigana al final: el ruby no se parte",
              html(page) == f"<div>本{R}</div>{S}<div><br></div><div>次</div>", html(page))
    preparar_vista(page, f"<div>本{R}です</div>")
    cursor(page, 3)
    ctrl_intro(page)
    res.anota("detrás de una palabra con furigana en medio",
              html(page) == f"<div>本{R}</div>{S}<div>です</div>", html(page))
    preparar_vista(page, f"<div>本{R}です</div>")
    elegir(page, 1, 2)  # media palabra con furigana: entra entera
    ctrl_intro(page)
    res.anota("con media palabra con furigana seleccionada, la sustituye entera",
              html(page) == f"<div>本</div>{S}<div>です</div>", html(page))

    preparar_vista(page, "<div>あ<b>いう</b>え</div><div>次</div>")
    cursor(page, 2)
    ctrl_intro(page)
    res.anota("dentro de negrita: la negrita sigue a los dos lados",
              html(page) == f"<div>あ<b>い</b></div>{S}<div><b>う</b>え</div><div>次</div>", html(page))

    preparar_vista(page, "あい<div>う</div>")
    cursor(page, 1)
    ctrl_intro(page)
    res.anota("en una línea suelta (la primera de un documento nuevo): pasa a párrafo",
              html(page) == f"<div>あ</div>{S}<div>い</div><div>う</div>", html(page))

    preparar_vista(page, "<div>あい</div><div>うえ</div>")
    elegir(page, 1, 3)
    ctrl_intro(page)
    res.anota("con una selección de dos párrafos, la sustituye",
              html(page) == f"<div>あ</div>{S}<div>え</div>", html(page))
    deshacer(page)
    res.anota("y un Ctrl+Z lo deja como estaba", html(page) == "<div>あい</div><div>うえ</div>", html(page))

    preparar_vista(page, "<div>あい</div>", vertical=True)
    cursor(page, 1)
    ctrl_intro(page)
    res.anota("en vertical, igual", html(page) == f"<div>あ</div>{S}<div>い</div>", html(page))

    print("\n== 2. El salto con Intro, flechas, Retroceso y Supr ==")
    doc = f"<div>あい</div>{S}<div>うえ</div>"
    preparar_vista(page, doc)
    en_linea(page, 0, True)
    page.keyboard.press("Enter")
    page.keyboard.type("z")
    res.anota("Intro al final del párrafo de antes: el párrafo nuevo va delante del salto",
              html(page) == f"<div>あい</div><div>z</div>{S}<div>うえ</div>", html(page))
    preparar_vista(page, doc)
    en_linea(page, 2)
    page.keyboard.press("Enter")
    page.keyboard.type("w")
    res.anota("Intro al principio del párrafo de después: el párrafo nuevo va detrás del salto",
              html(page) == f"<div>あい</div>{S}<div><br></div><div>wうえ</div>", html(page))
    preparar_vista(page, doc)
    en_linea(page, 0, True)
    page.keyboard.press("ArrowRight")
    page.keyboard.type("x")
    res.anota("→ al final del párrafo de antes salta al de después (no se escribe suelto)",
              html(page) == f"<div>あい</div>{S}<div>xうえ</div>", html(page))
    preparar_vista(page, doc)
    en_linea(page, 2)
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("y")
    res.anota("← al principio del párrafo de después salta al final del de antes",
              html(page) == f"<div>あいy</div>{S}<div>うえ</div>", html(page))
    preparar_vista(page, f"<div>あい</div>{S}<div>{R}え</div>")
    en_linea(page, 0, True)
    page.keyboard.press("ArrowRight")
    page.keyboard.type("w")
    res.anota("→ hacia un párrafo que empieza con furigana: delante del ruby",
              html(page) == f"<div>あい</div>{S}<div>w{R}え</div>", html(page))
    preparar_vista(page, f"<div>あ{R}</div>{S}<div>え</div>")
    en_linea(page, 2)
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("v")
    res.anota("← hacia un párrafo que acaba con furigana: detrás del ruby",
              html(page) == f"<div>あ{R}v</div>{S}<div>え</div>", html(page))
    preparar_vista(page, doc)
    en_linea(page, 0)
    page.keyboard.press("ArrowDown")
    page.keyboard.type("v")
    res.anota("↓ pasa por encima del salto", "v" in page.evaluate("() => editor.children[2].textContent"),
              html(page))
    preparar_vista(page, doc, vertical=True)
    en_linea(page, 0, True)
    page.keyboard.press("ArrowLeft")  # en vertical, ← va a la columna siguiente
    page.keyboard.type("u")
    res.anota("en vertical, ← tampoco se queda junto al salto", "u" in page.evaluate(
        "() => editor.children[0].textContent + editor.children[2].textContent") and S in html(page), html(page))

    preparar_vista(page, doc)
    en_linea(page, 2)
    page.keyboard.press("Backspace")
    res.anota("Retroceso al principio del párrafo de después: quita solo el salto",
              html(page) == "<div>あい</div><div>うえ</div>", html(page))
    page.keyboard.type("q")
    res.anota("y el cursor sigue al principio de ese párrafo",
              html(page) == "<div>あい</div><div>qうえ</div>", html(page))
    deshacer(page)
    deshacer(page)
    res.anota("Ctrl+Z vuelve a poner el salto", html(page) == doc, html(page))
    preparar_vista(page, doc)
    en_linea(page, 0, True)
    page.keyboard.press("Delete")
    page.keyboard.type("q")
    res.anota("Supr al final del párrafo de antes: quita solo el salto (y el cursor no se mueve)",
              html(page) == "<div>あいq</div><div>うえ</div>", html(page))
    preparar_vista(page, f'<div class="e-titulo1">題</div>{S}<div>{R}え</div>')
    en_linea(page, 2)
    page.keyboard.press("Backspace")
    res.anota("Retroceso ante un párrafo que empieza con furigana: quita el salto, no el kanji",
              html(page) == f'<div class="e-titulo1">題</div><div>{R}え</div>', html(page))
    preparar_vista(page, f"<div>あい</div>{S}<div><br></div><div>次</div>")
    en_linea(page, 2)
    page.keyboard.press("Backspace")
    res.anota("Retroceso en un párrafo vacío tras el salto: quita el salto",
              html(page) == "<div>あい</div><div><br></div><div>次</div>", html(page))
    preparar_vista(page, doc)
    cursor(page, 3)
    page.keyboard.press("Backspace")
    res.anota("Retroceso en medio del párrafo: borra una letra, como siempre",
              html(page) == f"<div>あい</div>{S}<div>え</div>", html(page))

    print("\n== 3. El salto con el IME ==")
    for nombre, linea, al_final, esperado in (
        ("al principio del párrafo de después", 2, False, f"<div>あい</div>{S}<div>漢字うえ</div>"),
        ("al final del párrafo de antes", 0, True, f"<div>あい漢字</div>{S}<div>うえ</div>"),
    ):
        preparar_vista(page, doc)
        en_linea(page, linea, al_final)
        cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
        cdp.send("Input.insertText", {"text": "漢字"})
        page.wait_for_timeout(50)
        res.anota(f"IME {nombre}: el texto no entra en el salto", html(page) == esperado, html(page))
    preparar_vista(page, f"<div>あい</div>{S}<div>うえ</div>")
    en_linea(page, 0, True)
    page.keyboard.press("ArrowRight")
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    cdp.send("Input.insertText", {"text": "漢字"})
    page.wait_for_timeout(50)
    res.anota("IME tras → por encima del salto: en el párrafo de después",
              html(page) == f"<div>あい</div>{S}<div>漢字うえ</div>", html(page))
    preparar_vista(page, "<div>あい</div>")
    cursor(page, 1)
    cdp.send("Input.imeSetComposition", {"text": "かん", "selectionStart": 2, "selectionEnd": 2})
    page.keyboard.press("Control+Enter")
    cdp.send("Input.insertText", {"text": "感"})
    page.wait_for_timeout(50)
    res.anota("Ctrl+Intro mientras se compone no pone salto", "salto" not in html(page), html(page))

    print("\n== 4. Copiar, pegar, ruby, estilo y formato ==")
    preparar_vista(page, f"<div>あ{R}</div>{S}<div>うえ</div>")
    elegir(page, 0, 5)
    copiado = page.evaluate(COPIAR_JS)
    res.anota("copiar: el texto plano no lleva línea vacía por el salto", copiado["texto"] == "あ今日\nうえ",
              repr(copiado["texto"]))
    res.anota("copiar: el HTML lleva el salto", "salto" in copiado["html"], copiado["html"])
    preparar_vista(page, "<div>xy</div><div>z</div>")
    cursor(page, 1)
    page.evaluate("""(h) => {
        const dt = new DataTransfer();
        dt.setData('text/html', h);
        editor.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
    }""", copiado["html"])
    res.anota("pegar lo copiado: el salto entra entero y en su sitio",
              html(page) == f"<div>xあ{R}</div>{S}<div>うえy</div><div>z</div>", html(page))
    deshacer(page)
    res.anota("y se deshace de un paso", html(page) == "<div>xy</div><div>z</div>", html(page))
    # htmlLimpio ya no existe: se abre el mismo HTML (ponerContenido usa el mismo lector que pegar).
    preparar_vista(page, '<div class="salto"><br>x</div><div class="otra">y</div>')
    limpio = html(page)
    res.anota("pegado limpio: el salto se conserva vacío", limpio == f"{S}<div>y</div>", limpio)

    doc = f'<div class="e-titulo1">{R}の題</div>{S}<div>本<b>文</b></div>'
    preparar_vista(page, doc)
    elegir(page, 0, 6)
    page.evaluate("() => aplicarEstilo('cita')")
    res.anota("estilo de párrafo sobre una selección que cruza el salto: el salto no lo toma",
              html(page) == f'<div class="e-cita">{R}の題</div>{S}<div class="e-cita">本<b>文</b></div>', html(page))
    preparar_vista(page, doc)
    elegir(page, 0, 6)
    page.evaluate("() => formatear('subrayado', null)")
    h = html(page)
    res.anota("formato sobre una selección que cruza el salto (el salto, igual)",
              S in h and page.evaluate("() => formatoSeleccion().subrayado") is True, h)
    elegir(page, 0, 4)
    res.anota("el estilo de la selección no cuenta el salto",
              page.evaluate("() => pruebas.estiloSeleccion()") == "titulo1")
    preparar_vista(page, doc)
    cursor(page, 0)  # sin selección, htmlSeleccion() selecciona todo el documento
    todo = page.evaluate("() => htmlSeleccion()")
    page.evaluate("(h) => reemplazarSeleccion(h)", todo)  # Añadir furigana a todo (sin kanji nuevo)
    res.anota("Añadir furigana a todo el documento conserva el salto y el título", html(page) == doc, html(page))
    preparar_vista(page, f"<div>本</div>{S}<div>{R}です</div>")
    en_linea(page, 2)  # junto a la palabra (antes era rubyObjetivo): F2 actúa sobre la que toca el cursor
    page.evaluate("() => { infoRuby(); reemplazarRuby('<ruby>今日<rt>こんにち</rt></ruby>'); }")
    res.anota("F2 en la palabra con furigana de detrás del salto",
              html(page) == f"<div>本</div>{S}<div><ruby>今日<rt>こんにち</rt></ruby>です</div>", html(page))
    preparar_vista(page, f"<div>本</div>{S}<div>{R}です</div>")
    en_linea(page, 2)
    page.keyboard.press("Delete")
    res.anota("Supr delante de la palabra con furigana de detrás del salto: borra un kanji, no el salto",
              html(page) == f"<div>本</div>{S}<div>日です</div>", html(page))

    print("\n== 5. Lo que no ve el salto, y cómo se ve ==")
    doc = f"<div>一{R}</div>{S}<div>二</div>"
    preparar_vista(page, doc)
    res.anota("texto plano y recuento (Python)", export.to_text(html(page)) == "一今日\n二\n"
              and export.contar_caracteres(html(page)) == 4 and export.estadisticas(html(page))["parrafos"] == 2)
    # El texto plano del editor nuevo es una línea por párrafo, sin «\n» final (el salto no añade línea vacía).
    res.anota("texto plano del editor (portapapeles)",
              page.evaluate("() => pruebas.textoPlano()") == "一今日\n二")
    res.anota("letras y búsqueda", page.evaluate("() => pruebas.letras()") == 4
              and page.evaluate("() => buscar('今日二', false).total") == 1)
    res.anota("análisis gramatical: corta la línea", page.evaluate("() => datosAnalisis().cortes") == [3])
    alto = page.evaluate("() => editor.querySelector('.salto').getBoundingClientRect().height")
    res.anota("en pantalla se ve (una raya con su nombre)", alto > 15, f"{alto:.1f} px")
    for tema in ("claro", "sepia", "oscuro"):
        page.evaluate(f"() => aplicarTema('{tema}')")
        c = page.evaluate("() => getComputedStyle(editor.querySelector('.salto'), '::after').color")
        f = page.evaluate("() => getComputedStyle(editor.querySelector('.salto'), '::after').backgroundColor")
        res.anota(f"tema {tema}: el nombre se lee (color de la lectura sobre el papel)", c != f, f"{c} sobre {f}")
    page.evaluate("() => aplicarTema('claro')")
    page.emulate_media(media="print")
    impr = page.evaluate("""() => { const s = editor.querySelector('.salto');
        return [s.getBoundingClientRect().height, getComputedStyle(s, '::after').display, getComputedStyle(s).breakAfter]; }""")
    page.emulate_media(media=None)
    res.anota("al imprimir no ocupa nada, sin nombre, y corta la hoja", impr == [0, "none", "page"], repr(impr))
    preparar_vista(page, f"<div>一</div>{S}<div>二</div>{S}<div>三</div>")
    page.evaluate("() => editor.blur()")
    pdf = page.pdf(format="A4", margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    try:
        from pypdf import PdfReader
        lector = PdfReader(io.BytesIO(pdf))
        # NFKC: pypdf lee 一 y 二 como los radicales ⼀ ⼆ (misma forma, otro código).
        paginas = [unicodedata.normalize("NFKC", p.extract_text().strip()) for p in lector.pages]
        res.anota("PDF: cada salto empieza hoja (tres hojas: 一, 二, 三)", paginas == ["一", "二", "三"], repr(paginas))
    except ImportError:
        res.anota("PDF: pypdf no está; se mira solo la impresión", True)
    preparar_vista(page, f"<div>一</div>{S}<div>二</div>", vertical=True)
    ancho = page.evaluate("() => editor.querySelector('.salto').getBoundingClientRect().width")
    res.anota("en vertical se ve (columna con la raya)", ancho > 15, f"{ancho:.1f} px")

    print("\n== 6. Rendimiento ==")
    largo = "".join(f"<div>私は<b>とても</b>元気です。{'あ' * 300}</div>" for _ in range(120))
    preparar_vista(page, largo)
    cursor(page, 5000)
    ms = page.evaluate("() => { const t = performance.now(); insertarSalto(); return performance.now() - t; }")
    res.anota(f"Ctrl+Intro en ~40.000 caracteres: {ms:.0f} ms (< 200)", ms < 200, f"{ms:.0f} ms")


def prueba_marcas(page, res):
    print("\n== 7. Marcas de formato ==")
    doc = (f'あい<div>{R}の　本</div><div><br></div><div class="e-titulo1">題　です</div>{S}'
           '<div><b>太</b>字</div>')
    preparar_vista(page, doc)
    # La línea suelta es ahora el primer párrafo: cada índice de #editor.children sube uno respecto al editor viejo.
    antes = page.evaluate("() => editor.innerHTML")
    lineas = page.evaluate(POSICIONES_JS)
    n = page.evaluate("() => mostrarMarcas(true)")
    res.anota("un ¶ por línea (también la suelta y la vacía; el salto no)", n == 5, f"{n}")
    res.anota("el documento no cambia", page.evaluate("() => editor.innerHTML") == antes)
    despues = page.evaluate(POSICIONES_JS)
    res.anota("ninguna letra se mueve (las marcas no ocupan sitio)", despues == lineas)
    espacios = page.evaluate("() => CSS.highlights.get('marca-espacio').size")
    res.anota("los dos 　 están marcados con CSS.highlights", espacios == 2, f"{espacios}")
    pos = page.evaluate("""() => {
        // ¶ del segundo párrafo (la primera línea es la suelta): tras 本.
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].lastChild;
        const r = document.createRange(); r.setStart(t, t.length - 1); r.setEnd(t, t.length);
        const b = r.getBoundingClientRect();
        return [m.left - b.right, Math.abs((m.top + m.bottom) / 2 - (b.top + b.bottom) / 2)]; }""")
    res.anota("el ¶ va justo detrás de la última letra y a su altura", 0 <= pos[0] < 4 and pos[1] < 4, repr(pos))
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[3].getBoundingClientRect();  // el del título, más grande
        const t = editor.children[3].firstChild;
        const r = document.createRange(); r.setStart(t, t.length - 1); r.setEnd(t, t.length);
        const b = r.getBoundingClientRect();
        return [m.left - b.right, Math.abs(m.height - b.height)]; }""")
    res.anota("en el título, del tamaño del título", 0 <= pos[0] < 4 and pos[1] < 2, repr(pos))
    ancho_antes = page.evaluate("() => document.getElementById('marcas').children[0].getBoundingClientRect().left")
    cursor(page, 2)
    page.keyboard.type("うえ")
    page.wait_for_timeout(80)
    ancho_luego = page.evaluate("() => document.getElementById('marcas').children[0].getBoundingClientRect().left")
    res.anota("al escribir, el ¶ se recoloca", ancho_luego > ancho_antes + 20, f"{ancho_antes:.0f} → {ancho_luego:.0f}")
    res.anota("con el texto pasa también el 　", page.evaluate("() => CSS.highlights.get('marca-espacio').size") == 2)
    page.evaluate("() => { const d = document.scrollingElement; d.scrollTop = 0; }")
    elegir(page, 0, 4)
    copiado = page.evaluate(COPIAR_JS)
    res.anota("no se copian", "¶" not in (copiado["html"] + copiado["texto"]))
    res.anota("ni se guardan (htmlDocumento)", "¶" not in page.evaluate("() => htmlDocumento()"))
    page.emulate_media(media="print")
    res.anota("ni se imprimen",
              page.evaluate("() => getComputedStyle(document.getElementById('marcas')).display") == "none")
    page.emulate_media(media=None)
    page.evaluate("() => mostrarMarcas(false)")
    res.anota("al ocultarlas no queda nada", page.evaluate(
        "() => document.getElementById('marcas').childElementCount === 0 && !CSS.highlights.has('marca-espacio')"))

    preparar_vista(page, "<div>あい</div><div>うえお</div>", vertical=True)
    page.evaluate("() => mostrarMarcas(true)")
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].firstChild;
        const r = document.createRange(); r.setStart(t, 2); r.setEnd(t, 3);
        const b = r.getBoundingClientRect();
        return [m.top - b.bottom, Math.abs((m.left + m.right) / 2 - (b.left + b.right) / 2)]; }""")
    res.anota("en vertical, debajo de la última letra y en su columna", -2 <= pos[0] < 6 and pos[1] < 4, repr(pos))
    page.evaluate("() => aplicarVista(false)")
    page.wait_for_timeout(80)
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].firstChild;
        const r = document.createRange(); r.setStart(t, 2); r.setEnd(t, 3);
        return m.left - r.getBoundingClientRect().right; }""")
    res.anota("al pasar a horizontal se recolocan", 0 <= pos < 4, f"{pos:.1f}")
    page.evaluate("() => mostrarMarcas(false)")

    preparar_vista(page, "<div>あい</div>")
    page.keyboard.press("Control+Shift+Digit8")
    res.anota("Ctrl+Mayús+8 lo pide a Python", page.evaluate("() => document.title").startswith("marcas:"),
              page.evaluate("() => document.title"))

    largo = "".join(f"<div>私は<b>とても</b>元気です。　{'あ' * 300}</div>" for _ in range(1100))
    preparar_vista(page, largo)
    ms = page.evaluate("() => { const t = performance.now(); mostrarMarcas(true); return performance.now() - t; }")
    res.anota(f"1.100 párrafos (≈ 330.000 caracteres): {ms:.0f} ms (< 400)", ms < 400, f"{ms:.0f} ms")
    largo = "".join(f"<div>私は<b>とても</b>元気です。　{'あ' * 300}</div>" for _ in range(120))
    preparar_vista(page, largo)
    ms = page.evaluate("() => { const t = performance.now(); mostrarMarcas(true); return performance.now() - t; }")
    res.anota(f"120 párrafos (≈ 40.000 caracteres, lo que se rehace al escribir): {ms:.0f} ms (< 60)", ms < 60,
              f"{ms:.0f} ms")
    page.evaluate("() => mostrarMarcas(false)")


def prueba_esquema(page, res):
    print("\n== 8. Panel de navegación (esquema) ==")
    doc = (f'suelta<div class="e-titulo1">{R}の章</div><div>本文</div><div class="e-titulo2">節<b>一</b></div>'
           f'<div class="e-titulo1"><br></div><div class="e-titulo2">節　二</div>{S}<div class="e-titulo1">終</div>')
    preparar_vista(page, doc)
    e = page.evaluate("() => esquema()")
    res.anota("Título 1 y 2 con su nivel, sin lecturas y sin los vacíos",
              [(x["nivel"], x["texto"]) for x in e] == [(1, "今日の章"), (2, "節一"), (2, "節　二"), (1, "終")], repr(e))
    res.anota("con el número de su línea (la suelta y el salto cuentan)", [x["linea"] for x in e] == [1, 3, 5, 7],
              repr(e))
    page.evaluate("([i, t]) => irATitulo(i, t)", [e[1]["linea"], e[1]["texto"]])
    page.keyboard.type("x")
    res.anota("al pulsar, el cursor va al principio del título",
              "<div class=\"e-titulo2\">x節<b>一</b></div>" in html(page), html(page))
    page.evaluate("([i, t]) => irATitulo(i, t)", [e[0]["linea"], e[0]["texto"]])
    page.keyboard.type("y")
    res.anota("también si empieza con furigana (delante del ruby)",
              f'<div class="e-titulo1">y{R}の章</div>' in html(page), html(page))
    # Un párrafo nuevo delante (el documento cambia): se abre el documento con él, sin tocar el DOM a mano.
    preparar_vista(page, "<div>nuevo</div>" + doc)
    ok = page.evaluate("([i, t]) => irATitulo(i, t)", [e[3]["linea"], e[3]["texto"]])
    page.keyboard.type("z")
    res.anota("si el documento ha cambiado, lo busca por su texto", ok and '<div class="e-titulo1">z終</div>' in html(page),
              html(page))
    res.anota("si ya no está, avisa (false)", page.evaluate("() => irATitulo(1, 'no existe')") is False)
    largo = "".join(f'<div class="e-titulo{1 + i % 2}">第{i}章</div><div>{"あ" * 300}</div>' for i in range(600))
    preparar_vista(page, largo)
    ms = page.evaluate("() => { const t = performance.now(); esquema(); return performance.now() - t; }")
    res.anota(f"600 títulos en ≈ 180.000 caracteres: {ms:.0f} ms (< 100)", ms < 100, f"{ms:.0f} ms")


def hueco_furigana(page, document, pct, interlineado):
    """Lo que queda entre la lectura de una línea y la letra de la de arriba (px; < 0, se pisan)."""
    datos = dict(document.DATOS_POR_DEFECTO, furigana=pct)
    datos["estilos"] = [dict(e, interlineado=interlineado) if e["id"] == "normal" else e for e in datos["estilos"]]
    preparar_vista(page, "<div>" + (R + "あいう") * 60 + "</div>", css=document.css_de_datos(datos))
    return page.evaluate("""() => {
        const bases = [], rts = [];
        for (const r of editor.querySelectorAll('ruby')) {
            const rt = r.querySelector('rt');
            const a = document.createRange(); a.setStart(r, 0); a.setEndBefore(rt); bases.push(a.getBoundingClientRect());
            const b = document.createRange(); b.selectNodeContents(rt.firstChild);
            rts.push(b.getBoundingClientRect());
        }
        const filas = [...new Set(bases.map((b) => Math.round(b.top)))].sort((x, y) => x - y);
        let min = 1e9;
        rts.forEach((rt, i) => {
            const k = filas.indexOf(Math.round(bases[i].top));
            if (k < 1) return;
            const abajo = Math.max(...bases.filter((b) => Math.round(b.top) === filas[k - 1]).map((b) => b.bottom));
            min = Math.min(min, rt.top - abajo);
        });
        return min; }""")


def prueba_furigana(page, res, document):
    print("\n== 9. Tamaño del furigana ==")
    por_defecto = document.DATOS_POR_DEFECTO
    for pct in (40, 50, 60):
        preparar_vista(page, f"<div>{R}</div>", css=document.css_de_datos(dict(por_defecto, furigana=pct)))
        rel = page.evaluate("""() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)
                                    / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)""")
        res.anota(f"{pct} %: la lectura mide el {pct} % de la letra", abs(rel - pct / 100) < 0.01, f"{rel:.3f}")
    preparar_vista(page, f'<div><span style="font-size: 30pt">{R}</span></div>',
                   css=document.css_de_datos(dict(por_defecto, furigana=60)))
    rel = page.evaluate("""() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)
                                / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)""")
    res.anota("también en una palabra con otro tamaño", abs(rel - 0.6) < 0.01, f"{rel:.3f}")
    base = hueco_furigana(page, document, 50, 1.8)
    for pct in (55, 60):
        hueco = hueco_furigana(page, document, pct, 1.8)  # el estilo dice 1,8; el CSS sube al mínimo
        res.anota(f"{pct} % con el interlineado más bajo (1,8 → {document.interlineado_minimo(pct):g}): "
                  "no se pisa más que al 50 %", hueco >= base - 0.5, f"{hueco:+.1f} px (al 50 %: {base:+.1f})")
    # Control: al 60 % con 1,8 a la fuerza (sin subir al mínimo) sí se pisaría más.
    page.evaluate("""() => { const s = document.createElement('style'); s.id = 'control-furi';
        s.textContent = '#editor { line-height: 1.8 !important; }'; document.head.append(s); }""")
    control = hueco_furigana(page, document, 60, 1.8)
    page.evaluate("() => document.getElementById('control-furi').remove()")
    res.anota("control: al 60 % con 1,8 a la fuerza sí se pisaría más (la prueba mide algo)", control < base - 0.5,
              f"{control:+.1f} px")
    preparar_vista(page, f"<div>{R}</div>")
    res.anota("por defecto, el 50 % de siempre", page.evaluate(
        """() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize) * 2
                 === parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)"""))


def prueba_de_paso(page, res):
    print("\n== 11. Corregido de paso ==")
    for estilo in ("titulo1", "normal"):
        preparar_vista(page, '<div>あい</div><div class="e-titulo1">うえ</div>' if estilo == "normal"
                       else "<div>あい</div><div>うえ</div>")
        en_linea(page, 1)
        page.evaluate("(e) => aplicarEstilo(e)", estilo)
        page.keyboard.type("x")
        res.anota(f"estilo {estilo} con el cursor al principio de un párrafo: el cursor no se va al de antes",
                  html(page).startswith("<div>あい</div>") and "xうえ" in html(page), html(page))


def prueba_pagina(page, res, pagina):
    print("\n== 10. Página ==")
    page.evaluate("(p) => configurarPagina(p)", pagina.para_editor())
    # PAGINA ya no es global: las medidas de la hoja salen de pruebas.paginas.medidasHoja() (px) y del CSS que pone
    # configurarPagina (--hoja-ancho y --hoja-margen, en mm).
    p = page.evaluate("""() => {
        const css = getComputedStyle(document.documentElement);
        return {altoUtilPx: pruebas.paginas.medidasHoja().util,
                margenMm: parseFloat(css.getPropertyValue('--hoja-margen')),
                anchoMm: parseFloat(css.getPropertyValue('--hoja-ancho'))}; }""")
    res.anota("el editor recibe la página de pagina.py (A4, 15 mm, alto nominal 1009,13 px)",
              abs(p["altoUtilPx"] - 1009.134) < 0.01 and p["margenMm"] == 15 and p["anchoMm"] == 210, repr(p))


def main() -> int:
    # Después de comun, que pone src/ en sys.path.
    from furiedit import conversion, document, export, pagina

    res = Resultados()
    with abrir_chrome() as page:
        page.evaluate("(t) => tablasBusqueda(t)", conversion.tablas_busqueda())
        cdp = page.context.new_cdp_session(page)
        prueba_salto(page, cdp, res, export)
        prueba_marcas(page, res)
        prueba_esquema(page, res)
        prueba_furigana(page, res, document)
        prueba_pagina(page, res, pagina)
        prueba_de_paso(page, res)
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
