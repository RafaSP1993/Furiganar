"""Análisis gramatical (Fase 6d, sección 8): pintado con CSS.highlights.

Carga `editor.html` a pelo en Chrome (sin Qt), como prueba_formato.py. MeCab no
hace falta: un analizador falso con un puñado de palabras da los tokens, y el
resto (agrupar, posiciones UTF-16, CSS) es el gramatica.py de verdad.

Comprueba: que el texto y los cortes de línea que se mandan a Python cuadran
con letras(); que los colores caen justo en su palabra con furigana, anclas y
kanji de dos unidades; que no se toca el DOM ni el deshacer; casillas, modos,
temas; que el PDF sale sin análisis; y mide el tiempo con textos largos.

Uso:  python tests/prueba_analisis_gramatical.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from furiedit import gramatica  # noqa: E402
from furiedit.readings import Token  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"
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


R = lambda base, rt: f"<ruby>{base}<rt>{rt}</rt></ruby>"  # noqa: E731

DOC = (
    f"<div>{R('私', 'わたし')}たちは{R('今日', 'きょう')}とても{R('元気', 'げんき')}です。</div>"
    f"<div>{R('日本語', 'にほんご')}を{R('勉強', 'べんきょう')}します。<br>{R('食', 'た')}べました。</div>"
    f"{R('静', 'しず')}かな{R('町', 'まち')}"
)
LETRAS = "私たちは今日とても元気です。日本語を勉強します。食べました。静かな町"

RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, url, html=DOC, tema="claro"):
    page.goto(url)
    page.evaluate(
        """([html, css, tema]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSAnalisis(css);   // lo hace Python al cargar el editor
            aplicarTema(tema);
            document.title = "FuriEdit";
            editor.focus();
        }""",
        [html, gramatica.css_analisis(), tema],
    )
    page.wait_for_timeout(30)


def analizar(page, terminaciones=True):
    """Lo mismo que MainWindow: datosAnalisis -> gramatica -> pintarAnalisis."""
    datos = page.evaluate("() => datosAnalisis()")
    tramos = gramatica.analizar_documento(datos["texto"], datos["cortes"], terminaciones, falso)
    ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [datos["version"], tramos])
    return datos, tramos, ok


def pintado(page):
    """{categoría: [texto de cada palabra]} tal como lo cubren los Highlight."""
    return page.evaluate(
        """() => {
            const out = {};
            for (const [nombre, h] of CSS.highlights) {
                out[nombre] = [...h].map((r) => r.toString());
            }
            return out;
        }"""
    )


def html(page):
    return page.evaluate("() => editor.innerHTML")


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    SALIDA.mkdir(exist_ok=True)
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})

        print("== Texto que se manda a Python ==")
        preparar(page, url)
        anota("CSS.highlights disponible", page.evaluate("() => analisisDisponible()"))
        datos = page.evaluate("() => datosAnalisis()")
        mismas = page.evaluate("() => letras(editor).map(([n, k]) => n.data[k]).join('')")
        anota("el texto es el de letras() (sin lecturas ni anclas)",
              datos["texto"] == mismas == LETRAS, datos["texto"])
        # Cortes: 2.º párrafo (14), tras el <br> (24) y el texto suelto final (30).
        anota("cortes de línea: párrafos, <br> y texto suelto", datos["cortes"] == [14, 24, 30],
              str(datos["cortes"]))

        print("\n== Pintado ==")
        antes = html(page)
        _datos, tramos, ok = analizar(page)
        p_ = pintado(page)
        anota("pinta y devuelve true", ok)
        anota("el DOM no cambia (ni anclas ni <ruby>)", html(page) == antes)
        esperado = {
            "g-pronombre": ["私", "たち"], "g-particula": ["は", "を"],
            "g-sustantivo": ["今日", "元気", "日本語", "町"],  # 元気です: sustantivo + です
            "g-adverbio": ["とても"], "g-adjetivo-na": ["静", "かな"], "g-auxiliar": ["です"],
            "g-verbo": ["勉強", "します", "食", "べました"],
        }
        anota("cada color cae justo en su palabra (un Range por nodo de texto, sin la lectura)",
              p_ == esperado, str(p_))
        # Comprobación general: el texto de cada tramo es el de la posición que dio Python.
        textos = page.evaluate(
            """(tramos) => {
                const ls = letras(editor);
                return tramos.map(([a, b]) => ls.slice(a, b).map(([n, k]) => n.data[k]).join(''));
            }""",
            tramos,
        )
        anota("todos los tramos cuadran con el texto de Python",
              textos == [LETRAS[a:b] for a, b, _c in tramos])
        sin_rt = page.evaluate(
            """() => [...CSS.highlights.values()].every((h) => [...h].every((r) =>
                 r.startContainer === r.endContainer && r.startContainer.nodeType === 3 &&
                 !r.startContainer.parentElement.closest('rt')))"""
        )
        anota("ningún color toca el furigana (<rt>)", sin_rt)

        print("\n== Kanji fuera del plano básico (dos unidades en JS) ==")
        preparar(page, url, f"<div>𠮟る{R('本', 'ほん')}</div><div>{R('本', 'ほん')}です</div>")
        analizar(page)
        p_ = pintado(page)
        anota("𠮟る no descoloca lo que viene detrás",
              p_.get("g-verbo") == ["𠮟る"] and p_.get("g-sustantivo") == ["本", "本"], str(p_))

        print("\n== Casillas, borrar, terminaciones ==")
        preparar(page, url)
        analizar(page)
        page.evaluate("() => mostrarCategorias(['verbo'])")
        anota("solo se ven las categorías marcadas", list(pintado(page)) == ["g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        anota("null = todas otra vez", len(pintado(page)) == 7)
        page.evaluate("() => mostrarCategorias(['verbo', 'sustantivo'])")
        analizar(page)
        anota("las casillas se respetan en el siguiente análisis",
              sorted(pintado(page)) == ["g-sustantivo", "g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        analizar(page, terminaciones=False)
        p_ = pintado(page)
        anota("sin terminaciones: ます, まし, た salen como auxiliares",
              p_.get("g-verbo") == ["勉強", "し", "食", "べ"] and "まし" in p_.get("g-auxiliar", []), str(p_))
        antes = html(page)
        page.evaluate("() => borrarAnalisis()")
        anota("Borrar análisis quita los colores y no toca el texto",
              pintado(page) == {} and html(page) == antes)

        print("\n== Texto cambiado durante el análisis ==")
        preparar(page, url)
        datos = page.evaluate("() => datosAnalisis()")
        tramos = gramatica.analizar_documento(datos["texto"], datos["cortes"], True, falso)
        page.evaluate("() => avisarCambio()")  # lo que hace el evento input al teclear
        ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [datos["version"], tramos])
        anota("si el texto cambió, no pinta (devuelve false para reintentar)",
              ok is False and pintado(page) == {})

        print("\n== Deshacer, cursor y escritura ==")
        preparar(page, url, "<div>静かな町</div>")
        page.evaluate("() => { const t = editor.firstChild.firstChild; ponerCursor(t, 4); }")
        # Un solo paso de deshacer (al teclear, Chromium deshace letra a letra).
        page.evaluate("() => document.execCommand('insertText', false, 'です')")
        analizar(page)
        cursor = page.evaluate("() => { const s = getSelection(); return [s.focusNode.data, s.focusOffset]; }")
        anota("analizar no mueve el cursor", cursor == ["静かな町です", 6], str(cursor))
        page.keyboard.press("Control+z")
        anota("Ctrl+Z deshace lo escrito, no el análisis (que no está en el historial)",
              page.evaluate("() => editor.textContent") == "静かな町", page.evaluate("() => editor.textContent"))
        preparar(page, url, "<div>静かな町</div>")
        analizar(page)
        page.evaluate("() => { const t = editor.firstChild.firstChild; ponerCursor(t, 3); }")
        page.keyboard.type("大きい")
        p_ = pintado(page)
        # Los Range son vivos: siguen a su palabra. Lo escrito justo delante de
        # una palabra entra en su Range (regla del DOM) hasta el próximo análisis.
        anota("al escribir, los colores siguen a sus palabras (lo escrito delante coge el color del siguiente)",
              p_.get("g-adjetivo-na") == ["静かな"] and p_.get("g-sustantivo") == ["大きい町"], str(p_))

        print("\n== Temas y colores ==")
        for tema in gramatica.TEMAS:
            preparar(page, url, tema=tema)
            vars_ = page.evaluate(
                """() => { const s = getComputedStyle(document.documentElement);
                           return [s.getPropertyValue('--papel').trim(), s.getPropertyValue('--tinta').trim()]; }"""
            )
            anota(f"tema {tema}: papel y tinta de gramatica.py = los de editor.html",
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
        anota("contraste del texto sobre el color más flojo ≥ 4,5", peor >= 4.5, f"peor = {peor:.2f}")

        print("\n== Pantalla frente a PDF ==")
        preparar(page, url)
        caja = page.locator("#editor")
        limpio = caja.screenshot()
        analizar(page)
        con_fondo = caja.screenshot()
        page.evaluate("() => modoAnalisis('subrayado')")
        con_subrayado = caja.screenshot()
        anota("en pantalla se ve (fondo y subrayado son distintos)",
              limpio != con_fondo and con_fondo != con_subrayado and limpio != con_subrayado)
        page.emulate_media(media="print")
        impreso = caja.screenshot()
        page.evaluate("() => modoAnalisis('fondo')")
        impreso_fondo = caja.screenshot()
        page.evaluate("() => borrarAnalisis()")
        impreso_limpio = caja.screenshot()
        page.emulate_media(media=None)
        anota("al imprimir (PDF) no sale el análisis", impreso == impreso_fondo == impreso_limpio)
        pdf = page.pdf(format="A4")
        anota("el PDF se genera", len(pdf) > 2000, f"{len(pdf)} bytes")
        analizar(page)
        exportado = page.evaluate("() => htmlDocumento()")
        anota("el HTML que se guarda/exporta no lleva nada del análisis",
              "highlight" not in exportado and "g-" not in exportado)

        print("\n== Vertical ==")
        # Captura de la página: la del elemento sale mal recortada en vertical.
        preparar(page, url)
        page.evaluate("() => aplicarVista(true)")
        v_limpio = page.screenshot()
        analizar(page)
        v_fondo = page.screenshot(path=str(SALIDA / "vertical_fondo.png"))
        page.evaluate("() => modoAnalisis('subrayado')")
        v_sub = page.screenshot(path=str(SALIDA / "vertical_subrayado.png"))
        anota("en vertical pinta el fondo", len(pintado(page)) == 7 and v_fondo != v_limpio)
        # Chromium no pinta el subrayado de ::highlight en vertical: ahí se queda el fondo.
        anota("en vertical, «subrayado» se ve como fondo (no desaparece)", v_sub == v_fondo)

        print("\n== Rendimiento (texto largo) ==")
        parrafo = (
            f"<div>{R('私', 'わたし')}たちは{R('日本語', 'にほんご')}を{R('勉強', 'べんきょう')}します。"
            f"{R('今日', 'きょう')}はとても{R('元気', 'げんき')}です。{R('静', 'しず')}かな{R('町', 'まち')}で"
            f"{R('食', 'た')}べました。</div>"
        )
        for n in (100, 1000):
            preparar(page, url, parrafo * n)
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
            ms_escribir = page.evaluate(
                """() => { const t = editor.firstChild.lastChild; ponerCursor(t, t.length);
                           const a = performance.now();
                           for (let i = 0; i < 30; i++) document.execCommand('insertText', false, 'あ');
                           return performance.now() - a; }"""
            )
            print(f"  {len(datos['texto']):>6} letras, {len(tramos):>5} palabras: "
                  f"datosAnalisis {ms_datos:.0f} ms, "
                  f"Python sin MeCab {1000 * (t2 - t1):.0f} ms, pintar {ms_pintar:.0f} ms, "
                  f"30 teclas {ms_escribir:.0f} ms")
            if n == 1000:
                page.evaluate("() => borrarAnalisis()")
                ms_sin = page.evaluate(
                    """() => { const t = editor.firstChild.lastChild; ponerCursor(t, t.length);
                               const a = performance.now();
                               for (let i = 0; i < 30; i++) document.execCommand('insertText', false, 'あ');
                               return performance.now() - a; }"""
                )
                print(f"  (las mismas 30 teclas sin análisis: {ms_sin:.0f} ms)")
                anota("con 36 000 letras, pintar tarda menos de 1 s", ms_pintar < 1000, f"{ms_pintar:.0f} ms")
                anota("escribir con el análisis puesto no se nota (< 2× sin él + 50 ms)",
                      ms_escribir < 2 * ms_sin + 50, f"{ms_escribir:.0f} frente a {ms_sin:.0f} ms")

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    print(f"Capturas en {SALIDA}")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
