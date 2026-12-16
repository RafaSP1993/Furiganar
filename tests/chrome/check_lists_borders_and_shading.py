"""Lists, borders and shading in the editor: numbering, markers, keys, and page mode against the PDF."""
import io
import pathlib
import shutil
import subprocess
import sys
import tempfile

from common import Results, html, open_chrome, prepare, url_editor

# isort: split
import page_mode_study as pp

LINE = "日本語の文章をここに書きます。" * 3
SHORT = "日本語の文章です。"
HIDE_TEXT = ("#editor, #editor * { color: transparent !important; caret-color: transparent !important; } "
             "#editor rt { visibility: hidden; }")
A4_PX = (794, 1123)  # 210 × 297 mm at 96 dpi


def data_css(data=None) -> str:
    from furiganar.document import DEFAULT_DATA
    from furiganar.document import data_css as css

    return css(data or DEFAULT_DATA)


def markers(page) -> list[str]:
    """Return the text Chromium lays out for each ::marker, in document order (DOMSnapshot)."""
    cdp = page.context.new_cdp_session(page)
    try:
        snap = cdp.send("DOMSnapshot.captureSnapshot", {"computedStyles": []})
    finally:
        cdp.detach()
    strings, doc = snap["strings"], snap["documents"][0]
    pseudo = dict(zip(doc["nodes"]["pseudoType"]["index"], doc["nodes"]["pseudoType"]["value"], strict=True))
    texts: dict[int, str] = {}
    for layout_index, node in enumerate(doc["layout"]["nodeIndex"]):
        text = doc["layout"]["text"][layout_index]
        if text < 0 or node not in pseudo or strings[pseudo[node]] != "marker":
            continue
        texts[node] = texts.get(node, "") + strings[text]
    return [texts[n] for n in sorted(texts)]


def check_numbering(page, res) -> None:
    print("== 1. Numeración y marcadores ==")
    prepare(page, '<div class="n-cifras">一</div><div class="n-cifras">二</div><div class="n-cifras">三</div>'
                  '<div>普通</div><div class="n-cifras">四</div>', data_css())
    res.check("tres numerados, uno normal y otro numerado dan 1, 2, 3 y 1",
              markers(page) == ["1.\t", "2.\t", "3.\t", "1.\t"], markers(page))
    prepare(page, '<div class="n-cifras">一</div><div class="salto"></div><div class="n-circulo">二</div>'
                  '<div class="n-kanji">三</div><div class="l-disco">四</div><div class="l-punto">五</div>', data_css())
    res.check("un salto de página no reinicia la cuenta y cambiar de formato tampoco; las viñetas no cuentan",
              markers(page) == ["1.\t", "②\t", "三、\t", "•\t", "・\t"], markers(page))
    res.check("la viñeta y el número no entran en el texto copiado",
              page.evaluate("() => pruebas.textoPlano()") == "一\n二\n三\n四\n五")


def check_marker_inside(page, res) -> None:
    print("\n== 2. Marcador por dentro, con tabulador y sangría francesa ==")
    for css_class, em in (("n-cifras", 2), ("n-kanji", 3.5), ("l-punto", 2)):
        for boxed in (False, True):
            classes = css_class + (" b-caja" if boxed else "")
            prepare(page, f'<div class="{classes}" data-s="r1">{LINE * 2}</div>', data_css())
            r = page.evaluate("""() => {
                const d = document.querySelector('#editor > div'), t = d.firstChild, g = document.createRange();
                const x = (i) => { g.setStart(t, i); g.setEnd(t, i + 1); return g.getBoundingClientRect(); };
                const first = x(0), caja = d.getBoundingClientRect(), s = getComputedStyle(d);
                let i = 1; while (x(i).top < first.bottom - 1) i++;
                return {primera: first.left, segunda: x(i).left, caja: caja.left,
                        borde: parseFloat(s.borderLeftWidth), letra: parseFloat(s.fontSize)};
            }""")
            hanging = r["caja"] + r["borde"] + (em + (0.5 if boxed else 0)) * r["letra"]
            res.check(f"{classes}: la primera línea empieza donde las siguientes, dentro de la caja",
                      abs(r["primera"] - r["segunda"]) < 1 and abs(r["segunda"] - hanging) < 1, r)


def check_keys(page, res) -> None:
    print("\n== 3. Intro y Retroceso en una lista (teclado de verdad) ==")
    prepare(page, '<div class="n-cifras b-caja">一</div>', data_css())
    page.evaluate("() => pruebas.ponerCursor(1)")
    page.keyboard.press("Enter")
    res.check("Intro al final crea otro elemento con la lista y el borde",
              html(page) == '<div class="n-cifras b-caja">一</div><div class="n-cifras b-caja"><br></div>', html(page))
    page.keyboard.press("Enter")
    res.check("Intro en el elemento vacío sale de la lista y deja el borde",
              html(page) == '<div class="n-cifras b-caja">一</div><div class="b-caja"><br></div>', html(page))
    prepare(page, '<div class="l-disco">一</div><div class="l-disco">二</div>', data_css())
    page.evaluate("() => pruebas.ponerCursor(1)")  # letter 1: the start of the second item
    page.keyboard.press("Backspace")
    res.check("Retroceso al principio quita la viñeta sin unir los párrafos",
              html(page) == '<div class="l-disco">一</div><div>二</div>', html(page))
    page.keyboard.press("Backspace")
    res.check("otro Retroceso ya une los párrafos", html(page) == '<div class="l-disco">一二</div>', html(page))


def check_vertical(page, res) -> None:
    print("\n== 4. Vertical ==")
    prepare(page, '<div class="n-cifras b-caja" data-s="r1">一</div>', data_css())
    page.evaluate("() => aplicarVista(true)")
    page.evaluate("() => pruebas.ponerCursor(1)")
    page.keyboard.type("abc")
    page.keyboard.press("Enter")
    page.keyboard.type("x")
    r = page.evaluate("""() => { const [a, b] = document.querySelectorAll('#editor > div');
        const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
        return {columnas: ra.left > rb.left}; }""")
    res.check("en vertical se escribe en la lista y Intro crea otro elemento, en la columna siguiente",
              html(page).startswith('<div class="n-cifras b-caja" data-s="r1">一abc</div>'
                                    '<div class="n-cifras b-caja" data-s="r1">x</div>') and r["columnas"],
              html(page))
    res.check("en vertical los numerados siguen 1, 2", markers(page) == ["1.\t", "2.\t"], markers(page))
    page.evaluate("() => aplicarVista(false)")


def check_theme(page, res) -> None:
    print("\n== 5. Temas ==")
    prepare(page, '<div class="b-caja" data-s="r1">一</div>', data_css(), tema="oscuro")
    dark = page.evaluate("() => { const s = getComputedStyle(document.querySelector('#editor > div'));"
                         " return [s.backgroundColor, s.borderTopColor]; }")
    prepare(page, '<div class="b-caja" data-s="r1">一</div>', data_css(), tema="claro")
    light = page.evaluate("() => { const s = getComputedStyle(document.querySelector('#editor > div'));"
                          " return [s.backgroundColor, s.borderTopColor]; }")
    res.check("en oscuro el sombreado es translúcido y el borde va del color del texto",
              dark[0] != light[0] and "rgb(230, 227, 220)" in dark[1] and "rgb(31, 31, 31)" in light[1],
              (dark, light))


# --- Page mode against the PDF ---


def load_page_mode(page, content) -> None:
    from furiganar import page as sheet

    page.evaluate("() => { modoPagina(false); aplicarVista(false); }")
    prepare(page, content, data_css())
    page.evaluate("(p) => configurarPagina(p)", sheet.editor_metrics())
    page.evaluate("() => document.fonts.ready")
    page.evaluate("() => { modoPagina(true); document.scrollingElement.scrollTop = 0; }")
    page.wait_for_timeout(50)


def breaks(page) -> list[tuple[int, str]]:
    """Return, for every sheet after the first, the line index inside its paragraph and the paragraph's classes."""
    return [tuple(x) for x in page.evaluate("""() => { const c = pruebas.paginas.resultado;
        return c.paginas.slice(1).map((k) => { const l = c.lineas[k], u = c.unidades[l.bloque];
            return [l.i, u.el ? u.el.className + (u.el.dataset.s ? ' s' : '') : '']; }); }""")]


def profile(image):
    """Return the rows and columns with shading and with border lines (text hidden)."""
    import numpy as np

    a = np.asarray(image.convert("RGB")).astype(int)
    dark = a.sum(axis=2) < 330
    shade = (a[..., 0] > 200) & (a[..., 2] < 215) & (a[..., 0] - a[..., 2] > 40)

    def span(v):
        idx = np.nonzero(v)[0]
        return (int(idx[0]), int(idx[-1])) if len(idx) else None

    return {"sombreado": span(shade.sum(1)), "bordes": span(dark.sum(1)), "sombreado_x": span(shade.sum(0)),
            "bordes_x": span(dark.sum(0)), "lineas": [int(i) for i in np.nonzero(dark.sum(1) > 300)[0]]}


def screen_sheets(page) -> list:
    from PIL import Image

    style = page.add_style_tag(content=HIDE_TEXT)
    page.wait_for_timeout(30)
    full = Image.open(io.BytesIO(page.screenshot(full_page=True)))
    style.evaluate("(s) => s.remove()")
    rects = page.evaluate("""() => [...document.querySelectorAll('#hojas .hoja')].map((h) => {
        const r = h.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY]; })""")
    return [full.crop((round(x), round(y), round(x) + A4_PX[0], round(y) + A4_PX[1])) for x, y in rects]


def pdf_sheets(page) -> list:
    from PIL import Image

    style = page.add_style_tag(content=HIDE_TEXT)
    pdf = pp.pdf_of(page, 210, 297, 15, print_background=True)
    style.evaluate("(s) => s.remove()")
    folder = pathlib.Path(tempfile.mkdtemp())
    (folder / "doc.pdf").write_bytes(pdf)
    subprocess.run(["pdftoppm", "-r", "96", "-png", str(folder / "doc.pdf"), str(folder / "p")], check=True)
    return [Image.open(f).copy() for f in sorted(folder.glob("p-*.png"))]


def same_profile(a, b) -> bool:
    """The screen crop and the PDF raster may be one pixel apart (rounding of the crop); nothing else may differ."""
    def near(x, y):
        if x is None or y is None:
            return x == y
        return all(abs((p - q) - 1) <= 1 for p, q in zip(x, y, strict=True))

    return (all(near(a[k], b[k]) for k in ("sombreado", "bordes", "sombreado_x", "bordes_x"))
            and len(a["lineas"]) == len(b["lineas"])
            and all(abs(p - q - 1) <= 1 for p, q in zip(a["lineas"], b["lineas"], strict=True)))


def check_page_mode(page, res) -> None:
    print("\n== 6. Modo página: listas, bordes y sombreados que cruzan de hoja, pantalla frente al PDF ==")
    if not shutil.which("pdftoppm"):
        res.omit("pantalla frente al PDF con bordes y sombreados (pdftoppm no está)")
        return
    wanted = {
        "la hoja empieza dentro de un recuadro (franja con máscara)":
            lambda i, c: i > 0 and "b-caja" in c and "n-" not in c,
        "la hoja empieza dentro de un elemento de lista con recuadro": lambda i, c: i > 0 and "n-cifras b-caja" in c,
        "la hoja empieza con un recuadro (empuje con margen)": lambda i, c: i == 0 and c == "b-caja s",
        "la hoja empieza entre dos párrafos de un recuadro compartido": lambda i, c: i == 0 and "n-cifras b-caja" in c,
    }
    found: dict[str, bool] = {}
    for n in range(40):
        if len(found) == len(wanted):
            break
        content = ("".join(f"<div>{SHORT}</div>" for _ in range(n)) + "".join(f"<div>{LINE}</div>" for _ in range(12))
                   + f'<div class="b-caja" data-s="r1">{LINE * 3}</div>'
                   + "".join(f'<div class="n-cifras b-caja" data-s="r1">{LINE * 2}</div>' for _ in range(3))
                   + "".join(f"<div>{LINE}</div>" for _ in range(6)))
        page.goto(url_editor())
        load_page_mode(page, content)
        cuts = breaks(page)
        cases = [name for name, test in wanted.items() if name not in found and any(test(i, c) for i, c in cuts)]
        if not cases:
            continue
        screen, pdf = screen_sheets(page), pdf_sheets(page)
        ok = len(screen) == len(pdf) and all(same_profile(profile(a), profile(b)) for a, b in zip(screen, pdf))
        for name in cases:
            found[name] = ok
            res.check(f"{name}: igual en pantalla y en el PDF ({len(screen)} hojas y {len(pdf)} páginas)", ok,
                      [(profile(a), profile(b)) for a, b in zip(screen, pdf)])
    for name in wanted:
        if name not in found:
            res.check(f"{name}: se ha dado algún caso", False)
    numbers = page.evaluate("""() => { configurarNumeracion({activa: true});
        const n = document.querySelector('#numeros .numero');
        return n ? [n.textContent, getComputedStyle(document.getElementById('numeros')).zIndex] : null; }""")
    res.check("los números de página van en su capa, encima del editor (la máscara no los tapa)",
              numbers is not None and numbers[0] == "1" and int(numbers[1]) > 1, numbers)
    page.evaluate("() => configurarNumeracion({activa: false})")


def main() -> int:
    res = Results()
    with open_chrome(url_editor()) as page:
        check_numbering(page, res)
        check_marker_inside(page, res)
        check_keys(page, res)
        check_vertical(page, res)
        check_theme(page, res)
        check_page_mode(page, res)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
