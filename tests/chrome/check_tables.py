"""Tables in the editor: IME and Tab, furigana in a cell, vertical text, pasting, the keys next to a table, lists, the
text inside the cells (Add furigana with Python, Replace all, search and ¶), and page mode: the screen against the PDF
with tables that cross sheets (the sweep of 0 to 24 paragraphs before a 50 × 3 table, row 0 starting a sheet, a table
at the start, after a page break and two tables in a row), the gap without borders, Go to page and the weight.

Chrome's page.pdf() has a usable height about 2 px taller than the nominal one the editor uses (Qt's printToPdf matches
the nominal one, see tecnico/COMPORTAMIENTO.md §9.2). A case whose break falls in those 2 px cannot be compared here: the
document is moved out of them and the move is reported.
"""
import re
import shutil
import statistics
import sys

from common import Results, html, open_chrome, prepare, url_editor

# isort: split
import check_lists_borders_and_shading as lbs
import page_mode_study as pp


def table(rows: list[list[str]]) -> str:
    """Return a table with the editor's HTML: one paragraph per cell, an empty one with its ``<br>``."""
    cells = "".join("<tr>" + "".join(f"<td><div>{c or '<br>'}</div></td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tbody>{cells}</tbody></table>"


ABC = [["a", "b", "c"], ["d", "e", "f"], ["g", "h", "i"]]
PASTE = """([h, t]) => { const dt = new DataTransfer(); if (h) dt.setData('text/html', h); if (t) dt.setData('text/plain', t);
    document.getElementById('editor').dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true})); }"""


def tables(page) -> list:
    return page.evaluate("() => pruebas.tablas()")


def cell(page) -> list | None:
    return page.evaluate("() => pruebas.celdaDelCursor()")


def load(page, content: str, vertical: bool = False) -> None:
    prepare(page, content)
    page.evaluate(f"() => {{ aplicarVista({str(vertical).lower()}); darFoco(); }}")


def to_cell(page, f: int, c: int, at_end: bool = False, t: int = 0) -> None:
    page.evaluate("([t, f, c, fin]) => pruebas.cursorEnCelda(t, f, c, fin)", [t, f, c, at_end])


class Ime:
    """Japanese input through the DevTools protocol: compose and then commit, as Chromium gets it from a real IME."""

    def __init__(self, page) -> None:
        self.page = page
        self.cdp = page.context.new_cdp_session(page)

    def compose(self, text: str) -> None:
        self.cdp.send("Input.imeSetComposition", {"text": text, "selectionStart": len(text), "selectionEnd": len(text)})
        self.page.wait_for_timeout(20)

    def commit(self, text: str) -> None:
        self.cdp.send("Input.insertText", {"text": text})
        self.page.wait_for_timeout(40)

    def write_once(self, text: str) -> None:
        """Compose and commit ``text`` in one step, as the other checks of words with furigana do."""
        self.compose(text)
        self.commit(text)

    def write(self, text: str) -> bool:
        """Compose and commit ``text``; return whether the editor saw the composition."""
        self.compose(text)
        self.compose(text + "ふ")
        composing = self.page.evaluate("() => pruebas.componiendo")
        self.commit(text)
        return composing


def check_ime_and_tab(page, res) -> None:
    ime = Ime(page)
    for vertical in (False, True):
        side = "vertical" if vertical else "horizontal"
        print(f"\n== 1. IME y Tab ({side}) ==")
        for name, f, c, at_end, expected in [
            ("al principio de la primera celda", 0, 0, False, "雨a"),
            ("al final de la primera celda", 0, 0, True, "a雨"),
            ("al principio de la última celda", 2, 2, False, "雨i"),
            ("al final de la última celda", 2, 2, True, "i雨"),
        ]:
            load(page, table(ABC) + "<div>後</div>", vertical)
            to_cell(page, f, c, at_end)
            composing = ime.write("雨")
            got = tables(page)[0][f][c]
            res.check(f"IME {name}: queda en su celda", got == expected and composing, (got, composing))
            before = page.evaluate("() => pruebas.visible().slice(0, pruebas.cursor() ?? 0)")
            res.check("   y el cursor detrás de lo escrito", before.endswith("雨") and cell(page) == [0, f, c],
                      (before[-3:], cell(page)))

        load(page, table(ABC) + "<div>後</div>", vertical)
        to_cell(page, 0, 0, True)
        ime.write("雨")
        page.keyboard.press("Tab")
        page.wait_for_timeout(30)
        ime.write("雪")
        res.check("Tab justo después de convertir elige la celda siguiente y lo escrito la sustituye, una sola vez",
                  tables(page)[0][0][:2] == ["a雨", "雪"], tables(page)[0][0])

        load(page, table(ABC) + "<div>後</div>", vertical)
        to_cell(page, 2, 2, True)
        ime.write("雨")
        page.keyboard.press("Tab")
        page.wait_for_timeout(30)
        ime.write("雪")
        added = tables(page)[0]
        res.check("Tab en la última celda tras convertir añade una fila y escribe en su primera celda",
                  len(added) == 4 and added[2][2] == "i雨" and added[3][0] == "雪", added)
        page.keyboard.press("Control+z")
        page.keyboard.press("Control+z")
        page.wait_for_timeout(30)
        back = tables(page)[0]
        res.check("   Ctrl+Z dos veces quita lo escrito y la fila, pero no lo escrito antes de Tab",
                  len(back) == 3 and back[2][2] == "i雨", back)

        load(page, table(ABC) + "<div>後</div>", vertical)
        to_cell(page, 0, 0, True)
        ime.compose("ゆき")
        page.keyboard.press("Tab")
        page.wait_for_timeout(30)
        focus = page.evaluate("() => document.activeElement === document.getElementById('editor')")
        ime.commit("雪")
        res.check("Tab con el IME componiendo no saca el foco del editor y la palabra queda en su celda",
                  focus and tables(page)[0][0][0] == "a雪", (focus, tables(page)[0][0]))


def check_ruby(page, res) -> None:
    ime = Ime(page)
    word = "<ruby>日本<rt>にほん</rt></ruby>の<ruby>英語<rt>えいご</rt></ruby>"
    content = "<div>前</div>" + table([["x", word], ["y", "z"]]) + "<div>後</div>"
    # Letters: 前 (0), x (1), 日本の英語 (2 to 6), y (7), z (8), 後 (9).
    for vertical in (False, True):
        side = "vertical" if vertical else "horizontal"
        forward, back = ("ArrowDown", "ArrowUp") if vertical else ("ArrowRight", "ArrowLeft")
        print(f"\n== 2. Furigana en una celda ({side}) ==")
        load(page, content, vertical)
        to_cell(page, 0, 1)
        page.keyboard.press(forward)
        res.check("→ salta la palabra con furigana del principio de la celda", page.evaluate("() => pruebas.cursor()") == 4,
                  page.evaluate("() => pruebas.cursor()"))
        to_cell(page, 0, 1, True)
        page.keyboard.press(back)
        res.check("← salta la del final", page.evaluate("() => pruebas.cursor()") == 5, page.evaluate("() => pruebas.cursor()"))
        page.evaluate("() => pruebas.ponerCursor(4)")
        info = page.evaluate("() => infoRuby()")
        res.check("F2 con el cursor detrás de la palabra la encuentra", info and info["base"] == "日本", info)

        page.evaluate("() => pruebas.ponerCursor(4)")
        page.keyboard.press("Backspace")
        after = tables(page)
        res.check("Retroceso junto a la palabra borra una letra y la tabla sigue entera",
                  after == [[["x", "日の英語"], ["y", "z"]]], after)
        load(page, content, vertical)
        page.evaluate("() => pruebas.ponerCursor(5)")
        page.keyboard.press("Delete")
        after = tables(page)
        res.check("Supr junto a la palabra borra una letra y la tabla sigue entera",
                  after == [[["x", "日本の語"], ["y", "z"]]], after)

        load(page, content, vertical)
        before = html(page)
        to_cell(page, 0, 0)
        page.keyboard.press("Backspace")
        to_cell(page, 0, 1, True)
        page.keyboard.press("Delete")
        res.check("Retroceso al principio de la primera celda y Supr al final de una celda no hacen nada",
                  html(page) == before, html(page))

        load(page, content, vertical)
        boxes = page.evaluate("""() => { const r = document.querySelector('#editor td rt').getBoundingClientRect();
            return [r.left, r.top, r.width, r.height]; }""")
        x, y, w, h = boxes
        first = (x + w * 0.2, y + h / 2) if not vertical else (x + w / 2, y + h * 0.2)
        second = (x + w * 0.8, y + h / 2) if not vertical else (x + w / 2, y + h * 0.8)
        page.mouse.click(*first)
        page.wait_for_timeout(30)
        at_first = page.evaluate("() => pruebas.cursor()")
        page.mouse.click(*second)
        page.wait_for_timeout(30)
        at_second = page.evaluate("() => pruebas.cursor()")
        res.check("un clic en la lectura pone el cursor delante o detrás de la palabra según la mitad",
                  (at_first, at_second) == (2, 4), (at_first, at_second))

        # In one composition step, as check_furigana_cursor.py and check_page_mode.py: with several steps, writing just
        # before a word with furigana at the start of a paragraph loses its furigana, also outside a table (tareas.md).
        load(page, content, vertical)
        to_cell(page, 0, 1)
        ime.write_once("雨")
        to_cell(page, 0, 1, True)
        ime.write_once("雪")
        res.check("con el IME, justo delante y justo detrás de la palabra queda fuera del <ruby>",
                  "<td><div>雨<ruby>日本<rt>にほん</rt></ruby>の<ruby>英語<rt>えいご</rt></ruby>雪</div></td>" in html(page),
                  html(page))


def check_vertical(page, res) -> None:
    print("\n== 3. Vertical ==")
    load(page, "<div>前</div>" + table(ABC) + "<div>後</div>", True)
    boxes = page.evaluate("""() => [...document.querySelectorAll('#editor tr')].map((tr) =>
        [...tr.children].map((td) => { const r = td.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }))""")
    rows_right_to_left = all(boxes[i][0][0] > boxes[i + 1][0][0] for i in range(2))
    cells_top_to_bottom = all(row[j][1] < row[j + 1][1] for row in boxes for j in range(2))
    heights = [round(c[3]) for row in boxes for c in row]
    res.check("las filas van de derecha a izquierda y las celdas de arriba abajo, igual de altas",
              rows_right_to_left and cells_top_to_bottom and max(heights) - min(heights) <= 1, boxes)

    x, y, w, h = boxes[1][2]
    page.mouse.click(x + w / 2, y + h / 2)
    page.wait_for_timeout(30)
    res.check("un clic en una celda pone el cursor en ella", cell(page) == [0, 1, 2], cell(page))
    page.keyboard.type("x")
    res.check("y lo escrito queda en ella", tables(page)[0][1][2] == "fx", tables(page)[0][1])
    page.keyboard.press("Tab")
    res.check("Tab pasa a la celda siguiente (la primera de la fila siguiente)", cell(page) == [0, 2, 0], cell(page))

    for name, start, at_end, key, expected in [
        ("↓ al final de una celda va a la de abajo, en la misma fila", (0, 0), True, "ArrowDown", [0, 0, 1]),
        ("↑ al principio de una celda va a la de arriba", (0, 1), False, "ArrowUp", [0, 0, 0]),
        ("← en una celda va a la fila siguiente (a la izquierda)", (0, 1), False, "ArrowLeft", [0, 1, 1]),
        ("→ en una celda va a la fila anterior (a la derecha)", (1, 1), True, "ArrowRight", [0, 0, 1]),
    ]:
        load(page, "<div>前</div>" + table(ABC) + "<div>後</div>", True)
        to_cell(page, *start, at_end)
        page.keyboard.press(key)
        page.wait_for_timeout(20)
        res.check(name, cell(page) == expected, cell(page))

    long_cell = "縦書きの長い文章がここに入ります。" * 4
    load(page, "<div>前</div>" + table([["a", long_cell], ["c", "d"]]) + "<div>後</div>", True)
    to_cell(page, 0, 1)
    page.keyboard.press("ArrowLeft")
    page.wait_for_timeout(20)
    res.check("← en una celda de varias columnas pasa a la columna siguiente de la misma celda",
              cell(page) == [0, 0, 1], cell(page))


def check_paste(page, res) -> None:
    print("\n== 4. Pegar ==")
    load(page, table([["a", "b"], ["c", "d"]]) + "<div>後</div>")
    to_cell(page, 0, 0, True)
    page.evaluate(PASTE, ["<table><tr><td>x</td><td>y</td></tr></table>", "x\ty"])
    res.check("una tabla pegada en una celda pasa a ser párrafos y no añade columnas",
              tables(page) == [[["ax|y", "b"], ["c", "d"]]], tables(page))
    load(page, table([["a", "b"], ["c", "d"]]) + "<div>後</div>")
    to_cell(page, 0, 1, True)
    page.evaluate(PASTE, ['<div>1</div><div class="salto"></div><div class="imagen a-centro"><img class="w-50" '
                          'src="data:image/png;base64,iVBORw0KGgo=" alt=""></div><div>2</div>', "1\n2"])
    res.check("una imagen y un salto pegados en una celda se quitan y la tabla no se parte",
              tables(page) == [[["a", "b1|2"], ["c", "d"]]] and "salto" not in html(page) and "imagen" not in html(page),
              html(page))

    load(page, "<div>前後</div>")
    page.evaluate("() => pruebas.ponerCursor(0)")
    page.evaluate(PASTE, [table([["x", "y"]]), "x\ty"])
    res.check("una tabla pegada al principio de un párrafo entra entera, sin un párrafo vacío delante",
              html(page) == table([["x", "y"]]) + "<div>前後</div>", html(page))
    load(page, "<div>前後</div>")
    page.evaluate("() => pruebas.ponerCursor(1)")
    page.evaluate(PASTE, [table([["x", "y"]]), "x\ty"])
    res.check("una tabla pegada en medio de un párrafo queda entre sus dos mitades",
              html(page) == "<div>前</div>" + table([["x", "y"]]) + "<div>後</div>", html(page))

    word = ("<html><body><!--StartFragment--><table class=MsoTableGrid border=1 style='border-collapse:collapse'>\r\n"
            "<tr><td width=100 style='border:solid'><p class=MsoNormal>一<o:p></o:p></p></td>\r\n"
            "<td colspan=2><p class=MsoNormal><b>二</b></p></td></tr>\r\n"
            "<tr><td rowspan=1>三</td><td>四</td><td>五</td></tr></table><!--EndFragment--></body></html>")
    load(page, "<div>前後</div>")
    page.evaluate("() => pruebas.ponerCursor(1)")
    page.evaluate(PASTE, [word, "一\t二\n三\t四\t五"])
    res.check("una tabla de Word entra limpia y sin celdas combinadas, con sus filas completas",
              tables(page) == [[["一", "二", ""], ["三", "四", "五"]]] and "Mso" not in html(page)
              and "colspan" not in html(page), html(page))


def check_backspace_and_delete(page, res) -> None:
    print("\n== 5. Retroceso y Supr junto a una tabla ==")
    cells = [["a", "b"], ["c", "d"]]
    for name, content, line, at_end, key, expected_html, expected_cell in [
        ("Retroceso al principio del párrafo de detrás", table(cells) + "<div>後</div>", 1, False, "Backspace",
         table(cells) + "<div>後</div>", [0, 1, 1]),
        ("Retroceso en un párrafo vacío detrás (no el último): lo quita",
         table(cells) + "<div><br></div><div>後</div>", 1, False, "Backspace", table(cells) + "<div>後</div>", [0, 1, 1]),
        ("Retroceso en el último párrafo, vacío: lo deja", table(cells) + "<div><br></div>", 1, False, "Backspace",
         table(cells) + "<div><br></div>", [0, 1, 1]),
        ("Supr al final del párrafo de delante", "<div>前</div>" + table(cells), 0, True, "Delete",
         "<div>前</div>" + table(cells) + "<div><br></div>", [0, 0, 0]),
        ("Supr en un párrafo vacío entre dos tablas: lo deja",
         table(cells) + "<div><br></div>" + table(cells), 1, True, "Delete",
         table(cells) + "<div><br></div>" + table(cells) + "<div><br></div>", [1, 0, 0]),
    ]:
        load(page, content)
        page.evaluate("([i, fin]) => pruebas.cursorEnLinea(i, fin)", [line, at_end])
        page.keyboard.press(key)
        page.wait_for_timeout(20)
        res.check(f"{name}: ninguna celda pierde nada y el cursor entra en la tabla",
                  html(page) == expected_html and cell(page) == expected_cell, (html(page), cell(page)))


def check_lists(page, res) -> None:
    print("\n== 6. Listas en las celdas ==")
    numbered = '<div class="n-cifras">{}</div>'
    content = (numbered.format("一") + "<table><tbody><tr>"
               f"<td>{numbered.format('a')}{numbered.format('b')}</td>"
               f"<td>{numbered.format('c')}<div>普通</div>{numbered.format('d')}{numbered.format('e')}</td>"
               "</tr></tbody></table>" + numbered.format("後"))
    load(page, content)
    got = lbs.markers(page)
    res.check("cada celda empieza en 1, un párrafo normal reinicia la cuenta y detrás de la tabla se vuelve a 1",
              got == ["1.\t", "1.\t", "2.\t", "1.\t", "1.\t", "2.\t", "1.\t"], got)


# --- Screen against the PDF (page mode, text hidden) ---


def fake_analyzer(text: str) -> list:
    """Give every run of kanji the reading «よみ»: MeCab is not needed to check how the editor applies the result."""
    from furiganar.readings import Segment

    return [Segment(part, "よみ" if re.match(r"[一-鿿々]", part) else None) for part in re.findall(r"[一-鿿々]+|[^一-鿿々]+", text)]


def add_furigana(page) -> bool:
    """Run «Add furigana» as the app does: the editor gives the selection, Python adds the <ruby> and the editor applies it."""
    from furiganar.render import furiganize_html

    request = page.evaluate("() => pedirSeleccionFurigana()")
    result = furiganize_html(request["html"], fake_analyzer)
    return page.evaluate("([v, h]) => terminarPedidoFurigana(v, h)", [request["version"], result])


def rubies(page) -> list[str]:
    return re.findall(r"<ruby>(.*?)<rt>", html(page))


def check_cell_text(page, res) -> None:
    print("\n== 7. El texto de las celdas ==")
    start = table([["日本", "語学"], ["", "英語"]]) + "<div>漢字です</div>" + table([["中国", "<b>文</b>"]])
    load(page, start)
    saved = html(page)
    to_cell(page, 0, 0)
    ok = add_furigana(page)
    res.check("Añadir furigana sin selección, con tablas al principio y al final: se aplica",
              ok and page.evaluate("() => pruebas.tipoSeleccion()") == "texto", ok)
    res.check("   la estructura se queda y cada texto lleva su lectura",
              tables(page) == [[["日本", "語学"], ["", "英語"]], [["中国", "文"]]]
              and rubies(page) == ["日本", "語学", "英語", "漢字", "中国", "文"]
              and "<td><div><b><ruby>文<rt>よみ</rt></ruby></b></div></td>" in html(page), html(page))
    page.keyboard.press("Control+z")
    page.wait_for_timeout(30)
    res.check("   un Ctrl+Z lo deshace entero", html(page) == saved, html(page))

    load(page, "<div>前の漢字</div>" + table([["日本", "語学"]]) + "<div>後の漢字</div>")
    page.evaluate("() => pruebas.elegir(2, 9)")
    add_furigana(page)
    res.check("Añadir furigana a una selección que cruza la tabla: solo lo elegido, y la tabla entera",
              rubies(page) == ["漢字", "日本", "語学", "後"] and tables(page) == [[["日本", "語学"]]], html(page))

    load(page, table([["日本", "中国", "韓国"], ["英語", "仏語", "独語"]]))
    a, b = page.evaluate("""() => [...document.querySelectorAll('#editor td')].filter((_, i) => i === 0 || i === 3)
        .map((td) => { const r = td.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })""")
    page.mouse.move(*a)
    page.mouse.down()
    page.mouse.move(*b, steps=8)
    page.mouse.up()
    page.wait_for_timeout(30)
    cells = page.evaluate("() => pruebas.tipoSeleccion()")
    add_furigana(page)
    res.check("Añadir furigana con celdas elegidas con el ratón: solo esas celdas",
              cells == "celdas" and rubies(page) == ["日本", "英語"], (cells, rubies(page)))

    load(page, "<div>日本</div>" + table([["日本", "語"], ["日本と日本", ""]]) + "<div>学生、日本語学</div>")
    saved = html(page)
    n = page.evaluate("() => reemplazarTodo('日本', 'にっぽん', {})")
    res.check("«Reemplazar todo» en párrafos y celdas conserva la estructura",
              n == 5 and tables(page) == [[["にっぽん", "語"], ["にっぽんとにっぽん", ""]]]
              and page.evaluate("() => pruebas.visible()").startswith("にっぽん"), (n, tables(page)))
    page.keyboard.press("Control+z")
    page.wait_for_timeout(30)
    res.check("   un Ctrl+Z lo deshace", html(page) == saved, html(page))

    load(page, table([["日本", "語学"]]) + "<div>学生、日本語学</div>")
    found = page.evaluate("() => buscar('本語', false, {})")
    where = page.evaluate("() => pruebas.celdaDelCursor()")
    res.check("buscar «本語» no cruza de una celda a otra: solo la del párrafo",
              found == {"total": 1, "indice": 1} and where is None, (found, where))
    res.check("   ni de la tabla a lo de detrás («学学»)", page.evaluate("() => buscar('学学', false, {}).total") == 0)

    for vertical in (False, True):
        side = "vertical" if vertical else "horizontal"
        load(page, "<div>前</div>" + table([["一<br>二", ""], ["三", "四"]]) + "<div>後</div>", vertical)
        n = page.evaluate("() => mostrarMarcas(true)")
        inside = page.evaluate("""() => {
            const marcas = [...document.getElementById('marcas').children].map((m) => m.getBoundingClientRect());
            const celdas = [...document.querySelectorAll('#editor td')].map((td) => td.getBoundingClientRect());
            const dentro = (m, c) => m.left + m.width / 2 >= c.left && m.left + m.width / 2 <= c.right
                && m.top + m.height / 2 >= c.top && m.top + m.height / 2 <= c.bottom;
            return marcas.slice(1, 5).map((m, i) => dentro(m, celdas[i]));
        }""")
        page.evaluate("() => mostrarMarcas(false)")
        res.check(f"¶ al final de cada párrafo de cada celda, dentro de su celda ({side})",
                  n == 6 and inside == [True] * 4, (n, inside))


def table_profile(image) -> dict:
    """Return the horizontal lines of a table in a sheet (rows with more than 300 dark pixels) and its left border.

    The left border is the first column with more than 40 dark pixels, with its first and last dark rows."""
    import numpy as np

    dark = np.asarray(image.convert("RGB")).astype(int).sum(axis=2) < 330
    lines = [int(i) for i in np.nonzero(dark.sum(1) > 300)[0]]
    columns = np.nonzero(dark.sum(0) > 40)[0]
    border = None
    if len(columns):
        rows = np.nonzero(dark[:, columns[0]])[0]
        border = (int(columns[0]), int(rows[0]), int(rows[-1]))
    return {"lineas": lines, "borde": border}


def same_table(a: dict, b: dict) -> bool:
    """Screen and PDF may be 1 px apart (rounding of the crop); nothing else may differ."""
    def near(p, q) -> bool:
        return abs(p - q) <= 1

    if (a["borde"] is None) != (b["borde"] is None) or len(a["lineas"]) != len(b["lineas"]):
        return False
    return all(near(p, q) for p, q in zip(a["lineas"], b["lineas"], strict=True)) and (
        a["borde"] is None or all(near(p, q) for p, q in zip(a["borde"], b["borde"], strict=True)))


def gap_is_clean(page, sheet_tops: list[float]) -> bool:
    """Whether the gap between sheets (of #hojas) has no dark pixel: no table border crosses it."""
    import io

    import numpy as np
    from PIL import Image

    style = page.add_style_tag(content=lbs.HIDE_TEXT)
    page.wait_for_timeout(30)
    full = np.asarray(Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("RGB")).astype(int)
    style.evaluate("(s) => s.remove()")
    gap = page.evaluate("() => pruebas.paginas.HUECO_HOJAS")
    for top in sheet_tops[1:]:
        band = full[round(top) - gap + 1:round(top) - 1]
        if (band.sum(axis=2) < 330).any():
            return False
    return True


def check_page_mode(page, res) -> None:
    print("\n== 8. Modo página: pantalla frente al PDF ==")
    if not shutil.which("pdftoppm"):
        res.omit("pantalla frente al PDF con tablas (pdftoppm no está)")
        return
    line = "日本語の文章をここに書きます。" * 3
    rows = [[f"{r}-{c}" for c in range(3)] for r in range(8)]
    page.goto(url_editor())
    lbs.load_page_mode(page, "".join(f"<div>{line}</div>" for _ in range(3)) + table(rows)
                       + "".join(f"<div>{line}</div>" for _ in range(30)))
    screen, pdf = lbs.screen_sheets(page), lbs.pdf_sheets(page)
    profiles = [(table_profile(a), table_profile(b)) for a, b in zip(screen, pdf, strict=False)]
    res.check(f"una tabla que cabe en una hoja: igual en pantalla y en el PDF ({len(screen)} hojas y {len(pdf)} páginas)",
              len(screen) == len(pdf) and all(same_table(a, b) for a, b in profiles)
              and len(profiles[0][0]["lineas"]) >= 9, profiles)
    tops = page.evaluate("() => [...document.querySelectorAll('#hojas .hoja')].map((h) => h.getBoundingClientRect().top + scrollY)")
    res.check("el hueco entre hojas no tiene ni un píxel oscuro", gap_is_clean(page, tops))
    page.evaluate("() => modoPagina(false)")


JS_BREAKS = """() => {
    const c = resultadoPaginas, u = pruebas.paginas.medidasHoja().util;
    return {util: u, paginas: c.paginas, p0: c.p0, unidades: c.unidades.length,
            lineas: c.lineas.map((l) => [l.bloque, l.abajo]),
            filas: c.unidades.map((x) => (x.tabla ? x.fila : null))};
}"""


def chrome_window(page, real: float) -> bool:
    """Whether a break of the current layout falls in the px by which Chrome's PDF is taller than the nominal height.

    That is, the first line of a sheet would still have fitted in the sheet before with Chrome's usable height."""
    c = page.evaluate(JS_BREAKS)
    for k in range(1, len(c["paginas"])):
        bottom = c["lineas"][c["paginas"][k]][1] - c["p0"][k - 1]
        if c["util"] < bottom <= real + 0.25:
            return True
    return False


def sheet_starts(page) -> list:
    """For each sheet: the row (of its table) that starts it, or None if it starts with a paragraph."""
    c = page.evaluate(JS_BREAKS)
    return [c["filas"][c["lineas"][k][0]] for k in c["paginas"]]


def same_on_paper(page) -> tuple[bool, int, int, list]:
    """Compare the sheets on screen with the PDF pages by the profile of the table lines and the left border."""
    screen, pdf = lbs.screen_sheets(page), lbs.pdf_sheets(page)
    profiles = [(table_profile(a), table_profile(b)) for a, b in zip(screen, pdf, strict=False)]
    ok = len(screen) == len(pdf) and all(same_table(a, b) for a, b in profiles)
    return ok, len(screen), len(pdf), [p for p in profiles if not same_table(*p)][:2]


def clean_gap(page) -> bool:
    tops = page.evaluate("() => [...document.querySelectorAll('#hojas .hoja')].map((h) => h.getBoundingClientRect().top + scrollY)")
    return gap_is_clean(page, tops)


def same_as_full(page) -> bool:
    """Whether the layout with the rules in place is the one computed from scratch."""
    return page.evaluate("""() => {
        const a = resultadoPaginas, pa = a.paginas.slice(), p0a = a.p0.slice();
        pruebas.paginas.invalidarPaginas(); const b = pruebas.paginas.paginar(null);
        return pa.length === b.paginas.length && pa.every((x, i) => x === b.paginas[i]) &&
            p0a.every((x, i) => Math.abs(x - b.p0[i]) < 0.02);
    }""")


def sweep_rows() -> list[list[str]]:
    """50 × 3, with four rows of two lines."""
    rows = [[f"{r}-{c}" for c in range(3)] for r in range(50)]
    for r in (5, 17, 30, 44):
        rows[r][1] = f"{r}-1<br>二行目"
    return rows


def check_crossing_tables(page, res, real: float) -> None:
    print("\n== 9. Modo página: tablas que cruzan hojas ==")
    para = "<div>" + lbs.LINE * 2 + "</div>"  # three lines
    lines = 0
    good, moved, gaps, row_starts = [], [], [], 0
    for n in range(25):
        content = para * n + table(sweep_rows()) + "<div>後</div>"
        lbs.load_page_mode(page, content)
        if n == 1:
            lines = page.evaluate("() => resultadoPaginas.lineas.filter((l) => l.bloque === 0).length")
        if chrome_window(page, real):
            # One paragraph of one line more moves every break of the table out of Chrome's 2 px.
            lbs.load_page_mode(page, "<div>" + lbs.SHORT + "</div>" + content)
            moved.append(n)
        ok, *_ = same_on_paper(page)
        good.append(ok)
        gaps.append(clean_gap(page))
        row_starts += sum(1 for f in sheet_starts(page) if f)
    res.check(f"barrido de 0 a 24 párrafos de {lines} líneas delante de una tabla de 50 × 3: igual en pantalla y en el "
              f"PDF ({good.count(True)} de 25; movidos fuera de la franja de Chrome: {moved or 'ninguno'})",
              all(good) and lines == 3 and row_starts >= 25, (good, row_starts))
    res.check("   el hueco entre hojas sin un píxel oscuro en los 25", all(gaps), gaps)
    res.check("   el cálculo con las reglas puestas es el mismo que desde cero", same_as_full(page))

    # Row 0 starting a sheet (the table is pushed with a margin) and row 0 alone at the end of a sheet (row 1 starts it).
    found: dict[str, bool] = {}
    short = "<div>" + lbs.SHORT + "</div>"
    rows12 = [[f"{r}-{c}" for c in range(3)] for r in range(12)]
    for n in range(26, 48):
        lbs.load_page_mode(page, short * n + table(rows12) + "<div>後</div>")
        if chrome_window(page, real):
            continue
        starts = sheet_starts(page)
        case = "fila 0" if 0 in starts else "fila 1" if 1 in starts else None
        if case and case not in found:
            ok, *_ = same_on_paper(page)
            margin = page.evaluate("() => pruebas.paginas.reglas().some((s) => /^#editor > :nth-(last-)?child\\(\\d+\\)$/.test(s))")
            found[case] = ok and clean_gap(page) and (case != "fila 0" or margin)
        if len(found) == 2:
            break
    res.check(f"la fila 0 empieza hoja (la tabla, empujada con margen) y la fila 1 la empieza con la 0 sola al final: "
              f"igual en pantalla y en el PDF ({', '.join(found) or 'ningún caso'})",
              found == {"fila 0": True, "fila 1": True}, found)

    rows30 = [[f"{r}-{c}" for c in range(3)] for r in range(30)]
    for name, content in [
        ("al principio del documento", table(sweep_rows()) + "<div>後</div>"),
        ("tras un salto de página", para * 3 + '<div class="salto"></div>' + table(sweep_rows()) + "<div>後</div>"),
        ("dos tablas seguidas", para * 2 + table(rows30) + table(rows30) + "<div>後</div>"),
    ]:
        lbs.load_page_mode(page, content)
        if chrome_window(page, real):
            lbs.load_page_mode(page, "<div>" + lbs.SHORT + "</div>" + content)
        ok, a, b, bad = same_on_paper(page)
        res.check(f"tabla {name}: igual en pantalla y en el PDF ({a} hojas y {b} páginas), el hueco limpio",
                  ok and clean_gap(page) and a > 1, bad)

    # Go to page in a row: its first text or, if it is empty, the row.
    for empty in (False, True):
        rows = [["", "", ""] for _ in range(50)] if empty else sweep_rows()
        lbs.load_page_mode(page, para * 5 + table(rows) + "<div>後</div>")
        starts = sheet_starts(page)
        k = next((i for i, f in enumerate(starts) if f), None)
        went = page.evaluate("(n) => irAPagina(n)", (k or 0) + 1)
        where = cell(page)
        res.check(f"Ir a página en una hoja que empieza con una fila {'vacía' if empty else 'con texto'}: el cursor en "
                  "su primera celda", k is not None and went == k + 1 and where == [0, starts[k], 0], (k, went, where))
    page.evaluate("() => modoPagina(false)")


def check_table_weight(page, res) -> None:
    print("\n== 10. Modo página: peso con dos tablas de 50 × 4 ==")
    rows = [[f"{r}-{c}" for c in range(4)] for r in range(50)]
    para = "<div>" + lbs.LINE * 3 + "</div>"
    lbs.load_page_mode(page, para * 60 + table(rows) + para * 60 + table(rows) + "<div>後</div>")
    sheets = page.evaluate("() => resultadoPaginas.p0.length")
    full = page.evaluate("() => { pruebas.paginas.invalidarPaginas(); return pruebas.paginas.paginar(null).ms; }")
    cached = page.evaluate("() => pruebas.paginas.paginar(null).ms")
    page.evaluate("() => { darFoco(); pruebas.cursorEnCelda(1, 25, 2, true); }")
    letters = page.evaluate("""() => { const out = [];
        for (let i = 0; i < 30; i++) { const t = performance.now(); insertarSimbolo('あ'); document.body.offsetHeight;
            out.push(performance.now() - t); } return out; }""")
    after_letters = page.evaluate("() => pruebas.paginas.paginar(null).ms")
    print(f"        {sheets} hojas: recalcular todo {full:.1f} ms, con la caché {cached:.1f} ms, tras 30 letras en una "
          f"celda {after_letters:.1f} ms; una letra {statistics.median(letters):.2f} ms de mediana")
    res.check(f"recalcular las {sheets} hojas con dos tablas de 50 filas: menos de 300 ms, y menos con la caché",
              sheets > 10 and full < 300 and cached <= full, (full, cached))
    res.check("una letra en una celda no tarda (mediana < 5 ms) y el recálculo de después tampoco (< 100 ms)",
              statistics.median(letters) < 5 and after_letters < 100, (statistics.median(letters), after_letters))
    res.check("tras escribir en una celda, el cálculo es el mismo que desde cero", same_as_full(page))
    page.evaluate("() => editarTabla('fila-despues')")
    page.evaluate("() => pruebas.paginas.paginar(null)")
    res.check("tras añadir una fila donde está el cursor, también", same_as_full(page))
    page.evaluate("() => modoPagina(false)")


def main() -> int:
    res = Results()
    with open_chrome(url_editor()) as page:
        check_ime_and_tab(page, res)
        check_ruby(page, res)
        check_vertical(page, res)
        check_paste(page, res)
        check_backspace_and_delete(page, res)
        check_lists(page, res)
        check_cell_text(page, res)
        check_page_mode(page, res)
        if shutil.which("pdftoppm"):
            real = pp.alto_real(page, 210, 297, 15)  # it loads its own pages: the editor goes back after it
            page.goto(url_editor())
            check_crossing_tables(page, res, real)
        else:
            res.omit("tablas que cruzan hojas, pantalla frente al PDF (pdftoppm no está)")
        page.goto(url_editor())
        check_table_weight(page, res)
    return res.output()


if __name__ == "__main__":
    sys.exit(main())
