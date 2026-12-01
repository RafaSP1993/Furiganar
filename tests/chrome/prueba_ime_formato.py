"""Furigana automático dentro de texto con formato (Playwright + Chrome, sin Qt), en el editor nuevo (6i.4).

Fallo visto en la app (2026-11-19): al escribir con el IME dentro de negrita, subrayado, etc., la palabra convertida
(辛い) perdía el formato, y al final de un párrafo con formato se salía incluso del párrafo. En el editor nuevo la
lectura se pone con una transacción que copia las marcas de lo que sustituye (reemplazarConHtml). Afecta al furigana
automático, a F2 y al retroceso junto a una palabra con furigana.

El IME se simula con CDP (imeSetComposition + insertText) y la respuesta de Python (MeCab) con
aplicarPendiente(id, html), que es lo que llama la app. El id de la lectura pendiente sale del aviso «furi:N».

Uso:  python tests/chrome/prueba_ime_formato.py [ruta/editor_nuevo.html]
Sale con 0 si todo está bien, con 1 si alguna comprobación falla.
"""
import re
import sys

from comun import Resultados, abrir_chrome, cursor, deshacer, html, preparar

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

# Espera al aviso «furi:N» (lo manda el editor al confirmar el IME un texto con kanji) y da su N, o null.
ESPERAR_FURI_JS = """() => new Promise((listo) => {
    const t0 = performance.now();
    const mirar = () => {
        const a = avisosPuente.filter((x) => x.startsWith('furi:'));
        if (a.length) listo(Number(a[a.length - 1].slice(5)));
        else if (performance.now() - t0 > 2000) listo(null);
        else setTimeout(mirar, 20);
    };
    mirar();
})"""


def sin_lecturas(fragmento: str) -> str:
    """El texto que se lee de un trozo de HTML (sin etiquetas ni lecturas)."""
    return re.sub(r"<rt>.*?</rt>|<[^>]+>", "", fragmento)


def poner(page, doc: str, letra: int | None = None) -> None:
    """Pone el documento y el cursor (en la marca CURSOR o delante de la letra `letra`, en letras visibles).

    Si la posición es el final de un párrafo, las letras no la distinguen del principio del siguiente: se pone el
    cursor en la letra anterior y se pulsa la flecha derecha, que lo deja al final del párrafo.
    """
    if CURSOR in doc:
        letra = len(sin_lecturas(doc.split(CURSOR)[0]))
        doc = doc.replace(CURSOR, "")
    preparar(page, doc)
    if letra is None:
        return
    final, acumulado = False, 0
    for parrafo in doc.split("</div>"):
        acumulado += len(sin_lecturas(parrafo))
        if sin_lecturas(parrafo) and acumulado == letra:
            final = True
    if final and letra > 0:
        cursor(page, letra - 1)
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(30)
    else:
        cursor(page, letra)


def rehacer(page) -> None:
    page.keyboard.press("Control+y")
    page.wait_for_timeout(30)


def main() -> int:
    res = Resultados()
    with abrir_chrome() as page:
        page.evaluate("() => activarAutoFurigana(true)")
        cdp = page.context.new_cdp_session(page)

        def escribir(texto: str) -> None:
            cdp.send("Input.insertText", {"text": texto})
            page.wait_for_timeout(30)

        def ime(aplicar: bool = True):
            """からい → 辛い con el IME; si aplicar, llega la lectura de Python."""
            cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
            escribir("辛い")
            ident = page.evaluate(ESPERAR_FURI_JS)
            if aplicar and ident:
                page.evaluate("([i, h]) => aplicarPendiente(i, h)", [ident, RUBY])
            return ident

        print("== 1. La palabra convertida se queda dentro del formato ==")
        for fnombre, plantilla, selector in FORMATOS:
            for cnombre, doc, dentro in CASOS:
                poner(page, doc.replace("{F}", plantilla.format(dentro)))
                pedido = ime()
                esperado = doc.replace("{F}", plantilla.format(dentro.replace(CURSOR, RUBY)))
                res.anota(f"{fnombre}, {cnombre}", bool(pedido) and html(page) == esperado, html(page))

        print("\n== 2. Después de la conversión ==")
        poner(page, "<div>私は<b>とても</b>です。</div>", 5)
        ime()
        escribir("ね")
        res.anota(
            "se sigue escribiendo en negrita",
            html(page) == f"<div>私は<b>とても{RUBY}ね</b>です。</div>",
            html(page),
        )
        poner(page, "<div>私は<b>とても</b>です。</div>", 5)
        pedido = ime(aplicar=False)
        escribir("ね")  # la lectura de Python llega después
        page.evaluate("([i, h]) => aplicarPendiente(i, h)", [pedido, RUBY])
        escribir("よ")
        res.anota(
            "si ya se ha seguido escribiendo, el cursor no se mueve",
            html(page) == f"<div>私は<b>とても{RUBY}ねよ</b>です。</div>",
            html(page),
        )
        poner(page, "<div>私は<b>とても</b>です。</div>", 5)
        ime()
        deshacer(page)
        a = html(page)
        deshacer(page)
        b = html(page)
        rehacer(page)
        rehacer(page)
        c = html(page)
        res.anota(
            "Ctrl+Z quita el furigana y luego el texto; Ctrl+Y lo devuelve",
            a == "<div>私は<b>とても辛い</b>です。</div>"
            and b == "<div>私は<b>とても</b>です。</div>"
            and c == f"<div>私は<b>とても{RUBY}</b>です。</div>",
            f"{a} | {b} | {c}",
        )

        print("\n== 3. F2 y retroceso dentro de un formato ==")
        poner(page, f"<div>私は<b>とても{RUBY}</b>です。</div>", 5)
        page.evaluate("() => { infoRuby(); reemplazarRuby('<ruby>辛<rt>つら</rt></ruby>'); }")
        res.anota(
            "F2: la palabra sigue en negrita",
            html(page) == "<div>私は<b>とても<ruby>辛<rt>つら</rt></ruby>い</b>です。</div>",
            html(page),
        )
        # Con el furigana automático puesto, lo que queda de la palabra conserva su marca y la lectura nueva la pide
        # el aviso «furi» (RF-03, criterio 4): en el editor viejo se le quitaba la marca. Lo que se mira es que lo
        # que queda sigue dentro de la negrita.
        poner(page, "<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 7)
        page.keyboard.press("Backspace")
        h = html(page)
        res.anota(
            "retroceso tras la palabra: lo que queda sigue en negrita",
            h.startswith("<div>私は<b>とても") and "日" in h.split("</b>")[0] and "本" not in sin_lecturas(h),
            h,
        )
        poner(page, "<div>私は<b>とても<ruby>日本<rt>にほん</rt></ruby>い</b>です。</div>", 5)
        page.keyboard.press("Delete")
        h = html(page)
        res.anota(
            "Supr ante la palabra: lo que queda sigue en negrita",
            h.startswith("<div>私は<b>とても") and "本" in h.split("</b>")[0] and "日" not in sin_lecturas(h),
            h,
        )

        print("\n== 4. Lo que ya funcionaba ==")
        poner(page, "<div>私はとても</div><div>次</div>", 5)
        ime()
        res.anota(
            "sin formato, al final del párrafo",
            html(page) == f"<div>私はとても{RUBY}</div><div>次</div>",
            html(page),
        )
        poner(page, "<div><b>とても</b>私は</div><div>次</div>", 5)
        ime()
        res.anota(
            "texto normal al final de un párrafo con negrita delante",
            html(page) == f"<div><b>とても</b>私は{RUBY}</div><div>次</div>",
            html(page),
        )
        poner(page, '<div class="e-titulo1">私は<b>とても</b></div><div>次</div>', 5)
        ime()
        res.anota(
            "negrita al final de un título",
            html(page) == f'<div class="e-titulo1">私は<b>とても{RUBY}</b></div><div>次</div>',
            html(page),
        )
        poner(page, '<div>私は<b><span data-c="c1">とても</span></b>です。</div>', 5)
        ime()
        res.anota(
            "formato anidado (negrita y color)",
            html(page) == f'<div>私は<b><span data-c="c1">とても{RUBY}</span></b>です。</div>',
            html(page),
        )
        # Al principio de un formato, Chromium escribe fuera de él (como Word: toma el formato de la letra de
        # antes). No es del furigana: se comprueba que la conversión no lo empeora.
        poner(page, f"<div>私は<b>{CURSOR}とても</b>です。</div>")
        ime()
        res.anota(
            "al principio del formato: fuera, como al escribir sin furigana",
            html(page) == f"<div>私は{RUBY}<b>とても</b>です。</div>",
            html(page),
        )

        print("\n== 5. Tiempo en un documento largo ==")
        largo = "".join(f"<div>私は<b>とても</b>元気です。{'あ' * 300}</div>" for _ in range(120))
        poner(page, largo, 5)
        cdp.send("Input.imeSetComposition", {"text": "からい", "selectionStart": 3, "selectionEnd": 3})
        escribir("辛い")
        pedido = page.evaluate(ESPERAR_FURI_JS)
        ms = page.evaluate(
            "([i, h]) => { const t = performance.now(); aplicarPendiente(i, h); return performance.now() - t; }",
            [pedido, RUBY],
        )
        res.anota(
            f"conversión dentro de negrita en ~40.000 caracteres: {ms:.0f} ms (< 150)",
            pedido is not None and ms < 150,
            f"{ms:.0f} ms, pedido={pedido}",
        )
    return res.salida()


if __name__ == "__main__":
    sys.exit(main())
