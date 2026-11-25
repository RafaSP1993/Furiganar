"""Fase 6f: herramientas de escritura en japonés, en el editor.

Tipo de carácter (con conversion.py de verdad), 縦中横, 禁則処理 (horizontal,
vertical, impresión y PDF), estadísticas, búsqueda que ignora el ancho o el
tipo de kana (con las tablas de conversion.py) y símbolos del menú Insertar.
Todo lo que cambia el documento se prueba con varios párrafos, con estilo y
sin él, con una palabra con furigana al principio de un párrafo y dentro de
texto con formato, y con un solo Ctrl+Z.

Carga `editor.html` a pelo en Chrome (sin Qt). Lo de Qt (menús, diálogos) lo
prueba `tests/prueba_6f_qt.py` en el PC.

Uso:  python tests/prueba_escritura_japonesa.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from furiedit import conversion, export  # noqa: E402
from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

R = "<ruby>今日<rt>きょう</rt></ruby>"
RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, html, vertical=False):
    page.evaluate(
        """([html, css, tablas, vertical]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);
            tablasBusqueda(tablas);
            aplicarTema('claro');
            aplicarVista(vertical);
            document.title = "FuriEdit";
            editor.focus();
        }""",
        [html, css_de_datos(DATOS_POR_DEFECTO), conversion.tablas_busqueda(), vertical],
    )


def html(page):
    return page.evaluate("() => sinAnclas(editor.innerHTML)")


def visible(page):
    return page.evaluate("() => sinAnclas(textoPlano(editor)).replace(/\\n$/, '')")


def elegir(page, ini, fin):
    page.evaluate("([a, b]) => seleccionar(rangoLetras(editor, a, b))", [ini, fin])


def seleccionado(page):
    info = page.evaluate("() => textoSeleccion()")
    return info["texto"] if info else ""


def deshacer(page):
    page.keyboard.press("Control+z")
    page.wait_for_timeout(120)


def convertir(page, tipo):
    """Lo mismo que hace la app: el editor da los trozos y Python los convierte."""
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
    // cada letra: en vertical, la columna; en horizontal, la fila).
    const p = editor.querySelector('div');
    const vertical = getComputedStyle(p).writingMode.startsWith('vertical');
    const out = [];
    let linea = null;
    for (const n of nodosTexto(p)) {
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


def inicios_prohibidos(page):
    inicios = page.evaluate(JS_INICIOS)
    return [c for c in inicios[1:] if c in PROHIBIDAS], len(inicios)


def prueba_kinsoku(page):
    print("\n== 3. 禁則処理 (line-break: strict) ==")
    anota("el editor usa line-break: strict",
          page.evaluate("() => getComputedStyle(editor).lineBreak") == "strict")
    for vertical, nombre in ((False, "horizontal"), (True, "vertical")):
        for medio in (None, "print"):
            preparar(page, f"<div>{TEXTO_KINSOKU}</div>", vertical)
            page.emulate_media(media=medio)
            malos, lineas = inicios_prohibidos(page)
            page.evaluate("() => { editor.style.lineBreak = 'normal'; }")
            malos_normal, _ = inicios_prohibidos(page)
            page.evaluate("() => { editor.style.lineBreak = ''; }")
            page.emulate_media(media=None)
            donde = f"{nombre}{', al imprimir' if medio else ''}"
            anota(f"{donde}: ninguna línea empieza por kana pequeña, ー o puntuación ({lineas} líneas)",
                  not malos and lineas > 5, repr(malos))
            anota(f"{donde}: sin strict sí pasaría (la prueba mide algo)", len(malos_normal) > 0,
                  repr(malos_normal[:6]))
    # El PDF de verdad: el texto de cada línea sale con pdftotext.
    for vertical, nombre in ((False, "horizontal"), (True, "vertical")):
        preparar(page, f"<div>{TEXTO_KINSOKU}</div>", vertical)
        page.evaluate("() => editor.blur()")
        lineas = lineas_pdf(page)
        if lineas is None:
            anota(f"PDF {nombre}: pdftotext no está; se mira solo la impresión", True)
            continue
        if vertical:
            # pdftotext no sabe leer en vertical: se comprueba que el PDF sale y
            # tiene el texto (la posición de las líneas ya la mira la impresión).
            anota("PDF vertical: se genera y lleva el texto", sum(len(x) for x in lineas) > 300,
                  f"{sum(len(x) for x in lineas)} caracteres")
            continue
        malos = [x[0] for x in lineas[1:] if x and x[0] in PROHIBIDAS]
        anota(f"PDF {nombre}: ninguna línea empieza por kana pequeña, ー o puntuación ({len(lineas)} líneas)",
              not malos and len(lineas) > 5, repr(malos))


def lineas_pdf(page):
    try:
        pdf = page.pdf(format="A4", margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    except Exception:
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


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})
        page.goto(url)

        print("== 1. Tipo de carácter ==")
        doc = "<div>ひらがなとカタカナ</div>"
        preparar(page, doc)
        elegir(page, 0, 9)
        res, _ = convertir(page, "katakana")
        anota("ひらがな → カタカナ", res == "ok" and html(page) == "<div>ヒラガナトカタカナ</div>", html(page))
        deshacer(page)
        anota("un Ctrl+Z lo deshace entero", html(page) == doc, html(page))

        doc = (f'<div class="e-titulo1">{R}のﾃｽﾄ</div>'
               f'<div>ｶﾞｲｺｸｺﾞと<b>ﾊﾟﾝ</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
               '<div>ABC 123</div>')
        preparar(page, doc)
        total = page.evaluate("() => letras(editor).length")
        elegir(page, 0, total)
        res, info = convertir(page, "completo")
        h = html(page)
        anota("半角 → 全角 en tres párrafos (título que empieza con furigana, negrita, palabra con furigana)",
              res == "ok" and h == (f'<div class="e-titulo1">{R}のテスト</div>'
                                    f'<div>ガイコクゴと<b>パン</b>と<ruby>仮名<rt>かな</rt></ruby></div>'
                                    '<div>ＡＢＣ　１２３</div>'), h)
        anota("las palabras con furigana se saltan y se cuentan (2)", info["rubies"] == 2, repr(info))
        anota("sigue habiendo tres párrafos y el título conserva su estilo",
              parrafos(page) == 3 and 'class="e-titulo1"' in h)
        anota("la selección vuelve con el largo nuevo (ｶﾞ → ガ)",
              seleccionado(page) == "今日のテストガイコクゴとパンと仮名ＡＢＣ　１２３", seleccionado(page))
        deshacer(page)
        anota("un Ctrl+Z lo deja como estaba", html(page) == doc, html(page))

        preparar(page, doc)
        elegir(page, 0, total)
        convertir(page, "completo")
        total = page.evaluate("() => letras(editor).length")
        elegir(page, 0, total)
        res, _ = convertir(page, "medio")
        anota("y 全角 → 半角 lo devuelve (la ー de テスト no estaba)", res == "ok" and html(page) == doc, html(page))

        preparar(page, "<div>あいうえお</div>")
        elegir(page, 1, 3)
        convertir(page, "katakana")
        anota("solo se convierte lo seleccionado", visible(page) == "あイウえお", visible(page))

        preparar(page, f"<div>{R}</div>")
        elegir(page, 0, 2)
        res, info = convertir(page, "katakana")
        anota("si solo hay palabras con furigana no cambia nada (y se avisa de cuántas)",
              res == "sin-cambio" and info["rubies"] == 1 and html(page) == f"<div>{R}</div>", f"{res} {info}")

        preparar(page, "<div>かな</div>")
        elegir(page, 0, 2)
        info = page.evaluate("() => textosParaConvertir()")
        page.evaluate("() => { editor.querySelector('div').append('x'); avisarCambio(); }")
        res = page.evaluate("(n) => aplicarConversion(n)", [conversion.convertir(t, "katakana") for t in info["textos"]])
        anota("si el texto cambia entre los dos pasos, no se toca", res == "cambiado" and visible(page) == "かなx",
              f"{res} {visible(page)}")

        print("\n== 2. Cifras en horizontal (縦中横) ==")
        doc = f'<div class="e-titulo1">{R}の12</div><div>平成<b>34</b>年</div>'
        preparar(page, doc, vertical=True)
        elegir(page, 3, 5)
        res = page.evaluate("() => cifrasEnHorizontal()")
        h = html(page)
        anota("pone las cifras en <span class=\"tcy\"> (título que empieza con furigana)",
              res == "ok" and h == f'<div class="e-titulo1">{R}の<span class="tcy">12</span></div><div>平成<b>34</b>年</div>',
              h)
        anota("la barra lo ve", page.evaluate("() => formatoSeleccion().tcy") is True)
        # Alto de las cifras en la columna, en em de su letra (el título es más grande).
        js_alto = ("() => { const s = editor.querySelector('.tcy');"
                   " return s.getBoundingClientRect().height / parseFloat(getComputedStyle(s).fontSize); }")
        alto = page.evaluate(js_alto)
        anota("en vertical las dos cifras ocupan una casilla (alto = 1 em; sin 縦中横, 2)",
              abs(alto - 1) < 0.1, f"{alto:.2f} em")
        page.emulate_media(media="print")
        alto_impr = page.evaluate(js_alto)
        page.emulate_media(media=None)
        anota("y al imprimir también", abs(alto_impr - 1) < 0.1, f"{alto_impr:.2f} em")
        deshacer(page)
        anota("un Ctrl+Z lo quita", html(page) == doc, html(page))
        elegir(page, 7, 9)  # 今日の12 = 0..4; 平成 = 5, 6; 34 = 7, 8
        page.evaluate("() => cifrasEnHorizontal()")
        anota("dentro de negrita", '<b><span class="tcy">34</span></b>' in html(page)
              or '<span class="tcy"><b>34</b></span>' in html(page), html(page))
        page.evaluate("() => cifrasEnHorizontal()")
        anota("otra vez lo quita", "tcy" not in html(page), html(page))
        preparar(page, "<div>平成12345年</div>")
        elegir(page, 0, 2)
        anota("no son cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras"
              and "tcy" not in html(page))
        elegir(page, 2, 7)
        anota("cinco cifras: no se pone", page.evaluate("() => cifrasEnHorizontal()") == "no-cifras")
        elegir(page, 2, 6)
        page.evaluate("() => cifrasEnHorizontal()")
        anota("cuatro cifras sí", '<span class="tcy">1234</span>' in html(page), html(page))
        page.evaluate("() => quitarFormato()")
        anota("Quitar formato lo quita", "tcy" not in html(page), html(page))
        preparar(page, "<div>年12月</div>")
        elegir(page, 1, 3)
        page.evaluate("() => cifrasEnHorizontal()")
        anota("en horizontal no cambia nada a la vista (solo actúa en vertical)",
              page.evaluate("() => editor.querySelector('.tcy').getBoundingClientRect().width") > 15)
        anota("el texto plano y el recuento no lo ven",
              export.to_text(html(page)) == "年12月\n" and export.contar_caracteres(html(page)) == 4)
        limpio = page.evaluate(
            """() => { const t = document.createElement('template');
                       t.innerHTML = '<span class="tcy">12</span><span class="tcy">abc</span>'
                                   + '<span class="tcy" style="font-size: 12pt">34</span>';
                       return htmlLimpio(t.content); }""")
        anota("al pegar se conserva con 2 a 4 cifras (y no con otra cosa)",
              limpio == '<span class="tcy">12</span>abc<span class="tcy"><span style="font-size: 12pt">34</span></span>',
              limpio)

        prueba_kinsoku(page)

        print("\n== 4. Estadísticas ==")
        doc = f'<div class="e-titulo1">{R}の題</div><div>本文　です。</div><div><br></div><div>終</div>'
        preparar(page, doc)
        elegir(page, 1, 6)  # dentro de 今日 → la palabra entera; acaba en «本文»
        datos = page.evaluate("() => datosEstadisticas()")
        e_doc = export.estadisticas(datos["documento"])
        e_sel = export.estadisticas(datos["seleccion"])
        anota("documento: caracteres, párrafos y 400字詰め",
              (e_doc["caracteres"], e_doc["parrafos"], e_doc["lineas_400"], e_doc["paginas_400"]) == (10, 3, 4, 1),
              repr(e_doc))
        anota("selección: la palabra con furigana entra entera y cruza párrafos",
              (e_sel["caracteres"], e_sel["parrafos"]) == (6, 2), repr(e_sel))
        anota("pedir los datos no cambia la selección", seleccionado(page) == "今日の題本文", seleccionado(page))
        page.evaluate("() => cursorEnLetra(2)")
        anota("sin selección, la selección va vacía", page.evaluate("() => datosEstadisticas().seleccion") == "")

        print("\n== 5. Buscar ignorando el ancho y el tipo de kana ==")
        doc = ('<div class="e-titulo1">ＡＢＣとABC</div>'
               '<div>ガイコクゴと<b>ｶﾞｲｺｸｺﾞ</b></div>'
               '<div><ruby>仮名<rt>かな</rt></ruby>とかなとカナ</div>')
        preparar(page, doc)
        busca = lambda t, op=None: page.evaluate("([t, op]) => buscar(t, false, op)", [t, op])  # noqa: E731
        anota("sin opciones, exacta (como antes)", busca("ABC")["total"] == 1 and busca("かな")["total"] == 1)
        anota("ancho: ABC = ＡＢＣ", busca("ABC", {"ancho": True})["total"] == 2)
        anota("ancho: ガイコクゴ = ｶﾞｲｺｸｺﾞ (dentro de negrita)", busca("ガイコクゴ", {"ancho": True})["total"] == 2)
        anota("ancho: buscando カ no se encuentra el principio de ガ ni de ｶﾞ (solo la カ de カナ)",
              busca("ｶ", {"ancho": True})["total"] == 1 and busca("カ", {"ancho": True})["total"] == 1)
        anota("kana: かな = カナ (la lectura de 仮名 no cuenta)", busca("かな", {"kana": True})["total"] == 2)
        anota("las dos: がいこくご = ガイコクゴ = ｶﾞｲｺｸｺﾞ",
              busca("がいこくご", {"ancho": True, "kana": True})["total"] == 2)
        anota("kana sin ancho: ｶﾞｲｺｸｺﾞ no", busca("がいこくご", {"kana": True})["total"] == 1)
        page.evaluate("() => cursorEnLetra(0)")
        r = busca("ｶﾞｲｺｸｺﾞ", {"ancho": True})
        anota("selecciona la coincidencia entera", r["indice"] == 1 and seleccionado(page) == "ガイコクゴ",
              seleccionado(page))
        muestra = "ＡＢＣ　ｶﾞｯｺｳとガッコウとがっこう、ヴｳﾞ"
        for op in ({"ancho": True, "kana": False}, {"ancho": False, "kana": True}, {"ancho": True, "kana": True}):
            js = page.evaluate("([t, op]) => normalizarTexto(t, op)", [muestra, op])
            anota(f"el editor normaliza igual que Python {op}",
                  js == conversion.normalizar_busqueda(muestra, op["ancho"], op["kana"]), repr(js))
        n = page.evaluate("() => reemplazarTodo('がいこくご', '外国語', {ancho: true, kana: true})")
        h = html(page)
        anota("Reemplazar todo con las dos opciones (en negrita, sigue en negrita)",
              n == 2 and h.count("外国語") == 2 and "<b>外国語</b>" in h and parrafos(page) == 3, h)
        deshacer(page)
        anota("un Ctrl+Z lo deshace", html(page) == doc, html(page))
        page.evaluate("() => cursorEnLetra(0)")
        # Como el botón: el primero solo busca; cada uno de los siguientes
        # reemplaza la seleccionada y pasa a la siguiente.
        for _ in range(3):
            page.evaluate("() => reemplazar('かな', '仮名', {kana: true})")
        anota("Reemplazar uno a uno con la opción", visible(page).endswith("仮名と仮名と仮名"), visible(page))

        print("\n== 6. Símbolos (menú Insertar) ==")
        preparar(page, "<div>あい</div>")
        page.evaluate("() => cursorEnLetra(1)")
        page.evaluate("() => insertarSimbolo('※', '')")
        anota("un símbolo suelto se escribe en el cursor", visible(page) == "あ※い", visible(page))
        page.evaluate("() => insertarSimbolo('「', '」')")
        page.keyboard.insert_text("か")
        anota("una pareja sin selección deja el cursor en medio", visible(page) == "あ※「か」い", visible(page))
        preparar(page, "<div>あい</div>")
        page.evaluate("() => cursorEnLetra(1)")
        page.evaluate("() => insertarSimbolo('「', '」')")
        deshacer(page)
        anota("Ctrl+Z quita la pareja de un paso", visible(page) == "あい", visible(page))
        doc = f'<div class="e-titulo1">{R}の題</div><div>本<b>文</b></div>'
        preparar(page, doc)
        elegir(page, 0, 6)  # 今日の題 = 0..3; 本文 = 4, 5
        page.evaluate("() => insertarSimbolo('『', '』')")
        h = html(page)
        anota("con selección de dos párrafos que empieza en una palabra con furigana, la envuelve",
              h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文』</b></div>'
              or h == f'<div class="e-titulo1">『{R}の題</div><div>本<b>文</b>』</div>', h)
        anota("y deja seleccionado lo de dentro", seleccionado(page) == "今日の題本文", seleccionado(page))
        deshacer(page)
        anota("un Ctrl+Z lo quita", html(page) == doc, html(page))
        preparar(page, "<div>あ<b>い</b></div>")
        page.evaluate("() => cursorEnLetra(2)")
        page.evaluate("() => insertarSimbolo('…', '')")
        anota("al final de una negrita queda dentro (como al teclear)", "<b>い…</b>" in html(page), html(page))
        preparar(page, f"<div>{R}</div>")
        page.evaluate("() => cursorEnLetra(2)")
        page.evaluate("() => insertarSimbolo('①', '')")
        anota("detrás de una palabra con furigana queda fuera del ruby",
              html(page) == f"<div>{R}①</div>", html(page))

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
