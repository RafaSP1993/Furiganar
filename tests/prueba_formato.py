"""Barra de formato: negrita, subrayado y puntos de énfasis (Fase 6c, sección 7).

Carga `editor.html` a pelo en Chrome (sin Qt ni el Python de la app), igual que
`prueba_cursor_furigana.py`, y comprueba lo que más fácil se rompe: que el
formato coge la palabra con furigana entera, que Ctrl+Z lo deshace de una vez,
que el cursor y las anclas siguen bien, y que el PDF sale igual.

Uso:  python tests/prueba_formato.py [ruta/editor.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

# El CSS de los resaltados lo genera Python, igual que en la app: así se
# comprueba de verdad que lo que escribe document.css_de_datos funciona.
from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

# Letras visibles (sin las lecturas):  私 は 今 日 と て も 元 気 で す 。
#                                      0  1  2  3  4  5  6  7  8  9  10 11
TEXTO = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>"
TODO = "私は今日とても元気です。"

# Párrafo que EMPIEZA por una palabra con furigana: es el caso que rompía el
# párrafo al dar formato y el que no dejaba seleccionar la primera palabra.
INICIO_RUBY = (
    "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、ひらがな、カタカナ、"
    "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>組<rt>く</rt></ruby>み"
    "<ruby>合<rt>あ</rt></ruby>わせて<ruby>構成<rt>こうせい</rt></ruby>されます。</div>"
)
INICIO_TEXTO = "日本語のテキストは、ひらがな、カタカナ、漢字を組み合わせて構成されます。"

RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + (f" — {detalle}" if detalle else ""))


def preparar(page, url, html=TEXTO):
    page.goto(url)
    page.evaluate(
        """([html, css]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);   // lo hace Python al abrir el documento
            aplicarTema("claro");
            document.title = "FuriEdit";
            editor.focus();
        }""",
        [html, css_de_datos(DATOS_POR_DEFECTO)],
    )
    page.wait_for_timeout(50)


def caja(page, selector, n=0):
    return page.evaluate(
        """([sel, n]) => {
            const r = document.querySelectorAll(sel)[n].getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2,
                    top: r.top, bottom: r.bottom, left: r.left, right: r.right};
        }""",
        [selector, n],
    )


def elegir(page, ini, fin):
    """Selecciona las letras visibles [ini, fin)."""
    page.evaluate("([a, b]) => seleccionar(rangoLetras(editor, a, b))", [ini, fin])


def html(page):
    return page.evaluate("() => editor.innerHTML.replaceAll('\\u200b', '')")


def visible(page):
    """El texto que se lee, sin las lecturas ni las anclas."""
    return page.evaluate(
        """() => {
            const c = editor.cloneNode(true);
            c.querySelectorAll('rt, rp').forEach((n) => n.remove());
            return c.textContent.replaceAll('\\u200b', '');
        }"""
    )


def estado(page):
    return page.evaluate("() => formatoSeleccion()")


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})

        print("== Negrita, subrayado y puntos de énfasis ==")
        # Texto suelto, sin furigana por medio.
        preparar(page, url)
        elegir(page, 4, 7)  # とても
        r = page.evaluate("() => formatear('negrita', null)")
        anota("negrita sobre texto suelto",
              r == "ok" and "<b>とても</b>" in html(page) and visible(page) == TODO,
              html(page))

        # Alternar: con todo en negrita, se quita.
        r2 = page.evaluate("() => formatear('negrita', null)")
        anota("volver a pulsar quita la negrita",
              r2 == "ok" and "<b>" not in html(page) and visible(page) == TODO, html(page))

        # La selección se conserva: así se puede aplicar otro formato encima.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        anota("la selección sigue puesta tras dar formato",
              page.evaluate("() => window.getSelection().toString()") == "とても",
              repr(page.evaluate("() => window.getSelection().toString()")))
        page.evaluate("() => formatear('subrayado', null)")
        h = html(page)
        anota("negrita y subrayado a la vez",
              ("<u><b>とても</b></u>" in h or "<b><u>とても</u></b>" in h) and visible(page) == TODO, h)

        print("\n== La palabra con furigana entra entera ==")
        # Selección que empieza dentro de 今日 y acaba dentro de 元気.
        preparar(page, url)
        elegir(page, 3, 8)
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        enteros = page.evaluate(
            """() => Array.from(editor.querySelectorAll('ruby')).map((ruby) => ({
                   base: baseDe(ruby),
                   lectura: ruby.querySelector('rt') ? ruby.querySelector('rt').textContent : '',
                   negrita: !!ruby.closest('b'),
                   peso: getComputedStyle(ruby).fontWeight,
               }))"""
        )
        anota("las dos palabras con furigana quedan enteras y en negrita",
              enteros == [
                  {"base": "今日", "lectura": "きょう", "negrita": True, "peso": "700"},
                  {"base": "元気", "lectura": "げんき", "negrita": True, "peso": "700"},
              ],
              repr(enteros))
        anota("no se parte ningún <ruby> ni ninguna lectura",
              h.count("<ruby>") == 2 and h.count("<rt>") == 2 and visible(page) == TODO, h)
        anota("la negrita no se come las letras de fuera",
              "私は" in h.split("<b>")[0] and "です。" in h.split("</b>")[-1], h)

        # El furigana de una palabra en negrita también se ve en negrita (va
        # dentro del <b>), pero sin puntos de énfasis cuando toca (más abajo).
        preparar(page, url)
        elegir(page, 2, 4)  # 今日 justo
        page.evaluate("() => formatear('negrita', null)")
        anota("la lectura de una palabra en negrita también está dentro",
              page.evaluate("() => !!document.querySelector('rt').closest('b')"))

        print("\n== Puntos de énfasis (傍点) ==")
        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatear('bouten', null)")
        est = page.evaluate(
            """() => {
                const em = editor.querySelector('em.bouten');
                const rt = editor.querySelector('rt');
                const s = em ? getComputedStyle(em) : null;
                return {
                    hay: !!em,
                    estilo: s ? s.fontStyle : "",
                    marca: s ? (s.webkitTextEmphasis || s.textEmphasis || "") : "",
                    sitio: s ? (s.webkitTextEmphasisPosition || s.textEmphasisPosition) : "",
                    lectura: rt ? (getComputedStyle(rt).webkitTextEmphasisStyle
                                   || getComputedStyle(rt).textEmphasisStyle) : "",
                };
            }"""
        )
        anota("<em class=\"bouten\"> con puntos sesame y sin cursiva",
              est["hay"] and est["estilo"] == "normal" and "sesame" in est["marca"], repr(est))
        anota("en horizontal los puntos van debajo (no chocan con el furigana)",
              "under" in est["sitio"], est["sitio"])
        anota("la lectura no lleva puntos de énfasis",
              est["lectura"] in ("none", ""), est["lectura"])

        # En vertical, los puntos pasan al lado derecho (como en los libros).
        # Chrome no devuelve el «right» porque es el lado predeterminado: solo
        # aparece en el valor calculado si se pide «left» (comprobado).
        page.evaluate("() => aplicarVista(true)")
        page.wait_for_timeout(60)
        sitio = page.evaluate(
            "() => { const s = getComputedStyle(editor.querySelector('em.bouten'));"
            " return s.webkitTextEmphasisPosition || s.textEmphasisPosition; }"
        )
        anota("en vertical los puntos van a la derecha (no a la izquierda)",
              "left" not in sitio, sitio)

        print("\n== Deshacer ==")
        preparar(page, url)
        antes = html(page)
        elegir(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        page.wait_for_timeout(60)
        page.keyboard.press("Control+z")
        page.wait_for_timeout(150)
        anota("Ctrl+Z deshace la negrita de una vez",
              "<b>" not in html(page) and visible(page) == TODO,
              f"antes={antes!r} ahora={html(page)!r}")

        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['negrita', true], ['subrayado', true], "
                      "['bouten', true], ['tamano', '24pt']])")
        page.wait_for_timeout(60)
        con_todo = html(page)
        page.keyboard.press("Control+z")
        page.wait_for_timeout(150)
        anota("varios formatos de golpe se deshacen en un solo paso",
              all(t in con_todo for t in ("<b>", "<u>", "bouten", "24pt"))
              and "<b>" not in html(page) and "24pt" not in html(page),
              html(page))

        print("\n== Estado de la barra ==")
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        elegir(page, 4, 7)
        e1 = estado(page)
        elegir(page, 0, 12)
        e2 = estado(page)
        elegir(page, 9, 11)
        e3 = estado(page)
        anota("con todo en negrita el botón sale marcado", e1["negrita"] is True, repr(e1))
        anota("con parte en negrita sale sin marcar", e2["negrita"] is False, repr(e2))
        anota("sin negrita sale sin marcar", e3["negrita"] is False, repr(e3))
        anota("el tamaño se devuelve en puntos", e3["tamano"] == 15, repr(e3["tamano"]))

        print("\n== Quitar el formato de una parte ==")
        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatear('negrita', null)")
        elegir(page, 4, 7)  # とても, en medio de la línea en negrita
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        partes = page.evaluate(
            """() => {
                const c = editor.cloneNode(true);
                c.querySelectorAll('rt, rp').forEach((n) => n.remove());
                return Array.from(c.querySelectorAll('b'))
                    .map((b) => b.textContent.replaceAll('\\u200b', ''));
            }"""
        )
        anota("quitar la negrita de en medio parte el <b> en dos",
              partes == ["私は今日", "元気です。"] and visible(page) == TODO, repr(partes))
        anota("y no se rompe ninguna palabra con furigana",
              h.count("<ruby>") == 2 and h.count("<rt>") == 2, h)

        print("\n== Atajos de teclado ==")
        preparar(page, url)
        elegir(page, 4, 7)
        page.keyboard.press("Control+b")
        page.wait_for_timeout(80)
        anota("Ctrl+B pone negrita", "<b>とても</b>" in html(page), html(page))
        elegir(page, 4, 7)
        page.keyboard.press("Control+u")
        page.wait_for_timeout(80)
        anota("Ctrl+U pone subrayado", "<u>" in html(page), html(page))
        elegir(page, 4, 7)
        page.keyboard.press("Control+Shift+p")
        page.wait_for_timeout(80)
        anota("Ctrl+Mayús+P pone los puntos de énfasis", "bouten" in html(page), html(page))
        elegir(page, 4, 7)
        page.keyboard.press("Control+i")
        page.wait_for_timeout(80)
        anota("Ctrl+I no mete cursiva",
              "<i>" not in html(page) and "italic" not in html(page), html(page))

        # Sin selección no se hace nada y se avisa.
        preparar(page, url)
        page.evaluate("() => cursorDetras(document.querySelector('ruby'))")
        r = page.evaluate("() => formatear('negrita', null)")
        anota("sin selección no se da formato", r == "sin-seleccion", r)

        print("\n== Fuente y tamaño de la selección ==")
        preparar(page, url)
        elegir(page, 2, 4)  # 今日, con furigana
        page.evaluate("() => formatear('tamano', '24pt')")
        page.evaluate("(v) => formatear('fuente', v)", '"Yu Mincho"')
        medidas = page.evaluate(
            """() => {
                const ruby = editor.querySelector('ruby'), rt = ruby.querySelector('rt');
                const s = getComputedStyle(ruby);
                return {
                    px: parseFloat(s.fontSize),
                    rt: parseFloat(getComputedStyle(rt).fontSize),
                    familia: s.fontFamily,
                    dentro: !!ruby.closest('span'),
                };
            }"""
        )
        anota("el tamaño en puntos llega al <ruby> entero",
              medidas["dentro"] and abs(medidas["px"] - 32) < 0.6, repr(medidas))
        anota("el furigana escala solo con la palabra",
              abs(medidas["rt"] - medidas["px"] / 2) < 0.6, repr(medidas))
        anota("la fuente se aplica a la selección",
              "Yu Mincho" in medidas["familia"], medidas["familia"])
        elegir(page, 2, 4)
        e = estado(page)
        anota("la barra lee el tamaño puesto (24 pt)", e["tamano"] == 24, repr(e["tamano"]))
        anota("un solo <span> con las dos cosas",
              html(page).count("<span") == 1, html(page))

        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['negrita', true], ['tamano', '24pt']])")
        elegir(page, 4, 7)
        page.evaluate("() => quitarFormato()")
        limpio = page.evaluate(
            """() => {
                const el = (i) => letras(editor)[i][0].parentElement;
                return {
                    medio: !!el(5).closest('b') || !!el(5).closest('span'),
                    fuera: !!el(1).closest('b') && !!el(1).closest('span'),
                };
            }"""
        )
        anota("«Quitar formato» deja limpia solo la selección",
              limpio["medio"] is False and limpio["fuera"] is True and visible(page) == TODO,
              repr(limpio))

        print("\n== Resaltados con nombre ==")
        amarillo, verde = DATOS_POR_DEFECTO["resaltados"][0], DATOS_POR_DEFECTO["resaltados"][1]
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        marca = page.evaluate(
            """() => {
                const m = editor.querySelector('mark');
                if (!m) return null;
                const s = getComputedStyle(m);
                return {id: m.dataset.r, texto: m.textContent,
                        fondo: s.backgroundColor, color: s.color};
            }"""
        )
        anota("resaltar guarda el id, no el color",
              marca and marca["id"] == "r1" and marca["texto"] == "とても", repr(marca))
        anota("el color sale del CSS que genera document.css_de_datos",
              marca and marca["fondo"] == "rgb(255, 233, 168)",
              f"{marca['fondo'] if marca else None} (esperado {amarillo['color']})")
        anota("el resaltado no cambia el color de la letra",
              marca and marca["color"] == "rgb(31, 31, 31)", marca and marca["color"])

        # Volver a pulsar el mismo color lo quita (como en Word).
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        anota("el mismo color otra vez quita el resaltado",
              "<mark" not in html(page) and visible(page) == TODO, html(page))

        # Cambiar de color no anida <mark>.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r2')")
        h = html(page)
        anota("cambiar de color sustituye el <mark>, no lo anida",
              h.count("<mark") == 1 and 'data-r="r2"' in h and 'data-r="r1"' not in h, h)
        anota("y el color nuevo es el del CSS",
              page.evaluate("() => getComputedStyle(editor.querySelector('mark')).backgroundColor")
              == "rgb(205, 235, 197)", verde["color"])

        # El ruby entero, igual que el resto de formatos.
        preparar(page, url)
        elegir(page, 3, 8)
        page.evaluate("() => resaltar('r1')")
        h = html(page)
        enteros = page.evaluate(
            """() => Array.from(editor.querySelectorAll('ruby')).map((ruby) => ({
                   base: baseDe(ruby), dentro: !!ruby.closest('mark'),
                   lectura: !!ruby.querySelector('rt').closest('mark'),
               }))"""
        )
        anota("el resaltado coge la palabra con furigana entera",
              enteros == [
                  {"base": "今日", "dentro": True, "lectura": True},
                  {"base": "元気", "dentro": True, "lectura": True},
              ],
              repr(enteros))
        anota("no se parte ningún <ruby> al resaltar",
              h.count("<ruby>") == 2 and h.count("<rt>") == 2 and visible(page) == TODO, h)

        # Quitar el resaltado de en medio parte el <mark> en dos.
        elegir(page, 4, 7)
        page.evaluate("() => formatear('resaltado', '')")
        trozos = page.evaluate(
            """() => {
                const c = editor.cloneNode(true);
                c.querySelectorAll('rt, rp').forEach((n) => n.remove());
                return Array.from(c.querySelectorAll('mark'))
                    .map((m) => m.textContent.replaceAll('\\u200b', ''));
            }"""
        )
        anota("quitar el resaltado de en medio parte el <mark> en dos",
              trozos == ["今日", "元気"] and visible(page) == TODO, repr(trozos))

        # Estado para el botón dividido.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        elegir(page, 4, 7)
        e1 = estado(page)
        elegir(page, 0, 12)
        e2 = estado(page)
        anota("formatoSeleccion dice qué resaltado hay", e1["resaltado"] == "r1", repr(e1["resaltado"]))
        anota("si no es el mismo en toda la selección, no hay ninguno",
              e2["resaltado"] == "", repr(e2["resaltado"]))

        # Deshacer, y resaltado junto con negrita en un solo paso.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => formatearVarios([['negrita', true], ['resaltado', 'r1']])")
        page.wait_for_timeout(60)
        con_las_dos = html(page)
        page.keyboard.press("Control+z")
        page.wait_for_timeout(150)
        anota("negrita y resaltado a la vez se deshacen en un paso",
              "<mark" in con_las_dos and "<b>" in con_las_dos
              and "<mark" not in html(page) and "<b>" not in html(page), html(page))

        # Tema oscuro: el color se pinta con transparencia para que se lea.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => resaltar('r1')")
        page.evaluate("() => aplicarTema('oscuro')")
        page.wait_for_timeout(60)
        oscuro = page.evaluate(
            """() => {
                const s = getComputedStyle(editor.querySelector('mark'));
                return {fondo: s.backgroundColor, color: s.color};
            }"""
        )
        # Chrome devuelve el color-mix como «color(srgb … / 0.32)», no como rgba.
        anota("en tema oscuro el resaltado es translúcido",
              "/ 0." in oscuro["fondo"] or oscuro["fondo"].startswith("rgba("),
              repr(oscuro))
        anota("y la letra sigue siendo la del tema oscuro",
              oscuro["color"] == "rgb(230, 227, 220)", oscuro["color"])

        # Al pegar se conserva el resaltado, pero no un data-r cualquiera.
        preparar(page, url)
        pegado = page.evaluate(
            """() => {
                const t = document.createElement("template");
                t.innerHTML = '<mark data-r="r2">色</mark><mark data-r="mal id">x</mark>'
                            + '<mark>sin id</mark>';
                return htmlLimpio(t.content);
            }"""
        )
        anota("al pegar se conserva el <mark data-r> válido y se tira el raro",
              pegado == '<mark data-r="r2">色</mark>xsin id', repr(pegado))

        # PDF: el fondo del resaltado se imprime (sin print-color-adjust no sale).
        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => resaltar('r1')")
        page.emulate_media(media="print")
        pint = page.evaluate(
            """() => {
                const s = getComputedStyle(editor.querySelector('mark'));
                return {fondo: s.backgroundColor,
                        ajuste: s.printColorAdjust || s.webkitPrintColorAdjust};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        anota("PDF: el resaltado se imprime",
              pint["ajuste"] == "exact" and pint["fondo"] == "rgb(255, 233, 168)"
              and len(pdf) > 2000,
              f"{pint} pdf={len(pdf)} bytes")

        print("\n== Palabra con furigana al principio del párrafo ==")
        # Si el párrafo empieza por un <ruby>, insertHTML sacaba la etiqueta del
        # <div> y partía el párrafo en dos; con el DOM roto, el cursor se
        # quedaba dentro del ruby y las flechas no hacían nada.
        preparar(page, url, INICIO_RUBY)
        elegir(page, 0, 8)  # 日本語のテキスト, empezando en la primera letra
        page.evaluate("() => formatear('negrita', null)")
        h = html(page)
        anota("negrita desde la primera letra no parte el párrafo",
              h.startswith("<div>") and h.count("<div>") == 1 and h.count("<b>") == 1, h[:150])
        anota("y la palabra con furigana sigue entera",
              h.count("<ruby>") == 5 and h.count("<rt>") == 5
              and visible(page) == INICIO_TEXTO, h[:150])

        # Las flechas tienen que volver a mover el cursor.
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        tras_flecha = page.evaluate(
            """() => {
                const s = window.getSelection(), r = s.getRangeAt(0);
                return {vacia: s.isCollapsed, enRuby: !!rubyDe(r.startContainer),
                        letra: indiceLetra(editor, r.startContainer, r.startOffset)};
            }"""
        )
        anota("tras dar formato, la flecha mueve el cursor",
              tras_flecha["vacia"] and not tras_flecha["enRuby"], repr(tras_flecha))
        antes_letra = tras_flecha["letra"]
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(60)
        despues_letra = page.evaluate(
            "() => { const r = window.getSelection().getRangeAt(0);"
            " return indiceLetra(editor, r.startContainer, r.startOffset); }"
        )
        anota("y sigue moviéndose con cada pulsación",
              despues_letra > antes_letra, f"{antes_letra} -> {despues_letra}")

        # (Seleccionar con el ratón una palabra con furigana que abre el
        # párrafo se comprueba en prueba_cursor_furigana.py, que es de eso.)

        print("\n== Estilos de párrafo ==")
        preparar(page, url)
        page.evaluate("() => seleccionar(rangoLetras(editor, 2, 4))")
        r = page.evaluate("() => aplicarEstilo('titulo1')")
        titulo = page.evaluate(
            """() => {
                const d = editor.querySelector('div');
                const s = getComputedStyle(d);
                return {clase: d.className, px: parseFloat(s.fontSize),
                        peso: s.fontWeight, margen: s.marginBlockStart};
            }"""
        )
        anota("el estilo va en la clase del párrafo",
              r == "ok" and titulo["clase"] == "e-titulo1" and visible(page) == TODO, repr(titulo))
        anota("y el CSS que genera Python lo pinta (26 pt y negrita)",
              abs(titulo["px"] - 26 * 4 / 3) < 0.6 and titulo["peso"] == "700", repr(titulo))

        # Volver a Normal quita la clase.
        page.evaluate("() => aplicarEstilo('normal')")
        anota("Normal quita la clase",
              html(page) == TEXTO and visible(page) == TODO, html(page))

        # Sin seleccionar nada: el párrafo del cursor, como en Word.
        preparar(page, url)
        page.evaluate("() => cursorEnLetra(3)")
        page.evaluate("() => aplicarEstilo('cita')")
        anota("con el cursor suelto se aplica a su párrafo",
              'class="e-cita"' in html(page), html(page))
        sangria = page.evaluate(
            "() => getComputedStyle(editor.querySelector('div')).paddingInlineStart"
        )
        anota("la sangría de Cita se aplica", sangria.startswith("40"), sangria)

        # Texto suelto (sin <div>): la línea se envuelve antes.
        preparar(page, url, "私は<ruby>元気<rt>げんき</rt></ruby>です。")
        page.evaluate("() => cursorEnLetra(1)")
        page.evaluate("() => aplicarEstilo('titulo2')")
        h = html(page)
        anota("el texto suelto se envuelve en un <div> con el estilo",
              h.startswith('<div class="e-titulo2">') and h.count("<div") == 1
              and h.count("<ruby>") == 1, h)

        # Varias líneas a la vez, y una línea vacía por medio.
        preparar(page, url, "<div>一</div><div><br></div><div>三</div>")
        page.evaluate("() => seleccionar(rangoLetras(editor, 0, 2))")
        page.evaluate("() => aplicarEstilo('nota')")
        clases = page.evaluate(
            "() => Array.from(editor.querySelectorAll('div')).map((d) => d.className)"
        )
        anota("varias líneas seguidas cogen el estilo, también la vacía",
              clases == ["e-nota", "e-nota", "e-nota"], repr(clases))

        # Estado del desplegable.
        preparar(page, url, '<div class="e-titulo1">題</div><div>本文</div>')
        page.evaluate("() => cursorEnLetra(0)")
        e1 = estado(page)
        page.evaluate("() => seleccionar(rangoLetras(editor, 0, 3))")
        e2 = estado(page)
        anota("el desplegable sabe el estilo del párrafo", e1["estilo"] == "titulo1", repr(e1["estilo"]))
        anota("con estilos distintos se queda en blanco", e2["estilo"] == "", repr(e2["estilo"]))

        # Normal es el predeterminado: documento vacío y párrafo sin clase.
        preparar(page, url, "")
        anota("en un documento vacío el estilo es Normal",
              page.evaluate("() => estiloSeleccion()") == "normal",
              repr(page.evaluate("() => estiloSeleccion()")))
        preparar(page, url)
        page.evaluate("() => cursorEnLetra(1)")
        anota("un párrafo sin clase es Normal", estado(page)["estilo"] == "normal",
              repr(estado(page)["estilo"]))

        # Aplicar un estilo marca el documento como modificado (desde la 6e
        # pasa por volcarCopia, que es un insertHTML: el evento input avisa).
        preparar(page, url)
        page.evaluate("() => { document.title = 'FuriEdit'; }")
        page.evaluate("() => cursorEnLetra(1)")
        page.evaluate("() => aplicarEstilo('titulo1')")
        anota("aplicar un estilo avisa a Python de que hay cambios",
              page.title().startswith("mod:"), f"title={page.title()!r}")

        # Desde la 6e el cambio de estilo entra en el historial (se hace por
        # copia): Ctrl+Z lo deshace y Ctrl+Y lo rehace, sin perder texto.
        page.wait_for_timeout(60)
        page.keyboard.press("Control+z")
        page.wait_for_timeout(150)
        anota("Ctrl+Z deshace el cambio de estilo",
              visible(page) == TODO and "e-titulo1" not in html(page), html(page))
        page.keyboard.press("Control+y")
        page.wait_for_timeout(150)
        anota("Ctrl+Y lo rehace",
              visible(page) == TODO and "e-titulo1" in html(page), html(page))

        # Intro al final de un título -> el párrafo siguiente es Normal.
        preparar(page, url, '<div class="e-titulo1">題名</div><div>本文</div>')
        page.evaluate("() => cursorEnLetra(2)")  # al final de 題名
        page.keyboard.press("Enter")
        page.wait_for_timeout(120)
        clases = page.evaluate(
            "() => Array.from(editor.querySelectorAll('div')).map((d) => d.className)"
        )
        anota("Intro al final de un título deja el siguiente en Normal",
              clases[:2] == ["e-titulo1", ""], repr(clases))

        # Pero partir un título por la mitad conserva el estilo en las dos partes.
        preparar(page, url, '<div class="e-titulo1">題名</div>')
        page.evaluate("() => cursorEnLetra(1)")
        page.keyboard.press("Enter")
        page.wait_for_timeout(120)
        clases = page.evaluate(
            "() => Array.from(editor.querySelectorAll('div')).map((d) => d.className)"
        )
        anota("partir un título por la mitad conserva el estilo en las dos partes",
              clases == ["e-titulo1", "e-titulo1"], repr(clases))

        # El formato de carácter sigue funcionando dentro de un párrafo con estilo.
        preparar(page, url, '<div class="e-titulo1">私は<ruby>元気<rt>げんき</rt></ruby>です。</div>')
        page.evaluate("() => seleccionar(rangoLetras(editor, 2, 4))")
        page.evaluate("() => formatear('bouten', null)")
        dentro = page.evaluate(
            """() => {
                const em = editor.querySelector('em.bouten');
                return {hay: !!em, ruby: !!(em && em.querySelector('ruby')),
                        clase: editor.querySelector('div').className,
                        marca: em ? (getComputedStyle(em).webkitTextEmphasisStyle
                                     || getComputedStyle(em).textEmphasisStyle) : ""};
            }"""
        )
        anota("dentro de un título, los puntos de énfasis siguen ganando al estilo",
              dentro["hay"] and dentro["ruby"] and dentro["clase"] == "e-titulo1"
              and "sesame" in dentro["marca"], repr(dentro))

        print("\n== Pegar y exportar ==")
        preparar(page, url)
        pegado = page.evaluate(
            """() => {
                const t = document.createElement("template");
                t.innerHTML = '<div class="e-titulo1">題</div>'
                  + '<div class="otra">x</div>'
                  + '<span style="font-family: Yu Mincho; font-size: 18pt">a</span>'
                  + '<span style="color: red; background: yellow">b</span>'
                  + '<span style="font-size: 3000zz">c</span>'
                  + '<i>d</i><em>e</em>';
                return htmlLimpio(t.content);
            }"""
        )
        anota("al pegar se conserva la clase del estilo y se tira la clase rara",
              '<div class="e-titulo1">題</div>' in pegado and "otra" not in pegado, pegado)
        anota("al pegar se conservan la fuente y el tamaño del <span>",
              '<span style="font-family: Yu Mincho; font-size: 18pt">a</span>' in pegado, pegado)
        anota("y se tiran el color, el fondo, los tamaños raros y la cursiva",
              "color" not in pegado and "3000zz" not in pegado
              and "<i>" not in pegado and "<em>" not in pegado
              and pegado.endswith("bcde"), pegado)

        # Exportar a HTML: el archivo tiene que llevar el CSS de los estilos.
        preparar(page, url, '<div class="e-titulo1">題名</div><div>本文</div>')
        guardado = page.evaluate("() => htmlDocumento()")
        anota("el HTML que se guarda lleva la clase del estilo",
              'class="e-titulo1"' in guardado and "​" not in guardado, guardado)

        # Texto plano: cada párrafo, una línea; los títulos, texto normal.
        plano = page.evaluate(
            """() => {
                const r = document.createRange();
                r.selectNodeContents(editor);
                const s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
                const dt = new DataTransfer();
                editor.dispatchEvent(new ClipboardEvent("copy",
                    {clipboardData: dt, bubbles: true, cancelable: true}));
                return dt.getData("text/plain");
            }"""
        )
        anota("en texto plano cada párrafo es una línea", plano == "題名\n本文", repr(plano))

        # PDF con un título y una cita.
        preparar(page, url, '<div class="e-titulo1">題名</div><div class="e-cita">引用</div>')
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => {
                const t = getComputedStyle(editor.querySelector('.e-titulo1'));
                const c = getComputedStyle(editor.querySelector('.e-cita'));
                return {px: parseFloat(t.fontSize), peso: t.fontWeight,
                        sangria: c.paddingInlineStart};
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        anota("PDF: los estilos de párrafo se imprimen",
              abs(impr["px"] - 26 * 4 / 3) < 0.6 and impr["peso"] == "700"
              and impr["sangria"].startswith("40") and len(pdf) > 2000,
              f"{impr} pdf={len(pdf)} bytes")

        print("\n== Lo que no debe romperse ==")
        # El cursor junto a una palabra con furigana que está dentro de un <b>.
        preparar(page, url)
        elegir(page, 2, 4)
        page.evaluate("() => formatear('negrita', null)")
        page.evaluate("() => cursorDetras(document.querySelector('ruby'))")
        cursor = page.evaluate(
            """() => ({
                antes: rubyAntes() ? baseDe(rubyAntes()) : null,
                ancla: !!document.querySelector('ruby').nextSibling,
            })"""
        )
        anota("el cursor sigue parando junto a la palabra en negrita",
              cursor["antes"] == "今日" and cursor["ancla"], repr(cursor))

        # Retroceso junto a una palabra con furigana en negrita.
        page.keyboard.press("Backspace")
        page.wait_for_timeout(100)
        anota("retroceso junto a la palabra en negrita",
              visible(page).startswith("私は今とても"), repr(visible(page)))

        # IME simulado: escribir junto a la palabra, dentro del <b>.
        preparar(page, url)
        elegir(page, 2, 4)
        page.evaluate("() => formatear('negrita', null)")
        cdp = page.context.new_cdp_session(page)
        for js, kana in (("cursorDetras", "あ"), ("cursorDelante", "い")):
            page.evaluate(f"() => {js}(document.querySelector('ruby'))")
            cdp.send("Input.imeSetComposition", {"text": kana, "selectionStart": 1, "selectionEnd": 1})
            cdp.send("Input.insertText", {"text": kana})
            page.wait_for_timeout(80)
        dentro = page.evaluate("() => document.querySelector('ruby').textContent")
        anota("IME simulado: lo escrito no entra en el <ruby> en negrita",
              "あ" not in dentro and "い" not in dentro, repr(visible(page)))

        # Copiar y pegar dentro del editor conserva el formato.
        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['negrita', true], ['bouten', true]])")
        copia = page.evaluate(
            """() => {
                const r = document.createRange();
                r.selectNodeContents(editor);
                const s = window.getSelection();
                s.removeAllRanges(); s.addRange(r);
                const dt = new DataTransfer();
                editor.dispatchEvent(new ClipboardEvent("copy",
                    {clipboardData: dt, bubbles: true, cancelable: true}));
                const limpio = document.createElement("template");
                limpio.innerHTML = dt.getData("text/html");
                return {html: dt.getData("text/html"), pegado: htmlLimpio(limpio.content)};
            }"""
        )
        anota("al pegar se conservan negrita y puntos de énfasis",
              "<b>" in copia["pegado"] and 'class="bouten"' in copia["pegado"],
              copia["pegado"][:160])
        anota("al pegar no se cuela la cursiva",
              "<i>" not in copia["pegado"] and "<em>" not in copia["pegado"],
              copia["pegado"][:160])

        # Buscar y reemplazar siguen funcionando con texto con formato.
        preparar(page, url)
        elegir(page, 4, 7)
        page.evaluate("() => formatear('negrita', null)")
        encontrado = page.evaluate("() => buscar('とても', false)")
        anota("la búsqueda encuentra el texto en negrita",
              encontrado["total"] == 1, repr(encontrado))

        # PDF: la negrita y los puntos de énfasis se imprimen.
        preparar(page, url)
        elegir(page, 0, 12)
        page.evaluate("() => formatearVarios([['negrita', true], ['bouten', true]])")
        page.emulate_media(media="print")
        impr = page.evaluate(
            """() => {
                const em = editor.querySelector('em.bouten');
                const s = getComputedStyle(em);
                return {
                    peso: getComputedStyle(editor.querySelector('b')).fontWeight,
                    marca: s.webkitTextEmphasisStyle || s.textEmphasisStyle,
                    lectura: getComputedStyle(editor.querySelector('rt')).visibility,
                };
            }"""
        )
        pdf = page.pdf(format="A4")
        page.emulate_media(media=None)
        anota("PDF: negrita, puntos de énfasis y furigana se imprimen",
              impr["peso"] == "700" and "sesame" in impr["marca"]
              and impr["lectura"] == "visible" and len(pdf) > 2000,
              f"{impr} pdf={len(pdf)} bytes")

        # Riesgo conocido: dar formato a media palabra deja el texto partido en
        # trozos y el autofurigana (que analiza cada trozo por separado) podría
        # leer mal. Se comprueba que al menos se ve venir.
        preparar(page, url, "<div>食べる</div>")
        elegir(page, 1, 2)  # solo べ
        page.evaluate("() => formatear('negrita', null)")
        anota("media palabra en negrita parte el texto (riesgo documentado)",
              html(page) == "<div>食<b>べ</b>る</div>", html(page))

        nav.close()

    fallos = [n for n, ok in RESULTADOS if not ok]
    print(f"\n== {len(RESULTADOS) - len(fallos)}/{len(RESULTADOS)} comprobaciones OK ==")
    for n in fallos:
        print("  FALLO:", n)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO))
