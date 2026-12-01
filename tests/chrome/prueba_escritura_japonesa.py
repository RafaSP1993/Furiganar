"""Herramientas de escritura en japonés, en el editor nuevo (6i.4, T10): la prueba de la fase 6f pasada del editor
viejo al nuevo, con los mismos casos y los mismos criterios.

Tipo de carácter (con conversion.py de verdad), 縦中横, 禁則処理 (horizontal, vertical, impresión y PDF), estadísticas,
búsqueda que ignora el ancho o el tipo de kana (con las tablas de conversion.py) y símbolos del menú Insertar. Todo
lo que cambia el documento se prueba con varios párrafos, con estilo y sin él, con una palabra con furigana al
principio de un párrafo y dentro de texto con formato, y con un solo Ctrl+Z. El HTML que se mira es el que se guarda
(htmlDocumento).

Carga el editor nuevo a pelo en Chrome (sin Qt). Lo de Qt (menús, diálogos) lo prueba `tests/prueba_6f_qt.py` en el PC.

Uso:  python tests/chrome/prueba_escritura_japonesa.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import subprocess
import sys
import tempfile

from comun import Resultados, abrir_chrome, cursor, deshacer, elegir, html, visible
from comun import preparar as preparar_base

R = "<ruby>今日<rt>きょう</rt></ruby>"


def preparar(page, contenido, vertical=False):
    """Un documento nuevo, como lo abre Python, con las tablas de búsqueda y la vista (horizontal o vertical)."""
    from furiedit import conversion

    preparar_base(page, contenido)
    page.evaluate(
        """([tablas, vertical]) => {
            tablasBusqueda(tablas);
            aplicarVista(vertical);
            editor.focus();
        }""",
        [conversion.tablas_busqueda(), vertical],
    )


def seleccionado(page):
    info = page.evaluate("() => textoSeleccion()")
    return info["texto"] if info else ""


def convertir(page, tipo):
    """Lo mismo que hace la app: el editor da los trozos y Python los convierte."""
    from furiedit import conversion

    info = page.evaluate("() => textosParaConvertir()")
    if not info:
        return None, None
    nuevos = [conversion.convertir(t, tipo) for t in info["textos"]]
    return page.evaluate("(n) => aplicarConversion(n)", nuevos), info


def parrafos(page):
    return page.evaluate("() => editor.querySelectorAll(':scope > div').length")


# ---------- 禁則処理 ----------

# Un párrafo largo con muchas kana pequeñas y ー: con line-break normal
# alguna cae a principio de línea; con strict, ninguna.
TEXTO_KINSOKU = "".join(
    f"{'あ' * (i % 7)}きっぷとコーヒーをちょっとだけ" for i in range(40)
)
PROHIBIDAS = "ーっゃゅょぁぃぅぇぉッャュョァィゥェォ、。」』）"
JS_INICIOS = """() => {
    // Primer carácter de cada línea del primer párrafo (por la posición de
    // cada letra: en vertical, la columna; en horizontal, la fila). Los nodos
    // de texto son los del párrafo, sin los de las lecturas (<rt>).
    const p = editor.querySelector('div');
    const vertical = getComputedStyle(p).writingMode.startsWith('vertical');
    const out = [];
    let linea = null;
    const it = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) {
        if (n.parentElement.closest('rt')) continue;
        for (let k = 0; k < n.length; k++) {
            const r = document.createRange();
            r.setStart(n, k); r.setEnd(n, k + 1);
            const b = r.getClientRects()[0];
            if (!b) continue;
            const pos = vertical ? Math.round(b.right) : Math.round(b.top);
            if (linea === null || Math.abs(pos - linea) > 4) { out.push(n.data[k]); linea = pos; }
        }
    }
    return out;
}"""

# line-break: normal solo para la comparación. No se escribe en #editor (ProseMirror lo lee como edición): va una
# hoja de estilos suelta en el <head>, que gana con !important, y se quita después.
JS_LINE_BREAK_NORMAL = """() => {
    const s = document.createElement('style');
    s.id = 'prueba-line-break';
    s.textContent = '#editor, #editor * { line-break: normal !important; }';
    document.head.appendChild(s);
}"""
JS_LINE_BREAK_STRICT = "() => { const s = document.getElementById('prueba-line-break'); if (s) s.remove(); }"


def inicios_prohibidos(page):
    inicios = page.evaluate(JS_INICIOS)
    return [c for c in inicios[1:] if c in PROHIBIDAS], len(inicios)


def prueba_kinsoku(page, res):
    print("\n== 3. 禁則処理 (line-break: strict) ==")
    res.anota("el editor usa line-break: strict",
              page.evaluate("() => getComputedStyle(editor).lineBreak") == "strict")
    for vertical, nombre in ((False, "horizontal"), (True, "vertical")):
        for medio in (None, "print"):
            preparar(page, f"<div>{TEXTO_KINSOKU}</div>", vertical)
            page.emulate_media(media=medio)
            malos, lineas = inicios_prohibidos(page)
            page.evaluate(JS_LINE_BREAK_NORMAL)
            malos_normal, _ = inicios_prohibidos(page)
            page.evaluate(JS_LINE_BREAK_STRICT)
            page.emulate_media(media=None)
            donde = f"{nombre}{', al imprimir' if medio else ''}"
            res.anota(f"{donde}: ninguna línea empieza por kana pequeña, ー o puntuación ({lineas} líneas)",
                      not malos and lineas > 5, repr(malos))
            res.anota(f"{donde}: sin strict sí pasaría (la prueba mide algo)", len(malos_normal) > 0,
                      repr(malos_normal[:6]))
    # El PDF de verdad: el texto de cada línea sale con pdftotext.
    for vertical, nombre in ((False, "horizontal"), (True, "vertical")):
        preparar(page, f"<div>{TEXTO_KINSOKU}</div>", vertical)
        page.evaluate("() => editor.blur()")
        lineas = lineas_pdf(page)
        if lineas is None:
            res.anota(f"PDF {nombre}: pdftotext no está; se mira solo la impresión", True)
            continue
        if vertical:
            # pdftotext no sabe leer en vertical: se comprueba que el PDF sale y
            # tiene el texto (la posición de las líneas ya la mira la impresión).
            res.anota("PDF vertical: se genera y lleva el texto", sum(len(x) for x in lineas) > 300,
                      f"{sum(len(x) for x in lineas)} caracteres")
            continue
        malos = [x[0] for x in lineas[1:] if x and x[0] in PROHIBIDAS]
        res.anota(f"PDF {nombre}: ninguna línea empieza por kana pequeña, ー o puntuación ({len(lineas)} líneas)",
                  not malos and len(lineas) > 5, repr(malos))


def lineas_pdf(page):
    from playwright.sync_api import Error

    try:
        pdf = page.pdf(format="A4", margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    except Error:
        return None
    with tempfile.TemporaryDirectory() as d:
        ruta = pathlib.Path(d) / "k.pdf"
        ruta.write_bytes(pdf)
        try:
            texto = subprocess.run(["pdftotext", "-layout", str(ruta), "-"], capture_output=True,
                                   text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
    return [x.strip() for x in texto.splitlines() if x.strip()]


def main() -> int:
    from furiedit import conversion, export

    res = Resultados()
    with abrir_chrome() as page:
        print("== 1. Tipo de carácter ==")
        doc = "<div>ひらがなとカタカナ</div>"
        preparar(page, doc)
        elegir(page, 0, 9)
        r, _ = convertir(page, "katakana")
        res.anota("ひらがな → カタカナ", r == "ok" and html(page) == "<div>ヒラガナトカタカナ</div>", html(page))
        deshacer(page)
        res.anota("un Ctrl+Z lo deshace entero", html(page) == doc, html(page))

        doc = (f'<div class="e-titulo1">{R}のﾃｽﾄ</div>'
               f'<div>ｶﾞｲｺｸｺﾞと<b>ﾊﾟﾝ</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
               '<div>ABC 123</div>')
        preparar(page, doc)
        total = page.evaluate("() => pruebas.letras()")
        elegir(page, 0, total)
        r, info = convertir(page, "completo")
        h = html(page)
        res.anota("半角 → 全角 en tres párrafos (título que empieza con furigana, negrita, palabra con furigana)",
                  r == "ok" and h == (f'<div class="e-titulo1">{R}のテスト</div>'
                                      f'<div>ガイコクゴと<b>パン</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
                                      '<div>ＡＢＣ　１２３</div>'), h)
        res.anota("las palabras con furigana se saltan y se cuentan (2)", info["rubies"] == 2, repr(info))
        res.anota("sigue habiendo tres párrafos y el título conserva su estilo",
                  parrafos(page) == 3 and 'class="e-titulo1"' in h)
        res.anota("la selección vuelve con el largo nuevo (ｶﾞ → ガ)",
                  seleccionado(page) == "今日のテストガイコクゴとパンと仮名ＡＢＣ　１２３", seleccionado(page))
        deshacer(page)
        res.anota("un Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        preparar(page, doc)
        elegir(page, 0, total)
        convertir(page, "completo")
        total = page.evaluate("() => pruebas.letras()")
        elegir(page, 0, total)
        r, _ = convertir(page, "medio")
        res.anota("y 全角 → 半角 lo devuelve (la ー de テスト no estaba)", r == "ok" and html(page) == doc, html(page))

        preparar(page, "<div>あいうえお</div>")
        elegir(page, 1, 3)
        convertir(page, "katakana")
        res.anota("solo se convierte lo seleccionado", visible(page) == "あイウえお", visible(page))

        preparar(page, f"<div>{R}</div>")
        elegir(page, 0, 2)
        r, info = convertir(page, "katakana")
        res.anota("si solo hay palabras con furigana no cambia nada (y se avisa de cuántas)",
                  r == "sin-cambio" and info["rubies"] == 1 and html(page) == f"<div>{R}</div>", f"{r} {info}")

        preparar(page, "<div>かな</div>")
        elegir(page, 0, 2)
        info = page.evaluate("() => textosParaConvertir()")
        # El texto cambia entre los dos pasos: se teclea una «x» al final (antes se añadía al DOM a mano).
        cursor(page, 2)
        page.keyboard.insert_text("x")
        page.wait_for_timeout(80)
        r = page.evaluate("(n) => aplicarConversion(n)", [conversion.convertir(t, "katakana") for t in info["textos"]])
        res.anota("si el texto cambia entre los dos pasos, no se toca", r == "cambiado" and visible(page) == "かなx",
                  f"{r} {visible(page)}")

        print("\n== 2. Cifras en horizontal (縦中横) ==")
        doc = f'<div class="e-titulo1">{R}の12</div><div>平成<b>34</b>年</div>'
        preparar(page, doc, vertical=True)
        elegir(page, 3, 5)
        r = page.evaluate("() => cifrasEnHorizontal()")
        h = html(page)
        res.anota("pone las cifras en <span class=\"tcy\"> (título que empieza con furigana)",
                  r == "ok" and h == f'<div class="e-titulo1">{R}の<span class="tcy">12</span></div><div>平成<b>34</b>年</div>',
                  h)
        res.anota("la barra lo ve", page.evaluate("() => formatoSeleccion().tcy") is True)
        # Alto de las cifras en la columna, en em de su letra (el título es más grande).
        js_alto = ("() => { const s = editor.querySelector('.tcy');"
                   " return s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).fontSize); }")
        alto = page.evaluate(js_alto)
        res.anota("en vertical las dos cifras ocupan una casilla (alto = 1 em; sin 縦中横, 2)",
                  abs(alto - 1) < 0.1, f"{alto:.2f} em")
        page.emulate_media(media="print")
        alto_impr = page.evaluate(js_alto)
        page.emulate_media(media=None)
        res.anota("y al imprimir también", abs(alto_impr - 1) < 0.1, f"{alto_impr:.2f} em")
        deshacer(page)
        res.anota("un Ctrl+Z lo quita", html(page) == doc, html(page))
        elegir(page, 7, 9)  # 今日の12 = 0..4; 平成 = 5, 6; 34 = 7, 8
        page.evaluate("() => cifrasEnHorizontal()")
        res.anota("dentro de negrita", '<b><span class="tcy">34</span></b>' in html(page)
                  or '<span class="tcy"><b>34</b></span>' in html(page), html(page))
        page.evaluate("() => cifrasEnHorizontal()")
        res.anota("otra vez lo quita", "tcy" not in html(page), html(page))
        preparar(page, "<div>平成12345年</div>")
        elegir(page, 0, 2)
        res.anota("no son cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras"
                  and "tcy" not in html(page))
        elegir(page, 2, 7)
        res.anota("cinco cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras")
        elegir(page, 2, 6)
        page.evaluate("() => cifrasEnHorizontal()")
        res.anota("cuatro cifras sí", '<span class="tcy">1234</span>' in html(page), html(page))
        page.evaluate("() => quitarFormato()")
        res.anota("Quitar formato lo quita", "tcy" not in html(page), html(page))
        preparar(page, "<div>年12月</div>")
        elegir(page, 1, 3)
        page.evaluate("() => cifrasEnHorizontal()")
        res.anota("en horizontal no cambia nada a la vista (solo actúa en vertical)",
                  page.evaluate("() => editor.querySelector('.tcy').getBoundingClientRect().width") > 15)
        res.anota("el texto plano y el recuento no lo ven",
                  export.to_text(html(page)) == "年12月\n" and export.contar_caracteres(html(page)) == 4)
        # htmlLimpio ya no existe: se abre el mismo HTML (ponerContenido usa el mismo lector que pegar) y se mira lo
        # que se guarda (con el párrafo que envuelve los <span> sueltos y el «;» al final del style).
        preparar(page, '<span class="tcy">12</span><span class="tcy">abc</span>'
                       '<span class="tcy" style="font-size: 12pt">34</span>')
        limpio = html(page)
        res.anota("al pegar se conserva con 2 a 4 cifras (y no con otra cosa)",
                  limpio == '<div><span class="tcy">12</span>abc'
                            '<span class="tcy"><span style="font-size: 12pt;">34</span></span></div>',
                  limpio)

        prueba_kinsoku(page, res)

        print("\n== 4. Estadísticas ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文　です。</div><div><br></div><div>終</div>'
        preparar(page, doc)
        elegir(page, 1, 6)  # dentro de 今日 → la palabra entera; acaba en «本文»
        datos = page.evaluate("() => datosEstadisticas()")
        e_doc = export.estadisticas(datos["documento"])
        e_sel = export.estadisticas(datos["seleccion"])
        res.anota("documento: caracteres, párrafos y 400字詰め",
                  (e_doc["caracteres"], e_doc["parrafos"], e_doc["lineas_400"], e_doc["paginas_400"]) == (10, 3, 4, 1),
                  repr(e_doc))
        res.anota("selección: la palabra con furigana entra entera y cruza párrafos",
                  (e_sel["caracteres"], e_sel["parrafos"]) == (6, 2), repr(e_sel))
        # El plugin de la palabra ya amplió la selección a 今日 entero: textoSeleccion da lo de antes.
        res.anota("pedir los datos no cambia la selección", seleccionado(page) == "今日の題本文", seleccionado(page))
        cursor(page, 2)
        res.anota("sin selección, la selección va vacía", page.evaluate("() => datosEstadisticas().seleccion") == "")

        print("\n== 5. Buscar ignorando el ancho y el tipo de kana ==")
        doc = ('<div class="e-titulo1">ＡＢＣとABC</div>'
               '<div>ガイコクゴと<b>ｶﾞｲｺｸｺﾞ</b></div>'
               '<div><ruby>仮名<rt>かな</rt></ruby>とかなとカナ</div>')
        preparar(page, doc)

        def busca(t, op=None):
            return page.evaluate("([t, op]) => buscar(t, false, op)", [t, op])

        res.anota("sin opciones, exacta (como antes)", busca("ABC")["total"] == 1 and busca("かな")["total"] == 1)
        res.anota("ancho: ABC = ＡＢＣ", busca("ABC", {"ancho": True})["total"] == 2)
        res.anota("ancho: ガイコクゴ = ｶﾞｲｺｸｺﾞ (dentro de negrita)", busca("ガイコクゴ", {"ancho": True})["total"] == 2)
        res.anota("ancho: buscando カ no se encuentra el principio de ガ ni de ｶﾞ (solo la カ de カナ)",
                  busca("ｶ", {"ancho": True})["total"] == 1 and busca("カ", {"ancho": True})["total"] == 1)
        res.anota("kana: かな = カナ (la lectura de 仮名 no cuenta)", busca("かな", {"kana": True})["total"] == 2)
        res.anota("las dos: がいこくご = ガイコクゴ = ｶﾞｲｺｸｺﾞ",
                  busca("がいこくご", {"ancho": True, "kana": True})["total"] == 2)
        res.anota("kana sin ancho: ｶﾞｲｺｸｺﾞ no", busca("がいこくご", {"kana": True})["total"] == 1)
        cursor(page, 0)
        r = busca("ｶﾞｲｺｸｺﾞ", {"ancho": True})
        res.anota("selecciona la coincidencia entera", r["indice"] == 1 and seleccionado(page) == "ガイコクゴ",
                  seleccionado(page))
        muestra = "ＡＢＣ　ｶﾞｯｺｳとガッコウとがっこう、ヴｳﾞ"
        for op in ({"ancho": True, "kana": False}, {"ancho": False, "kana": True}, {"ancho": True, "kana": True}):
            js = page.evaluate("([t, op]) => pruebas.normalizarTexto(t, op)", [muestra, op])
            res.anota(f"el editor normaliza igual que Python {op}",
                      js == conversion.normalizar_busqueda(muestra, op["ancho"], op["kana"]), repr(js))
        n = page.evaluate("() => reemplazarTodo('がいこくご', '外国語', {ancho: true, kana: true})")
        h = html(page)
        res.anota("Reemplazar todo con las dos opciones (en negrita, sigue en negrita)",
                  n == 2 and h.count("外国語") == 2 and "<b>外国語</b>" in h and parrafos(page) == 3, h)
        deshacer(page)
        res.anota("un Ctrl+Z lo deshace", html(page) == doc, html(page))
        cursor(page, 0)
        # Como el botón: el primero solo busca; cada uno de los siguientes
        # reemplaza la seleccionada y pasa a la siguiente.
        for _ in range(3):
            page.evaluate("() => reemplazar('かな', '仮名', {kana: true})")
        res.anota("Reemplazar uno a uno con la opción", visible(page).endswith("仮名と仮名と仮名"), visible(page))

        print("\n== 6. Símbolos (menú Insertar) ==")
        preparar(page, "<div>あい</div>")
        cursor(page, 1)
        page.evaluate("() => insertarSimbolo('※', '')")
        res.anota("un símbolo suelto se escribe en el cursor", visible(page) == "あ※い", visible(page))
        page.evaluate("() => insertarSimbolo('「', '」')")
        page.keyboard.insert_text("か")
        page.wait_for_timeout(80)
        res.anota("una pareja sin selección deja el cursor en medio", visible(page) == "あ※「か」い", visible(page))
        preparar(page, "<div>あい</div>")
        cursor(page, 1)
        page.evaluate("() => insertarSimbolo('「', '」')")
        deshacer(page)
        res.anota("Ctrl+Z quita la pareja de un paso", visible(page) == "あい", visible(page))
        doc = f'<div class="e-titulo1">{R}の題</div><div>本<b>文</b></div>'
        preparar(page, doc)
        elegir(page, 0, 6)  # 今日の題 = 0..3; 本文 = 4, 5
        page.evaluate("() => insertarSimbolo('『', '』')")
        h = html(page)
        res.anota("con selección de dos párrafos que empieza en una palabra con furigana, la envuelve",
                  h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文』</b></div>'
                  or h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文</b>』</div>', h)
        res.anota("y deja seleccionado lo de dentro", seleccionado(page) == "今日の題本文", seleccionado(page))
        deshacer(page)
        res.anota("un Ctrl+Z lo quita", html(page) == doc, html(page))
        preparar(page, "<div>あ<b>い</b></div>")
        cursor(page, 2)
        page.evaluate("() => insertarSimbolo('…', '')")
        res.anota("al final de una negrita queda dentro (como al teclear)", "<b>い…</b>" in html(page), html(page))
        preparar(page, f"<div>{R}</div>")
        cursor(page, 2)
        page.evaluate("() => insertarSimbolo('①', '')")
        res.anota("detrás de una palabra con furigana queda fuera del ruby",
                  html(page) == f"<div>{R}①</div>", html(page))
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
