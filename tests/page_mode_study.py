"""Feasibility study for page mode."""
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pages_common import (  # noqa: E402
    CASOS_PAGE,
    CRITERIO,
    CUERPO_PAGE,
    JS_PAGINAS,
    PAGINAS,
    POR_DEFECTO,
    PX_POR_MM,
    compare,
    criterion,
    css_page_mode,
    pdf_numbers,
    table,
    texts,
)

from furiganar.document import DEFAULT_DATA, data_css  # noqa: E402

CHROME = "/usr/bin/google-chrome"


def prepare(page, url, html, ancho_mm, margen_mm):
    page.goto(url)
    page.evaluate(
        """([html, css]) => {
            ponerContenido(html);
            aplicarCSSDatos(css);
            aplicarTema("claro");
            const st = document.createElement("style");
            st.id = "modo-pagina";
            document.head.append(st);
            editor.blur();
        }""",
        [html, data_css(DEFAULT_DATA)],
    )
    page.evaluate("(css) => { document.getElementById('modo-pagina').textContent = css; }",
                  css_page_mode(ancho_mm, margen_mm))
    page.evaluate("() => document.fonts.ready")


def pdf_texts(pdf):
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages]


def pdf_of(page, ancho, alto, margen, **extra):
    m = f"{margen}mm"
    return page.pdf(width=f"{ancho}mm", height=f"{alto}mm",
                    margin={"top": m, "bottom": m, "left": m, "right": m}, **extra)


def alto_real(page, ancho, alto, margen):
    """Usable height Chromium actually uses when printing, in CSS px."""
    from pypdf import PdfReader

    def one_page(x):
        page.set_content(
            f"<body style='margin:0'><div style='height:{x}px'></div>"
            "<div style='height:1px'><span style='display:inline-block;height:1px;"
            "width:1px;vertical-align:top'></span></div></body>")
        return len(PdfReader(io.BytesIO(pdf_of(page, ancho, alto, margen))).pages) == 1

    lo, hi = (alto - 2 * margen) * PX_POR_MM - 10, (alto - 2 * margen) * PX_POR_MM + 10
    while hi - lo > 1 / 64:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if one_page(m) else (lo, m)
    return lo + 1


def estudiar(page, url, ancho, alto, margen, real=None):
    """Run every text through all three approaches."""
    resultados = {}
    nominal = (alto - 2 * margen) * PX_POR_MM
    for name, html in texts().items():
        prepare(page, url, html, ancho, margen)
        calculo = page.evaluate(JS_PAGINAS, [nominal, False])
        calculo_real = page.evaluate(JS_PAGINAS, [real, False]) if real else None
        page.evaluate("() => editor.classList.add('sin-furigana')")
        pdf_page_texts = pdf_texts(pdf_of(page, ancho, alto, margen))
        r = compare(calculo, pdf_page_texts)
        r["ms"] = calculo["ms"]
        if calculo_real:
            r["real"] = compare(calculo_real, pdf_page_texts)
        page.evaluate("() => editor.classList.remove('sin-furigana')")
        r["mismas_paginas_con_lecturas"] = len(pdf_texts(pdf_of(page, ancho, alto, margen))) == len(pdf_page_texts)
        prepare(page, url, html, ancho, margen)
        forzado = page.evaluate(JS_PAGINAS, [nominal, True])
        page.evaluate("() => editor.classList.add('sin-furigana')")
        r["reserva"] = compare(forzado, pdf_texts(pdf_of(page, ancho, alto, margen)))
        resultados[name] = r
    return resultados


def probar_page(nav):
    """Run each case in an A4 PDF with 15 mm margins. Returns [(name, ok, detail)]."""
    salida = []
    page = nav.new_page()

    def pdf(css, **extra):
        page.set_content(
            "<html lang='ja'><style>body { margin: 0; font: 20px/2.3 'Noto Serif CJK JP', serif }"
            f" @page {{ size: 210mm 297mm; margin: 15mm }} {css}</style><body>{CUERPO_PAGE}</body></html>")
        return pdf_numbers(page.pdf(**extra))

    for name, css, ok in CASOS_PAGE:
        r = pdf(css, prefer_css_page_size=True)
        salida.append((name, bool(ok(r)), " · ".join(p["abajo"] or p["arriba"] or "∅" for p in r[:3])
                       + f" … {r[9]['abajo'] or r[9]['arriba']} ({len(r)} págs.)"))

    css30 = "@page { margin: 30mm; @bottom-center { content: counter(page) } }"
    r = pdf(css30, width="210mm", height="297mm",
            margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    top_mm = (r[0]["alto"] - r[0]["primera_y"]) / 72 * 25.4
    salida.append(("márgenes: manda @page (30 mm) sobre los de page.pdf() (15 mm)",
                   top_mm > 30, f"primera línea a {top_mm:.0f} mm del borde superior"))
    page.close()
    return salida


BARRIDO = [(n, a, h, m) for n, a, h in [("A4", 210, 297), ("A5", 148, 210), ("A6", 105, 148),
                                        ("B5 JIS", 182, 257), ("B6 JIS", 128, 182)]
           for m in (12, 15, 20)]


def main(ruta, barrido=False):
    from playwright.sync_api import sync_playwright

    url = pathlib.Path(ruta).resolve().as_uri()
    informe = []
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        print(f"Editor: {url}\nChrome {nav.version}\n")
        informe.append(f"Chrome {nav.version} (Playwright, sin Qt)\n")
        page = nav.new_page(viewport={"width": 1100, "height": 800})
        sonda = nav.new_page()

        pasa = True
        for i, (name, ancho, alto, margen) in enumerate(PAGINAS):
            real = alto_real(sonda, ancho, alto, margen)
            nominal = (alto - 2 * margen) * PX_POR_MM
            res = estudiar(page, url, ancho, alto, margen, real)
            titulo = (f"{name} ({ancho} × {alto} mm, márgenes de {margen} mm): alto útil nominal "
                      f"{nominal:.2f} px, real de Chromium {real:.2f} px")
            t = table(res, titulo)
            print(t, "\n")
            informe.append(t + "\n")
            for n, r in res.items():
                if not r["coincide"]:
                    print(f"  {n}: " + "; ".join(
                        f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})"
                        for d in r["detalle"] if d["desvio"])[:400])
                if not r["mismas_paginas_con_lecturas"]:
                    print(f"  {n}: con las lecturas visibles el PDF tiene otro número de páginas")
            ok = criterion(res)
            reserva = all(r["reserva"]["coincide"] for r in res.values())
            ms = res["largo (informativo)"]["ms"]
            paginas = res["largo (informativo)"]["paginas_calc"]
            line = (f"Criterio del enfoque B (4 de 5 iguales y desvío ≤ 1 línea) en {name}: "
                    f"{'CUMPLE' if ok else 'NO CUMPLE'}. Plan de reserva: "
                    f"{'todas las páginas iguales' if reserva else 'HAY DIFERENCIAS'}. "
                    f"Cálculo del texto largo ({paginas} págs.): {ms:.0f} ms.")
            print(line, "\n")
            informe.append(line + "\n")
            if i == 0:
                pasa = ok

        if barrido:
            filas = ["### Barrido de tamaños y márgenes (cinco textos)", "",
                     "| Página | Margen | Alto nominal / real (px) | Enfoque B: textos iguales, desvío máx. |"
                     " Plan de reserva |", "|---|---|---|---|---|"]
            for name, ancho, alto, margen in BARRIDO:
                real = alto_real(sonda, ancho, alto, margen)
                res = {n: r for n, r in estudiar(page, url, ancho, alto, margen).items() if n in CRITERIO}
                iguales = sum(r["coincide"] for r in res.values())
                desvio = max(r["desvio_max"] for r in res.values())
                reserva = sum(r["reserva"]["coincide"] for r in res.values())
                filas.append(f"| {name} | {margen} mm | {(alto - 2 * margen) * PX_POR_MM:.2f} / {real:.2f} | "
                             f"{iguales} de 5, {desvio} | {reserva} de 5 iguales |")
                print(filas[-1])
            informe.append("\n".join(filas) + "\n")

        print("== @page y cajas de margen ==")
        informe.append("### @page y cajas de margen\n")
        for name, ok, detalle in probar_page(nav):
            print(("  OK    " if ok else "  FALLO ") + name + f" — {detalle}")
            informe.append(f"- {'OK' if ok else 'FALLO'}: {name} — {detalle}")
            pasa = pasa and ok
        nav.close()

    salida = ROOT / "tests/datos/paginas_chrome.md"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text("\n".join(informe) + "\n", encoding="utf-8")
    print(f"\nResultado escrito en {salida}")
    return 0 if pasa else 1


if __name__ == "__main__":
    argumentos = [a for a in sys.argv[1:] if a != "--barrido"]
    sys.exit(main(argumentos[0] if argumentos else POR_DEFECTO, "--barrido" in sys.argv))
