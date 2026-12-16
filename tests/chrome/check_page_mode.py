"""Page mode in the editor."""
import random
import sys

from common import Results, has_pypdf, open_chrome, prepare, undo, url_editor
from common import html as html_doc

# isort: split
import page_mode_study as pp
import pages_common as pc
from pages_common import JS_NUMEROS, JS_VIEW

NOMINAL_HEIGHT = (297 - 2 * 15) * 96 / 25.4


PASTE_JS = """(html) => {
    const dt = new DataTransfer();
    dt.setData('text/html', html);
    document.getElementById('editor').dispatchEvent(
        new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
}"""

def new_page(page):
    """Open another Chrome page (the test browser) for the reference."""
    return page.context.browser.new_page(viewport={"width": 1100, "height": 800})


def prepare_page(page, content, data=None, page_mode=True):
    """Load the document with the given data and enable page mode."""
    from furiganar import conversion
    from furiganar import page as sheet
    from furiganar.document import DEFAULT_DATA, data_css

    page.evaluate(
        """() => {
            modoPagina(false);
            mostrarMarcas(false);
            aplicarVista(false);
        }"""
    )
    prepare(page, content, data_css(data or DEFAULT_DATA))
    page.evaluate(
        """([tablas, pag]) => {
            tablasBusqueda(tablas);
            configurarPagina(pag);
            document.scrollingElement.scrollTop = 0;
            editor.focus();
        }""",
        [conversion.search_tables(), sheet.editor_metrics()],
    )
    page.evaluate("() => document.fonts.ready")
    if page_mode:
        page.evaluate("() => modoPagina(true)")


def prepare_reference(ref, url, content, width_mm, margin_mm, data=None):
    """Load the reference page: the editor at the sheet's usable width, with no sheets or rules."""
    from furiganar.document import DEFAULT_DATA, data_css

    ref.goto(url)
    ref.evaluate(
        """([html, css, modo]) => {
            ponerContenido(html);
            aplicarCSSDatos(css);
            aplicarTema("claro");
            const st = document.createElement("style");
            st.id = "modo-pagina";
            st.textContent = modo;
            document.head.append(st);
            editor.blur();
        }""",
        [content, data_css(data or DEFAULT_DATA), pc.css_page_mode(width_mm, margin_mm)],
    )
    ref.evaluate("() => document.fonts.ready")


def wait_for_pause(page):
    """Wait for the pause to elapse and the layout to be recalculated."""
    page.wait_for_timeout(420)
    page.wait_for_function("() => !pruebas.paginas.pendiente")


def layout(page):
    """Return the last layout in the form of JS_PAGINAS (for pc.compare)."""
    return page.evaluate("""() => {
        const c = resultadoPaginas;
        return {paginas: c.paginas, p0: c.p0, ms: c.ms,
                lineas: c.lineas.map((l) => ({texto: l.texto, bloque: l.bloque}))};
    }""")


def same_as_full(page):
    """Return whether the current layout equals one computed from scratch."""
    return page.evaluate("""() => {
        const a = resultadoPaginas;
        const pa = a.paginas.slice(), p0a = a.p0.slice();
        pruebas.paginas.invalidarPaginas(); const b = pruebas.paginas.paginar();
        const igual = pa.length === b.paginas.length && pa.every((x, i) => x === b.paginas[i]) &&
          p0a.every((x, i) => Math.abs(x - b.p0[i]) < 0.02);
        return {igual, antes: pa.length, despues: b.paginas.length,
                peor: Math.max(0, ...p0a.map((x, i) => Math.abs(x - (b.p0[i] ?? 1e9))))};
    }""")


def view_ok(page, res, label):
    """Check that each line falls inside its sheet's box and that the gap separates the sheets."""
    view = page.evaluate(JS_VIEW)
    res.check(f"{label}: cada línea en la caja de su hoja, hojas separadas por el hueco",
              view["malas"] == 0 and view["huecos"] and view["hojas"] == view["calculadas"],
              f"{view['hojas']} hojas, {view['malas']} líneas fuera (peor {view['peor']:.1f} px, {view['ejemplo']})")
    return view


JS_PARAGRAPHS = "[...editor.children].filter((e) => !e.classList.contains('salto'))"


def check_calculation(page, res, url):
    print("\n== 1. El cálculo, el de referencia y el PDF de Chrome (A4, 15 mm) ==")
    for name, content in pc.texts().items():
        prepare_page(page, content)
        app = layout(page)
        ref_page = new_page(page)
        prepare_reference(ref_page, url, content, 210, 15)
        ref = ref_page.evaluate(pc.JS_PAGINAS, [NOMINAL_HEIGHT, False])
        ref_page.close()
        res.check(f"{name}: las mismas páginas que el script de referencia",
                  app["paginas"] == ref["paginas"], f"{len(app['paginas'])} y {len(ref['paginas'])}")
        page.evaluate("() => mostrarFurigana(false)")
        if has_pypdf():
            texts = pp.pdf_texts(pp.pdf_of(page, 210, 297, 15))
            page.evaluate("() => mostrarFurigana(true)")
            r = pc.compare(app, texts)
            res.check(f"{name}: las mismas páginas que el PDF de Chrome (con el modo página puesto)",
                      r["coincide"] and r["integro"], f"{r['paginas_calc']}/{r['paginas_pdf']}, desvío {r['desvio_max']}")
        else:
            page.evaluate("() => mostrarFurigana(true)")
            res.omit(f"{name}: las mismas páginas que el PDF de Chrome (pypdf no está)")
        view_ok(page, res, name)


def check_document(page, res):
    print("\n== 2. El documento no cambia ==")
    content = pc.texts()["con títulos"] + pc.texts()["con furigana"]
    prepare_page(page, content, page_mode=False)
    before = page.evaluate("""() => ({html: editor.innerHTML, doc: htmlDocumento(),
        caja: JSON.stringify(editor.getBoundingClientRect()),
        ultima: editor.lastElementChild.getBoundingClientRect().top})""")
    continuous_pdf = pp.pdf_texts(pp.pdf_of(page, 210, 297, 15)) if has_pypdf() else None
    page.evaluate("() => modoPagina(true)")
    in_page_mode = page.evaluate("() => ({html: editor.innerHTML, doc: htmlDocumento()})")
    res.check("con el modo página el HTML del editor y el que se guarda son los mismos",
              in_page_mode["html"] == before["html"] and in_page_mode["doc"] == before["doc"])
    res.check("el HTML guardado no lleva nada de las páginas",
              not any(x in in_page_mode["doc"] for x in ("hoja", "franja", "modo-pagina", "padding")))
    if continuous_pdf is None:
        res.omit("el PDF sale igual con el modo página que sin él (pypdf no está)")
    else:
        page_pdf = pp.pdf_texts(pp.pdf_of(page, 210, 297, 15))
        res.check("el PDF sale igual con el modo página que sin él (las reglas son solo de pantalla)",
                  page_pdf == continuous_pdf, f"{len(page_pdf)} y {len(continuous_pdf)} páginas")
    rule_count = page.evaluate("() => pruebas.paginas.reglas().length")
    res.check("hay reglas de franjas y relleno mientras se ve en modo página", rule_count > 0,
              f"{rule_count} reglas")
    page.evaluate("() => modoPagina(false)")
    after = page.evaluate("""() => ({html: editor.innerHTML,
        caja: JSON.stringify(editor.getBoundingClientRect()),
        ultima: editor.lastElementChild.getBoundingClientRect().top,
        reglas: pruebas.paginas.reglas().length, hojas: document.querySelectorAll('#hojas *').length,
        clase: document.documentElement.classList.contains('modo-pagina')})""")
    res.check("al volver al modo continuo todo está donde estaba (caja del editor y último párrafo)",
              after["caja"] == before["caja"] and abs(after["ultima"] - before["ultima"]) < 0.01)
    res.check("al volver al modo continuo no queda ninguna regla ni hoja",
              after["reglas"] == 0 and after["hojas"] == 0 and not after["clase"]
              and after["html"] == before["html"])


def check_shapes(page, res):
    from furiganar.document import DEFAULT_DATA

    print("\n== 3. Texto suelto, párrafos que cruzan varias hojas, furigana al 60 %, documento vacío ==")
    rng = random.Random(7)
    long_text = "".join(rng.choice(pc.SENTENCES) for _ in range(160))
    prepare_page(page, long_text + "<div>" + long_text + long_text + "</div><div>おわり</div>")
    current = layout(page)
    res.check("texto suelto y un párrafo de tres hojas: varias hojas", len(current["paginas"]) >= 4,
              f"{len(current['paginas'])} hojas")
    # The editor puts loose text in its own paragraph: page mode has no loose-text path (no #editor::before rule).
    first_rule = page.evaluate("""() => pruebas.paginas.reglas().some((s) =>
        s === '#editor > :nth-last-child(3)::before' || s === '#editor > :nth-child(1)::before')""")
    several_rules = page.evaluate("""() => [...document.getElementById('franjas').sheet.cssRules].some((r) =>
        (r.style.shapeOutside.match(/polygon/g) && r.style.shapeOutside.split(',').length >= 8))""")
    res.check("el texto suelto entra como párrafo y lleva su franja; el párrafo largo, dos franjas",
              html_doc(page).startswith("<div>") and first_rule and several_rules)
    view_ok(page, res, "texto suelto y párrafo de tres hojas")
    r = same_as_full(page)
    res.check("texto suelto: el cálculo con las reglas puestas es el mismo que desde cero", r["igual"], repr(r))

    data = dict(DEFAULT_DATA, furigana=60)
    content = pc.texts()["con furigana"]
    prepare_page(page, content, data=data)
    app = layout(page)
    ref_page = new_page(page)
    prepare_reference(ref_page, page.url, content, 210, 15, data=data)
    ref = ref_page.evaluate(pc.JS_PAGINAS, [NOMINAL_HEIGHT, False])
    ref_page.close()
    res.check("furigana al 60 %: las mismas páginas que el script de referencia",
              app["paginas"] == ref["paginas"], f"{len(app['paginas'])} y {len(ref['paginas'])}")
    view_ok(page, res, "furigana al 60 %")

    prepare_page(page, "")
    info = page.evaluate(
        "() => ({n: resultadoPaginas.p0.length, hojas: document.querySelectorAll('#hojas .hoja').length})")
    res.check("documento vacío: una hoja", info["n"] == 1 and info["hojas"] == 1, repr(info))


def cursor_on_page(page, page_index, at_end=False, offset=0):
    """Put the cursor at the start of the first line of the given sheet."""
    page.evaluate("""([k, final, dentro]) => {
        const c = resultadoPaginas; const l = c.lineas[c.paginas[k]];
        const d = Math.min(l.ini + dentro, l.nodo.length || 0);
        if (final) pruebas.ponerCursor(Math.max(0, pruebas.letraDeDom(l.nodo, d) - 1));
        else pruebas.cursorEnDom(l.nodo, d);
    }""", [page_index, at_end, offset])


def cursor_page(page):
    """Return the sheet where the cursor is visible (-1 if it falls outside the sheets)."""
    return page.evaluate("""() => {
        const s = getSelection(); const r = s.getRangeAt(0).cloneRange();
        const rects = r.getClientRects();
        let rect = rects.length ? rects[0] : null;  // un cursor vacío: la caja de su elemento
        if (!rect) {
            const n = s.focusNode, el = n.nodeType === Node.TEXT_NODE ? n.parentElement : n;
            rect = el.getBoundingClientRect();
        }
        const y = (rect.top + rect.bottom) / 2;
        const hojas = [...document.querySelectorAll('#hojas .hoja')].map((h) => h.getBoundingClientRect());
        return hojas.findIndex((h) => y >= h.top && y <= h.bottom);
    }""")


def check_typing(page, res, cdp):
    print("\n== 4. Escribir en modo página ==")
    content = pc.texts()["largo (informativo)"]
    prepare_page(page, content)
    current = layout(page)
    page_count = len(current["paginas"])

    kinds = page.evaluate("""() => { const c = resultadoPaginas;
        return c.paginas.map((k) => c.lineas[k].i === 0 ? 'p' : 'f'); }""")
    paragraph_page = next((k for k, t in enumerate(kinds) if k and t == "p"), None)
    band_page = next((k for k, t in enumerate(kinds) if k and t == "f"), None)
    res.check("el texto largo tiene hojas que empiezan con párrafo y dentro de un párrafo",
              paragraph_page is not None and band_page is not None, "".join(kinds))

    cursor_on_page(page, band_page)
    page.evaluate("() => { resultadoPaginas.marca = 1; }")
    page.keyboard.type("あ")
    still_pending = page.evaluate("() => resultadoPaginas.marca === 1 && pruebas.paginas.pendiente")
    wait_for_pause(page)
    recomputed = page.evaluate("() => resultadoPaginas.marca === undefined")
    res.check("al write no se recalcula enseguida; tras la pausa (~300 ms), sí", still_pending and recomputed)

    steps = [
        ("una letra al principio de la hoja que empieza dentro de un párrafo",
         lambda: (cursor_on_page(page, band_page), page.keyboard.type("い"))),
        ("una letra al principio de la hoja que empieza con un párrafo",
         lambda: (cursor_on_page(page, paragraph_page), page.keyboard.type("う"))),
        ("una línea más (40 letras) al final de la hoja anterior",
         lambda: (cursor_on_page(page, paragraph_page, at_end=True), page.keyboard.type("か" * 40))),
        ("Intro al final de una hoja",
         lambda: (cursor_on_page(page, band_page, at_end=True), page.keyboard.press("Enter"))),
        ("Intro y texto en la primera hoja",
         lambda: (cursor_on_page(page, 0), page.keyboard.press("Enter"), page.keyboard.type("はじめに"))),
        ("Retroceso al principio de la hoja que empieza con un párrafo (une párrafos)",
         lambda: (cursor_on_page(page, paragraph_page), page.keyboard.press("Backspace"))),
        ("pegar tres párrafos en medio",
         lambda: (cursor_on_page(page, 3), page.evaluate(PASTE_JS, '<div>一</div><div>二</div><div>三</div>'))),
        ("Ctrl+Z", lambda: page.keyboard.press("Control+z")),
        ("Ctrl+Z otra vez", lambda: page.keyboard.press("Control+z")),
        ("Ctrl+Y", lambda: page.keyboard.press("Control+y")),
        ("borrar media hoja seleccionada", lambda: (page.evaluate("""() => { const c = resultadoPaginas;
            const a = c.lineas[c.paginas[2] - 3], b = c.lineas[c.paginas[2] + 8];
            pruebas.elegir(pruebas.letraDeDom(a.nodo, a.ini), pruebas.letraDeDom(b.nodo, b.ini)); }"""),
            page.keyboard.press("Delete"))),
    ]
    for name, run in steps:
        run()
        wait_for_pause(page)
        r = same_as_full(page)
        view = page.evaluate(JS_VIEW)
        res.check(f"{name}: el cálculo por partes es igual que uno entero y todo cae en su hoja",
                  r["igual"] and view["malas"] == 0 and view["huecos"],
                  f"{r['despues']} hojas; {view['malas']} líneas fuera" + ("" if r["igual"] else f"; {r}"))

    cursor_on_page(page, band_page)
    page.evaluate("() => { resultadoPaginas.marca = 2; }")
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    page.wait_for_timeout(450)
    still_composing = page.evaluate("() => pruebas.componiendo && resultadoPaginas.marca === 2")
    cdp.send("Input.insertText", {"text": "漢字"})
    wait_for_pause(page)
    r = same_as_full(page)
    res.check("IME: mientras compone no se recalcula; al confirmar, sí, y bien",
              still_composing and r["igual"] and "漢字" in html_doc(page))
    view_ok(page, res, "tras write con el IME")

    k = page.evaluate("""() => { const c = resultadoPaginas;
        return c.paginas.findIndex((j, k) => k >= 3 && c.lineas[j].nodo && c.lineas[j].nodo.length > c.lineas[j].ini + 8); }""")
    cursor_on_page(page, k, offset=3)
    letter_top = """() => { const s = getSelection(); const r = document.createRange();
        r.setStart(s.focusNode, s.focusOffset); r.setEnd(s.focusNode, s.focusOffset + 1);
        return r.getBoundingClientRect().top; }"""
    letter = page.evaluate("() => pruebas.cursor()")
    cursor_on_page(page, 0)
    for _ in range(3):
        page.keyboard.type("前書き")
        page.keyboard.press("Enter")
    y_before, pending = page.evaluate(
        "(en) => { pruebas.ponerCursor(en + 9); "
        "getSelection().focusNode.parentElement.scrollIntoView({block: 'center'}); "
        "return [(" + letter_top + ")(), pruebas.paginas.pendiente]; }", letter)
    wait_for_pause(page)
    y_after = page.evaluate(letter_top)
    res.check("tras recalcular, la vista no salta (el cursor no se mueve en la pantalla)",
              pending and abs(y_after - y_before) < 2, f"{y_before:.1f} → {y_after:.1f} (pendiente al medir: {pending})")
    res.check(f"el texto largo sigue con unas {page_count} hojas",
              abs(len(layout(page)["paginas"]) - page_count) <= 2)


def check_cursor(page, res):
    print("\n== 5. Clic en el hueco, flechas, marcas y vertical ==")
    prepare_page(page, pc.texts()["largo (informativo)"])
    kinds = page.evaluate(
        "() => resultadoPaginas.paginas.map((k) => resultadoPaginas.lineas[k].i === 0 ? 'p' : 'f')")
    for kind, label in (("f", "dentro de un párrafo"), ("p", "con un párrafo")):
        k = next(k for k, t in enumerate(kinds) if k and t == kind)
        point = page.evaluate("""(k) => {
            const hs = [...document.querySelectorAll('#hojas .hoja')];
            const a = hs[k - 1].getBoundingClientRect(), b = hs[k].getBoundingClientRect();
            const y = (a.bottom + b.top) / 2;
            document.scrollingElement.scrollTop += y - innerHeight / 2;
            const e = editor.getBoundingClientRect();
            return [e.left + 200, innerHeight / 2];
        }""", k)
        page.mouse.click(*point)
        page_index = cursor_page(page)
        res.check(f"clic en el hueco antes de una hoja que empieza {label}: el cursor va a una de las dos hojas",
                  page_index in (k - 1, k) and page.evaluate("() => editor.contains(getSelection().focusNode)"),
                  f"hoja {page_index + 1}")
        before = html_doc(page)
        page.keyboard.type("ん")
        res.check(f"…y se escribe ahí (hoja que empieza {label})",
                  html_doc(page) != before and "ん" in html_doc(page))
        page.keyboard.press("Backspace")
        wait_for_pause(page)
        cursor_on_page(page, k, at_end=True)
        p1 = cursor_page(page)
        page.keyboard.press("ArrowDown")
        p2 = cursor_page(page)
        page.keyboard.press("ArrowUp")
        p3 = cursor_page(page)
        res.check(f"↓ y ↑ pasan de una hoja a la siguiente y vuelven (hoja que empieza {label})",
                  (p1, p2, p3) == (k - 1, k, k - 1), f"{p1 + 1} → {p2 + 1} → {p3 + 1}")
        cursor_on_page(page, k)
        page.keyboard.press("ArrowLeft")
        p4 = cursor_page(page)
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowRight")
        p5 = cursor_page(page)
        res.check(f"← al principio de la hoja vuelve a la anterior y → → regresa (hoja que empieza {label})",
                  (p4, p5) == (k - 1, k), f"{p4 + 1} → {p5 + 1}")

    page.evaluate("() => mostrarMarcas(true)")
    page.wait_for_timeout(50)
    marks = page.evaluate("""() => {
        const marcas = [...document.querySelectorAll('#marcas span')].map((s) => s.getBoundingClientRect());
        const fines = """ + JS_PARAGRAPHS + """.map((p) => pruebas.paginas.finDeLinea(p)).filter(Boolean);
        let mal = 0;
        fines.forEach((f, i) => { const s = marcas[i]; if (!s || Math.abs(s.top - f.rect.top) > 1 || Math.abs(s.left - (f.rect.right + 1)) > 1.5) mal++; });
        return {n: marcas.length, fines: fines.length, mal};
    }""")
    res.check("marcas de formato en modo página: cada ¶ junto a la última letra de su párrafo",
              marks["n"] == marks["fines"] and marks["mal"] == 0, repr(marks))
    page.evaluate("() => mostrarMarcas(false)")

    view = page.evaluate("""() => { aplicarVista(true);
        const r = {clase: document.documentElement.classList.contains('modo-pagina'), activo: infoPaginas().activo,
                   reglas: pruebas.paginas.reglas().length, hojas: document.querySelectorAll('#hojas .hoja').length,
                   info: infoPaginas()};
        aplicarVista(false);
        r.vuelve = infoPaginas().activo && document.querySelectorAll('#hojas .hoja').length > 1;
        return r; }""")
    res.check("en vertical se ve continuo (sin hojas ni reglas) y al volver a horizontal vuelve el modo página",
              not view["clase"] and not view["activo"] and view["reglas"] == 0 and view["hojas"] == 0
              and view["vuelve"], repr(view))
    view = page.evaluate(
        "() => { modoPagina(false); aplicarVista(true); const r = modoPagina(true); aplicarVista(false); return r; }")
    res.check("pedir el modo página en vertical no lo enciende (devuelve activo: false)",
              view["activo"] is False, repr(view))
    page.evaluate("() => modoPagina(false)")


def check_numbers(page, res):
    print("\n== 6. Números en la capa (los datos los pone el documento) ==")
    prepare_page(page, pc.texts()["con títulos"])
    count = page.evaluate("() => document.querySelectorAll('#numeros .numero').length")
    res.check("sin numeración no hay números", count == 0)
    cases = [
        ({"activa": True}, ["1", "2", "3"]),
        ({"activa": True, "formato": "ancho", "inicio": 9}, ["９", "１０", "１１"]),
        ({"activa": True, "formato": "kanji", "inicio": 9}, ["九", "十", "十一"]),
        ({"activa": True, "formato": "arabe", "inicio": 1, "primera": False, "prefijo": "- ", "sufijo": " -"},
         ["", "- 2 -", "- 3 -"]),
    ]
    for config, expected in cases:
        current = page.evaluate("""(n) => { configurarNumeracion(n);
            return [...document.querySelectorAll('#numeros .hoja')].slice(0, 3).map((h) => h.textContent); }""", config)
        res.check(f"numeración {config}: {' · '.join(e or '∅' for e in expected)}", current == expected, repr(current))
    kanji = page.evaluate("""() => [1, 10, 11, 20, 99, 100, 101, 110, 1000, 1234, 2005].map((v) => {
        configurarNumeracion({activa: true, formato: 'kanji', inicio: v, primera: true, prefijo: '', sufijo: '', total: false});
        return document.querySelector('#numeros .hoja').textContent; }).join(' ')""")
    res.check("números en kanji como japanese-informal", kanji == "一 十 十一 二十 九十九 百 百一 百十 千 千二百三十四 二千五", kanji)
    for position in ("abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha"):
        r = page.evaluate("""(p) => { configurarNumeracion({activa: true, posicion: p, formato: 'arabe', inicio: 1, primera: true, prefijo: '', sufijo: ''});
            const h = document.querySelector('#hojas .hoja').getBoundingClientRect();
            const n = document.querySelector('#numeros .numero'); const g = document.createRange(); g.selectNodeContents(n);
            const r = g.getBoundingClientRect(); const m = medidasHoja().margen;
            return {abajo: r.top > h.bottom - m, arriba: r.bottom < h.top + m,
                    x: (r.left + r.right) / 2 - h.left, ancho: h.width}; }""", position)
        vertical_ok = r["abajo"] if position.startswith("abajo") else r["arriba"]
        horizontal_ok = {"centro": abs(r["x"] - r["ancho"] / 2) < 3, "derecha": r["x"] > r["ancho"] * 0.8,
                         "izquierda": r["x"] < r["ancho"] * 0.2}[position.split("-")[1]]
        res.check(f"número en {position}", vertical_ok and horizontal_ok, repr(r))
    page.evaluate("() => configurarNumeracion({activa: false})")


def numbers_on_screen(page):
    return page.evaluate("() => [...document.querySelectorAll('#numeros .hoja')].map((h) => h.textContent)")


def check_numbering_from_data(page, res):
    from furiganar.document import normalize, number_text

    print("\n== 9. Numeración desde los datos del documento ==")
    prepare_page(page, pc.texts()["con títulos"])
    total = page.evaluate("() => resultadoPaginas.p0.length")
    cases = [
        {"activa": True},
        {"activa": True, "total": True},
        {"activa": True, "formato": "kanji", "inicio": 9, "total": True},
        {"activa": True, "formato": "ancho", "primera": False, "prefijo": "- ", "sufijo": " -"},
        {"activa": True, "posicion": "arriba-derecha", "inicio": 9999, "formato": "kanji"},
        {"activa": False, "total": True},
    ]
    for raw in cases:
        n = normalize({"numeracion": raw})["numeracion"]
        page.evaluate("(n) => configurarNumeracion(n)", n)
        expected = [number_text(n, k, total) for k in range(total)]
        current = numbers_on_screen(page)
        res.check(f"los datos {raw} numeran la pantalla como number_text de Python",
                  current == expected, f"{current[:3]} … de {len(current)}")
    page.evaluate("(n) => configurarNumeracion(n)", normalize({"numeracion": {"activa": True, "total": True}})["numeracion"])
    current = numbers_on_screen(page)
    res.check("el total es el número de hojas («1 / N»)",
              current[0] == f"1 / {total}" and current[-1] == f"{total} / {total}", f"{current[0]} … {current[-1]}")

    cursor_on_page(page, 2, offset=3)
    page.evaluate("() => { resultadoPaginas.marca = 'numeracion'; }")
    before = page.evaluate("""() => ({html: htmlDocumento(), cambios: pruebas.cambios, marca: resultadoPaginas.marca,
        p0: resultadoPaginas.p0.slice(), sel: pruebas.seleccion(),
        titulo: document.title})""")
    for raw in cases:
        page.evaluate("(n) => configurarNumeracion(n)", normalize({"numeracion": raw})["numeracion"])
    after = page.evaluate("""() => ({html: htmlDocumento(), cambios: pruebas.cambios, marca: resultadoPaginas.marca,
        p0: resultadoPaginas.p0.slice(), sel: pruebas.seleccion(),
        titulo: document.title, pendiente: pruebas.paginas.pendiente})""")
    res.check("cambiar la numeración no toca el texto", after["html"] == before["html"])
    res.check("cambiar la numeración no avisa de un cambio del texto (ni entra en Ctrl+Z)",
              after["cambios"] == before["cambios"] and after["titulo"] == before["titulo"])
    res.check("cambiar la numeración no recalcula las hojas ni mueve el cursor",
              after["marca"] == before["marca"] and after["p0"] == before["p0"] and after["sel"] == before["sel"]
              and not after["pendiente"], f"marca {before['marca']} → {after['marca']}")
    page.evaluate("(n) => configurarNumeracion(n)", normalize({"numeracion": {"activa": True, "total": True}})["numeracion"])
    cursor_on_page(page, 1)
    page.keyboard.press("Enter")
    for _ in range(25):
        page.keyboard.press("Enter")
    wait_for_pause(page)
    new_total = page.evaluate("() => resultadoPaginas.p0.length")
    current = numbers_on_screen(page)
    res.check("al añadir hojas escribiendo, los números y el total se rehacen",
              new_total > total and current == [f"{k + 1} / {new_total}" for k in range(new_total)],
              f"{total} → {new_total} hojas; {current[-1]}")
    page.evaluate("() => configurarNumeracion({activa: false, total: false})")


def check_numbers_in_pdf(page, res):
    from furiganar.document import NUMBER_FONT, NUMBER_SIZE_PX, normalize

    print("\n== 10. Números en el PDF: los mismos que en pantalla ==")
    if not has_pypdf():
        res.omit("los números del PDF son los de la pantalla (pypdf no está)")
        return
    cases = [
        ("con títulos", {"activa": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-derecha", "formato": "kanji", "inicio": 9, "total": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-izquierda", "formato": "ancho", "primera": False,
                         "prefijo": "- ", "sufijo": " -"}),
        ("con títulos", {"activa": True, "posicion": "arriba-centro", "formato": "kanji"}),
        ("con títulos", {"activa": True, "posicion": "arriba-derecha", "total": True, "prefijo": "p. "}),
        ("largo (informativo)", {"activa": True, "formato": "kanji", "inicio": 9, "primera": False,
                                 "prefijo": "- ", "sufijo": " -", "total": True}),
    ]
    for name, raw in cases:
        data = normalize({"numeracion": raw})
        prepare_page(page, pc.texts()[name], data)
        page.evaluate("(n) => configurarNumeracion(n)", data["numeracion"])
        screen = page.evaluate(JS_NUMEROS)
        page.evaluate("() => mostrarFurigana(false)")
        pdf = pc.pdf_numbers(pp.pdf_of(page, 210, 297, 15))
        page.evaluate("() => mostrarFurigana(true)")
        side = data["numeracion"]["posicion"].split("-")[0]
        compact_screen = [x["texto"].replace(" ", "") for x in screen]
        compact_pdf = [q[side].replace(" ", "") for q in pdf]
        sides = all(x["lado"] == side for x in screen if x["texto"])
        offsets = [q["x"][0] / 72 * 25.4 - x["x"] for x, q in zip(screen, pdf) if x["texto"] and q["x"]]
        offset = max(offsets, key=abs, default=0)
        res.check(f"{name} con {raw}: el PDF lleva en cada página el número de su hoja",
                  len(screen) == len(pdf) and compact_screen == compact_pdf and sides,
                  f"{len(screen)} hojas y {len(pdf)} páginas; {compact_pdf[:3]} … {compact_pdf[-1:]}")
        res.check(f"{name} con {raw}: en el mismo sitio (desvío < 1,5 mm)", abs(offset) < 1.5,
                  f"{offset:+.2f} mm")
    font = page.evaluate("""() => { const n = document.querySelector('#numeros .numero');
        const s = getComputedStyle(n); return [s.fontFamily, s.fontSize]; }""")
    same_font = font[0].replace(" ", "").replace('"', "") == NUMBER_FONT.replace(" ", "").replace('"', "")
    res.check("el número del PDF usa la letra y el tamaño del de la pantalla",
              same_font and font[1] == f"{NUMBER_SIZE_PX}px", repr(font))
    prepare_page(page, pc.texts()["con títulos"])
    page.evaluate("() => configurarNumeracion({activa: false})")
    pdf = pc.pdf_numbers(pp.pdf_of(page, 210, 297, 15))
    res.check("sin numeración el PDF no lleva números",
              all(not q["arriba"] and not q["abajo"] for q in pdf))


JS_LETTER_PAGE = """() => {
  const letra = pruebas.seleccion()[0];
  const w = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => n.parentElement.closest('rt') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  let acumulado = 0, n = null, o = 0;
  for (let t = w.nextNode(); t; t = w.nextNode()) {
    if (letra < acumulado + t.length) { n = t; o = letra - acumulado; break; }
    acumulado += t.length;
  }
  if (!n) return -1;
  const r = document.createRange(); r.setStart(n, o); r.setEnd(n, o + 1);
  const y = (r.getBoundingClientRect().top + r.getBoundingClientRect().bottom) / 2;
  const hojas = [...document.querySelectorAll('#hojas .hoja')].map((h) => h.getBoundingClientRect());
  return hojas.findIndex((h) => y >= h.top && y <= h.bottom);
}"""


def check_navigation(page, res, cdp):
    print("\n== 11. Navegar por páginas ==")
    prepare_page(page, pc.texts()["largo (informativo)"])
    html_before = html_doc(page)
    total = page.evaluate("() => resultadoPaginas.p0.length")
    bad = []
    for k in (0, 1, 7, total // 2, total - 1):
        cursor_on_page(page, k, offset=2)
        info = page.evaluate("() => infoPaginas()")
        if info["actual"] != k + 1 or page.evaluate(JS_LETTER_PAGE) != k:
            bad.append((k, info["actual"], page.evaluate(JS_LETTER_PAGE)))
    res.check("infoPaginas da la hoja del cursor (X de «Página X de Y») y el total",
              not bad and page.evaluate("() => infoPaginas().paginas") == total, repr(bad))
    cursor_on_page(page, 3, at_end=True)
    res.check("con el cursor al final de una hoja, X es esa hoja",
              page.evaluate("() => infoPaginas().actual") == 3)

    kinds = page.evaluate(
        "() => resultadoPaginas.paginas.map((k) => resultadoPaginas.lineas[k].i === 0 ? 'p' : 'f')")
    cases = [1, 2, kinds.index("p") + 1, kinds.index("f") + 1, total]
    bad = []
    for n in cases:
        r = page.evaluate("""(n) => { document.scrollingElement.scrollTop = 0; const h = irAPagina(n);
            const c = resultadoPaginas, l = c.lineas[c.paginas[h - 1]];
            const s = getSelection();
            const el = s.focusNode.nodeType === Node.TEXT_NODE ? s.focusNode.parentElement : s.focusNode;
            const hoja = document.querySelectorAll('#hojas .hoja')[h - 1].getBoundingClientRect();
            return {h, entre: pruebas.seleccion()[0] === pruebas.letraDeDom(l.nodo, l.ini) ? '' : 'otra letra',
                    ruby: !!el.closest('ruby'), colapsada: s.isCollapsed,
                    arriba: hoja.top, foco: document.activeElement === editor}; }""", n)
        ok = (r["h"] == n and r["entre"] == "" and not r["ruby"] and r["colapsada"] and r["foco"]
              and -1 <= r["arriba"] <= 40 and page.evaluate(JS_LETTER_PAGE) == n - 1
              and page.evaluate("() => infoPaginas().actual") == n)
        if not ok:
            bad.append((n, r))
    res.check("Ir a página pone el cursor al principio de la hoja pedida y la enseña arriba "
              "(hojas que empiezan con un párrafo y dentro de uno, la primera y la última)", not bad, repr(bad)[:300])
    clamped = page.evaluate(f"() => [irAPagina(0), irAPagina(-3), irAPagina({total + 50})]")
    res.check("un número fuera de 1…Y va a la primera o a la última hoja", clamped == [1, 1, total], repr(clamped))
    res.check("Ir a página no cambia el documento", html_doc(page) == html_before)

    prepare_page(page, "".join(f"<div><ruby>漢字<rt>かんじ</rt></ruby>{'あ' * (20 if i % 2 else 50)}</div>"
                               for i in range(80)))
    ruby_pages = page.evaluate("""() => { const c = resultadoPaginas;
        const dentro = (n) => !!(n.nodeType === Node.TEXT_NODE ? n.parentElement : n).closest('ruby');
        return c.paginas.map((k, i) => [i + 1, dentro(c.lineas[k].nodo)])
          .filter((x) => x[1] && x[0] > 1).map((x) => x[0]); }""")
    # Chromium puts the DOM caret at offset 0 of the ruby text, as with a click or Home there. What counts is that the
    # cursor is never in the reading and that what the IME writes stays out of the word.
    name = "en una hoja que empieza por una palabra con furigana, lo escrito con el IME queda delante del <ruby>"
    if ruby_pages:
        r = page.evaluate("""(n) => { const h = irAPagina(n); const s = getSelection();
            const el = s.focusNode.nodeType === Node.TEXT_NODE ? s.focusNode.parentElement : s.focusNode;
            return {h, rt: !!el.closest('rt')}; }""", ruby_pages[0])
        letter_page = page.evaluate(JS_LETTER_PAGE)
        cdp.send("Input.imeSetComposition", {"text": "い", "selectionStart": 1, "selectionEnd": 1})
        cdp.send("Input.insertText", {"text": "い"})
        page.wait_for_timeout(50)
        typed = html_doc(page)
        page.keyboard.press("Control+z")
        res.check(name, r["h"] == ruby_pages[0] and not r["rt"] and letter_page == ruby_pages[0] - 1
                  and "<div>い<ruby>" in typed and "<ruby>い" not in typed, f"hoja {ruby_pages[0]}: {r}")
    else:
        res.check(name, False, "ninguna hoja de «con furigana» empieza por una palabra con furigana")

    prepare_page(page, pc.texts()["largo (informativo)"])
    cursor_on_page(page, 2)
    page.keyboard.press("Enter")
    for _ in range(30):
        page.keyboard.press("Enter")
    r = page.evaluate("""() => { const antes = pruebas.paginas.pendiente; const h = irAPagina(10);
        return {antes, h, pendiente: pruebas.paginas.pendiente}; }""")
    full = same_as_full(page)
    res.check("con un cambio pendiente, recalcula antes de ir (y queda igual que un cálculo entero)",
              r["antes"] and r["h"] == 10 and not r["pendiente"] and full["igual"]
              and page.evaluate(JS_LETTER_PAGE) == 9,
              f"{r}, {full}")
    undo(page)
    wait_for_pause(page)

    cursor_on_page(page, 4, offset=1)
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    selection_before = page.evaluate("() => pruebas.seleccion()")
    r = page.evaluate("() => irAPagina(2)")
    selection_after = page.evaluate("() => pruebas.seleccion()")
    cdp.send("Input.insertText", {"text": "漢字"})
    wait_for_pause(page)
    res.check("mientras el IME compone, Ir a página no hace nada (devuelve 0)",
              r == 0 and selection_before == selection_after)

    page.evaluate("() => ponerZoomVista(1.3)")
    r = page.evaluate("""() => { const h = irAPagina(20);
        const hoja = document.querySelectorAll('#hojas .hoja')[19].getBoundingClientRect(); return {h, arriba: hoja.top}; }""")
    res.check("con zoom al 130 %, Ir a página va a la hoja y la enseña arriba",
              r["h"] == 20 and -1 <= r["arriba"] <= 40 and page.evaluate(JS_LETTER_PAGE) == 19
              and page.evaluate("() => infoPaginas().actual") == 20, repr(r))
    page.evaluate("() => ponerZoomVista(1)")

    page.evaluate("() => { document.title = ''; }")
    cursor_on_page(page, 1)
    for _ in range(30):
        page.keyboard.press("Enter")
    wait_for_pause(page)
    title = page.evaluate("() => document.title")
    res.check("al cambiar el número de hojas el editor avisa a Python («pag:»)", title.startswith("pag:"), title)
    page.evaluate("() => { document.title = ''; }")
    cursor_on_page(page, 5, offset=1)
    page.keyboard.type("あ")
    wait_for_pause(page)
    title = page.evaluate("() => document.title")
    res.check("si el número de hojas no cambia, no hay aviso «pag:»", not title.startswith("pag:"), title)
    page.evaluate("() => modoPagina(false)")
    res.check("fuera del modo página, infoPaginas no da hojas e Ir a página no hace nada",
              page.evaluate("() => [infoPaginas().activo, infoPaginas().actual, irAPagina(3)]") == [False, 0, 0])


def check_timings(page, res):
    print("\n== 7. Tiempos con más de 100 páginas ==")
    rng = random.Random(3)
    content = "".join(pc._length(rng) for _ in range(3))
    prepare_page(page, content, page_mode=False)
    entry = page.evaluate(
        "() => { const t0 = performance.now(); const r = modoPagina(true); return [performance.now() - t0, r.paginas]; }")
    print(f"        entrar en modo página: {entry[0]:.0f} ms con {entry[1]} hojas")
    res.check("más de 100 hojas", entry[1] > 100, f"{entry[1]}")
    res.check("entrar en modo página con más de 100 hojas tarda menos de 1 s", entry[0] < 1000, f"{entry[0]:.0f} ms")
    timings = {}
    cursor_on_page(page, entry[1] - 1)
    page.keyboard.type("あ")
    wait_for_pause(page)
    timings["una letra en la última hoja"] = layout(page)["ms"]
    cursor_on_page(page, 50)
    page.keyboard.type("あ")
    wait_for_pause(page)
    timings["una letra en la hoja 51"] = layout(page)["ms"]
    cursor_on_page(page, 50, at_end=True)
    page.keyboard.type("か" * 40)
    wait_for_pause(page)
    timings["una línea más en la hoja 50 (mueve las hojas de detrás)"] = layout(page)["ms"]
    cursor_on_page(page, 1)
    page.keyboard.press("Enter")
    wait_for_pause(page)
    timings["Intro en la hoja 2 (mueve todas las hojas)"] = layout(page)["ms"]
    for label, ms in timings.items():
        print(f"        recalcular tras {label}: {ms:.0f} ms")
    res.check("recalcular tras write sin cambiar de línea: menos de 300 ms",
              timings["una letra en la hoja 51"] < 300 and timings["una letra en la última hoja"] < 300)
    res.check("recalcular cuando se mueven todas las hojas de detrás: menos de 300 ms",
              max(timings.values()) < 300, f"{max(timings.values()):.0f} ms")

    def keystroke_ms():
        return page.evaluate("""() => { const t0 = performance.now();
            for (let i = 0; i < 40; i++) { document.execCommand('insertText', false, 'あ'); editor.getBoundingClientRect(); }
            return performance.now() - t0; }""")
    with_mode = []
    for _ in range(3):
        cursor_on_page(page, 50, offset=2)
        with_mode.append(keystroke_ms())
        wait_for_pause(page)
    cursor_on_page(page, 50, offset=2)
    page.evaluate("() => modoPagina(false)")
    without_mode = min(keystroke_ms() for _ in range(3))
    with_mode = min(with_mode)
    print(f"        40 letras seguidas: {with_mode:.0f} ms con el modo página, {without_mode:.0f} ms sin él")
    res.check("write en modo página: menos de 50 ms por tecla (40 letras con su maquetación)",
              with_mode < 2000, f"{with_mode / 40:.1f} ms por tecla ({without_mode / 40:.1f} sin el modo página)")


def check_zoom(page, res):
    print("\n== 8. Zoom en modo página (se amplía la vista; el texto no cambia) ==")
    prepare_page(page, pc.texts()["largo (informativo)"])
    base = layout(page)["paginas"]
    initial_html = html_doc(page)
    initial_pdf = pp.pdf_texts(pp.pdf_of(page, 210, 297, 15)) if has_pypdf() else None
    for zoom in (0.5, 0.9, 1.3, 2.0):
        applied = page.evaluate("(z) => ponerZoomVista(z)", zoom)
        page.evaluate("() => { pruebas.paginas.invalidarPaginas(); pruebas.paginas.paginar(); }")
        current = layout(page)
        view = page.evaluate(JS_VIEW)
        res.check(f"zoom {round(zoom * 100)} %: las mismas hojas que al 100 % y cada línea en su hoja",
                  applied == zoom and current["paginas"] == base and view["malas"] == 0 and view["huecos"],
                  f"{len(current['paginas'])} hojas, {view['malas']} fuera")
        box = page.evaluate("""() => { const h = document.querySelector('#hojas .hoja').getBoundingClientRect();
            const d = document.scrollingElement;
            return {ancho: h.width, alto: d.scrollHeight, ultima: [...document.querySelectorAll('#hojas .hoja')].pop()
                    .getBoundingClientRect().bottom + d.scrollTop}; }""")
        res.check(f"zoom {round(zoom * 100)} %: la hoja mide {round(zoom * 100)} % y el documento acaba tras la última hoja",
                  abs(box["ancho"] - 793.7 * zoom) < 1 and box["alto"] - box["ultima"] < 60 * max(zoom, 1),
                  f"hoja {box['ancho']:.0f} px; sobra {box['alto'] - box['ultima']:.0f} px abajo")
    page.evaluate("() => ponerZoomVista(1.3)")
    point = page.evaluate("""() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[2] + 3];
        const g = document.createRange(); g.setStart(l.nodo, l.ini + 5); g.setEnd(l.nodo, l.ini + 6);
        l.nodo.parentElement.scrollIntoView({block: 'center'});
        const r = g.getBoundingClientRect(); return [r.left + 2, (r.top + r.bottom) / 2, l.nodo.data[l.ini + 5]]; }""")
    page.mouse.click(point[0], point[1])
    page.keyboard.type("ゑ")
    res.check("zoom 130 %: un clic sobre una letra pone el cursor delante de ella y se escribe ahí",
              ("ゑ" + point[2]) in html_doc(page), point[2])
    page.keyboard.press("Backspace")
    page.evaluate("() => mostrarMarcas(true)")
    marks = page.evaluate("""() => { const marcas = [...document.querySelectorAll('#marcas span')].map((s) => s.getBoundingClientRect());
        const fines = """ + JS_PARAGRAPHS + """.map((p) => pruebas.paginas.finDeLinea(p)).filter(Boolean);
        let mal = 0; fines.forEach((f, i) => { const s = marcas[i]; if (!s || Math.abs(s.top - f.rect.top) > 1.5 ||
            Math.abs(s.left - f.rect.right) > 3) mal++; }); return {n: marcas.length, mal}; }""")
    res.check("zoom 130 %: cada ¶ junto a la última letra de su párrafo", marks["mal"] == 0, repr(marks))
    page.evaluate("() => mostrarMarcas(false)")
    wait_for_pause(page)
    if initial_pdf is None:
        res.omit("zoom 130 %: el documento no cambia y el PDF sale igual (pypdf no está)")
    else:
        res.check("zoom 130 %: el documento no cambia y el PDF sale igual (al 100 %)",
                  html_doc(page) == initial_html and pp.pdf_texts(pp.pdf_of(page, 210, 297, 15)) == initial_pdf)
    view = page.evaluate("() => { ponerZoomVista(1.3); modoPagina(false); const r = {z: zoomEfectivo(), clase: "
                         "document.documentElement.classList.contains('con-zoom')}; return r; }")
    res.check("al volver a continuo el zoom del editor se quita (lo vuelve a hacer Qt)",
              view["z"] == 1 and not view["clase"], repr(view))
    page.evaluate("() => { modoPagina(true); ponerZoomVista(1); modoPagina(false); }")


def main() -> int:
    url = url_editor()
    print(f"Editor: {url}")
    res = Results()
    with open_chrome(url) as page:
        print(f"Chrome {page.context.browser.version}")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.reload()
        cdp = page.context.new_cdp_session(page)
        check_calculation(page, res, url)
        check_document(page, res)
        check_shapes(page, res)
        check_typing(page, res, cdp)
        check_cursor(page, res)
        check_numbers(page, res)
        check_timings(page, res)
        check_zoom(page, res)
        check_numbering_from_data(page, res)
        check_numbers_in_pdf(page, res)
        check_navigation(page, res, cdp)
        res.check("ningún error de JavaScript", not errors, "; ".join(errors[:3]))
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
