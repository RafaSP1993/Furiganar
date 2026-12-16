"""Links in the editor: clicks never navigate, Ctrl+K and Ctrl+click notices, IME next to a link, and the PDF link."""
import io
import sys

from common import Results, cursor, html, notices, open_chrome, prepare, url_editor

# isort: split
import page_mode_study as pp

LINK = "https://example.com/a"
DOC = f'<div>前<a href="{LINK}"><ruby>今日<rt>きょう</rt></ruby>は</a>後</div>'


def check_clicks(page, res) -> None:
    print("== 1. Clics: el editor nunca navega ==")
    prepare(page, DOC)
    url, pages = page.url, len(page.context.pages)
    page.click("#editor a", position={"x": 30, "y": 20})
    page.wait_for_timeout(200)
    res.check("un clic en el enlace no navega ni abre ventanas", page.url == url and len(page.context.pages) == pages)
    res.check("un clic pone el cursor en el enlace", cursor(page) is not None and cursor(page) >= 1, cursor(page))
    res.check("y no pide abrirlo", not any(n.startswith("abrir:") for n in notices(page)), notices(page))
    page.click("#editor a", position={"x": 30, "y": 20}, modifiers=["Control"])
    page.wait_for_timeout(200)
    res.check("Ctrl+clic no navega ni abre ventanas", page.url == url and len(page.context.pages) == pages)
    res.check("Ctrl+clic pide a Python que lo abra", any(n.startswith("abrir:") for n in notices(page)), notices(page))
    res.check("Ctrl+clic deja el cursor en el enlace (no selecciona el párrafo)",
              page.evaluate("() => infoEnlace()")["href"] == LINK and cursor(page) is not None,
              page.evaluate("() => infoEnlace()"))
    page.keyboard.press("Control+k")
    res.check("Ctrl+K pide a Python el diálogo", any(n.startswith("enlace:") for n in notices(page)), notices(page))
    res.check("Ctrl+K no cambia el documento", html(page) == DOC, html(page))


def check_rejected(page, res) -> None:
    print("\n== 2. Direcciones que no valen ==")
    prepare(page, '<div><a href="javascript:alert(1)">一</a><a href="file:///C:/x.html">二</a>'
                  '<a href="https://ok.example">三</a></div>')
    res.check("al abrir un archivo se quitan javascript: y file: (el texto se queda)",
              html(page) == '<div>一二<a href="https://ok.example">三</a></div>', html(page))
    prepare(page, "<div>前後</div>")
    cursor(page, 1)
    page.evaluate("""() => { const dt = new DataTransfer();
        dt.setData('text/html', '<a href="javascript:alert(1)">x</a><a href="https://ok.example">y</a>');
        dt.setData('text/plain', 'xy');
        document.getElementById('editor').dispatchEvent(
            new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true})); }""")
    res.check("al pegar también", html(page) == '<div>前x<a href="https://ok.example">y</a>後</div>', html(page))
    prepare(page, "<div>前</div>")
    page.evaluate("() => pruebas.elegir(0, 1)")
    res.check("ponerEnlace no acepta javascript:", page.evaluate("() => ponerEnlace('前', 'javascript:x')") == "no-valida")


def check_ime(page, res) -> None:
    print("\n== 3. IME junto al enlace ==")
    cdp = page.context.new_cdp_session(page)

    def ime(text: str) -> None:
        cdp.send("Input.imeSetComposition", {"text": text, "selectionStart": len(text), "selectionEnd": len(text)})
        cdp.send("Input.insertText", {"text": text})
        page.wait_for_timeout(30)

    for where, letter, expected in (
        ("justo detrás", 4, f'<div>前<a href="{LINK}"><ruby>今日<rt>きょう</rt></ruby>は</a>雨後</div>'),
        ("dentro", 3, f'<div>前<a href="{LINK}"><ruby>今日<rt>きょう</rt></ruby>雨は</a>後</div>'),
        ("justo delante", 1, f'<div>前雨<a href="{LINK}"><ruby>今日<rt>きょう</rt></ruby>は</a>後</div>'),
    ):
        prepare(page, DOC)
        cursor(page, letter)
        ime("雨")
        res.check(f"lo escrito con el IME {where} del enlace queda {'dentro' if where == 'dentro' else 'fuera'}",
                  html(page) == expected, html(page))


def check_look_and_pdf(page, res) -> None:
    print("\n== 4. Aspecto, archivo y PDF ==")
    for theme, color in (("claro", "rgb(26, 95, 180)"), ("sepia", "rgb(26, 95, 180)"), ("oscuro", "rgb(138, 180, 248)")):
        prepare(page, DOC, tema=theme)
        style = page.evaluate("() => { const s = getComputedStyle(document.querySelector('#editor a'));"
                              " return [s.color, s.textDecorationLine]; }")
        res.check(f"en {theme} el enlace va subrayado y en su color", style == [color, "underline"], style)
    prepare(page, DOC)
    res.check("el HTML guardado lleva el <a href>", f'<a href="{LINK}">' in html(page))
    try:
        from pypdf import PdfReader
    except ImportError:
        res.omit("el enlace se puede pulsar en el PDF (falta pypdf)")
        return
    pdf = pp.pdf_of(page, 210, 297, 15, print_background=True)
    uris = [annot.get_object().get("/A", {}).get("/URI")
            for p in PdfReader(io.BytesIO(pdf)).pages for annot in (p.get("/Annots") or [])]
    res.check("el enlace se puede pulsar en el PDF", LINK in uris, uris)


def main() -> int:
    res = Results()
    with open_chrome(url_editor()) as page:
        check_clicks(page, res)
        check_rejected(page, res)
        check_ime(page, res)
        check_look_and_pdf(page, res)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
