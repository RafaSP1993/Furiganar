"""Japanese writing tools in the editor."""
import pathlib
import subprocess
import sys
import tempfile

from common import Results, choose, cursor, html, open_chrome, undo, visible
from common import prepare as prepare_base

R = "<ruby>今日<rt>きょう</rt></ruby>"


def prepare(page, content, vertical=False):
    """Open a fresh document as Python does, with the search tables and the view."""
    from furiganar import conversion

    prepare_base(page, content)
    page.evaluate(
        """([tablas, vertical]) => {
            tablasBusqueda(tablas);
            aplicarVista(vertical);
            editor.focus();
        }""",
        [conversion.search_tables(), vertical],
    )


def selected(page):
    info = page.evaluate("() => textoSeleccion()")
    return info["texto"] if info else ""


def convert(page, kind):
    """Do what the app does: the editor provides the chunks and Python converts them."""
    from furiganar import conversion

    info = page.evaluate("() => textosParaConvertir()")
    if not info:
        return None, None
    converted = [conversion.convert(t, kind) for t in info["textos"]]
    return page.evaluate("(n) => aplicarConversion(n)", converted), info


def paragraphs(page):
    return page.evaluate("() => editor.querySelectorAll(':scope > div').length")


KINSOKU_TEXT = "".join(
    f"{'あ' * (i % 7)}きっぷとコーヒーをちょっとだけ" for i in range(40)
)
FORBIDDEN = "ーっゃゅょぁぃぅぇぉッャュョァィゥェォ、。」』）"
JS_LINE_STARTS = """() => {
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

JS_LINE_BREAK_NORMAL = """() => {
    const s = document.createElement('style');
    s.id = 'prueba-line-break';
    s.textContent = '#editor, #editor * { line-break: normal !important; }';
    document.head.appendChild(s);
}"""
JS_LINE_BREAK_STRICT = "() => { const s = document.getElementById('prueba-line-break'); if (s) s.remove(); }"


def forbidden_line_starts(page):
    starts = page.evaluate(JS_LINE_STARTS)
    return [c for c in starts[1:] if c in FORBIDDEN], len(starts)


def check_kinsoku(page, res):
    print("\n== 3. 禁則処理 (line-break: strict) ==")
    res.check("el editor usa line-break: strict",
              page.evaluate("() => getComputedStyle(editor).lineBreak") == "strict")
    for vertical, name in ((False, "horizontal"), (True, "vertical")):
        for media in (None, "print"):
            prepare(page, f"<div>{KINSOKU_TEXT}</div>", vertical)
            page.emulate_media(media=media)
            bad, lines = forbidden_line_starts(page)
            page.evaluate(JS_LINE_BREAK_NORMAL)
            bad_normal, _ = forbidden_line_starts(page)
            page.evaluate(JS_LINE_BREAK_STRICT)
            page.emulate_media(media=None)
            where = f"{name}{', al imprimir' if media else ''}"
            res.check(f"{where}: ninguna línea empieza por kana pequeña, ー o puntuación ({lines} líneas)",
                      not bad and lines > 5, repr(bad))
            res.check(f"{where}: sin strict sí pasaría (la prueba mide algo)", len(bad_normal) > 0,
                      repr(bad_normal[:6]))
    for vertical, name in ((False, "horizontal"), (True, "vertical")):
        prepare(page, f"<div>{KINSOKU_TEXT}</div>", vertical)
        page.evaluate("() => editor.blur()")
        lines = pdf_lines(page)
        if lines is None:
            res.omit(f"PDF {name}: ninguna línea empieza por kana pequeña, ー o puntuación (pdftotext no está)")
            continue
        if vertical:
            res.check("PDF vertical: se genera y lleva el texto", sum(len(x) for x in lines) > 300,
                      f"{sum(len(x) for x in lines)} caracteres")
            continue
        bad = [x[0] for x in lines[1:] if x and x[0] in FORBIDDEN]
        res.check(f"PDF {name}: ninguna línea empieza por kana pequeña, ー o puntuación ({len(lines)} líneas)",
                  not bad and len(lines) > 5, repr(bad))


def pdf_lines(page):
    from playwright.sync_api import Error

    try:
        pdf = page.pdf(format="A4", margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    except Error:
        return None
    with tempfile.TemporaryDirectory() as tmp_dir:
        path = pathlib.Path(tmp_dir) / "k.pdf"
        path.write_bytes(pdf)
        try:
            text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                                  text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
    return [x.strip() for x in text.splitlines() if x.strip()]


def main() -> int:
    from furiganar import conversion, export

    res = Results()
    with open_chrome() as page:
        print("== 1. Tipo de carácter ==")
        doc = "<div>ひらがなとカタカナ</div>"
        prepare(page, doc)
        choose(page, 0, 9)
        r, _ = convert(page, "katakana")
        res.check("ひらがな → カタカナ", r == "ok" and html(page) == "<div>ヒラガナトカタカナ</div>", html(page))
        undo(page)
        res.check("un Ctrl+Z lo deshace entero", html(page) == doc, html(page))

        doc = (f'<div class="e-titulo1">{R}のﾃｽﾄ</div>'
               f'<div>ｶﾞｲｺｸｺﾞと<b>ﾊﾟﾝ</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
               '<div>ABC 123</div>')
        prepare(page, doc)
        total = page.evaluate("() => pruebas.letras()")
        choose(page, 0, total)
        r, info = convert(page, "completo")
        h = html(page)
        res.check("半角 → 全角 en tres párrafos (título que empieza con furigana, negrita, palabra con furigana)",
                  r == "ok" and h == (f'<div class="e-titulo1">{R}のテスト</div>'
                                      f'<div>ガイコクゴと<b>パン</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
                                      '<div>ＡＢＣ　１２３</div>'), h)
        res.check("las palabras con furigana se saltan y se cuentan (2)", info["rubies"] == 2, repr(info))
        res.check("sigue habiendo tres párrafos y el título conserva su estilo",
                  paragraphs(page) == 3 and 'class="e-titulo1"' in h)
        res.check("la selección vuelve con el largo nuevo (ｶﾞ → ガ)",
                  selected(page) == "今日のテストガイコクゴとパンと仮名ＡＢＣ　１２３", selected(page))
        undo(page)
        res.check("un Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        prepare(page, doc)
        choose(page, 0, total)
        convert(page, "completo")
        total = page.evaluate("() => pruebas.letras()")
        choose(page, 0, total)
        r, _ = convert(page, "medio")
        res.check("y 全角 → 半角 lo devuelve (la ー de テスト no estaba)", r == "ok" and html(page) == doc, html(page))

        prepare(page, "<div>あいうえお</div>")
        choose(page, 1, 3)
        convert(page, "katakana")
        res.check("solo se convierte lo seleccionado", visible(page) == "あイウえお", visible(page))

        prepare(page, f"<div>{R}</div>")
        choose(page, 0, 2)
        r, info = convert(page, "katakana")
        res.check("si solo hay palabras con furigana no cambia nada (y se avisa de cuántas)",
                  r == "sin-cambio" and info["rubies"] == 1 and html(page) == f"<div>{R}</div>", f"{r} {info}")

        prepare(page, "<div>かな</div>")
        choose(page, 0, 2)
        info = page.evaluate("() => textosParaConvertir()")
        cursor(page, 2)
        page.keyboard.insert_text("x")
        page.wait_for_timeout(80)
        r = page.evaluate("(n) => aplicarConversion(n)", [conversion.convert(t, "katakana") for t in info["textos"]])
        res.check("si el texto cambia entre los dos pasos, no se toca", r == "cambiado" and visible(page) == "かなx",
                  f"{r} {visible(page)}")

        print("\n== 2. Cifras en horizontal (縦中横) ==")
        doc = f'<div class="e-titulo1">{R}の12</div><div>平成<b>34</b>年</div>'
        prepare(page, doc, vertical=True)
        choose(page, 3, 5)
        r = page.evaluate("() => cifrasEnHorizontal()")
        h = html(page)
        res.check("pone las cifras en <span class=\"tcy\"> (título que empieza con furigana)",
                  r == "ok" and h == f'<div class="e-titulo1">{R}の<span class="tcy">12</span></div><div>平成<b>34</b>年</div>',
                  h)
        res.check("la barra lo ve", page.evaluate("() => formatoSeleccion().tcy") is True)
        js_height = ("() => { const s = editor.querySelector('.tcy');"
                     " return s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).fontSize); }")
        height = page.evaluate(js_height)
        res.check("en vertical las dos cifras ocupan una casilla (alto = 1 em; sin 縦中横, 2)",
                  abs(height - 1) < 0.1, f"{height:.2f} em")
        page.emulate_media(media="print")
        print_height = page.evaluate(js_height)
        page.emulate_media(media=None)
        res.check("y al imprimir también", abs(print_height - 1) < 0.1, f"{print_height:.2f} em")
        undo(page)
        res.check("un Ctrl+Z lo quita", html(page) == doc, html(page))
        choose(page, 7, 9)
        page.evaluate("() => cifrasEnHorizontal()")
        res.check("dentro de negrita", '<b><span class="tcy">34</span></b>' in html(page)
                  or '<span class="tcy"><b>34</b></span>' in html(page), html(page))
        page.evaluate("() => cifrasEnHorizontal()")
        res.check("otra vez lo quita", "tcy" not in html(page), html(page))
        prepare(page, "<div>平成12345年</div>")
        choose(page, 0, 2)
        res.check("no son cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras"
                  and "tcy" not in html(page))
        choose(page, 2, 7)
        res.check("cinco cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras")
        choose(page, 2, 6)
        page.evaluate("() => cifrasEnHorizontal()")
        res.check("cuatro cifras sí", '<span class="tcy">1234</span>' in html(page), html(page))
        page.evaluate("() => quitarFormato()")
        res.check("Quitar formato lo quita", "tcy" not in html(page), html(page))
        prepare(page, "<div>年12月</div>")
        choose(page, 1, 3)
        page.evaluate("() => cifrasEnHorizontal()")
        res.check("en horizontal no cambia nada a la vista (solo actúa en vertical)",
                  page.evaluate("() => editor.querySelector('.tcy').getBoundingClientRect().width") > 15)
        res.check("el texto plano y el recuento no lo ven",
                  export.to_text(html(page)) == "年12月\n" and export.count_characters(html(page)) == 4)
        prepare(page, '<span class="tcy">12</span><span class="tcy">abc</span>'
                      '<span class="tcy" style="font-size: 12pt">34</span>')
        clean = html(page)
        res.check("al pegar se conserva con 2 a 4 cifras (y no con otra cosa)",
                  clean == '<div><span class="tcy">12</span>abc'
                           '<span class="tcy"><span style="font-size: 12pt;">34</span></span></div>',
                  clean)

        check_kinsoku(page, res)

        print("\n== 4. Estadísticas ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文　です。</div><div><br></div><div>終</div>'
        prepare(page, doc)
        choose(page, 1, 6)
        data = page.evaluate("() => datosEstadisticas()")
        doc_stats = export.statistics(data["documento"])
        sel_stats = export.statistics(data["seleccion"])
        res.check("documento: caracteres, párrafos y 400字詰め",
                  (doc_stats["caracteres"], doc_stats["parrafos"],
                   doc_stats["lineas_400"], doc_stats["paginas_400"]) == (10, 3, 4, 1),
                  repr(doc_stats))
        res.check("selección: la palabra con furigana entra entera y cruza párrafos",
                  (sel_stats["caracteres"], sel_stats["parrafos"]) == (6, 2), repr(sel_stats))
        res.check("pedir los datos no cambia la selección", selected(page) == "今日の題本文", selected(page))
        cursor(page, 2)
        res.check("sin selección, la selección va vacía", page.evaluate("() => datosEstadisticas().seleccion") == "")

        print("\n== 5. Buscar ignorando el ancho y el tipo de kana ==")
        doc = ('<div class="e-titulo1">ＡＢＣとABC</div>'
               '<div>ガイコクゴと<b>ｶﾞｲｺｸｺﾞ</b></div>'
               '<div><ruby>仮名<rt>かな</rt></ruby>とかなとカナ</div>')
        prepare(page, doc)

        def find(text, options=None):
            return page.evaluate("([t, op]) => buscar(t, false, op)", [text, options])

        res.check("sin opciones, exacta", find("ABC")["total"] == 1 and find("かな")["total"] == 1)
        res.check("ancho: ABC = ＡＢＣ", find("ABC", {"ancho": True})["total"] == 2)
        res.check("ancho: ガイコクゴ = ｶﾞｲｺｸｺﾞ (dentro de negrita)", find("ガイコクゴ", {"ancho": True})["total"] == 2)
        res.check("ancho: buscando カ no se encuentra el principio de ガ ni de ｶﾞ (solo la カ de カナ)",
                  find("ｶ", {"ancho": True})["total"] == 1 and find("カ", {"ancho": True})["total"] == 1)
        res.check("kana: かな = カナ (la lectura de 仮名 no cuenta)", find("かな", {"kana": True})["total"] == 2)
        res.check("las dos: がいこくご = ガイコクゴ = ｶﾞｲｺｸｺﾞ",
                  find("がいこくご", {"ancho": True, "kana": True})["total"] == 2)
        res.check("kana sin ancho: ｶﾞｲｺｸｺﾞ no", find("がいこくご", {"kana": True})["total"] == 1)
        cursor(page, 0)
        r = find("ｶﾞｲｺｸｺﾞ", {"ancho": True})
        res.check("selecciona la coincidencia entera", r["indice"] == 1 and selected(page) == "ガイコクゴ",
                  selected(page))
        sample = "ＡＢＣ　ｶﾞｯｺｳとガッコウとがっこう、ヴｳﾞ"
        for options in ({"ancho": True, "kana": False}, {"ancho": False, "kana": True}, {"ancho": True, "kana": True}):
            js = page.evaluate("([t, op]) => pruebas.normalizarTexto(t, op)", [sample, options])
            res.check(f"el editor normaliza igual que Python {options}",
                      js == conversion.normalize_for_search(sample, options["ancho"], options["kana"]), repr(js))
        n = page.evaluate("() => reemplazarTodo('がいこくご', '外国語', {ancho: true, kana: true})")
        h = html(page)
        res.check("Reemplazar todo con las dos opciones (en negrita, sigue en negrita)",
                  n == 2 and h.count("外国語") == 2 and "<b>外国語</b>" in h and paragraphs(page) == 3, h)
        undo(page)
        res.check("un Ctrl+Z lo deshace", html(page) == doc, html(page))
        cursor(page, 0)
        for _ in range(3):
            page.evaluate("() => reemplazar('かな', '仮名', {kana: true})")
        res.check("Reemplazar uno a uno con la opción", visible(page).endswith("仮名と仮名と仮名"), visible(page))

        print("\n== 6. Símbolos (menú Insertar) ==")
        prepare(page, "<div>あい</div>")
        cursor(page, 1)
        page.evaluate("() => insertarSimbolo('※', '')")
        res.check("un símbolo suelto se escribe en el cursor", visible(page) == "あ※い", visible(page))
        page.evaluate("() => insertarSimbolo('「', '」')")
        page.keyboard.insert_text("か")
        page.wait_for_timeout(80)
        res.check("una pareja sin selección deja el cursor en medio", visible(page) == "あ※「か」い", visible(page))
        prepare(page, "<div>あい</div>")
        cursor(page, 1)
        page.evaluate("() => insertarSimbolo('「', '」')")
        undo(page)
        res.check("Ctrl+Z quita la pareja de un paso", visible(page) == "あい", visible(page))
        doc = f'<div class="e-titulo1">{R}の題</div><div>本<b>文</b></div>'
        prepare(page, doc)
        choose(page, 0, 6)
        page.evaluate("() => insertarSimbolo('『', '』')")
        h = html(page)
        res.check("con selección de dos párrafos que empieza en una palabra con furigana, la envuelve",
                  h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文』</b></div>'
                  or h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文</b>』</div>', h)
        res.check("y deja seleccionado lo de dentro", selected(page) == "今日の題本文", selected(page))
        undo(page)
        res.check("un Ctrl+Z lo quita", html(page) == doc, html(page))
        prepare(page, "<div>あ<b>い</b></div>")
        cursor(page, 2)
        page.evaluate("() => insertarSimbolo('…', '')")
        res.check("al final de una negrita queda dentro (como al teclear)", "<b>い…</b>" in html(page), html(page))
        prepare(page, f"<div>{R}</div>")
        cursor(page, 2)
        page.evaluate("() => insertarSimbolo('①', '')")
        res.check("detrás de una palabra con furigana queda fuera del ruby",
                  html(page) == f"<div>{R}①</div>", html(page))
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
