"""Grammatical analysis in the editor: painting with CSS.highlights."""
import pathlib
import sys
import tempfile
import time

from common import Results, cursor, html, open_chrome, prepare, undo, visible

OUTPUT = pathlib.Path(tempfile.gettempdir()) / "furiganar_grammar_analysis"

WORDS = {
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
LETTERS = "私たちは今日とても元気です。日本語を勉強します。食べました。静かな町"

HIGHLIGHTS_JS = """() => {
    const out = {};
    for (const [nombre, h] of CSS.highlights) {
        out[nombre] = [...h].map((r) => r.toString());
    }
    return out;
}"""


def painted(page):
    """Return the text covered by each Highlight, grouped by category."""
    return page.evaluate(HIGHLIGHTS_JS)


def main() -> int:
    from furiganar import grammar
    from furiganar.readings import Token

    def fake_analyzer(text):
        """Tokenize by the longest dictionary word; other characters become single tokens."""
        out, i = [], 0
        while i < len(text):
            for length in range(min(4, len(text) - i), 0, -1):
                t = text[i:i + length]
                if t in WORDS:
                    pos1, pos2, pos3, base = WORDS[t]
                    out.append(Token(i, t, None, base, pos1, pos2, pos3))
                    i += length
                    break
            else:
                out.append(Token(i, text[i], None, text[i], "補助記号"))
                i += 1
        return out

    def prepare_analysis(page, content=DOC, theme="claro"):
        """Prepare a new document (comun.prepare) plus the analysis CSS injected by Python, in background mode."""
        prepare(page, content, tema=theme)
        page.evaluate("(css) => aplicarCSSAnalisis(css)", grammar.analysis_css())
        page.evaluate("() => modoAnalisis('fondo')")  # a previous check may have left the underline mode on
        page.wait_for_timeout(30)

    def analyze(page, endings=True):
        """Run the same steps as MainWindow: datosAnalisis -> grammar -> pintarAnalisis."""
        data = page.evaluate("() => datosAnalisis()")
        runs = grammar.analyze_document(data["texto"], data["cortes"], endings, fake_analyzer)
        ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [data["version"], runs])
        return data, runs, ok

    res = Results()
    OUTPUT.mkdir(exist_ok=True)
    with open_chrome() as page:
        print("== Texto que se manda a Python ==")
        prepare_analysis(page)
        res.check("CSS.highlights disponible", page.evaluate("() => analisisDisponible()"))
        data = page.evaluate("() => datosAnalisis()")
        same_text = visible(page)
        res.check("el texto es el de letras() (sin lecturas ni anclas)",
                  data["texto"] == same_text == LETTERS, data["texto"])
        res.check("cortes de línea: párrafos, <br> y texto suelto", data["cortes"] == [14, 24, 30],
                  str(data["cortes"]))

        print("\n== Pintado ==")
        before = html(page)
        _data, runs, ok = analyze(page)
        p_ = painted(page)
        res.check("pinta y devuelve true", ok)
        res.check("el DOM no cambia (ni anclas ni <ruby>)", html(page) == before)
        expected = {
            "g-pronombre": ["私", "たち"], "g-particula": ["は", "を"],
            "g-sustantivo": ["今日", "元気", "日本語", "町"],
            "g-adverbio": ["とても"], "g-adjetivo-na": ["静", "かな"], "g-auxiliar": ["です"],
            "g-verbo": ["勉強", "します", "食", "べました"],
        }
        res.check("cada color cae justo en su palabra (un Range por nodo de texto, sin la lectura)",
                  p_ == expected, str(p_))
        texts = page.evaluate(
            """(tramos) => {
                const t = pruebas.visible();
                return tramos.map(([a, b]) => t.slice(a, b));
            }""",
            runs,
        )
        res.check("todos los tramos cuadran con el texto de Python",
                  texts == [LETTERS[a:b] for a, b, _c in runs])
        without_rt = page.evaluate(
            """() => [...CSS.highlights.values()].every((h) => [...h].every((r) =>
                 r.startContainer === r.endContainer && r.startContainer.nodeType === 3 &&
                 !r.startContainer.parentElement.closest('rt')))"""
        )
        res.check("ningún color toca el furigana (<rt>)", without_rt)

        print("\n== Kanji fuera del plano básico (dos unidades en JS) ==")
        prepare_analysis(page, f"<div>𠮟る{R('本', 'ほん')}</div><div>{R('本', 'ほん')}です</div>")
        analyze(page)
        p_ = painted(page)
        res.check("𠮟る no descoloca lo que viene detrás",
                  p_.get("g-verbo") == ["𠮟る"] and p_.get("g-sustantivo") == ["本", "本"], str(p_))

        print("\n== Casillas, borrar, endings ==")
        prepare_analysis(page)
        analyze(page)
        page.evaluate("() => mostrarCategorias(['verbo'])")
        res.check("solo se ven las categorías marcadas", list(painted(page)) == ["g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        res.check("null = todas otra vez", len(painted(page)) == 7)
        page.evaluate("() => mostrarCategorias(['verbo', 'sustantivo'])")
        analyze(page)
        res.check("las casillas se respetan en el siguiente análisis",
                  sorted(painted(page)) == ["g-sustantivo", "g-verbo"])
        page.evaluate("() => mostrarCategorias(null)")
        analyze(page, endings=False)
        p_ = painted(page)
        res.check("sin endings: ます, まし, た salen como auxiliares",
                  p_.get("g-verbo") == ["勉強", "し", "食", "べ"] and "まし" in p_.get("g-auxiliar", []), str(p_))
        before = html(page)
        page.evaluate("() => borrarAnalisis()")
        res.check("Borrar análisis quita los colores y no toca el texto",
                  painted(page) == {} and html(page) == before)

        print("\n== Texto cambiado durante el análisis ==")
        prepare_analysis(page)
        data = page.evaluate("() => datosAnalisis()")
        runs = grammar.analyze_document(data["texto"], data["cortes"], True, fake_analyzer)
        cursor(page, 0)
        page.keyboard.type("あ")
        page.wait_for_timeout(30)
        ok = page.evaluate("([v, t]) => pintarAnalisis(v, t)", [data["version"], runs])
        res.check("si el texto cambió, no pinta (devuelve false para reintentar)",
                  ok is False and painted(page) == {})

        print("\n== Deshacer, cursor y escritura ==")
        prepare_analysis(page, "<div>静かな町</div>")
        cursor(page, 4)
        page.evaluate("() => document.execCommand('insertText', false, 'です')")
        page.wait_for_timeout(50)
        analyze(page)
        c = (cursor(page), visible(page))
        res.check("analizar no mueve el cursor", c == (6, "静かな町です"), str(c))
        undo(page)
        res.check("Ctrl+Z deshace lo escrito, no el análisis (que no está en el historial)",
                  visible(page) == "静かな町", visible(page))
        prepare_analysis(page, "<div>静かな町</div>")
        analyze(page)
        cursor(page, 3)
        page.keyboard.type("大きい")
        p_ = painted(page)
        res.check("al write, los colores siguen a sus palabras (lo escrito delante coge el color del siguiente)",
                  p_.get("g-adjetivo-na") == ["静かな"] and p_.get("g-sustantivo") == ["大きい町"], str(p_))

        print("\n== Temas y colores ==")
        for theme in grammar.THEMES:
            prepare_analysis(page, theme=theme)
            css_vars = page.evaluate(
                """() => { const s = getComputedStyle(document.documentElement);
                           return [s.getPropertyValue('--papel').trim(), s.getPropertyValue('--tinta').trim()]; }"""
            )
            res.check(f"tema {theme}: papel y tinta de gramatica.py = los de editor.html",
                      tuple(css_vars) == grammar.THEMES[theme], str(css_vars))
            analyze(page)
            page.locator("#editor").screenshot(path=str(OUTPUT / f"background_{theme}.png"))
            page.evaluate("() => modoAnalisis('subrayado')")
            page.locator("#editor").screenshot(path=str(OUTPUT / f"subrayado_{theme}.png"))
        worst = min(
            grammar.contrast(t, grammar.blend(grammar.background(c, theme)[:7], pa,
                                                    int(grammar.background(c, theme)[7:], 16) / 255))
            for theme, (pa, t) in grammar.THEMES.items() for c in grammar.CATEGORY_KEYS
        )
        res.check("contrast del texto sobre el color más flojo ≥ 4,5", worst >= 4.5, f"peor = {worst:.2f}")

        print("\n== Pantalla frente a PDF ==")
        prepare_analysis(page)
        editor_box = page.locator("#editor")
        clean = editor_box.screenshot()
        analyze(page)
        with_background = editor_box.screenshot()
        page.evaluate("() => modoAnalisis('subrayado')")
        with_underline = editor_box.screenshot()
        res.check("en pantalla se ve (background y subrayado son distintos)",
                  clean != with_background and with_background != with_underline and clean != with_underline)
        page.emulate_media(media="print")
        printed = editor_box.screenshot()
        page.evaluate("() => modoAnalisis('background')")
        printed_background = editor_box.screenshot()
        page.evaluate("() => borrarAnalisis()")
        printed_clean = editor_box.screenshot()
        page.emulate_media(media=None)
        res.check("al imprimir (PDF) no sale el análisis", printed == printed_background == printed_clean)
        pdf = page.pdf(format="A4")
        res.check("el PDF se genera", len(pdf) > 2000, f"{len(pdf)} bytes")
        analyze(page)
        exported = html(page)
        res.check("el HTML que se guarda/exporta no lleva nada del análisis",
                  "highlight" not in exported and "g-" not in exported)

        print("\n== Vertical ==")
        # Two frames after each change: on a slower PC the screenshot could come before the vertical layout or the paint.
        next_frames = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
        prepare_analysis(page)
        page.evaluate("() => aplicarVista(true)")
        page.evaluate(next_frames)
        v_clean = page.screenshot()
        _, _, v_painted = analyze(page)
        page.evaluate(next_frames)
        v_background = page.screenshot(path=str(OUTPUT / "vertical_background.png"))
        page.evaluate("() => modoAnalisis('subrayado')")
        page.evaluate(next_frames)
        v_sub = page.screenshot(path=str(OUTPUT / "vertical_subrayado.png"))
        n = len(painted(page))
        res.check("en vertical pinta el background", v_painted and n == 7 and v_background != v_clean,
                  f"pintarAnalisis={v_painted}, categorías={n}, captura distinta={v_background != v_clean}")
        res.check("en vertical, «subrayado» se ve como background (no desaparece)", v_sub == v_background)

        print("\n== Rendimiento (texto largo) ==")
        paragraph = (
            f"<div>{R('私', 'わたし')}たちは{R('日本語', 'にほんご')}を{R('勉強', 'べんきょう')}します。"
            f"{R('今日', 'きょう')}はとても{R('元気', 'げんき')}です。{R('静', 'しず')}かな{R('町', 'まち')}で"
            f"{R('食', 'た')}べました。</div>"
        )
        paragraph_letters = len("私たちは日本語を勉強します。今日はとても元気です。静かな町で食べました。")
        write_js = """() => { const a = performance.now();
                                 for (let i = 0; i < 30; i++) document.execCommand('insertText', false, 'あ');
                                 return performance.now() - a; }"""
        for n in (100, 1000):
            prepare_analysis(page, paragraph * n)
            ms_data = page.evaluate(
                "() => { const a = performance.now(); datosAnalisis(); return performance.now() - a; }"
            )
            data = page.evaluate("() => datosAnalisis()")
            t1 = time.perf_counter()
            runs = grammar.analyze_document(data["texto"], data["cortes"], True, fake_analyzer)
            t2 = time.perf_counter()
            ms_paint = page.evaluate(
                "([v, t]) => { const a = performance.now(); pintarAnalisis(v, t); return performance.now() - a; }",
                [data["version"], runs],
            )
            page.wait_for_timeout(50)
            cursor(page, paragraph_letters - 1)
            ms_write = page.evaluate(write_js)
            print(f"  {len(data['texto']):>6} letras, {len(runs):>5} palabras: "
                  f"datosAnalisis {ms_data:.0f} ms, "
                  f"Python sin MeCab {1000 * (t2 - t1):.0f} ms, pintar {ms_paint:.0f} ms, "
                  f"30 teclas {ms_write:.0f} ms")
            if n == 1000:
                page.evaluate("() => borrarAnalisis()")
                cursor(page, paragraph_letters - 1 + 30)
                ms_without = page.evaluate(write_js)
                print(f"  (las mismas 30 teclas sin análisis: {ms_without:.0f} ms)")
                res.check("con 36 000 letras, pintar tarda menos de 1 s", ms_paint < 1000, f"{ms_paint:.0f} ms")
                res.check("write con el análisis puesto no se nota (< 2× sin él + 50 ms)",
                          ms_write < 2 * ms_without + 50, f"{ms_write:.0f} frente a {ms_without:.0f} ms")

    print(f"Capturas en {OUTPUT}")
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
