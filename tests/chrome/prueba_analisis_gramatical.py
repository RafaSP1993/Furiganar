"""Análisis gramatical en el editor nuevo (6i.4, RF-36): pintado con CSS.highlights.

Carga el editor nuevo a pelo en Chrome (sin Qt), como prueba_formato.py. MeCab no hace falta: un analizador falso con
un puñado de palabras da los tokens, y el resto (agrupar, posiciones UTF-16, CSS) es el gramatica.py de verdad.

Comprueba: que el texto y los cortes de línea que se mandan a Python cuadran con las letras visibles; que los colores
caen justo en su palabra con furigana y kanji de dos unidades; que no se toca el DOM ni el deshacer; casillas, modos,
temas; que el PDF sale sin análisis; y mide el tiempo con textos largos.

Uso:  python tests/chrome/prueba_analisis_gramatical.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys
import tempfile
import time

from comun import Resultados, abrir_chrome, cursor, deshacer, html, preparar, visible

SALIDA = pathlib.Path(tempfile.gettempdir()) / "furiedit_prueba_analisis"  # capturas para mirar a ojo

# Diccionario del analizador falso: palabra -> (pos1, pos2, pos3, base).
PALABRAS = {
    "私": ("代名詞", "", "", "私"),
    "たち": ("接尾辞", "名詞的", "", "たち"),
    "は": ("助詞", "係助詞", "", "は"),
    "今日": ("名詞", "普通名詞", "", "今日"),
    "とても": ("副詞", "", "", "とても"),
    "元気": ("名詞", "普通名詞", "形状詞可能", "元気"),
    "です": ("助動詞", "", "", "です"),
    "食べ": ("動詞", "一般", "", "食べる"),
    "まし": ("助動詞", "", "", "ます"),
    "た": ("助動詞", "", "", "た"),
    "日本語": ("名詞", "普通名詞", "", "日本語"),
    "を": ("助詞", "格助詞", "", "を"),
    "勉強": ("名詞", "普通名詞", "サ変可能", "勉強"),
    "し": ("動詞", "非自立可能", "", "する"),
    "ます": ("助動詞", "", "", "ます"),
    "𠮟る": ("動詞", "一般", "", "𠮟る"),
    "本": ("名詞", "普通名詞", "", "本"),
    "静か": ("形状詞", "一般", "", "静か"),
    "な": ("助動詞", "", "", "だ"),
    "町": ("名詞", "普通名詞", "", "町"),
}


def R(base, rt):
    return f"<ruby>{base}<rt>{rt}</rt></ruby>"


DOC = (
    f"<div>{R('私', 'わたし')}たちは{R('今日', 'きょう')}とても{R('元気', 'げんき')}です。</div>"
    f"<div>{R('日本語', 'にほんご')}を{R('勉強', 'べんきょう')}します。<br>{R('食', 'た')}べました。</div>"
    f"<div>{R('静', 'しず')}かな{R('町', 'まち')}</div>"
)
LETRAS = "私たちは今日とても元気です。日本語を勉強します。食べました。静かな町"

# Lo que cubren los Highlight: {categoría: [texto de cada rango]}.
PINTADO_JS = """() => {
    const out = {};
    for (const [nombre, h] of CSS.highlights) {
        out[nombre] = [...h].map((r) => r.toString());
    }
    return out;
}"""


def pintado(page):
    """{categoría: [texto de cada palabra]} tal como lo cubren los Highlight."""
    return page.evaluate(PINTADO_JS)


def main() -> int:
    # Los imports de furiedit, después de comun (que pone src/ en sys.path).
    from furiedit.readings import Token

    from furiedit import gramatica

    def falso(texto):
        """Corta por la palabra más larga del diccionario; lo demás, signo suelto."""
        out, i = [], 0
        while i < len(texto):
            for largo in range(min(4, len(texto) - i), 0, -1):
                t = texto[i:i + largo]
                if t in PALABRAS:
                    pos1, pos2, pos3, base = PALABRAS[t]
                    out.append(Token(i, t, None, base, pos1, pos2, pos3))
                    i += largo
                    break
            else:
                out.append(Token(i, texto[i], None, texto[i], "補助記号"))
                i += 1
        return out

    def preparar_analisis(page, contenido=DOC, tema="claro"):
        """Un documento nuevo (comun.preparar) y, además, el CSS del análisis, que lo pone Python al cargar."""
        preparar(page, contenido, tema=tema)
        page.evaluate("(css) => aplicarCSSAnalisis(css)", gramatica.css_analisis())
        page.wait_for_timeout(30)

    def analizar(page, terminaciones=True):
        """Lo mismo que MainWindow: datosAnalisis -> gramatica -> pintarAnalisis."""
        datos = page.evaluate("() => datosAnalisis()")
        tramos = gramatica.analizar_documento(datos["texto"], datos["cortes"], terminaciones, falso)
        ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [datos["version"], tramos])
        return datos, tramos, ok

    res = Resultados()
    SALIDA.mkdir(exist_ok=True)
    with abrir_chrome() as page:
        print("== Texto que se manda a Python ==")
        preparar_analisis(page)
        res.anota("CSS.highlights disponible", page.evaluate("() => analisisDisponible()"))
        datos = page.evaluate("() => datosAnalisis()")
        mismas = visible(page)  # el texto sin lecturas: lo que antes daba letras(editor)
        res.anota("el texto es el de letras() (sin lecturas ni anclas)",
                  datos["texto"] == mismas == LETRAS, datos["texto"])
        # Cortes: 2.º párrafo (14), tras el <br> (24) y el 3.er párrafo (30).
        res.anota("cortes de línea: párrafos, <br> y texto suelto", datos["cortes"] == [14, 24, 30],
                  str(datos["cortes"]))

        print("\n== Pintado ==")
        antes = html(page)
        _datos, tramos, ok = analizar(page)
        p_ = pintado(page)
        res.anota("pinta y devuelve true", ok)
        res.anota("el DOM no cambia (ni anclas ni <ruby>)", html(page) == antes)
        esperado = {
            "g-pronombre": ["私", "たち"], "g-particula": ["は", "を"],
            "g-sustantivo": ["今日", "元気", "日本語", "町"],  # 元気です: sustantivo + です
            "g-adverbio": ["とても"], "g-adjetivo-na": ["静", "かな"], "g-auxiliar": ["です"],
            "g-verbo": ["勉強", "します", "食", "べました"],
        }
        res.anota("cada color cae justo en su palabra (un Range por nodo de texto, sin la lectura)",
                  p_ == esperado, str(p_))
        # Comprobación general: el texto de cada tramo es el de la posición que dio Python.
        textos = page.evaluate(
            """(tramos) => {
                const t = pruebas.visible();
                return tramos.map(([a, b]) => t.slice(a, b));
            }""",
            tramos,
        )
        res.anota("todos los tramos cuadran con el texto de Python",
                  textos == [LETRAS[a:b] for a, b, _c in tramos])
        sin_rt = page.evaluate(
            """() => [...CSS.highlights.values()].every((h) => [...h].every((r) =>
                 r.startContainer === r.endContainer && r.startContainer.nodeType === 3 &&
                 !r.startContainer.parentElement.closest('rt')))"""
        )
        res.anota("ningún color toca el furigana (<rt>)", sin_rt)

        print("\n== Kanji fuera del plano básico (dos unidades en JS) ==")
        preparar_analisis(page, f"<div>𠮟る{R('本', 'ほん')}</div><div>{R('本', 'ほん')}です</div>")
        analizar(page)
        p_ = pintado(page)
        res.anota("𠮟る no descoloca lo que viene detrás",
                  p_.get("g-verbo") == ["𠮟る"] and p_.get("g-sustantivo") == ["本", "本"], str(p_))

        print("\n== Casillas, borrar, terminaciones ==")
        preparar_analisis(page)
        analizar(page)
        page.evaluate("() => mostrarCategorias(['verbo'])")
        res.anota("solo se ven las categorías marcadas", list(pintado(page)) == ["g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        res.anota("null = todas otra vez", len(pintado(page)) == 7)
        page.evaluate("() => mostrarCategorias(['verbo', 'sustantivo'])")
        analizar(page)
        res.anota("las casillas se respetan en el siguiente análisis",
                  sorted(pintado(page)) == ["g-sustantivo", "g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        analizar(page, terminaciones=False)
        p_ = pintado(page)
        res.anota("sin terminaciones: ます, まし, た salen como auxiliares",
                  p_.get("g-verbo") == ["勉強", "し", "食", "べ"] and "まし" in p_.get("g-auxiliar", []), str(p_))
        antes = html(page)
        page.evaluate("() => borrarAnalisis()")
        res.anota("Borrar análisis quita los colores y no toca el texto",
                  pintado(page) == {} and html(page) == antes)

        print("\n== Texto cambiado durante el análisis ==")
        preparar_analisis(page)
        datos = page.evaluate("() => datosAnalisis()")
        tramos = gramatica.analizar_documento(datos["texto"], datos["cortes"], True, falso)
        # Lo que hace el usuario al teclear (avisarCambio no está en window en el editor nuevo): un cambio de verdad.
        cursor(page, 0)
        page.keyboard.type("あ")
        page.wait_for_timeout(30)
        ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [datos["version"], tramos])
        res.anota("si el texto cambió, no pinta (devuelve false para reintentar)",
                  ok is False and pintado(page) == {})

        print("\n== Deshacer, cursor y escritura ==")
        preparar_analisis(page, "<div>静かな町</div>")
        cursor(page, 4)
        # Un solo paso de deshacer (al teclear, Chromium deshace letra a letra).
        page.evaluate("() => document.execCommand('insertText', false, 'です')")
        page.wait_for_timeout(50)
        analizar(page)
        c = (cursor(page), visible(page))
        res.anota("analizar no mueve el cursor", c == (6, "静かな町です"), str(c))
        deshacer(page)
        res.anota("Ctrl+Z deshace lo escrito, no el análisis (que no está en el historial)",
                  visible(page) == "静かな町", visible(page))
        preparar_analisis(page, "<div>静かな町</div>")
        analizar(page)
        cursor(page, 3)
        page.keyboard.type("大きい")
        p_ = pintado(page)
        # Los tramos siguen al texto con el mapping de ProseMirror (seguirAnalisis): el principio de un tramo se
        # queda detrás de lo que se escribe justo delante, así que 大きい no coge color hasta el próximo análisis.
        # Como los Range vivos de antes: lo escrito justo delante de una palabra entra en su tramo hasta el próximo
        # análisis (seguirAnalisis mapea el principio hacia atrás).
        res.anota("al escribir, los colores siguen a sus palabras (lo escrito delante coge el color del siguiente)",
                  p_.get("g-adjetivo-na") == ["静かな"] and p_.get("g-sustantivo") == ["大きい町"], str(p_))

        print("\n== Temas y colores ==")
        for tema in gramatica.TEMAS:
            preparar_analisis(page, tema=tema)
            vars_ = page.evaluate(
                """() => { const s = getComputedStyle(document.documentElement);
                           return [s.getPropertyValue('--papel').trim(), s.getPropertyValue('--tinta').trim()]; }"""
            )
            res.anota(f"tema {tema}: papel y tinta de gramatica.py = los de editor.html",
                      tuple(vars_) == gramatica.TEMAS[tema], str(vars_))
            analizar(page)
            page.locator("#editor").screenshot(path=str(SALIDA / f"fondo_{tema}.png"))
            page.evaluate("() => modoAnalisis('subrayado')")
            page.locator("#editor").screenshot(path=str(SALIDA / f"subrayado_{tema}.png"))
        peor = min(
            gramatica.contraste(t, gramatica.mezcla(gramatica.fondo(c, tema)[:7], pa,
                                                    int(gramatica.fondo(c, tema)[7:], 16) / 255))
            for tema, (pa, t) in gramatica.TEMAS.items() for c in gramatica.CLAVES
        )
        res.anota("contraste del texto sobre el color más flojo ≥ 4,5", peor >= 4.5, f"peor = {peor:.2f}")

        print("\n== Pantalla frente a PDF ==")
        preparar_analisis(page)
        caja = page.locator("#editor")
        limpio = caja.screenshot()
        analizar(page)
        con_fondo = caja.screenshot()
        page.evaluate("() => modoAnalisis('subrayado')")
        con_subrayado = caja.screenshot()
        res.anota("en pantalla se ve (fondo y subrayado son distintos)",
                  limpio != con_fondo and con_fondo != con_subrayado and limpio != con_subrayado)
        page.emulate_media(media="print")
        impreso = caja.screenshot()
        page.evaluate("() => modoAnalisis('fondo')")
        impreso_fondo = caja.screenshot()
        page.evaluate("() => borrarAnalisis()")
        impreso_limpio = caja.screenshot()
        page.emulate_media(media=None)
        res.anota("al imprimir (PDF) no sale el análisis", impreso == impreso_fondo == impreso_limpio)
        pdf = page.pdf(format="A4")
        res.anota("el PDF se genera", len(pdf) > 2000, f"{len(pdf)} bytes")
        analizar(page)
        exportado = html(page)
        res.anota("el HTML que se guarda/exporta no lleva nada del análisis",
                  "highlight" not in exportado and "g-" not in exportado)

        print("\n== Vertical ==")
        # Captura de la página: la del elemento sale mal recortada en vertical.
        preparar_analisis(page)
        page.evaluate("() => aplicarVista(true)")
        v_limpio = page.screenshot()
        analizar(page)
        v_fondo = page.screenshot(path=str(SALIDA / "vertical_fondo.png"))
        page.evaluate("() => modoAnalisis('subrayado')")
        v_sub = page.screenshot(path=str(SALIDA / "vertical_subrayado.png"))
        res.anota("en vertical pinta el fondo", len(pintado(page)) == 7 and v_fondo != v_limpio)
        # Chromium no pinta el subrayado de ::highlight en vertical: ahí se queda el fondo.
        res.anota("en vertical, «subrayado» se ve como fondo (no desaparece)", v_sub == v_fondo)

        print("\n== Rendimiento (texto largo) ==")
        parrafo = (
            f"<div>{R('私', 'わたし')}たちは{R('日本語', 'にほんご')}を{R('勉強', 'べんきょう')}します。"
            f"{R('今日', 'きょう')}はとても{R('元気', 'げんき')}です。{R('静', 'しず')}かな{R('町', 'まち')}で"
            f"{R('食', 'た')}べました。</div>"
        )
        # Escribir 30 letras dentro del primer párrafo: la letra n-1 (la n ya es del párrafo siguiente: cursor(n)
        # va al principio de este).
        letras_parrafo = len("私たちは日本語を勉強します。今日はとても元気です。静かな町で食べました。")
        escribir_js = """() => { const a = performance.now();
                                 for (let i = 0; i < 30; i++) document.execCommand('insertText', false, 'あ');
                                 return performance.now() - a; }"""
        for n in (100, 1000):
            preparar_analisis(page, parrafo * n)
            ms_datos = page.evaluate(
                "() => { const a = performance.now(); datosAnalisis(); return performance.now() - a; }"
            )
            datos = page.evaluate("() => datosAnalisis()")
            t1 = time.perf_counter()
            tramos = gramatica.analizar_documento(datos["texto"], datos["cortes"], True, falso)
            t2 = time.perf_counter()
            ms_pintar = page.evaluate(
                "([v, t]) => { const a = performance.now(); pintarAnalisis(v, t); return performance.now() - a; }",
                [datos["version"], tramos],
            )
            page.wait_for_timeout(50)
            # Escribir con el análisis puesto: 30 letras al final del primer párrafo.
            cursor(page, letras_parrafo - 1)
            ms_escribir = page.evaluate(escribir_js)
            print(f"  {len(datos['texto']):>6} letras, {len(tramos):>5} palabras: "
                  f"datosAnalisis {ms_datos:.0f} ms, "
                  f"Python sin MeCab {1000 * (t2 - t1):.0f} ms, pintar {ms_pintar:.0f} ms, "
                  f"30 teclas {ms_escribir:.0f} ms")
            if n == 1000:
                page.evaluate("() => borrarAnalisis()")
                cursor(page, letras_parrafo - 1 + 30)  # el mismo sitio: tras las 30 letras de antes
                ms_sin = page.evaluate(escribir_js)
                print(f"  (las mismas 30 teclas sin análisis: {ms_sin:.0f} ms)")
                res.anota("con 36 000 letras, pintar tarda menos de 1 s", ms_pintar < 1000, f"{ms_pintar:.0f} ms")
                res.anota("escribir con el análisis puesto no se nota (< 2× sin él + 50 ms)",
                          ms_escribir < 2 * ms_sin + 50, f"{ms_escribir:.0f} frente a {ms_sin:.0f} ms")

    print(f"Capturas en {SALIDA}")
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
