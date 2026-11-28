"""Estudio de viabilidad del modo página (fase 6h, tarea 1).

¿Coincide el cálculo de saltos de página hecho en pantalla (enfoque B: un
script mide dónde cae cada línea) con las páginas que saca Chromium al
imprimir el PDF? Si coincide, la pantalla puede dibujar las hojas y los números
sin tocar el documento y el PDF saldrá igual. Si no, plan de reserva: la
exportación fuerza los saltos que diga el script.

Carga `editor.html` a pelo en Chrome (sin Qt), igual que las otras pruebas, y
para cada texto de prueba:

1. Pone el editor como estaría en «modo página»: el ancho útil de la hoja en mm,
   sin relleno. Las lecturas se ven, como en pantalla.
2. Calcula los saltos con `JS_PAGINAS` (el script de B).
3. Genera el PDF con `page.pdf()` al mismo tamaño y márgenes, con las lecturas
   ocultas (`visibility: hidden` no cambia la maquetación) para que el texto
   que se extrae de cada página sea solo el de la base.
4. Compara dónde empieza cada página en el PDF con lo que dijo el cálculo y
   mide el desvío en líneas.

Criterio de paso (sección 10.5): las páginas coinciden en 4 de los 5 textos y el
desvío máximo es de una línea.

Además comprueba `@page` con cajas de margen (número de página, formatos,
empezar en N, sin número en la portada, márgenes).

Uso:  python tests/estudio_modo_pagina.py [ruta/editor.html] [--barrido]
      (--barrido: además 15 tamaños y márgenes; tarda unos minutos)
Sale con 0 si se cumple el criterio y todo `@page` funciona, con 1 si no.

Herramientas: Playwright + Chrome y `pypdf` para leer el texto del PDF. Son del
entorno de pruebas, no de la app (no van en pyproject.toml). La parte que sirve
también para el Chromium de PySide6 (textos, script y comparación) no importa
Playwright: está en `tests/paginas_comun.py` (H-15).
"""
import io
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from paginas_comun import (  # noqa: E402  (lo común de las pruebas del modo página, H-15)
    CASOS_PAGE,
    CRITERIO,
    CUERPO_PAGE,
    JS_PAGINAS,
    PAGINAS,
    POR_DEFECTO,
    PX_POR_MM,
    comparar,
    criterio,
    css_modo_pagina,
    numeros_de_pdf,
    tabla,
    textos,
)

from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado



# ---------------------------------------------------------------------------
# Chrome con Playwright
# ---------------------------------------------------------------------------


def preparar(page, url, html, ancho_mm, margen_mm):
    page.goto(url)
    page.evaluate(
        """([html, css]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);
            aplicarTema("claro");
            const st = document.createElement("style");
            st.id = "modo-pagina";
            document.head.append(st);
            editor.blur();
        }""",
        [html, css_de_datos(DATOS_POR_DEFECTO)],
    )
    page.evaluate("(css) => { document.getElementById('modo-pagina').textContent = css; }",
                  css_modo_pagina(ancho_mm, margen_mm))
    page.evaluate("() => document.fonts.ready")


def textos_de_pdf(pdf):
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages]


def pdf_de(page, ancho, alto, margen, **extra):
    m = f"{margen}mm"
    return page.pdf(width=f"{ancho}mm", height=f"{alto}mm",
                    margin={"top": m, "bottom": m, "left": m, "right": m}, **extra)


def alto_real(page, ancho, alto, margen):
    """Alto útil que usa de verdad Chromium al imprimir, en px CSS.

    No es exactamente (alto − 2 × margen) en mm: el tamaño de página se
    redondea por el camino (medido: entre 0,8 y 2,7 px más). Se busca con
    PDFs de prueba: un bloque de x px seguido de otro de 1 px que no se puede
    partir; el mayor x con una sola página da el alto.
    """
    from pypdf import PdfReader

    def una_pagina(x):
        page.set_content(
            f"<body style='margin:0'><div style='height:{x}px'></div>"
            "<div style='height:1px'><span style='display:inline-block;height:1px;"
            "width:1px;vertical-align:top'></span></div></body>")
        return len(PdfReader(io.BytesIO(pdf_de(page, ancho, alto, margen))).pages) == 1

    lo, hi = (alto - 2 * margen) * PX_POR_MM - 10, (alto - 2 * margen) * PX_POR_MM + 10
    while hi - lo > 1 / 64:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if una_pagina(m) else (lo, m)
    return lo + 1


def estudiar(page, url, ancho, alto, margen, real=None):
    """Para cada texto: enfoque B con el alto nominal (el que decide), enfoque B
    con el alto real de Chromium (si se da) y plan de reserva (saltos forzados
    en la copia impresa, calculados con el alto nominal)."""
    resultados = {}
    nominal = (alto - 2 * margen) * PX_POR_MM
    for nombre, html in textos().items():
        preparar(page, url, html, ancho, margen)
        calculo = page.evaluate(JS_PAGINAS, [nominal, False])
        calculo_real = page.evaluate(JS_PAGINAS, [real, False]) if real else None
        # Para el texto: lecturas ocultas (no cambia la maquetación).
        page.evaluate("() => editor.classList.add('sin-furigana')")
        textos_pdf = textos_de_pdf(pdf_de(page, ancho, alto, margen))
        r = comparar(calculo, textos_pdf)
        r["ms"] = calculo["ms"]
        if calculo_real:
            r["real"] = comparar(calculo_real, textos_pdf)
        # Comprobación: con las lecturas visibles salen las mismas páginas.
        page.evaluate("() => editor.classList.remove('sin-furigana')")
        r["mismas_paginas_con_lecturas"] = len(textos_de_pdf(pdf_de(page, ancho, alto, margen))) == len(textos_pdf)
        # Plan de reserva: la página es desechable, así que se fuerza aquí mismo.
        preparar(page, url, html, ancho, margen)
        forzado = page.evaluate(JS_PAGINAS, [nominal, True])
        page.evaluate("() => editor.classList.add('sin-furigana')")
        r["reserva"] = comparar(forzado, textos_de_pdf(pdf_de(page, ancho, alto, margen)))
        resultados[nombre] = r
    return resultados


# ---------------------------------------------------------------------------


def probar_page(nav):
    """Cada caso en un PDF A4 con 15 mm de margen. Devuelve [(nombre, ok, detalle)]."""
    salida = []
    page = nav.new_page()

    def pdf(css, **extra):
        page.set_content(
            "<html lang='ja'><style>body { margin: 0; font: 20px/2.3 'Noto Serif CJK JP', serif }"
            f" @page {{ size: 210mm 297mm; margin: 15mm }} {css}</style><body>{CUERPO_PAGE}</body></html>")
        return numeros_de_pdf(page.pdf(**extra))

    for nombre, css, ok in CASOS_PAGE:
        r = pdf(css, prefer_css_page_size=True)
        salida.append((nombre, bool(ok(r)), " · ".join(p["abajo"] or p["arriba"] or "∅" for p in r[:3])
                       + f" … {r[9]['abajo'] or r[9]['arriba']} ({len(r)} págs.)"))

    # Márgenes: la exportación de la app da los suyos (QPageLayout, 15 mm) y el
    # CSS podría pedir otros. Aquí, page.pdf() con 15 mm y @page con 30 mm.
    css30 = "@page { margin: 30mm; @bottom-center { content: counter(page) } }"
    r = pdf(css30, width="210mm", height="297mm",
            margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    arriba_mm = (r[0]["alto"] - r[0]["primera_y"]) / 72 * 25.4
    salida.append(("márgenes: manda @page (30 mm) sobre los de page.pdf() (15 mm)",
                   arriba_mm > 30, f"primera línea a {arriba_mm:.0f} mm del borde superior"))
    page.close()
    return salida


# ---------------------------------------------------------------------------


# Barrido opcional (--barrido): más tamaños y márgenes, para ver cuánto
# depende el enfoque B de la suerte con el redondeo del alto de la página.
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
        for i, (nombre, ancho, alto, margen) in enumerate(PAGINAS):
            real = alto_real(sonda, ancho, alto, margen)
            nominal = (alto - 2 * margen) * PX_POR_MM
            res = estudiar(page, url, ancho, alto, margen, real)
            titulo = (f"{nombre} ({ancho} × {alto} mm, márgenes de {margen} mm): alto útil nominal "
                      f"{nominal:.2f} px, real de Chromium {real:.2f} px")
            t = tabla(res, titulo)
            print(t, "\n")
            informe.append(t + "\n")
            for n, r in res.items():
                if not r["coincide"]:
                    print(f"  {n}: " + "; ".join(
                        f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})"
                        for d in r["detalle"] if d["desvio"])[:400])
                if not r["mismas_paginas_con_lecturas"]:
                    print(f"  {n}: con las lecturas visibles el PDF tiene otro número de páginas")
            ok = criterio(res)
            reserva = all(r["reserva"]["coincide"] for r in res.values())
            ms = res["largo (informativo)"]["ms"]
            paginas = res["largo (informativo)"]["paginas_calc"]
            linea = (f"Criterio del enfoque B (4 de 5 iguales y desvío ≤ 1 línea) en {nombre}: "
                     f"{'CUMPLE' if ok else 'NO CUMPLE'}. Plan de reserva: "
                     f"{'todas las páginas iguales' if reserva else 'HAY DIFERENCIAS'}. "
                     f"Cálculo del texto largo ({paginas} págs.): {ms:.0f} ms.")
            print(linea, "\n")
            informe.append(linea + "\n")
            if i == 0:
                pasa = ok

        if barrido:
            filas = ["### Barrido de tamaños y márgenes (cinco textos)", "",
                     "| Página | Margen | Alto nominal / real (px) | Enfoque B: textos iguales, desvío máx. |"
                     " Plan de reserva |", "|---|---|---|---|---|"]
            for nombre, ancho, alto, margen in BARRIDO:
                real = alto_real(sonda, ancho, alto, margen)
                res = {n: r for n, r in estudiar(page, url, ancho, alto, margen).items() if n in CRITERIO}
                iguales = sum(r["coincide"] for r in res.values())
                desvio = max(r["desvio_max"] for r in res.values())
                reserva = sum(r["reserva"]["coincide"] for r in res.values())
                filas.append(f"| {nombre} | {margen} mm | {(alto - 2 * margen) * PX_POR_MM:.2f} / {real:.2f} | "
                             f"{iguales} de 5, {desvio} | {reserva} de 5 iguales |")
                print(filas[-1])
            informe.append("\n".join(filas) + "\n")

        print("== @page y cajas de margen ==")
        informe.append("### @page y cajas de margen\n")
        for nombre, ok, detalle in probar_page(nav):
            print(("  OK    " if ok else "  FALLO ") + nombre + f" — {detalle}")
            informe.append(f"- {'OK' if ok else 'FALLO'}: {nombre} — {detalle}")
            pasa = pasa and ok
        nav.close()

    salida = RAIZ / "tests/datos/paginas_chrome.md"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text("\n".join(informe) + "\n", encoding="utf-8")
    print(f"\nResultado escrito en {salida}")
    return 0 if pasa else 1


if __name__ == "__main__":
    argumentos = [a for a in sys.argv[1:] if a != "--barrido"]
    sys.exit(main(argumentos[0] if argumentos else POR_DEFECTO, "--barrido" in sys.argv))
