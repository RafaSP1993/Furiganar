"""Page break, format marks, navigation panel and furigana size in the editor."""
import io
import sys
import unicodedata

from common import Results, choose, cursor, html, open_chrome, prepare, undo

R = "<ruby>今日<rt>きょう</rt></ruby>"
S = '<div class="salto"></div>'

POSITIONS_JS = """() => {
    const out = [];
    const it = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT, {
        acceptNode: (n) => (n.parentElement && n.parentElement.closest('rt')
            ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) });
    for (let n = it.nextNode(); n; n = it.nextNode()) for (let k = 0; k < n.length; k++) {
        const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + 1);
        const b = r.getBoundingClientRect(); out.push([Math.round(b.left), Math.round(b.top)]); }
    return out; }"""

COPY_JS = """() => {
    const dt = new DataTransfer();
    editor.dispatchEvent(new ClipboardEvent('copy', {clipboardData: dt, bubbles: true, cancelable: true}));
    return {html: dt.getData('text/html'), texto: dt.getData('text/plain')};
}"""


def prepare_view(page, content, vertical=False, css=None):
    """Open a fresh document, horizontal or vertical, with focus in the editor."""
    page.evaluate("() => mostrarMarcas(false)")
    prepare(page, content, css)
    page.evaluate("(v) => { aplicarVista(v); editor.focus(); }", vertical)
    page.wait_for_timeout(30)


def to_line(page, i, at_end=False):
    """Place the cursor at the start (or end) of line *i*."""
    page.evaluate(
        "([i, f]) => { const el = editor.children[i]; pruebas.cursorEnDom(el, f ? el.childNodes.length : 0); }",
        [i, at_end],
    )


def press_ctrl_enter(page):
    """Press Ctrl+Enter and wait for the editor to settle."""
    page.keyboard.press("Control+Enter")
    page.wait_for_timeout(60)


def test_page_break(page, cdp, res, export):
    print("== 1. Salto de página (Ctrl+Intro) ==")
    doc = "<div>あいう</div><div>次</div>"
    prepare_view(page, doc)
    cursor(page, 1)
    press_ctrl_enter(page)
    res.check("en medio de un párrafo: lo parte y el salto va en medio",
              html(page) == f"<div>あ</div>{S}<div>いう</div><div>次</div>", html(page))
    page.keyboard.type("x")
    res.check("el cursor queda al principio del párrafo de después",
              html(page) == f"<div>あ</div>{S}<div>xいう</div><div>次</div>", html(page))
    undo(page)
    undo(page)
    res.check("un Ctrl+Z quita el salto (y la x, otro)", html(page) == doc, html(page))

    doc = f'<div class="e-titulo1">題</div><div>{R}の本文</div>'
    prepare_view(page, doc)
    cursor(page, 1)
    press_ctrl_enter(page)
    res.check("al final de un título: detrás queda un párrafo vacío y Normal",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div><br></div><div>{R}の本文</div>', html(page))
    page.keyboard.type("y")
    res.check("y se escribe en él",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div>y</div><div>{R}の本文</div>', html(page))

    prepare_view(page, doc)
    cursor(page, 1)
    page.keyboard.press("ArrowRight")
    press_ctrl_enter(page)
    res.check("al principio de un párrafo que empieza con furigana: sin párrafo vacío delante, el ruby entero",
              html(page) == f'<div class="e-titulo1">題</div>{S}<div>{R}の本文</div>', html(page))
    prepare_view(page, f'<div class="e-titulo1">{R}の題</div><div>本文</div>')
    cursor(page, 0)
    press_ctrl_enter(page)
    res.check("al principio de un título: el título pasa detrás del salto con su estilo",
              html(page) == f'{S}<div class="e-titulo1">{R}の題</div><div>本文</div>', html(page))

    prepare_view(page, f"<div>本{R}</div><div>次</div>")
    cursor(page, 3)
    press_ctrl_enter(page)
    res.check("detrás de una palabra con furigana al final: el ruby no se parte",
              html(page) == f"<div>本{R}</div>{S}<div><br></div><div>次</div>", html(page))
    prepare_view(page, f"<div>本{R}です</div>")
    cursor(page, 3)
    press_ctrl_enter(page)
    res.check("detrás de una palabra con furigana en medio",
              html(page) == f"<div>本{R}</div>{S}<div>です</div>", html(page))
    prepare_view(page, f"<div>本{R}です</div>")
    choose(page, 1, 2)
    press_ctrl_enter(page)
    res.check("con media palabra con furigana seleccionada, la sustituye entera",
              html(page) == f"<div>本</div>{S}<div>です</div>", html(page))

    prepare_view(page, "<div>あ<b>いう</b>え</div><div>次</div>")
    cursor(page, 2)
    press_ctrl_enter(page)
    res.check("dentro de negrita: la negrita sigue a los dos lados",
              html(page) == f"<div>あ<b>い</b></div>{S}<div><b>う</b>え</div><div>次</div>", html(page))

    prepare_view(page, "あい<div>う</div>")
    cursor(page, 1)
    press_ctrl_enter(page)
    res.check("en una línea suelta (la primera de un documento nuevo): pasa a párrafo",
              html(page) == f"<div>あ</div>{S}<div>い</div><div>う</div>", html(page))

    prepare_view(page, "<div>あい</div><div>うえ</div>")
    choose(page, 1, 3)
    press_ctrl_enter(page)
    res.check("con una selección de dos párrafos, la sustituye",
              html(page) == f"<div>あ</div>{S}<div>え</div>", html(page))
    undo(page)
    res.check("y un Ctrl+Z lo deja como estaba", html(page) == "<div>あい</div><div>うえ</div>", html(page))

    prepare_view(page, "<div>あい</div>", vertical=True)
    cursor(page, 1)
    press_ctrl_enter(page)
    res.check("en vertical, igual", html(page) == f"<div>あ</div>{S}<div>い</div>", html(page))

    print("\n== 2. El salto con Intro, flechas, Retroceso y Supr ==")
    doc = f"<div>あい</div>{S}<div>うえ</div>"
    prepare_view(page, doc)
    to_line(page, 0, True)
    page.keyboard.press("Enter")
    page.keyboard.type("z")
    res.check("Intro al final del párrafo de antes: el párrafo nuevo va delante del salto",
              html(page) == f"<div>あい</div><div>z</div>{S}<div>うえ</div>", html(page))
    prepare_view(page, doc)
    to_line(page, 2)
    page.keyboard.press("Enter")
    page.keyboard.type("w")
    res.check("Intro al principio del párrafo de después: el párrafo nuevo va detrás del salto",
              html(page) == f"<div>あい</div>{S}<div><br></div><div>wうえ</div>", html(page))
    prepare_view(page, doc)
    to_line(page, 0, True)
    page.keyboard.press("ArrowRight")
    page.keyboard.type("x")
    res.check("→ al final del párrafo de antes salta al de después (no se escribe suelto)",
              html(page) == f"<div>あい</div>{S}<div>xうえ</div>", html(page))
    prepare_view(page, doc)
    to_line(page, 2)
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("y")
    res.check("← al principio del párrafo de después salta al final del de antes",
              html(page) == f"<div>あいy</div>{S}<div>うえ</div>", html(page))
    prepare_view(page, f"<div>あい</div>{S}<div>{R}え</div>")
    to_line(page, 0, True)
    page.keyboard.press("ArrowRight")
    page.keyboard.type("w")
    res.check("→ hacia un párrafo que empieza con furigana: delante del ruby",
              html(page) == f"<div>あい</div>{S}<div>w{R}え</div>", html(page))
    prepare_view(page, f"<div>あ{R}</div>{S}<div>え</div>")
    to_line(page, 2)
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("v")
    res.check("← hacia un párrafo que acaba con furigana: detrás del ruby",
              html(page) == f"<div>あ{R}v</div>{S}<div>え</div>", html(page))
    prepare_view(page, doc)
    to_line(page, 0)
    page.keyboard.press("ArrowDown")
    page.keyboard.type("v")
    res.check("↓ pasa por encima del salto", "v" in page.evaluate("() => editor.children[2].textContent"),
              html(page))
    prepare_view(page, doc, vertical=True)
    to_line(page, 0, True)
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("u")
    res.check("en vertical, ← tampoco se queda junto al salto", "u" in page.evaluate(
        "() => editor.children[0].textContent + editor.children[2].textContent") and S in html(page), html(page))

    prepare_view(page, doc)
    to_line(page, 2)
    page.keyboard.press("Backspace")
    res.check("Retroceso al principio del párrafo de después: quita solo el salto",
              html(page) == "<div>あい</div><div>うえ</div>", html(page))
    page.keyboard.type("q")
    res.check("y el cursor sigue al principio de ese párrafo",
              html(page) == "<div>あい</div><div>qうえ</div>", html(page))
    undo(page)
    undo(page)
    res.check("Ctrl+Z vuelve a poner el salto", html(page) == doc, html(page))
    prepare_view(page, doc)
    to_line(page, 0, True)
    page.keyboard.press("Delete")
    page.keyboard.type("q")
    res.check("Supr al final del párrafo de antes: quita solo el salto (y el cursor no se mueve)",
              html(page) == "<div>あいq</div><div>うえ</div>", html(page))
    prepare_view(page, f'<div class="e-titulo1">題</div>{S}<div>{R}え</div>')
    to_line(page, 2)
    page.keyboard.press("Backspace")
    res.check("Retroceso ante un párrafo que empieza con furigana: quita el salto, no el kanji",
              html(page) == f'<div class="e-titulo1">題</div><div>{R}え</div>', html(page))
    prepare_view(page, f"<div>あい</div>{S}<div><br></div><div>次</div>")
    to_line(page, 2)
    page.keyboard.press("Backspace")
    res.check("Retroceso en un párrafo vacío tras el salto: quita el salto",
              html(page) == "<div>あい</div><div><br></div><div>次</div>", html(page))
    prepare_view(page, doc)
    cursor(page, 3)
    page.keyboard.press("Backspace")
    res.check("Retroceso en medio del párrafo: borra una letra, como siempre",
              html(page) == f"<div>あい</div>{S}<div>え</div>", html(page))

    print("\n== 3. El salto con el IME ==")
    for name, line, at_end, expected in (
        ("al principio del párrafo de después", 2, False, f"<div>あい</div>{S}<div>漢字うえ</div>"),
        ("al final del párrafo de antes", 0, True, f"<div>あい漢字</div>{S}<div>うえ</div>"),
    ):
        prepare_view(page, doc)
        to_line(page, line, at_end)
        cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
        cdp.send("Input.insertText", {"text": "漢字"})
        page.wait_for_timeout(50)
        res.check(f"IME {name}: el texto no entra en el salto", html(page) == expected, html(page))
    prepare_view(page, f"<div>あい</div>{S}<div>うえ</div>")
    to_line(page, 0, True)
    page.keyboard.press("ArrowRight")
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    cdp.send("Input.insertText", {"text": "漢字"})
    page.wait_for_timeout(50)
    res.check("IME tras → por encima del salto: en el párrafo de después",
              html(page) == f"<div>あい</div>{S}<div>漢字うえ</div>", html(page))
    prepare_view(page, "<div>あい</div>")
    cursor(page, 1)
    cdp.send("Input.imeSetComposition", {"text": "かん", "selectionStart": 2, "selectionEnd": 2})
    page.keyboard.press("Control+Enter")
    cdp.send("Input.insertText", {"text": "感"})
    page.wait_for_timeout(50)
    res.check("Ctrl+Intro mientras se compone no pone salto", "salto" not in html(page), html(page))

    print("\n== 4. Copiar, pegar, ruby, estilo y formato ==")
    prepare_view(page, f"<div>あ{R}</div>{S}<div>うえ</div>")
    choose(page, 0, 5)
    copied = page.evaluate(COPY_JS)
    res.check("copiar: el texto plano no lleva línea vacía por el salto", copied["texto"] == "あ今日\nうえ",
              repr(copied["texto"]))
    res.check("copiar: el HTML lleva el salto", "salto" in copied["html"], copied["html"])
    prepare_view(page, "<div>xy</div><div>z</div>")
    cursor(page, 1)
    page.evaluate("""(h) => {
        const dt = new DataTransfer();
        dt.setData('text/html', h);
        editor.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
    }""", copied["html"])
    res.check("pegar lo copiado: el salto entra entero y en su sitio",
              html(page) == f"<div>xあ{R}</div>{S}<div>うえy</div><div>z</div>", html(page))
    undo(page)
    res.check("y se deshace de un paso", html(page) == "<div>xy</div><div>z</div>", html(page))
    prepare_view(page, '<div class="salto"><br>x</div><div class="otra">y</div>')
    cleaned = html(page)
    res.check("pegado limpio: el salto se conserva vacío", cleaned == f"{S}<div>y</div>", cleaned)

    doc = f'<div class="e-titulo1">{R}の題</div>{S}<div>本<b>文</b></div>'
    prepare_view(page, doc)
    choose(page, 0, 6)
    page.evaluate("() => aplicarEstilo('cita')")
    res.check("estilo de párrafo sobre una selección que cruza el salto: el salto no lo toma",
              html(page) == f'<div class="e-cita">{R}の題</div>{S}<div class="e-cita">本<b>文</b></div>', html(page))
    prepare_view(page, doc)
    choose(page, 0, 6)
    page.evaluate("() => formatear('subrayado', null)")
    h = html(page)
    res.check("formato sobre una selección que cruza el salto (el salto, igual)",
              S in h and page.evaluate("() => formatoSeleccion().subrayado") is True, h)
    choose(page, 0, 4)
    res.check("el estilo de la selección no cuenta el salto",
              page.evaluate("() => pruebas.estiloSeleccion()") == "titulo1")
    prepare_view(page, doc)
    cursor(page, 0)
    everything = page.evaluate("() => htmlSeleccion()")
    page.evaluate("(h) => reemplazarSeleccion(h)", everything)
    res.check("Añadir furigana a todo el documento conserva el salto y el título", html(page) == doc, html(page))
    prepare_view(page, f"<div>本</div>{S}<div>{R}です</div>")
    to_line(page, 2)
    page.evaluate("() => { infoRuby(); reemplazarRuby('<ruby>今日<rt>こんにち</rt></ruby>'); }")
    res.check("F2 en la palabra con furigana de detrás del salto",
              html(page) == f"<div>本</div>{S}<div><ruby>今日<rt>こんにち</rt></ruby>です</div>", html(page))
    prepare_view(page, f"<div>本</div>{S}<div>{R}です</div>")
    to_line(page, 2)
    page.keyboard.press("Delete")
    res.check("Supr delante de la palabra con furigana de detrás del salto: borra un kanji, no el salto",
              html(page) == f"<div>本</div>{S}<div>日です</div>", html(page))

    print("\n== 5. Lo que no ve el salto, y cómo se ve ==")
    doc = f"<div>一{R}</div>{S}<div>二</div>"
    prepare_view(page, doc)
    res.check("texto plano y recuento (Python)", export.to_text(html(page)) == "一今日\n二\n"
              and export.count_characters(html(page)) == 4 and export.statistics(html(page))["parrafos"] == 2)
    res.check("texto plano del editor (portapapeles)",
              page.evaluate("() => pruebas.textoPlano()") == "一今日\n二")
    res.check("letras y búsqueda", page.evaluate("() => pruebas.letras()") == 4
              and page.evaluate("() => buscar('今日二', false).total") == 1)
    res.check("análisis gramatical: corta la línea", page.evaluate("() => datosAnalisis().cortes") == [3])
    height = page.evaluate("() => editor.querySelector('.salto').getBoundingClientRect().height")
    res.check("en pantalla se ve (una raya con su nombre)", height > 15, f"{height:.1f} px")
    for theme in ("claro", "sepia", "oscuro"):
        page.evaluate(f"() => aplicarTema('{theme}')")
        c = page.evaluate("() => getComputedStyle(editor.querySelector('.salto'), '::after').color")
        f = page.evaluate("() => getComputedStyle(editor.querySelector('.salto'), '::after').backgroundColor")
        res.check(f"tema {theme}: el nombre se lee (color de la lectura sobre el papel)", c != f, f"{c} sobre {f}")
    page.evaluate("() => aplicarTema('claro')")
    page.emulate_media(media="print")
    printed = page.evaluate("""() => { const s = editor.querySelector('.salto');
        return [s.getBoundingClientRect().height, getComputedStyle(s, '::after').display, getComputedStyle(s).breakAfter]; }""")
    page.emulate_media(media=None)
    res.check("al imprimir no ocupa nada, sin nombre, y corta la hoja", printed == [0, "none", "page"], repr(printed))
    prepare_view(page, f"<div>一</div>{S}<div>二</div>{S}<div>三</div>")
    page.evaluate("() => editor.blur()")
    pdf = page.pdf(format="A4", margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(pdf))
        pages = [unicodedata.normalize("NFKC", p.extract_text().strip()) for p in reader.pages]
        res.check("PDF: cada salto empieza hoja (tres hojas: 一, 二, 三)", pages == ["一", "二", "三"], repr(pages))
    except ImportError:
        res.check("PDF: pypdf no está; se mira solo la impresión", True)
    prepare_view(page, f"<div>一</div>{S}<div>二</div>", vertical=True)
    width = page.evaluate("() => editor.querySelector('.salto').getBoundingClientRect().width")
    res.check("en vertical se ve (columna con la raya)", width > 15, f"{width:.1f} px")

    print("\n== 6. Rendimiento ==")
    long_doc = "".join(f"<div>私は<b>とても</b>元気です。{'あ' * 300}</div>" for _ in range(120))
    prepare_view(page, long_doc)
    cursor(page, 5000)
    ms = page.evaluate("() => { const t = performance.now(); insertarSalto(); return performance.now() - t; }")
    res.check(f"Ctrl+Intro en ~40.000 caracteres: {ms:.0f} ms (< 200)", ms < 200, f"{ms:.0f} ms")


def test_format_marks(page, res):
    print("\n== 7. Marcas de formato ==")
    doc = (f'あい<div>{R}の　本</div><div><br></div><div class="e-titulo1">題　です</div>{S}'
           '<div><b>太</b>字</div>')
    prepare_view(page, doc)
    before = page.evaluate("() => editor.innerHTML")
    lines = page.evaluate(POSITIONS_JS)
    n = page.evaluate("() => mostrarMarcas(true)")
    res.check("un ¶ por línea (también la suelta y la vacía; el salto no)", n == 5, f"{n}")
    res.check("el documento no cambia", page.evaluate("() => editor.innerHTML") == before)
    after = page.evaluate(POSITIONS_JS)
    res.check("ninguna letra se mueve (las marcas no ocupan sitio)", after == lines)
    spaces = page.evaluate("() => CSS.highlights.get('marca-espacio').size")
    res.check("los dos 　 están marcados con CSS.highlights", spaces == 2, f"{spaces}")
    pos = page.evaluate("""() => {
        // ¶ del segundo párrafo (la primera línea es la suelta): tras 本.
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].lastChild;
        const r = document.createRange(); r.setStart(t, t.length - 1); r.setEnd(t, t.length);
        const b = r.getBoundingClientRect();
        return [m.left - b.right, Math.abs((m.top + m.bottom) / 2 - (b.top + b.bottom) / 2)]; }""")
    res.check("el ¶ va justo detrás de la última letra y a su altura", 0 <= pos[0] < 4 and pos[1] < 4, repr(pos))
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[3].getBoundingClientRect();  // el del título, más grande
        const t = editor.children[3].firstChild;
        const r = document.createRange(); r.setStart(t, t.length - 1); r.setEnd(t, t.length);
        const b = r.getBoundingClientRect();
        return [m.left - b.right, Math.abs(m.height - b.height)]; }""")
    res.check("en el título, del tamaño del título", 0 <= pos[0] < 4 and pos[1] < 2, repr(pos))
    width_before = page.evaluate("() => document.getElementById('marcas').children[0].getBoundingClientRect().left")
    cursor(page, 2)
    page.keyboard.type("うえ")
    page.wait_for_timeout(80)
    width_after = page.evaluate("() => document.getElementById('marcas').children[0].getBoundingClientRect().left")
    res.check("al write, el ¶ se recoloca", width_after > width_before + 20, f"{width_before:.0f} → {width_after:.0f}")
    res.check("con el texto pasa también el 　", page.evaluate("() => CSS.highlights.get('marca-espacio').size") == 2)
    page.evaluate("() => { const d = document.scrollingElement; d.scrollTop = 0; }")
    choose(page, 0, 4)
    copied = page.evaluate(COPY_JS)
    res.check("no se copian", "¶" not in (copied["html"] + copied["texto"]))
    res.check("ni se guardan (htmlDocumento)", "¶" not in page.evaluate("() => htmlDocumento()"))
    page.emulate_media(media="print")
    res.check("ni se imprimen",
              page.evaluate("() => getComputedStyle(document.getElementById('marcas')).display") == "none")
    page.emulate_media(media=None)
    page.evaluate("() => mostrarMarcas(false)")
    res.check("al ocultarlas no queda nada", page.evaluate(
        "() => document.getElementById('marcas').childElementCount === 0 && !CSS.highlights.has('marca-espacio')"))

    prepare_view(page, "<div>あい</div><div>うえお</div>", vertical=True)
    page.evaluate("() => mostrarMarcas(true)")
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].firstChild;
        const r = document.createRange(); r.setStart(t, 2); r.setEnd(t, 3);
        const b = r.getBoundingClientRect();
        return [m.top - b.bottom, Math.abs((m.left + m.right) / 2 - (b.left + b.right) / 2)]; }""")
    res.check("en vertical, debajo de la última letra y en su columna", -2 <= pos[0] < 6 and pos[1] < 4, repr(pos))
    page.evaluate("() => aplicarVista(false)")
    page.wait_for_timeout(80)
    pos = page.evaluate("""() => {
        const m = document.getElementById('marcas').children[1].getBoundingClientRect();
        const t = editor.children[1].firstChild;
        const r = document.createRange(); r.setStart(t, 2); r.setEnd(t, 3);
        return m.left - r.getBoundingClientRect().right; }""")
    res.check("al pasar a horizontal se recolocan", 0 <= pos < 4, f"{pos:.1f}")
    page.evaluate("() => mostrarMarcas(false)")

    prepare_view(page, "<div>あい</div>")
    page.keyboard.press("Control+Shift+Digit8")
    res.check("Ctrl+Mayús+8 lo pide a Python", page.evaluate("() => document.title").startswith("marcas:"),
              page.evaluate("() => document.title"))

    long_doc = "".join(f"<div>私は<b>とても</b>元気です。　{'あ' * 300}</div>" for _ in range(1100))
    prepare_view(page, long_doc)
    ms = page.evaluate("() => { const t = performance.now(); mostrarMarcas(true); return performance.now() - t; }")
    res.check(f"1.100 párrafos (≈ 330.000 caracteres): {ms:.0f} ms (< 400)", ms < 400, f"{ms:.0f} ms")
    long_doc = "".join(f"<div>私は<b>とても</b>元気です。　{'あ' * 300}</div>" for _ in range(120))
    prepare_view(page, long_doc)
    ms = page.evaluate("() => { const t = performance.now(); mostrarMarcas(true); return performance.now() - t; }")
    res.check(f"120 párrafos (≈ 40.000 caracteres, lo que se rehace al write): {ms:.0f} ms (< 60)", ms < 60,
              f"{ms:.0f} ms")
    page.evaluate("() => mostrarMarcas(false)")


def test_outline(page, res):
    print("\n== 8. Panel de navegación (outline) ==")
    doc = (f'suelta<div class="e-titulo1">{R}の章</div><div>本文</div><div class="e-titulo2">節<b>一</b></div>'
           f'<div class="e-titulo1"><br></div><div class="e-titulo2">節　二</div>{S}<div class="e-titulo1">終</div>')
    prepare_view(page, doc)
    entries = page.evaluate("() => outline()")
    res.check("Título 1 y 2 con su nivel, sin lecturas y sin los vacíos",
              [(x["nivel"], x["texto"]) for x in entries] == [(1, "今日の章"), (2, "節一"), (2, "節　二"), (1, "終")],
              repr(entries))
    res.check("con el número de su línea (la suelta y el salto cuentan)", [x["linea"] for x in entries] == [1, 3, 5, 7],
              repr(entries))
    page.evaluate("([i, t]) => irATitulo(i, t)", [entries[1]["linea"], entries[1]["texto"]])
    page.keyboard.type("x")
    res.check("al pulsar, el cursor va al principio del título",
              "<div class=\"e-titulo2\">x節<b>一</b></div>" in html(page), html(page))
    page.evaluate("([i, t]) => irATitulo(i, t)", [entries[0]["linea"], entries[0]["texto"]])
    page.keyboard.type("y")
    res.check("también si empieza con furigana (delante del ruby)",
              f'<div class="e-titulo1">y{R}の章</div>' in html(page), html(page))
    prepare_view(page, "<div>nuevo</div>" + doc)
    ok = page.evaluate("([i, t]) => irATitulo(i, t)", [entries[3]["linea"], entries[3]["texto"]])
    page.keyboard.type("z")
    res.check("si el documento ha cambiado, lo busca por su texto", ok and '<div class="e-titulo1">z終</div>' in html(page),
              html(page))
    res.check("si no existe, avisa (false)", page.evaluate("() => irATitulo(1, 'no existe')") is False)
    long_doc = "".join(f'<div class="e-titulo{1 + i % 2}">第{i}章</div><div>{"あ" * 300}</div>' for i in range(600))
    prepare_view(page, long_doc)
    ms = page.evaluate("() => { const t = performance.now(); outline(); return performance.now() - t; }")
    res.check(f"600 títulos en ≈ 180.000 caracteres: {ms:.0f} ms (< 100)", ms < 100, f"{ms:.0f} ms")


def furigana_gap(page, document, pct, line_height):
    """Return the gap between a line's reading and the text of the line above (px; < 0 means they overlap)."""
    data = dict(document.DEFAULT_DATA, furigana=pct)
    data["estilos"] = [dict(e, interlineado=line_height) if e["id"] == "normal" else e for e in data["estilos"]]
    prepare_view(page, "<div>" + (R + "あいう") * 60 + "</div>", css=document.data_css(data))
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


def test_furigana(page, res, document):
    print("\n== 9. Tamaño del furigana ==")
    defaults = document.DEFAULT_DATA
    for pct in (40, 50, 60):
        prepare_view(page, f"<div>{R}</div>", css=document.data_css(dict(defaults, furigana=pct)))
        rel = page.evaluate("""() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)
                                    / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)""")
        res.check(f"{pct} %: la lectura mide el {pct} % de la letra", abs(rel - pct / 100) < 0.01, f"{rel:.3f}")
    prepare_view(page, f'<div><span style="font-size: 30pt">{R}</span></div>',
                 css=document.data_css(dict(defaults, furigana=60)))
    rel = page.evaluate("""() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)
                                / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)""")
    res.check("también en una palabra con otro tamaño", abs(rel - 0.6) < 0.01, f"{rel:.3f}")
    base = furigana_gap(page, document, 50, 1.8)
    for pct in (55, 60):
        gap = furigana_gap(page, document, pct, 1.8)
        res.check(f"{pct} % con el interlineado más bajo (1,8 → {document.minimum_line_height(pct):g}): "
                  "no se pisa más que al 50 %", gap >= base - 0.5, f"{gap:+.1f} px (al 50 %: {base:+.1f})")
    page.evaluate("""() => { const s = document.createElement('style'); s.id = 'control-furi';
        s.textContent = '#editor { line-height: 1.8 !important; }'; document.head.append(s); }""")
    control = furigana_gap(page, document, 60, 1.8)
    page.evaluate("() => document.getElementById('control-furi').remove()")
    res.check("control: al 60 % con 1,8 a la fuerza sí se pisaría más (la prueba mide algo)", control < base - 0.5,
              f"{control:+.1f} px")
    prepare_view(page, f"<div>{R}</div>")
    res.check("por defecto, el 50 % de siempre", page.evaluate(
        """() => parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize) * 2
                 === parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)"""))


def test_incidental_fix(page, res):
    print("\n== 11. Corregido de paso ==")
    for style in ("titulo1", "normal"):
        prepare_view(page, '<div>あい</div><div class="e-titulo1">うえ</div>' if style == "normal"
                       else "<div>あい</div><div>うえ</div>")
        to_line(page, 1)
        page.evaluate("(e) => aplicarEstilo(e)", style)
        page.keyboard.type("x")
        res.check(f"estilo {style} con el cursor al principio de un párrafo: el cursor no se va al de antes",
                  html(page).startswith("<div>あい</div>") and "xうえ" in html(page), html(page))


def test_page(page, res, page_module):
    print("\n== 10. Página ==")
    page.evaluate("(p) => configurarPagina(p)", page.editor_metrics())
    p = page.evaluate("""() => {
        const css = getComputedStyle(document.documentElement);
        return {altoUtilPx: pruebas.paginas.medidasHoja().util,
                margenMm: parseFloat(css.getPropertyValue('--hoja-margen')),
                anchoMm: parseFloat(css.getPropertyValue('--hoja-ancho'))}; }""")
    res.check("el editor recibe la página de pagina.py (A4, 15 mm, alto nominal 1009,13 px)",
              abs(p["altoUtilPx"] - 1009.134) < 0.01 and p["margenMm"] == 15 and p["anchoMm"] == 210, repr(p))


def main() -> int:
    from furiedit import conversion, document, export
    from furiedit import page as page_module

    res = Results()
    with open_chrome() as page:
        page.evaluate("(t) => tablasBusqueda(t)", conversion.search_tables())
        cdp = page.context.new_cdp_session(page)
        test_page_break(page, cdp, res, export)
        test_format_marks(page, res)
        test_outline(page, res)
        test_furigana(page, res, document)
        test_page(page, res, page_module)
        test_incidental_fix(page, res)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
