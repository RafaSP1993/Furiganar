"""Modo página en el editor nuevo (6i.4): la prueba de la fase 6h pasada al editor nuevo en la 6i.4 T9, con los mismos
casos, en el mismo orden y con los mismos criterios.

Lo que se comprueba (tarea 2, modo página en pantalla):

1. El cálculo de la app da las mismas páginas que el script del estudio
   (`JS_PAGINAS` de `paginas_comun.py`) en los seis textos, y que el PDF de
   Chrome en A4 con 15 mm (en Chrome el alto nominal coincide en A4; en Qt lo
   comprueba `test_modo_pagina_qt.py`).
2. Lo que se ve: cada línea cae dentro de la caja de texto de su hoja, las
   hojas están separadas por el hueco, el texto suelto y los párrafos que
   cruzan varias hojas también.
3. El documento no cambia: el HTML es el mismo, al volver al modo continuo todo
   está donde estaba, y el PDF sale igual con el modo página que sin él.
4. Escribir: tras la pausa, el cálculo por partes (con la caché) da lo mismo que
   uno entero; con letras, Intro, Retroceso, pegar, Ctrl+Z, Ctrl+Y, el IME
   (simulado con CDP), en un párrafo que empieza hoja y en uno que la cruza.
   La pausa (no se recalcula en cada tecla ni mientras se compone).
5. Clic en el hueco, flechas entre hojas, marcas de formato, furigana al 60 %,
   vertical (vuelve a continuo y recuerda el modo).
6. Tiempos con un texto de más de 100 páginas.
7. Numeración desde los datos del documento (RF-41, tarea 3): los números de
   la pantalla son los de `document.texto_numero`, con el total; cambiarla no
   toca el texto, ni el reparto, ni el cursor, ni avisa de un cambio.
8. Números en el PDF (RF-41, tarea 4): con el @page de css_de_datos, cada
   página del PDF de Chrome lleva el mismo número que su hoja en pantalla, en
   el mismo sitio y con la misma letra (también en el texto de 44 páginas).
9. Navegar por páginas (RF-42, tarea 5): la hoja del cursor (infoPaginas),
   Ir a página (irAPagina) en hojas de cada tipo, con furigana al principio,
   con un cambio pendiente, con zoom y mientras el IME compone, y el aviso
   «pag:» a Python cuando cambia el número de hojas.

Carga el editor nuevo a pelo en Chrome (sin Qt). Lo de Qt (menú, botón,
QSettings, el PDF de printToPdf, el zoom) lo prueba `tests/test_modo_pagina_qt.py` en
el PC, con `JS_VISTA` de `paginas_comun.py` (Playwright se importa en `abrir_chrome`).

Uso:  python tests/chrome/prueba_modo_pagina.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import random
import sys

from comun import Resultados, abrir_chrome, deshacer, preparar, url_editor
from comun import html as html_doc

# isort: split
import estudio_modo_pagina as pp  # Chrome con Playwright: PDF y texto del PDF
import paginas_comun as pc  # textos, script del estudio y comparación (H-15)
from paginas_comun import JS_NUMEROS, JS_VISTA

ALTO_NOMINAL = (297 - 2 * 15) * 96 / 25.4



# Pega HTML como Ctrl+V (el plugin de pegado de ProseMirror lee el portapapeles del evento).
PEGAR_JS = """(html) => {
    const dt = new DataTransfer();
    dt.setData('text/html', html);
    document.getElementById('editor').dispatchEvent(
        new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
}"""

def pagina_nueva(page):
    """Otra página de Chrome (el navegador de la prueba) para la referencia del estudio."""
    return page.context.browser.new_page(viewport={"width": 1100, "height": 800})


def preparar_pagina(page, contenido, datos=None, modo=True):
    """El documento con los datos dados, y el modo página puesto."""
    from furiedit import conversion, pagina
    from furiedit.document import DATOS_POR_DEFECTO, css_de_datos

    page.evaluate(
        """() => {
            modoPagina(false);
            mostrarMarcas(false);
            aplicarVista(false);
        }"""
    )
    preparar(page, contenido, css_de_datos(datos or DATOS_POR_DEFECTO))
    page.evaluate(
        """([tablas, pag]) => {
            tablasBusqueda(tablas);
            configurarPagina(pag);
            document.scrollingElement.scrollTop = 0;
            editor.focus();
        }""",
        [conversion.tablas_busqueda(), pagina.para_editor()],
    )
    page.evaluate("() => document.fonts.ready")
    if modo:
        page.evaluate("() => modoPagina(true)")


def preparar_referencia(ref, url, contenido, ancho_mm, margen_mm, datos=None):
    """La página de referencia del estudio: el editor con el ancho útil de la hoja y sin hojas ni reglas."""
    from furiedit.document import DATOS_POR_DEFECTO, css_de_datos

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
        [contenido, css_de_datos(datos or DATOS_POR_DEFECTO), pc.css_modo_pagina(ancho_mm, margen_mm)],
    )
    ref.evaluate("() => document.fonts.ready")


def esperar(page):
    """Espera a que pase la pausa y se haya recalculado."""
    page.wait_for_timeout(420)
    page.wait_for_function("() => !pruebas.paginas.pendiente")


def calculo(page):
    """El último reparto, en la forma de JS_PAGINAS (para pc.comparar)."""
    return page.evaluate("""() => {
        const c = resultadoPaginas;
        return {paginas: c.paginas, p0: c.p0, ms: c.ms,
                lineas: c.lineas.map((l) => ({texto: l.texto, bloque: l.bloque}))};
    }""")


def igual_que_entero(page):
    """¿El reparto actual es el mismo que uno hecho desde cero?"""
    return page.evaluate("""() => {
        const a = resultadoPaginas;
        const pa = a.paginas.slice(), p0a = a.p0.slice();
        pruebas.paginas.invalidarPaginas(); const b = pruebas.paginas.paginar();
        const igual = pa.length === b.paginas.length && pa.every((x, i) => x === b.paginas[i]) &&
          p0a.every((x, i) => Math.abs(x - b.p0[i]) < 0.02);
        return {igual, antes: pa.length, despues: b.paginas.length,
                peor: Math.max(0, ...p0a.map((x, i) => Math.abs(x - (b.p0[i] ?? 1e9))))};
    }""")


def vista_bien(page, res, que):
    v = page.evaluate(JS_VISTA)
    res.anota(f"{que}: cada línea en la caja de su hoja, hojas separadas por el hueco",
              v["malas"] == 0 and v["huecos"] and v["hojas"] == v["calculadas"],
              f"{v['hojas']} hojas, {v['malas']} líneas fuera (peor {v['peor']:.1f} px, {v['ejemplo']})")
    return v


# Los párrafos de #editor que no son un salto de página (cada párrafo es un hijo de #editor).
JS_PARRAFOS = "[...editor.children].filter((e) => !e.classList.contains('salto'))"

# ---------------------------------------------------------------------------


def prueba_calculo(page, res, url):
    print("\n== 1. El cálculo, el del estudio y el PDF de Chrome (A4, 15 mm) ==")
    for nombre, contenido in pc.textos().items():
        preparar_pagina(page, contenido)
        app = calculo(page)
        ref_pagina = pagina_nueva(page)
        preparar_referencia(ref_pagina, url, contenido, 210, 15)
        ref = ref_pagina.evaluate(pc.JS_PAGINAS, [ALTO_NOMINAL, False])
        ref_pagina.close()
        res.anota(f"{nombre}: las mismas páginas que el script del estudio",
                  app["paginas"] == ref["paginas"], f"{len(app['paginas'])} y {len(ref['paginas'])}")
        page.evaluate("() => mostrarFurigana(false)")  # el PDF, sin lecturas: solo el texto base
        textos = pp.textos_de_pdf(pp.pdf_de(page, 210, 297, 15))
        page.evaluate("() => mostrarFurigana(true)")
        r = pc.comparar(app, textos)
        res.anota(f"{nombre}: las mismas páginas que el PDF de Chrome (con el modo página puesto)",
                  r["coincide"] and r["integro"], f"{r['paginas_calc']}/{r['paginas_pdf']}, desvío {r['desvio_max']}")
        vista_bien(page, res, nombre)


def prueba_documento(page, res):
    print("\n== 2. El documento no cambia ==")
    contenido = pc.textos()["con títulos"] + pc.textos()["con furigana"]
    preparar_pagina(page, contenido, modo=False)
    antes = page.evaluate("""() => ({html: editor.innerHTML, doc: htmlDocumento(),
        caja: JSON.stringify(editor.getBoundingClientRect()),
        ultima: editor.lastElementChild.getBoundingClientRect().top})""")
    pdf_continuo = pp.textos_de_pdf(pp.pdf_de(page, 210, 297, 15))
    page.evaluate("() => modoPagina(true)")
    en_pagina = page.evaluate("() => ({html: editor.innerHTML, doc: htmlDocumento()})")
    res.anota("con el modo página el HTML del editor y el que se guarda son los mismos",
              en_pagina["html"] == antes["html"] and en_pagina["doc"] == antes["doc"])
    res.anota("el HTML guardado no lleva nada de las páginas",
              not any(x in en_pagina["doc"] for x in ("hoja", "franja", "modo-pagina", "padding")))
    pdf_pagina = pp.textos_de_pdf(pp.pdf_de(page, 210, 297, 15))
    res.anota("el PDF sale igual con el modo página que sin él (las reglas son solo de pantalla)",
              pdf_pagina == pdf_continuo, f"{len(pdf_pagina)} y {len(pdf_continuo)} páginas")
    hay = page.evaluate("() => pruebas.paginas.reglas().length")
    res.anota("hay reglas de franjas y relleno mientras se ve en modo página", hay > 0, f"{hay} reglas")
    page.evaluate("() => modoPagina(false)")
    despues = page.evaluate("""() => ({html: editor.innerHTML,
        caja: JSON.stringify(editor.getBoundingClientRect()),
        ultima: editor.lastElementChild.getBoundingClientRect().top,
        reglas: pruebas.paginas.reglas().length, hojas: document.querySelectorAll('#hojas *').length,
        clase: document.documentElement.classList.contains('modo-pagina')})""")
    res.anota("al volver al modo continuo todo está donde estaba (caja del editor y último párrafo)",
              despues["caja"] == antes["caja"] and abs(despues["ultima"] - antes["ultima"]) < 0.01)
    res.anota("al volver al modo continuo no queda ninguna regla ni hoja",
              despues["reglas"] == 0 and despues["hojas"] == 0 and not despues["clase"]
              and despues["html"] == antes["html"])


def prueba_formas(page, res):
    from furiedit.document import DATOS_POR_DEFECTO

    print("\n== 3. Texto suelto, párrafos que cruzan varias hojas, furigana al 60 %, documento vacío ==")
    azar = random.Random(7)
    largo = "".join(azar.choice(pc.FRASES) for _ in range(160))
    # Texto suelto (la primera línea de un documento nuevo no lleva <div>) de
    # más de una hoja, y un párrafo de casi tres hojas.
    preparar_pagina(page, largo + "<div>" + largo + largo + "</div><div>おわり</div>")
    c = calculo(page)
    res.anota("texto suelto y un párrafo de tres hojas: varias hojas", len(c["paginas"]) >= 4, f"{len(c['paginas'])} hojas")
    # Las reglas generadas (<style id="franjas">): aquí hacen falta sus declaraciones, no solo el selector.
    raiz = page.evaluate("() => pruebas.paginas.reglas().some((s) => s === '#editor::before')")
    varias = page.evaluate("""() => [...document.getElementById('franjas').sheet.cssRules].some((r) =>
        (r.style.shapeOutside.match(/polygon/g) && r.style.shapeOutside.split(',').length >= 8))""")
    res.anota("el texto suelto lleva su franja en #editor::before; el párrafo largo, dos franjas", raiz and varias)
    vista_bien(page, res, "texto suelto y párrafo de tres hojas")
    r = igual_que_entero(page)
    res.anota("texto suelto: el cálculo con las reglas puestas es el mismo que desde cero", r["igual"], repr(r))

    datos = dict(DATOS_POR_DEFECTO, furigana=60)
    contenido = pc.textos()["con furigana"]
    preparar_pagina(page, contenido, datos=datos)
    app = calculo(page)
    ref_pagina = pagina_nueva(page)
    preparar_referencia(ref_pagina, page.url, contenido, 210, 15, datos=datos)
    ref = ref_pagina.evaluate(pc.JS_PAGINAS, [ALTO_NOMINAL, False])
    ref_pagina.close()
    res.anota("furigana al 60 %: las mismas páginas que el script del estudio",
              app["paginas"] == ref["paginas"], f"{len(app['paginas'])} y {len(ref['paginas'])}")
    vista_bien(page, res, "furigana al 60 %")

    preparar_pagina(page, "")
    v = page.evaluate("() => ({n: resultadoPaginas.p0.length, hojas: document.querySelectorAll('#hojas .hoja').length})")
    res.anota("documento vacío: una hoja", v["n"] == 1 and v["hojas"] == 1, repr(v))


def cursor_en_hoja(page, k, final=False, dentro=0):
    """Cursor al principio de la primera línea de la hoja k (dentro: tantas
    letras más allá); con final, delante de la última letra de la hoja k−1."""
    page.evaluate("""([k, final, dentro]) => {
        const c = resultadoPaginas; const l = c.lineas[c.paginas[k]];
        const d = Math.min(l.ini + dentro, l.nodo.length || 0);
        if (final) pruebas.ponerCursor(Math.max(0, pruebas.letraDeDom(l.nodo, d) - 1));
        else pruebas.cursorEnDom(l.nodo, d);
    }""", [k, final, dentro])


def hoja_del_cursor(page):
    """La hoja en la que se ve el cursor (-1 si cae fuera de las hojas)."""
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


def prueba_escribir(page, res, cdp):
    print("\n== 4. Escribir en modo página ==")
    contenido = pc.textos()["largo (informativo)"]
    preparar_pagina(page, contenido)
    c = calculo(page)
    hojas = len(c["paginas"])

    # Una hoja que empieza con un párrafo (relleno) y otra dentro de un párrafo (franja).
    tipos = page.evaluate("""() => { const c = resultadoPaginas;
        return c.paginas.map((k) => c.lineas[k].i === 0 ? 'p' : 'f'); }""")
    k_parrafo = next((k for k, t in enumerate(tipos) if k and t == "p"), None)
    k_franja = next((k for k, t in enumerate(tipos) if k and t == "f"), None)
    res.anota("el texto largo tiene hojas que empiezan con párrafo y dentro de un párrafo",
              k_parrafo is not None and k_franja is not None, "".join(tipos))

    # La pausa: justo después de escribir no se recalcula; tras la pausa, sí.
    cursor_en_hoja(page, k_franja)
    page.evaluate("() => { resultadoPaginas.marca = 1; }")
    page.keyboard.type("あ")
    sigue = page.evaluate("() => resultadoPaginas.marca === 1 && pruebas.paginas.pendiente")
    esperar(page)
    nuevo = page.evaluate("() => resultadoPaginas.marca === undefined")
    res.anota("al escribir no se recalcula enseguida; tras la pausa (~300 ms), sí", sigue and nuevo)

    pruebas = [
        ("una letra al principio de la hoja que empieza dentro de un párrafo", lambda: (cursor_en_hoja(page, k_franja), page.keyboard.type("い"))),
        ("una letra al principio de la hoja que empieza con un párrafo", lambda: (cursor_en_hoja(page, k_parrafo), page.keyboard.type("う"))),
        ("una línea más (40 letras) al final de la hoja anterior", lambda: (cursor_en_hoja(page, k_parrafo, final=True), page.keyboard.type("か" * 40))),
        ("Intro al final de una hoja", lambda: (cursor_en_hoja(page, k_franja, final=True), page.keyboard.press("Enter"))),
        ("Intro y texto en la primera hoja", lambda: (cursor_en_hoja(page, 0), page.keyboard.press("Enter"), page.keyboard.type("はじめに"))),
        ("Retroceso al principio de la hoja que empieza con un párrafo (une párrafos)", lambda: (cursor_en_hoja(page, k_parrafo), page.keyboard.press("Backspace"))),
        ("pegar tres párrafos en medio", lambda: (cursor_en_hoja(page, 3), page.evaluate(PEGAR_JS, '<div>一</div><div>二</div><div>三</div>'))),
        ("Ctrl+Z", lambda: page.keyboard.press("Control+z")),
        ("Ctrl+Z otra vez", lambda: page.keyboard.press("Control+z")),
        ("Ctrl+Y", lambda: page.keyboard.press("Control+y")),
        ("borrar media hoja seleccionada", lambda: (page.evaluate("""() => { const c = resultadoPaginas;
            const a = c.lineas[c.paginas[2] - 3], b = c.lineas[c.paginas[2] + 8];
            pruebas.elegir(pruebas.letraDeDom(a.nodo, a.ini), pruebas.letraDeDom(b.nodo, b.ini)); }"""),
            page.keyboard.press("Delete"))),
    ]
    for nombre, hacer in pruebas:
        hacer()
        esperar(page)
        r = igual_que_entero(page)
        v = page.evaluate(JS_VISTA)
        res.anota(f"{nombre}: el cálculo por partes es igual que uno entero y todo cae en su hoja",
                  r["igual"] and v["malas"] == 0 and v["huecos"],
                  f"{r['despues']} hojas; {v['malas']} líneas fuera" + ("" if r["igual"] else f"; {r}"))

    # IME: mientras compone no se recalcula; al confirmar, sí.
    cursor_en_hoja(page, k_franja)
    page.evaluate("() => { resultadoPaginas.marca = 2; }")
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    page.wait_for_timeout(450)
    quieto = page.evaluate("() => pruebas.componiendo && resultadoPaginas.marca === 2")
    cdp.send("Input.insertText", {"text": "漢字"})
    esperar(page)
    r = igual_que_entero(page)
    res.anota("IME: mientras compone no se recalcula; al confirmar, sí, y bien",
              quieto and r["igual"] and "漢字" in html_doc(page))
    vista_bien(page, res, "tras escribir con el IME")

    # La vista no salta: con el cursor a la vista, se añaden líneas al
    # principio del documento y, tras recalcular, el cursor sigue en el mismo
    # sitio de la pantalla. (En el editor nuevo no se escribe en el DOM: las tres
    # líneas se teclean al principio y el cursor vuelve a su letra, 9 más allá.)
    k = page.evaluate("""() => { const c = resultadoPaginas;
        return c.paginas.findIndex((j, k) => k >= 3 && c.lineas[j].nodo && c.lineas[j].nodo.length > c.lineas[j].ini + 8); }""")
    cursor_en_hoja(page, k, dentro=3)
    letra = """() => { const s = getSelection(); const r = document.createRange();
        r.setStart(s.focusNode, s.focusOffset); r.setEnd(s.focusNode, s.focusOffset + 1);
        return r.getBoundingClientRect().top; }"""
    en = page.evaluate("() => pruebas.cursor()")
    cursor_en_hoja(page, 0)
    for _ in range(3):
        page.keyboard.type("前書き")
        page.keyboard.press("Enter")
    y0, pendiente = page.evaluate(
        "(en) => { pruebas.ponerCursor(en + 9); "
        "getSelection().focusNode.parentElement.scrollIntoView({block: 'center'}); "
        "return [(" + letra + ")(), pruebas.paginas.pendiente]; }", en)
    esperar(page)
    y1 = page.evaluate(letra)
    # pendiente: y0 se mide antes del recálculo (si no, la comprobación no miraría nada).
    res.anota("tras recalcular, la vista no salta (el cursor no se mueve en la pantalla)",
              pendiente and abs(y1 - y0) < 2, f"{y0:.1f} → {y1:.1f} (pendiente al medir: {pendiente})")
    res.anota(f"el texto largo sigue con unas {hojas} hojas", abs(len(calculo(page)["paginas"]) - hojas) <= 2)


def prueba_cursor(page, res):
    print("\n== 5. Clic en el hueco, flechas, marcas y vertical ==")
    preparar_pagina(page, pc.textos()["largo (informativo)"])
    tipos = page.evaluate("() => resultadoPaginas.paginas.map((k) => resultadoPaginas.lineas[k].i === 0 ? 'p' : 'f')")
    for tipo, nombre in (("f", "dentro de un párrafo"), ("p", "con un párrafo")):
        k = next(k for k, t in enumerate(tipos) if k and t == tipo)
        # Clic en el hueco entre las hojas k−1 y k, a media altura.
        pos = page.evaluate("""(k) => {
            const hs = [...document.querySelectorAll('#hojas .hoja')];
            const a = hs[k - 1].getBoundingClientRect(), b = hs[k].getBoundingClientRect();
            const y = (a.bottom + b.top) / 2;
            document.scrollingElement.scrollTop += y - innerHeight / 2;
            const e = editor.getBoundingClientRect();
            return [e.left + 200, innerHeight / 2];
        }""", k)
        page.mouse.click(*pos)
        hoja = hoja_del_cursor(page)
        res.anota(f"clic en el hueco antes de una hoja que empieza {nombre}: el cursor va a una de las dos hojas",
                  hoja in (k - 1, k) and page.evaluate("() => editor.contains(getSelection().focusNode)"), f"hoja {hoja + 1}")
        antes = html_doc(page)
        page.keyboard.type("ん")
        res.anota(f"…y se escribe ahí (hoja que empieza {nombre})", html_doc(page) != antes and "ん" in html_doc(page))
        page.keyboard.press("Backspace")
        esperar(page)
        # Flechas: del final de la hoja k−1 a la hoja k y vuelta.
        cursor_en_hoja(page, k, final=True)
        h1 = hoja_del_cursor(page)
        page.keyboard.press("ArrowDown")
        h2 = hoja_del_cursor(page)
        page.keyboard.press("ArrowUp")
        h3 = hoja_del_cursor(page)
        res.anota(f"↓ y ↑ pasan de una hoja a la siguiente y vuelven (hoja que empieza {nombre})",
                  (h1, h2, h3) == (k - 1, k, k - 1), f"{h1 + 1} → {h2 + 1} → {h3 + 1}")
        # ← al principio de la hoja: a la anterior; → → (la primera deja el
        # cursor al final de la línea de arriba, como en modo continuo): vuelve.
        cursor_en_hoja(page, k)
        page.keyboard.press("ArrowLeft")
        h4 = hoja_del_cursor(page)
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowRight")
        h5 = hoja_del_cursor(page)
        res.anota(f"← al principio de la hoja vuelve a la anterior y → → regresa (hoja que empieza {nombre})",
                  (h4, h5) == (k - 1, k), f"{h4 + 1} → {h5 + 1}")

    # Marcas de formato: un ¶ por párrafo, junto a la última letra, también tras las franjas.
    page.evaluate("() => mostrarMarcas(true)")
    page.wait_for_timeout(50)
    m = page.evaluate("""() => {
        const marcas = [...document.querySelectorAll('#marcas span')].map((s) => s.getBoundingClientRect());
        const fines = """ + JS_PARRAFOS + """.map((p) => pruebas.paginas.finDeLinea(p)).filter(Boolean);
        let mal = 0;
        fines.forEach((f, i) => { const s = marcas[i]; if (!s || Math.abs(s.top - f.rect.top) > 1 || Math.abs(s.left - (f.rect.right + 1)) > 1.5) mal++; });
        return {n: marcas.length, fines: fines.length, mal};
    }""")
    res.anota("marcas de formato en modo página: cada ¶ junto a la última letra de su párrafo",
              m["n"] == m["fines"] and m["mal"] == 0, repr(m))
    page.evaluate("() => mostrarMarcas(false)")

    # Vertical: el modo página es solo horizontal; vuelve al pasar a horizontal.
    v = page.evaluate("""() => { aplicarVista(true);
        const r = {clase: document.documentElement.classList.contains('modo-pagina'), activo: infoPaginas().activo,
                   reglas: pruebas.paginas.reglas().length, hojas: document.querySelectorAll('#hojas .hoja').length,
                   info: infoPaginas()};
        aplicarVista(false);
        r.vuelve = infoPaginas().activo && document.querySelectorAll('#hojas .hoja').length > 1;
        return r; }""")
    res.anota("en vertical se ve continuo (sin hojas ni reglas) y al volver a horizontal vuelve el modo página",
              not v["clase"] and not v["activo"] and v["reglas"] == 0 and v["hojas"] == 0 and v["vuelve"], repr(v))
    v = page.evaluate("() => { modoPagina(false); aplicarVista(true); const r = modoPagina(true); aplicarVista(false); return r; }")
    res.anota("pedir el modo página en vertical no lo enciende (devuelve activo: false)", v["activo"] is False, repr(v))
    page.evaluate("() => modoPagina(false)")


def prueba_numeros(page, res):
    print("\n== 6. Números en la capa (los datos los pone la 6h.3) ==")
    preparar_pagina(page, pc.textos()["con títulos"])
    hay = page.evaluate("() => document.querySelectorAll('#hojas .numero').length")
    res.anota("sin numeración no hay números", hay == 0)
    casos = [
        ({"activa": True}, ["1", "2", "3"]),
        ({"activa": True, "formato": "ancho", "inicio": 9}, ["９", "１０", "１１"]),
        ({"activa": True, "formato": "kanji", "inicio": 9}, ["九", "十", "十一"]),
        ({"activa": True, "formato": "arabe", "inicio": 1, "primera": False, "prefijo": "- ", "sufijo": " -"},
         ["", "- 2 -", "- 3 -"]),
    ]
    for n, esperado in casos:
        r = page.evaluate("""(n) => { configurarNumeracion(n);
            return [...document.querySelectorAll('#hojas .hoja')].slice(0, 3).map((h) => h.textContent); }""", n)
        res.anota(f"numeración {n}: {' · '.join(e or '∅' for e in esperado)}", r == esperado, repr(r))
    # numeroKanji no está en window: se lee del número de la primera hoja con el formato en kanji y ese inicio.
    kanji = page.evaluate("""() => [1, 10, 11, 20, 99, 100, 101, 110, 1000, 1234, 2005].map((v) => {
        configurarNumeracion({activa: true, formato: 'kanji', inicio: v, primera: true, prefijo: '', sufijo: '', total: false});
        return document.querySelector('#hojas .hoja').textContent; }).join(' ')""")
    res.anota("números en kanji como japanese-informal", kanji == "一 十 十一 二十 九十九 百 百一 百十 千 千二百三十四 二千五", kanji)
    for posicion in ("abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha"):
        r = page.evaluate("""(p) => { configurarNumeracion({activa: true, posicion: p, formato: 'arabe', inicio: 1, primera: true, prefijo: '', sufijo: ''});
            const h = document.querySelector('#hojas .hoja').getBoundingClientRect();
            const n = document.querySelector('#hojas .numero'); const g = document.createRange(); g.selectNodeContents(n);
            const r = g.getBoundingClientRect(); const m = medidasHoja().margen;
            return {abajo: r.top > h.bottom - m, arriba: r.bottom < h.top + m,
                    x: (r.left + r.right) / 2 - h.left, ancho: h.width}; }""", posicion)
        vertical_ok = r["abajo"] if posicion.startswith("abajo") else r["arriba"]
        x_ok = {"centro": abs(r["x"] - r["ancho"] / 2) < 3, "derecha": r["x"] > r["ancho"] * 0.8,
                "izquierda": r["x"] < r["ancho"] * 0.2}[posicion.split("-")[1]]
        res.anota(f"número en {posicion}", vertical_ok and x_ok, repr(r))
    page.evaluate("() => configurarNumeracion({activa: false})")


def numeros_en_pantalla(page):
    return page.evaluate("() => [...document.querySelectorAll('#hojas .hoja')].map((h) => h.textContent)")


def prueba_numeracion_datos(page, res):
    from furiedit.document import normalizar, texto_numero

    print("\n== 9. Numeración desde los datos del documento (RF-41) ==")
    preparar_pagina(page, pc.textos()["con títulos"])
    total = page.evaluate("() => resultadoPaginas.p0.length")
    casos = [
        {"activa": True},
        {"activa": True, "total": True},
        {"activa": True, "formato": "kanji", "inicio": 9, "total": True},
        {"activa": True, "formato": "ancho", "primera": False, "prefijo": "- ", "sufijo": " -"},
        {"activa": True, "posicion": "arriba-derecha", "inicio": 9999, "formato": "kanji"},
        {"activa": False, "total": True},
    ]
    for crudo in casos:
        n = normalizar({"numeracion": crudo})["numeracion"]
        page.evaluate("(n) => configurarNumeracion(n)", n)
        esperado = [texto_numero(n, k, total) for k in range(total)]
        r = numeros_en_pantalla(page)
        res.anota(f"RF-41: los datos {crudo} numeran la pantalla como texto_numero de Python",
                  r == esperado, f"{r[:3]} … de {len(r)}")
    page.evaluate("(n) => configurarNumeracion(n)", normalizar({"numeracion": {"activa": True, "total": True}})["numeracion"])
    r = numeros_en_pantalla(page)
    res.anota("RF-41: el total es el número de hojas («1 / N»)",
              r[0] == f"1 / {total}" and r[-1] == f"{total} / {total}", f"{r[0]} … {r[-1]}")

    # Cambiar la numeración no toca nada más.
    cursor_en_hoja(page, 2, dentro=3)
    page.evaluate("() => { resultadoPaginas.marca = 'numeracion'; }")  # sigue ahí si no se recalcula
    antes = page.evaluate("""() => ({html: htmlDocumento(), cambios: pruebas.cambios, marca: resultadoPaginas.marca,
        p0: resultadoPaginas.p0.slice(), sel: pruebas.seleccion(),
        titulo: document.title})""")
    for crudo in casos:
        page.evaluate("(n) => configurarNumeracion(n)", normalizar({"numeracion": crudo})["numeracion"])
    despues = page.evaluate("""() => ({html: htmlDocumento(), cambios: pruebas.cambios, marca: resultadoPaginas.marca,
        p0: resultadoPaginas.p0.slice(), sel: pruebas.seleccion(),
        titulo: document.title, pendiente: pruebas.paginas.pendiente})""")
    res.anota("RF-41: cambiar la numeración no toca el texto", despues["html"] == antes["html"])
    res.anota("RF-41: cambiar la numeración no avisa de un cambio del texto (ni entra en Ctrl+Z)",
              despues["cambios"] == antes["cambios"] and despues["titulo"] == antes["titulo"])
    res.anota("RF-41: cambiar la numeración no recalcula las hojas ni mueve el cursor",
              despues["marca"] == antes["marca"] and despues["p0"] == antes["p0"] and despues["sel"] == antes["sel"]
              and not despues["pendiente"], f"marca {antes['marca']} → {despues['marca']}")
    # Escribir con numeración: los números siguen a las hojas.
    page.evaluate("(n) => configurarNumeracion(n)", normalizar({"numeracion": {"activa": True, "total": True}})["numeracion"])
    cursor_en_hoja(page, 1)
    page.keyboard.press("Enter")
    for _ in range(25):
        page.keyboard.press("Enter")
    esperar(page)
    total2 = page.evaluate("() => resultadoPaginas.p0.length")
    r = numeros_en_pantalla(page)
    res.anota("RF-41: al añadir hojas escribiendo, los números y el total se rehacen",
              total2 > total and r == [f"{k + 1} / {total2}" for k in range(total2)], f"{total} → {total2} hojas; {r[-1]}")
    page.evaluate("() => configurarNumeracion({activa: false, total: false})")


def prueba_numeros_pdf(page, res):
    from furiedit.document import FUENTE_NUMERO, TAMANO_NUMERO_PX, normalizar

    print("\n== 10. Números en el PDF: los mismos que en pantalla (RF-41) ==")
    casos = [
        ("con títulos", {"activa": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-derecha", "formato": "kanji", "inicio": 9, "total": True}),
        ("con títulos", {"activa": True, "posicion": "abajo-izquierda", "formato": "ancho", "primera": False,
                         "prefijo": "- ", "sufijo": " -"}),
        ("con títulos", {"activa": True, "posicion": "arriba-centro", "formato": "kanji"}),
        ("con títulos", {"activa": True, "posicion": "arriba-derecha", "total": True, "prefijo": "p. "}),
        ("largo (informativo)", {"activa": True, "formato": "kanji", "inicio": 9, "primera": False,
                                 "prefijo": "- ", "sufijo": " -", "total": True}),
    ]
    for nombre, crudo in casos:
        datos = normalizar({"numeracion": crudo})
        preparar_pagina(page, pc.textos()[nombre], datos)
        page.evaluate("(n) => configurarNumeracion(n)", datos["numeracion"])
        pantalla = page.evaluate(JS_NUMEROS)
        # Sin lecturas: el furigana de la primera línea de una hoja cae en la franja que lee numeros_de_pdf.
        page.evaluate("() => mostrarFurigana(false)")
        pdf = pc.numeros_de_pdf(pp.pdf_de(page, 210, 297, 15))
        page.evaluate("() => mostrarFurigana(true)")
        # Se lee la franja del lado de la posición elegida: pypdf da a veces una
        # coordenada falsa a un trozo de texto del cuerpo, y en la otra franja sobra.
        lado = datos["numeracion"]["posicion"].split("-")[0]
        sin_espacios = [x["texto"].replace(" ", "") for x in pantalla]
        en_pdf = [q[lado].replace(" ", "") for q in pdf]
        lados = all(x["lado"] == lado for x in pantalla if x["texto"])
        # Desvío con signo (PDF − pantalla, en mm). Cada motor redondea la geometría de la página al
        # imprimir y el número se mueve un poco, siempre lo mismo: en Chrome ±0,2 mm al centro y a la
        # izquierda y +0,5 mm a la derecha; en Qt, hasta 1,06 mm. Límite: 1,5 mm (media cifra).
        desvios = [q["x"][0] / 72 * 25.4 - x["x"] for x, q in zip(pantalla, pdf) if x["texto"] and q["x"]]
        desvio = max(desvios, key=abs, default=0)
        res.anota(f"RF-41: {nombre} con {crudo}: el PDF lleva en cada página el número de su hoja",
                  len(pantalla) == len(pdf) and sin_espacios == en_pdf and lados,
                  f"{len(pantalla)} hojas y {len(pdf)} páginas; {en_pdf[:3]} … {en_pdf[-1:]}")
        res.anota(f"RF-41: {nombre} con {crudo}: en el mismo sitio (desvío < 1,5 mm)", abs(desvio) < 1.5,
                  f"{desvio:+.2f} mm")
    fuente = page.evaluate("""() => { const n = document.querySelector('#hojas .numero');
        const s = getComputedStyle(n); return [s.fontFamily, s.fontSize]; }""")
    igual = fuente[0].replace(" ", "").replace('"', "") == FUENTE_NUMERO.replace(" ", "").replace('"', "")
    res.anota("RF-41: el número del PDF usa la letra y el tamaño del de la pantalla",
              igual and fuente[1] == f"{TAMANO_NUMERO_PX}px", repr(fuente))
    # Sin numeración, el PDF no lleva nada en los márgenes.
    preparar_pagina(page, pc.textos()["con títulos"])
    page.evaluate("() => configurarNumeracion({activa: false})")
    pdf = pc.numeros_de_pdf(pp.pdf_de(page, 210, 297, 15))
    res.anota("RF-41: sin numeración el PDF no lleva números", all(not q["arriba"] and not q["abajo"] for q in pdf))


# La hoja en la que cae la letra de detrás del cursor (el cursor se pinta delante
# de ella). hoja_del_cursor mide el rango vacío, que en una hoja que empieza a
# mitad de párrafo cae al final de la línea de antes. La letra se busca por su
# número (pruebas.seleccion) entre los textos de #editor que no son lecturas.
JS_HOJA_DE_LA_LETRA = """() => {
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


def prueba_navegar(page, res, cdp):
    print("\n== 11. Navegar por páginas (RF-42) ==")
    preparar_pagina(page, pc.textos()["largo (informativo)"])
    html_antes = html_doc(page)
    total = page.evaluate("() => resultadoPaginas.p0.length")
    malas = []
    for k in (0, 1, 7, total // 2, total - 1):
        cursor_en_hoja(page, k, dentro=2)
        info = page.evaluate("() => infoPaginas()")
        if info["actual"] != k + 1 or page.evaluate(JS_HOJA_DE_LA_LETRA) != k:
            malas.append((k, info["actual"], page.evaluate(JS_HOJA_DE_LA_LETRA)))
    res.anota("RF-42: infoPaginas da la hoja del cursor (X de «Página X de Y») y el total",
              not malas and page.evaluate("() => infoPaginas().paginas") == total, repr(malas))
    cursor_en_hoja(page, 3, final=True)  # última letra de la hoja 3: sigue en la 3
    res.anota("RF-42: con el cursor al final de una hoja, X es esa hoja",
              page.evaluate("() => infoPaginas().actual") == 3)

    tipos = page.evaluate("() => resultadoPaginas.paginas.map((k) => resultadoPaginas.lineas[k].i === 0 ? 'p' : 'f')")
    casos = [1, 2, tipos.index("p") + 1, tipos.index("f") + 1, total]
    malas = []
    for n in casos:
        r = page.evaluate("""(n) => { document.scrollingElement.scrollTop = 0; const h = irAPagina(n);
            const c = resultadoPaginas, l = c.lineas[c.paginas[h - 1]];
            const s = getSelection();
            const el = s.focusNode.nodeType === Node.TEXT_NODE ? s.focusNode.parentElement : s.focusNode;
            const hoja = document.querySelectorAll('#hojas .hoja')[h - 1].getBoundingClientRect();
            return {h, entre: pruebas.seleccion()[0] === pruebas.letraDeDom(l.nodo, l.ini) ? '' : 'otra letra',
                    ruby: !!el.closest('ruby'), colapsada: s.isCollapsed,
                    arriba: hoja.top, foco: document.activeElement === editor}; }""", n)
        bien = (r["h"] == n and r["entre"] == "" and not r["ruby"] and r["colapsada"] and r["foco"]
                and -1 <= r["arriba"] <= 40 and page.evaluate(JS_HOJA_DE_LA_LETRA) == n - 1
                and page.evaluate("() => infoPaginas().actual") == n)
        if not bien:
            malas.append((n, r))
    res.anota("RF-42: Ir a página pone el cursor al principio de la hoja pedida y la enseña arriba "
              "(hojas que empiezan con un párrafo y dentro de uno, la primera y la última)", not malas, repr(malas)[:300])
    fuera = page.evaluate(f"() => [irAPagina(0), irAPagina(-3), irAPagina({total + 50})]")
    res.anota("RF-42: un número fuera de 1…Y va a la primera o a la última hoja", fuera == [1, 1, total], repr(fuera))
    res.anota("RF-42: Ir a página no cambia el documento", html_doc(page) == html_antes)

    # Una hoja (no la primera) que empieza por una palabra con furigana: cada
    # párrafo empieza con una, y la mitad de los párrafos son de dos líneas.
    preparar_pagina(page, "".join(f"<div><ruby>漢字<rt>かんじ</rt></ruby>{'あ' * (20 if i % 2 else 50)}</div>"
                                  for i in range(80)))
    con_ruby = page.evaluate("""() => { const c = resultadoPaginas;
        const dentro = (n) => !!(n.nodeType === Node.TEXT_NODE ? n.parentElement : n).closest('ruby');
        return c.paginas.map((k, i) => [i + 1, dentro(c.lineas[k].nodo) || (c.lineas[k].nodo.data || '').startsWith('\\u200b')])
          .filter((x) => x[1] && x[0] > 1).map((x) => x[0]); }""")
    if con_ruby:
        r = page.evaluate("""(n) => { const h = irAPagina(n); const s = getSelection();
            const el = s.focusNode.nodeType === Node.TEXT_NODE ? s.focusNode.parentElement : s.focusNode;
            return {h, ruby: !!el.closest('ruby'), rt: !!el.closest('rt')}; }""",
                          con_ruby[0])
        res.anota("RF-42: en una hoja que empieza por una palabra con furigana, el cursor queda fuera del <ruby>",
                  r["h"] == con_ruby[0] and not r["ruby"] and not r["rt"]
                  and page.evaluate(JS_HOJA_DE_LA_LETRA) == con_ruby[0] - 1,
                  f"hoja {con_ruby[0]}: {r}")
    else:
        res.anota("RF-42: en una hoja que empieza por una palabra con furigana, el cursor queda fuera del <ruby>",
                  False, "ninguna hoja de «con furigana» empieza por una palabra con furigana")

    # Con un cambio pendiente: recalcula antes de ir.
    preparar_pagina(page, pc.textos()["largo (informativo)"])
    cursor_en_hoja(page, 2)
    page.keyboard.press("Enter")
    for _ in range(30):
        page.keyboard.press("Enter")
    r = page.evaluate("""() => { const antes = pruebas.paginas.pendiente; const h = irAPagina(10);
        return {antes, h, pendiente: pruebas.paginas.pendiente}; }""")
    entero = igual_que_entero(page)
    res.anota("RF-42: con un cambio pendiente, recalcula antes de ir (y queda igual que un cálculo entero)",
              r["antes"] and r["h"] == 10 and not r["pendiente"] and entero["igual"]
              and page.evaluate(JS_HOJA_DE_LA_LETRA) == 9,
              f"{r}, {entero}")
    deshacer(page)  # el editor nuevo lleva su propio historial: Ctrl+Z, no execCommand('undo')
    esperar(page)

    # Mientras el IME compone no hace nada (la composición, con CDP: el editor no deja poner `componiendo` a mano).
    cursor_en_hoja(page, 4, dentro=1)
    cdp.send("Input.imeSetComposition", {"text": "かんじ", "selectionStart": 3, "selectionEnd": 3})
    antes = page.evaluate("() => pruebas.seleccion()")
    r = page.evaluate("() => irAPagina(2)")
    despues = page.evaluate("() => pruebas.seleccion()")
    cdp.send("Input.insertText", {"text": "漢字"})
    esperar(page)
    res.anota("RF-42: mientras el IME compone, Ir a página no hace nada (devuelve 0)", r == 0 and antes == despues)

    # Con zoom (la vista ampliada con transform).
    page.evaluate("() => ponerZoomVista(1.3)")
    r = page.evaluate("""() => { const h = irAPagina(20);
        const hoja = document.querySelectorAll('#hojas .hoja')[19].getBoundingClientRect(); return {h, arriba: hoja.top}; }""")
    res.anota("RF-42: con zoom al 130 %, Ir a página va a la hoja y la enseña arriba",
              r["h"] == 20 and -1 <= r["arriba"] <= 40 and page.evaluate(JS_HOJA_DE_LA_LETRA) == 19
              and page.evaluate("() => infoPaginas().actual") == 20, repr(r))
    page.evaluate("() => ponerZoomVista(1)")

    # El aviso a Python cuando cambia el número de hojas.
    page.evaluate("() => { document.title = ''; }")
    cursor_en_hoja(page, 1)
    for _ in range(30):
        page.keyboard.press("Enter")
    esperar(page)
    titulo = page.evaluate("() => document.title")
    res.anota("RF-42: al cambiar el número de hojas el editor avisa a Python («pag:»)", titulo.startswith("pag:"), titulo)
    page.evaluate("() => { document.title = ''; }")
    cursor_en_hoja(page, 5, dentro=1)
    page.keyboard.type("あ")
    esperar(page)
    titulo = page.evaluate("() => document.title")
    res.anota("RF-42: si el número de hojas no cambia, no hay aviso «pag:»", not titulo.startswith("pag:"), titulo)
    page.evaluate("() => modoPagina(false)")
    res.anota("RF-42: fuera del modo página, infoPaginas no da hojas e Ir a página no hace nada",
              page.evaluate("() => [infoPaginas().activo, infoPaginas().actual, irAPagina(3)]") == [False, 0, 0])


def prueba_tiempos(page, res):
    print("\n== 7. Tiempos con más de 100 páginas ==")
    azar = random.Random(3)
    contenido = "".join(pc._largo(azar) for _ in range(3))
    preparar_pagina(page, contenido, modo=False)
    t = page.evaluate("() => { const t0 = performance.now(); const r = modoPagina(true); return [performance.now() - t0, r.paginas]; }")
    print(f"        entrar en modo página: {t[0]:.0f} ms con {t[1]} hojas")
    res.anota("más de 100 hojas", t[1] > 100, f"{t[1]}")
    res.anota("entrar en modo página con más de 100 hojas tarda menos de 1 s", t[0] < 1000, f"{t[0]:.0f} ms")
    tiempos = {}
    cursor_en_hoja(page, t[1] - 1)
    page.keyboard.type("あ")
    esperar(page)
    tiempos["una letra en la última hoja"] = calculo(page)["ms"]
    cursor_en_hoja(page, 50)
    page.keyboard.type("あ")
    esperar(page)
    tiempos["una letra en la hoja 51"] = calculo(page)["ms"]
    cursor_en_hoja(page, 50, final=True)
    page.keyboard.type("か" * 40)
    esperar(page)
    tiempos["una línea más en la hoja 50 (mueve las hojas de detrás)"] = calculo(page)["ms"]
    cursor_en_hoja(page, 1)
    page.keyboard.press("Enter")
    esperar(page)
    tiempos["Intro en la hoja 2 (mueve todas las hojas)"] = calculo(page)["ms"]
    for k, v in tiempos.items():
        print(f"        recalcular tras {k}: {v:.0f} ms")
    res.anota("RNF-02: recalcular tras escribir sin cambiar de línea: menos de 300 ms",
              tiempos["una letra en la hoja 51"] < 300 and tiempos["una letra en la última hoja"] < 300)
    res.anota("RNF-02: recalcular cuando se mueven todas las hojas de detrás: menos de 300 ms",
              max(tiempos.values()) < 300, f"{max(tiempos.values()):.0f} ms")

    # Lo que cuesta cada tecla: con el modo página, lo mismo que sin él (el
    # MutationObserver solo apunta; se recalcula en la pausa).
    def teclas():
        return page.evaluate("""() => { const t0 = performance.now();
            for (let i = 0; i < 40; i++) { document.execCommand('insertText', false, 'あ'); editor.getBoundingClientRect(); }
            return performance.now() - t0; }""")
    # Lo mejor de tres (la máquina hace otras cosas a la vez).
    con = []
    for _ in range(3):
        cursor_en_hoja(page, 50, dentro=2)
        con.append(teclas())
        esperar(page)
    cursor_en_hoja(page, 50, dentro=2)
    page.evaluate("() => modoPagina(false)")
    sin = min(teclas() for _ in range(3))
    con = min(con)
    print(f"        40 letras seguidas: {con:.0f} ms con el modo página, {sin:.0f} ms sin él")
    # Cada tecla cuesta algo más en modo página (Chromium tiene en cuenta los
    # flotantes de las franjas al maquetar la línea), pero muy por debajo de lo
    # que se nota. Límite de la spec (RNF-02): menos de 50 ms por tecla, con la maquetación incluida.
    res.anota("RNF-02: escribir en modo página: menos de 50 ms por tecla (40 letras con su maquetación)", con < 2000,
              f"{con / 40:.1f} ms por tecla ({sin / 40:.1f} sin el modo página)")


def prueba_zoom(page, res):
    print("\n== 8. Zoom en modo página (se amplía la vista; el texto no cambia) ==")
    preparar_pagina(page, pc.textos()["largo (informativo)"])
    base = calculo(page)["paginas"]
    html0 = html_doc(page)
    pdf0 = pp.textos_de_pdf(pp.pdf_de(page, 210, 297, 15))
    for z in (0.5, 0.9, 1.3, 2.0):
        r = page.evaluate("(z) => ponerZoomVista(z)", z)
        page.evaluate("() => { pruebas.paginas.invalidarPaginas(); pruebas.paginas.paginar(); }")  # desde cero, con el zoom puesto
        c = calculo(page)
        v = page.evaluate(JS_VISTA)
        res.anota(f"zoom {round(z * 100)} %: las mismas hojas que al 100 % y cada línea en su hoja",
                  r == z and c["paginas"] == base and v["malas"] == 0 and v["huecos"],
                  f"{len(c['paginas'])} hojas, {v['malas']} fuera")
        caja = page.evaluate("""() => { const h = document.querySelector('#hojas .hoja').getBoundingClientRect();
            const d = document.scrollingElement;
            return {ancho: h.width, alto: d.scrollHeight, ultima: [...document.querySelectorAll('#hojas .hoja')].pop()
                    .getBoundingClientRect().bottom + d.scrollTop}; }""")
        res.anota(f"zoom {round(z * 100)} %: la hoja mide {round(z * 100)} % y el documento acaba tras la última hoja",
                  abs(caja["ancho"] - 793.7 * z) < 1 and caja["alto"] - caja["ultima"] < 60 * max(z, 1),
                  f"hoja {caja['ancho']:.0f} px; sobra {caja['alto'] - caja['ultima']:.0f} px abajo")
    # Con zoom: clic sobre una letra, escribir, marcas y el PDF (sin zoom).
    page.evaluate("() => ponerZoomVista(1.3)")
    pos = page.evaluate("""() => { const c = resultadoPaginas; const l = c.lineas[c.paginas[2] + 3];
        const g = document.createRange(); g.setStart(l.nodo, l.ini + 5); g.setEnd(l.nodo, l.ini + 6);
        l.nodo.parentElement.scrollIntoView({block: 'center'});
        const r = g.getBoundingClientRect(); return [r.left + 2, (r.top + r.bottom) / 2, l.nodo.data[l.ini + 5]]; }""")
    page.mouse.click(pos[0], pos[1])
    page.keyboard.type("ゑ")
    res.anota("zoom 130 %: un clic sobre una letra pone el cursor delante de ella y se escribe ahí",
              ("ゑ" + pos[2]) in html_doc(page), pos[2])
    page.keyboard.press("Backspace")
    page.evaluate("() => mostrarMarcas(true)")
    m = page.evaluate("""() => { const marcas = [...document.querySelectorAll('#marcas span')].map((s) => s.getBoundingClientRect());
        const fines = """ + JS_PARRAFOS + """.map((p) => pruebas.paginas.finDeLinea(p)).filter(Boolean);
        let mal = 0; fines.forEach((f, i) => { const s = marcas[i]; if (!s || Math.abs(s.top - f.rect.top) > 1.5 ||
            Math.abs(s.left - f.rect.right) > 3) mal++; }); return {n: marcas.length, mal}; }""")
    res.anota("zoom 130 %: cada ¶ junto a la última letra de su párrafo", m["mal"] == 0, repr(m))
    page.evaluate("() => mostrarMarcas(false)")
    esperar(page)
    res.anota("zoom 130 %: el documento no cambia y el PDF sale igual (al 100 %)",
              html_doc(page) == html0 and pp.textos_de_pdf(pp.pdf_de(page, 210, 297, 15)) == pdf0)
    v = page.evaluate("() => { ponerZoomVista(1.3); modoPagina(false); const r = {z: zoomEfectivo(), clase: "
                      "document.documentElement.classList.contains('con-zoom')}; return r; }")
    res.anota("al volver a continuo el zoom del editor se quita (lo vuelve a hacer Qt)", v["z"] == 1 and not v["clase"], repr(v))
    page.evaluate("() => { modoPagina(true); ponerZoomVista(1); modoPagina(false); }")


def main() -> int:
    url = url_editor()
    print(f"Editor: {url}")
    res = Resultados()
    with abrir_chrome(url) as page:
        print(f"Chrome {page.context.browser.version}")
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.reload()  # abrir_chrome ya cargó el editor: se recarga para ver también los errores de arranque
        cdp = page.context.new_cdp_session(page)
        prueba_calculo(page, res, url)
        prueba_documento(page, res)
        prueba_formas(page, res)
        prueba_escribir(page, res, cdp)
        prueba_cursor(page, res)
        prueba_numeros(page, res)
        prueba_tiempos(page, res)
        prueba_zoom(page, res)
        prueba_numeracion_datos(page, res)
        prueba_numeros_pdf(page, res)
        prueba_navegar(page, res, cdp)
        res.anota("ningún error de JavaScript", not errores, "; ".join(errores[:3]))
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
