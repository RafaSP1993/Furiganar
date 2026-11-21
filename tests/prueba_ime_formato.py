"""Furigana automático dentro de texto con formato (Playwright + Chrome, sin Qt).

Fallo visto en la app (2026-11-19): al escribir con el IME dentro de negrita,
subrayado, etc., la palabra convertida (辛い) perdía el formato, y al final de un
párrafo con formato se salía incluso del párrafo. Causa: insertHTML de Chromium
saca a propósito lo insertado fuera de <b>, <u>, <s> y <span style>. Arreglo:
dentro de un formato, insertarHTML usa el motor por copia (reemplazarRango).
Afecta al furigana automático, a F2 y al retroceso junto a una palabra con furigana.

El IME se simula con CDP (imeSetComposition + insertText) y la respuesta de
Python (MeCab) con aplicarPendiente(id, html), que es lo que llama la app.

Uso:
    python tests/prueba_ime_formato.py [ruta/a/editor.html]
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parents[1]
POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado

RUBY = "<ruby>辛<rt>から</rt></ruby>い"
CURSOR = "⁣"  # marca dónde va el cursor en los HTML de prueba
FORMATOS = [  # (nombre, plantilla, selector)
    ("negrita", "<b>{}</b>", "b"),
    ("subrayado", "<u>{}</u>", "u"),
    ("傍点", '<em class="bouten">{}</em>', "em"),
    ("tachado", "<s>{}</s>", "s"),
    ("color", '<span data-c="c1">{}</span>', "[data-c]"),
    ("tamaño", '<span style="font-size: 20pt;">{}</span>', "span[style]"),
    ("resaltado", '<mark data-r="r1">{}</mark>', "mark"),
]
CASOS = [  # (nombre, documento, texto con formato y el cursor)
    ("en medio", "<div>私は{F}です。</div>", f"とて{CURSOR}も"),
    ("al final del formato", "<div>私は{F}です。</div>", f"とても{CURSOR}"),
    ("al final del párrafo", "<div>私は{F}</div><div>次</div>", f"とても{CURSOR}"),
    ("párrafo entero con formato", "<div>{F}</div><div>次</div>", f"とても{CURSOR}"),
]
RESULTADOS = []


def anota(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, ok))
    print(("  OK    " if ok else "  FALLO ") + nombre + ("" if ok else f" — {detalle}"))


def main(ruta):
    url = pathlib.Path(ruta).resolve().as_uri()
    print(f"Editor: {url}\n")
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        page = nav.new_page(viewport={"width": 1100, "height": 760})
        page.goto(url)
        page.evaluate("() => activarAutoFurigana(true)")
        cdp = page.context.new_cdp_session(page)

        def html():
            return page.evaluate("() => sinAnclas(editor.innerHTML)")

        def poner(doc, letra=None):
            """Pone el documento y el cursor (en la marca CURSOR o tras la letra n)."""
            page.evaluate(
                """([h, i, marca]) => {
                    editor.innerHTML = h; anclarRubies(); editor.focus();
                    if (i !== null) { cursorEnLetra(i); return; }
                    const w = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT);
                    for (let n; (n = w.nextNode());) {
                        const k = n.data.indexOf(marca);
                        if (k < 0) continue;
                        n.deleteData(k, 1);
                        const r = document.createRange();
                        r.setStart(n, k);
                        const s = getSelection(); s.removeAllRanges(); s.addRange(r);
                        return;
                    }
                }""",
                [doc, letra, CURSOR],
            )

        def escribir(texto):
            cdp.send("Input.insertText", {"text": texto})
            page.wait_for_timeout(30)

        def ime(aplicar=True):
            """からい → 辛い con el IME; si aplicar, llega la lectura de Python."""
            cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
            escribir("辛い")
            ident = page.evaluate("() => pendiente && pendiente.id")
            if aplicar and ident:
                page.evaluate("([i, h]) => aplicarPendiente(i, h)", [ident, RUBY])
            return ident

        print("== 1. La palabra convertida se queda dentro del formato ==")
        for fnombre, plantilla, selector in FORMATOS:
            for cnombre, doc, dentro in CASOS:
                poner(doc.replace("{F}", plantilla.format(dentro)))
                pedido = ime()
                esperado = doc.replace("{F}", plantilla.format(dentro.replace(CURSOR, RUBY)))
                anota(f"{fnombre}, {cnombre}", bool(pedido) and html() == esperado, html())

        print("\n== 2. Después de la conversión ==")
        poner("<div>私は<b>とても</b>です。</div>", 5)
        ime()
        escribir("ね")
        anota("se sigue escribiendo en negrita",
              html() == f"<div>私は<b>とても{RUBY}ね</b>です。</div>", html())
        poner("<div>私は<b>とても</b>です。</div>", 5)
        pedido = ime(aplicar=False)
        escribir("ね")  # la lectura de Python llega después
        page.evaluate("([i, h]) => aplicarPendiente(i, h)", [pedido, RUBY])
        escribir("よ")
        anota("si ya se ha seguido escribiendo, el cursor no se mueve",
              html() == f"<div>私は<b>とても{RUBY}ねよ</b>です。</div>", html())
        poner("<div>私は<b>とても</b>です。</div>", 5)
        ime()
        page.keyboard.press("Control+z")
        a = html()
        page.keyboard.press("Control+z")
        b = html()
        page.keyboard.press("Control+y")
        page.keyboard.press("Control+y")
        c = html()
        anota("Ctrl+Z quita el furigana y luego el texto; Ctrl+Y lo devuelve",
              a == "<div>私は<b>とても辛い</b>です。</div>" and b == "<div>私は<b>とても</b>です。</div>"
              and c == f"<div>私は<b>とても{RUBY}</b>です。</div>", f"{a} | {b} | {c}")

        print("\n== 3. F2 y retroceso dentro de un formato ==")
        poner(f"<div>私は<b>とても{RUBY}</b>です。</div>", 5)
        page.evaluate("() => { infoRuby(); reemplazarRuby('<ruby>辛<rt>つら</rt></ruby>'); }")
        anota("F2: la palabra sigue en negrita",
              html() == "<div>私は<b>とても<ruby>辛<rt>つら</rt></ruby>い</b>です。</div>", html())
        poner("<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 7)
        page.keyboard.press("Backspace")
        anota("retroceso tras la palabra: lo que queda sigue en negrita",
              html().startswith("<div>私は<b>とても日"), html())
        poner("<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 5)
        page.keyboard.press("Delete")
        anota("Supr ante la palabra: lo que queda sigue en negrita",
              html().startswith("<div>私は<b>とても本"), html())

        print("\n== 4. Lo que ya funcionaba ==")
        poner("<div>私はとても</div><div>次</div>", 5)
        ime()
        anota("sin formato, al final del párrafo",
              html() == f"<div>私はとても{RUBY}</div><div>次</div>", html())
        poner("<div><b>とても</b>私は</div><div>次</div>", 5)
        ime()
        anota("texto normal al final de un párrafo con negrita delante",
              html() == f"<div><b>とても</b>私は{RUBY}</div><div>次</div>", html())
        poner('<div class="e-titulo1">私は<b>とても</b></div><div>次</div>', 5)
        ime()
        anota("negrita al final de un título",
              html() == f'<div class="e-titulo1">私は<b>とても{RUBY}</b></div><div>次</div>', html())
        poner('<div>私は<b><span data-c="c1">とても</span></b>です。</div>', 5)
        ime()
        anota("formato anidado (negrita y color)",
              html() == f'<div>私は<b><span data-c="c1">とても{RUBY}</span></b>です。</div>', html())
        # Al principio de un formato, Chromium escribe fuera de él (como Word: toma
        # el formato de la letra de antes). No es del furigana: se comprueba que
        # la conversión no lo empeora.
        poner(f"<div>私は<b>{CURSOR}とても</b>です。</div>")
        ime()
        anota("al principio del formato: fuera, como al escribir sin furigana",
              html() == f"<div>私は{RUBY}<b>とても</b>です。</div>", html())

        print("\n== 5. Tiempo en un documento largo ==")
        largo = "".join(f"<div>私は<b>とても</b>元気です。{'あ' * 300}</div>" for _ in range(120))
        poner(largo, 5)
        cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
        escribir("辛い")
        pedido = page.evaluate("() => pendiente && pendiente.id")
        ms = page.evaluate(
            "([i, h]) => { const t = performance.now(); aplicarPendiente(i, h); return performance.now() - t; }",
            [pedido, RUBY])
        anota(f"conversión dentro de negrita en ~40.000 caracteres: {ms:.0f} ms (< 150)", ms < 150, f"{ms:.0f} ms")

        nav.close()

    bien = sum(ok for _, ok in RESULTADOS)
    print(f"\n== {bien}/{len(RESULTADOS)} comprobaciones OK ==")
    for nombre, ok in RESULTADOS:
        if not ok:
            print(f"  FALLO: {nombre}")
    return bien == len(RESULTADOS)


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else POR_DEFECTO) else 1)
