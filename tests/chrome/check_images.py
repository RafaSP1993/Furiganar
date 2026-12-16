"""Images in the editor: page mode against the PDF, gapcursor and IME, deleting, pasting, vertical text and weight."""
import base64
import os
import re
import shutil
import statistics
import struct
import sys
import zlib

from common import Results, html, open_chrome, prepare, url_editor

# isort: split
import check_lists_borders_and_shading as lbs

LINE = "日本語の文章をここに書きます。" * 3


def _png(width: int, height: int, rows: bytes) -> bytes:
    """Return a PNG file (RGB, 8 bits) from its raw rows, without Pillow."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def png(width: int, height: int, color=(0, 0, 255)) -> str:
    row = b"\x00" + bytes(color) * width
    return "data:image/png;base64," + base64.b64encode(_png(width, height, row * height)).decode()


def photo() -> str:
    """Return a 2000 × 1500 image with noise (about 12 MB in base64), as heavy as a photo PNG."""
    rows = b"".join(b"\x00" + os.urandom(2000 * 3) for _ in range(1500))
    return "data:image/png;base64," + base64.b64encode(_png(2000, 1500, rows)).decode()


def image(src: str, width: str = "50", alignment: str = "centro") -> str:
    return f'<div class="imagen a-{alignment}"><img class="w-{width}" src="{src}" alt=""></div>'


def short(text: str) -> str:
    return re.sub(r'<div class="imagen[^>]*><img[^>]*></div>', "[IMG]", text)


def blue(sheet):
    """Return the first and last rows and columns of the blue image in a sheet, or None."""
    import numpy as np

    a = np.asarray(sheet.convert("RGB")).astype(int)
    mask = (a[..., 2] > 200) & (a[..., 0] < 60) & (a[..., 1] < 60)
    rows, cols = np.nonzero(mask.sum(1))[0], np.nonzero(mask.sum(0))[0]
    return (int(rows[0]), int(rows[-1]), int(cols[0]), int(cols[-1])) if len(rows) else None


def near(a, b) -> bool:
    """Screen and PDF may be 1 or 2 px apart (rounding of the crop and of a fractional image height)."""
    if a is None or b is None:
        return a == b
    return all(0 <= p - q <= 2 for p, q in zip(a, b, strict=True))


def wait_images(page) -> None:
    page.evaluate("() => Promise.all([...document.images].map((i) => i.decode().catch(() => null)))")
    page.wait_for_timeout(400)


def same_as_pdf(page, res, name: str) -> None:
    screen, pdf = lbs.screen_sheets(page), lbs.pdf_sheets(page)
    pairs = list(zip(screen, pdf, strict=False))
    images = [(blue(a), blue(b)) for a, b in pairs]
    shading = [(lbs.profile(a)["sombreado"], lbs.profile(b)["sombreado"]) for a, b in pairs]
    ok = (len(screen) == len(pdf) and all(near(a, b) for a, b in images)
          and all(near(a, b) for a, b in shading))
    res.check(f"{name}: igual en pantalla y en el PDF ({len(screen)} hojas y {len(pdf)} páginas)", ok,
              {"imagen": images, "sombreado": shading})


def check_page_mode(page, res) -> None:
    print("== 1. Modo página: la imagen no se parte, pantalla frente al PDF ==")
    if not shutil.which("pdftoppm"):
        res.omit("pantalla frente al PDF con imágenes (pdftoppm no está)")
        return
    wide = png(800, 600)
    seen: set[bool] = set()
    for n in range(10, 30):
        content = ("".join(f"<div>{LINE}</div>" for _ in range(n)) + image(wide, "75")
                   + "".join(f'<div data-s="r1">{LINE}</div>' for _ in range(6)))
        page.goto(url_editor())
        lbs.load_page_mode(page, content)
        wait_images(page)
        starts = page.evaluate("""() => { const c = pruebas.paginas.resultado;
            const u = c.unidades.findIndex((u) => u.el && u.el.classList.contains('imagen'));
            return c.paginas.includes(c.lineas.findIndex((l) => l.bloque === u)); }""")
        if starts in seen:
            continue
        seen.add(starts)
        same_as_pdf(page, res, "una imagen que no cabe pasa entera a la hoja siguiente" if starts
                    else "una imagen dentro de la hoja")
        if len(seen) == 2:
            break
    res.check("se han dado los dos casos (imagen que empieza hoja y dentro de una hoja)", len(seen) == 2, seen)

    page.goto(url_editor())
    lbs.load_page_mode(page, f"<div>{LINE}</div>" + image(png(600, 3000), "100")
                       + "".join(f'<div data-s="r1">{LINE}</div>' for _ in range(3)))
    wait_images(page)
    height = page.evaluate("() => document.querySelector('#editor img').getBoundingClientRect().height")
    useful = page.evaluate("() => medidasHoja().util")
    res.check("una imagen más alta que el área útil queda por debajo de ella", useful - 3 <= height <= useful - 1,
              (height, useful))
    same_as_pdf(page, res, "una imagen más alta que el área útil")

    page.goto(url_editor())
    lbs.load_page_mode(page, image(wide, "50") + "".join(f'<div data-s="r1">{LINE}</div>' for _ in range(4))
                       + '<div class="salto"></div>' + image(wide, "25", "derecha")
                       + "".join(f'<div data-s="r1">{LINE}</div>' for _ in range(4)))
    wait_images(page)
    same_as_pdf(page, res, "una imagen al principio del documento y otra justo detrás de un salto")

    page.goto(url_editor())
    lbs.load_page_mode(page, "".join(f"<div>{LINE}</div>" for _ in range(20)))
    sheets = page.evaluate("() => pruebas.paginas.resultado.p0.length")
    page.evaluate("() => { darFoco(); pruebas.ponerCursor(30); }")
    page.evaluate("(src) => insertarImagen(src, '', '100')", photo())
    page.wait_for_timeout(500)
    after = page.evaluate("""() => { const c = pruebas.paginas.resultado;
        const u = c.unidades.find((u) => u.el && u.el.classList.contains('imagen'));
        return {hojas: c.p0.length, alto: u.B - u.T, img: document.querySelector('#editor img').getBoundingClientRect().height}; }""")
    res.check("al insertar una imagen las hojas se recalculan con su alto", after["hojas"] > sheets
              and abs(after["alto"] - after["img"]) < 1, (sheets, after))


def check_cursor_and_ime(page, res) -> None:
    src = png(800, 600)
    img = image(src)
    cdp = page.context.new_cdp_session(page)

    def ime(text: str) -> bool:
        cdp.send("Input.imeSetComposition", {"text": text, "selectionStart": len(text), "selectionEnd": len(text)})
        page.wait_for_timeout(20)
        cdp.send("Input.imeSetComposition", {"text": text + "ふ", "selectionStart": len(text) + 1,
                                             "selectionEnd": len(text) + 1})
        page.wait_for_timeout(20)
        composing = page.evaluate("() => pruebas.componiendo")
        cdp.send("Input.insertText", {"text": text})
        page.wait_for_timeout(40)
        return composing

    def load(content: str, vertical: bool) -> None:
        prepare(page, content)
        page.evaluate(f"() => {{ aplicarVista({str(vertical).lower()}); darFoco(); }}")

    def before_cursor() -> str:
        return page.evaluate("() => pruebas.visible().slice(0, pruebas.cursor() ?? 0)")

    for vertical in (False, True):
        print(f"\n== 2. Cursor e IME junto a una imagen ({'vertical' if vertical else 'horizontal'}) ==")
        back = "ArrowUp" if vertical else "ArrowLeft"
        up = "ArrowLeft" if vertical else "ArrowUp"
        cases = [
            ("al principio, con ← (selecciona la imagen y luego el hueco)", img + "<div>後</div>", 0, [back, back],
             "<div>雨</div>[IMG]<div>後</div>"),
            ("al principio, con ↑", img + "<div>後</div>", 0, [up, up], "<div>雨</div>[IMG]<div>後</div>"),
            ("entre dos imágenes", "<div>前</div>" + img + img + "<div>後</div>", 1, [back, back],
             "<div>前</div>[IMG]<div>雨</div>[IMG]<div>後</div>"),
            ("entre un salto y una imagen", '<div>前</div><div class="salto"></div>' + img + "<div>後</div>", 1,
             [back, back], '<div>前</div><div class="salto"></div><div>雨</div>[IMG]<div>後</div>'),
            ("detrás de una imagen (el párrafo de detrás)", "<div>前</div>" + img + "<div>後</div>", 1, [],
             "<div>前</div>[IMG]<div>雨後</div>"),
        ]
        for name, content, letter, keys, expected in cases:
            load(content, vertical)
            page.evaluate("(n) => pruebas.ponerCursor(n)", letter)
            steps = []
            for key in keys:
                page.keyboard.press(key)
                page.wait_for_timeout(20)
                steps.append(page.evaluate("() => pruebas.tipoSeleccion()"))
            composing = ime("雨")
            res.check(f"IME {name} [{' → '.join(steps) or 'texto'}]", short(html(page)) == expected and composing,
                      (short(html(page)), composing))
            res.check("   y el cursor queda detrás de lo escrito", before_cursor().endswith("雨"), before_cursor())
        load("<div>前</div>" + img, vertical)
        page.evaluate("() => pruebas.ponerCursor(1)")
        page.keyboard.press("ArrowRight" if not vertical else "ArrowDown")
        page.keyboard.press("ArrowRight" if not vertical else "ArrowDown")
        ime("雨")
        res.check("IME al final: detrás de la última imagen siempre hay un párrafo",
                  short(html(page)) == "<div>前</div>[IMG]<div>雨</div>", short(html(page)))

        load("<div>前</div>" + img + "<div>後</div>", vertical)
        page.evaluate("() => quitarFoco()")
        centre = page.evaluate("""() => { const r = document.querySelector('#editor img').getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2]; }""")
        page.mouse.click(*centre)
        page.wait_for_timeout(30)
        res.check("un clic en la imagen con el editor sin foco la selecciona",
                  page.evaluate("() => pruebas.tipoSeleccion()") == "imagen", page.evaluate("() => pruebas.tipoSeleccion()"))
        composing = ime("雨")
        res.check("con la imagen seleccionada, el IME escribe detrás de ella una sola vez y no la borra",
                  short(html(page)) == "<div>前</div>[IMG]<div>雨後</div>" and composing, short(html(page)))
        load("<div>前</div>" + img + "<div>後</div>", vertical)
        page.evaluate("() => pruebas.seleccionarBloque(1)")
        page.keyboard.type("a")
        res.check("con la imagen seleccionada, una letra va detrás de ella",
                  short(html(page)) == "<div>前</div>[IMG]<div>a後</div>", short(html(page)))

        print(f"\n== 3. Borrar una imagen ({'vertical' if vertical else 'horizontal'}) ==")
        load("<div>前</div>" + img + "<div>後</div>", vertical)
        page.evaluate("() => pruebas.cursorEnLinea(2)")
        page.keyboard.press("Backspace")
        res.check("Retroceso al principio del párrafo de detrás la borra",
                  short(html(page)) == "<div>前</div><div>後</div>", short(html(page)))
        page.keyboard.press("Control+z")
        page.wait_for_timeout(30)
        res.check("   y Ctrl+Z la devuelve", short(html(page)) == "<div>前</div>[IMG]<div>後</div>", short(html(page)))
        page.evaluate("() => pruebas.cursorEnLinea(0, true)")
        page.keyboard.press("Delete")
        res.check("Supr al final del párrafo de delante la borra",
                  short(html(page)) == "<div>前</div><div>後</div>", short(html(page)))
        load("<div>前</div>" + img + img + "<div>後</div>", vertical)
        page.evaluate("() => pruebas.seleccionarBloque(2, true)")
        page.keyboard.press("Backspace")
        res.check("Retroceso con el hueco entre dos imágenes borra la de delante a la primera",
                  short(html(page)) == "<div>前</div>[IMG]<div>後</div>", short(html(page)))
        load(img + "<div>後</div>", vertical)
        page.evaluate("() => pruebas.seleccionarBloque(0, true)")
        page.keyboard.press("Delete")
        res.check("Supr con el hueco delante borra la imagen a la primera", short(html(page)) == "<div>後</div>",
                  short(html(page)))

        print(f"\n== 4. El ancho ({'vertical' if vertical else 'horizontal'}) ==")
        load("<div>前</div>" + image(src, "50") + "<div>後</div>", vertical)
        page.wait_for_timeout(50)
        sizes = page.evaluate("""() => { const i = document.querySelector('#editor img').getBoundingClientRect();
            const d = document.querySelector('#editor .imagen').getBoundingClientRect();
            return {img: [i.width, i.height], bloque: [d.width, d.height]}; }""")
        line = sizes["bloque"][1] if vertical else sizes["bloque"][0]
        along = sizes["img"][1] if vertical else sizes["img"][0]
        res.check(f"w-50 ocupa la mitad de la línea ({'alto de la columna' if vertical else 'ancho'})",
                  abs(along - line / 2) < 1.5, sizes)
    page.evaluate("() => aplicarVista(false)")


def check_paste(page, res) -> None:
    print("\n== 5. Pegar ==")
    requests: list[str] = []
    page.on("request", lambda r: requests.append(r.url) if r.url.startswith("http") else None)
    paste = """([h, t]) => { const dt = new DataTransfer(); if (h) dt.setData('text/html', h); if (t) dt.setData('text/plain', t);
        document.getElementById('editor').dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true})); }"""
    prepare(page, "<div>ああ</div>")
    page.evaluate("() => { darFoco(); pruebas.ponerCursor(1); }")
    page.evaluate(paste, ['<p>前<img src="https://example.com/a.png">後</p>', "前後"])
    page.wait_for_timeout(300)
    res.check("una imagen de internet se descarta y el texto se queda", html(page) == "<div>あ前後あ</div>", html(page))
    res.check("   sin pedir nada a la red", not requests, requests)
    prepare(page, "<div>ああ</div>")
    page.evaluate("() => { darFoco(); pruebas.ponerCursor(1); }")
    page.evaluate(paste, ['<img src="https://example.com/b.png">', ""])
    page.wait_for_timeout(300)
    res.check("una imagen copiada del navegador (sin texto) se pide a Python (aviso «imagen»)",
              any(n.startswith("imagen:") for n in page.evaluate("() => [...avisosPuente]")) and not requests,
              (page.evaluate("() => [...avisosPuente]"), requests))
    res.check("   y no cambia el documento", html(page) == "<div>ああ</div>", html(page))


def check_weight(page, res) -> None:
    print("\n== 6. Peso: 10 MB de imágenes ==")
    src = photo()
    content = "".join(f"<div>{LINE}</div>" + (image(src, "50") if i == 12 else "") for i in range(24))
    prepare(page, content)
    size = page.evaluate("() => htmlDocumento().length") / 1e6
    page.evaluate("() => { darFoco(); pruebas.ponerCursor(200); }")
    times = page.evaluate("""() => { const out = [];
        for (let i = 0; i < 30; i++) { const t = performance.now(); insertarSimbolo('あ'); document.body.offsetHeight;
            out.push(performance.now() - t); } return out; }""")
    res.check(f"escribir con {size:.1f} MB de imágenes no tarda (mediana < 5 ms)", size > 10
              and statistics.median(times) < 5, (size, statistics.median(times)))
    data = page.evaluate("() => JSON.stringify(datosEstadisticas()).length")
    res.check("el recuento y las estadísticas no llevan las imágenes (< 50 KB)", data < 50_000, data)
    uses = page.evaluate("() => { const t = performance.now(); usosDatos(); return performance.now() - t; }")
    res.check("los usos de los datos no recorren las imágenes (< 20 ms)", uses < 20, uses)


def main() -> int:
    res = Results()
    with open_chrome(url_editor()) as page:
        check_page_mode(page, res)
        page.goto(url_editor())
        check_cursor_and_ime(page, res)
        check_paste(page, res)
        check_weight(page, res)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
