"""Tables in the file: CSS rules, plain text, counts and statistics, «Add furigana», the names shared with the editor and the
bridge, and the window: the table presenter, the notices and the texts."""

import re
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar import document, export, render, texts
from furiganar.images import LoadedImage
from furiganar.readings import Segment
from furiganar.schemas import EDITOR_COMMANDS, TABLE_ACTIONS, TABLE_MAX_COLUMNS, TABLE_MAX_ROWS
from furiganar.services.css_builder import data_css
from furiganar.texts import TEXTS, editor_texts

FRONTEND = Path(__file__).parents[1] / "frontend/src"


def table(rows: list[list[str]]) -> str:
    """Return a table with the editor's HTML: one paragraph per cell, an empty one with its ``<br>``."""
    cells = "".join("<tr>" + "".join(f"<td><div>{cell or '<br>'}</div></td>" for cell in row) + "</tr>" for row in rows)
    return f"<table><tbody>{cells}</tbody></table>"


# --- CSS ---


def test_table_rules_give_equal_columns_cell_borders_and_rows_that_do_not_split():
    css = data_css(None)
    assert "#editor table { border-collapse: collapse; table-layout: fixed; inline-size: 100%; margin-block: 0.5em; }" in css
    assert "#editor td { border: 1px solid var(--tinta, #1f1f1f); padding: 0.2em 0.4em; vertical-align: top; }" in css
    assert "#editor tr { break-inside: avoid; }" in css


def test_each_cell_starts_its_own_list_numbering_and_a_plain_paragraph_in_a_cell_starts_it_again():
    css = data_css(None).splitlines()
    assert "  #editor td { counter-reset: furiganar-n; }" in css
    # counter-set, not counter-reset: with a new counter in a cell, Chromium kept counting (1, 2, plain, 3).
    assert "  #editor td > :not(.n-cifras):not(.n-circulo):not(.n-kanji) { counter-set: furiganar-n 0; }" in css
    # The table is a child of #editor that is not numbered: it restarts the count, so after it the list starts at 1.
    assert any(line.startswith("  #editor > :not(.n-cifras)") and "counter-reset" in line for line in css)


# --- Plain text, counts and statistics ---


def test_plain_text_gives_one_line_per_row_with_tabs_and_cell_paragraphs_joined_by_a_space():
    html = (
        "<div>前</div><table><tbody><tr><td><div>一</div><div>二</div></td><td><div>三<br>四</div></td></tr>"
        "<tr><td><div><ruby>日本<rt>にほん</rt></ruby></div></td><td><div><br></div></td></tr></tbody></table>"
        "<div>後</div>"
    )
    assert export.to_text(html) == "前\n一 二\t三 四\n日本\t\n後\n"


def test_plain_text_is_the_same_as_the_editors():
    # The editor's rule (pegado.ts, lineaDeFila) and this one join cell paragraphs with a space and cells with a tab.
    source = (FRONTEND / "pegado.ts").read_text(encoding="utf-8")
    assert 'partes.join(" ")' in source and 'celdas.join("\\t")' in source
    # A paragraph's last <br> is not text, inside a cell too: "a<br><br>" is "a" and a line break, as in the editor.
    assert export.to_text(table([["a<br>", "b"]])) == "a\tb\n"
    assert export.to_text(table([["a<br><br>", "b"]])) == "a \tb\n"


def test_rows_inside_thead_tbody_and_tfoot_keep_their_order():
    html = "<table><thead><tr><th>A</th></tr></thead><tbody><tr><td>b</td></tr></tbody><tfoot><tr><td>c</td></tr></tfoot></table>"
    assert export.to_text(html) == "A\nb\nc\n"


def test_counts_and_statistics_take_a_row_as_a_line_and_a_paragraph():
    html = "<div>前</div>" + table([["一二", "三"], ["", ""], ["四", ""]]) + "<div><br></div>"
    assert export.count_characters(html) == 5
    stats = export.statistics(html)
    assert stats["caracteres"] == 5
    assert stats["parrafos"] == 3  # 前, the first row and the last row (the empty row is not a paragraph)
    assert stats["lineas_400"] == 4  # 前 and the three rows (the last empty line is not counted, as before)


# --- File ---


def fake_analyzer(text: str) -> list[Segment]:
    """Give every run of kanji the reading «よみ» (MeCab is not needed)."""
    return [Segment(part, "よみ" if re.match(r"[一-鿿々]", part) else None) for part in re.findall(r"[一-鿿々]+|[^一-鿿々]+", text)]


def test_add_furigana_keeps_tables_rows_and_cells_and_adds_ruby_only_to_their_text():
    html = (
        '<div class="e-titulo1">見出し</div>'
        + '<table><tbody><tr><td><div class="n-cifras">日本</div><div><b>語学</b></div></td><td><div><br></div></td></tr>'
        + '<tr><td><div><ruby>英語<rt>えいご</rt></ruby>の本</div></td><td><div data-s="r1">中国</div></td></tr></tbody></table>'
        + "<div>漢字</div>"
    )
    out = render.furiganize_html(html, fake_analyzer)
    assert out == (
        '<div class="e-titulo1"><ruby>見出<rt>よみ</rt></ruby>し</div>'
        + '<table><tbody><tr><td><div class="n-cifras"><ruby>日本<rt>よみ</rt></ruby></div>'
        + "<div><b><ruby>語学<rt>よみ</rt></ruby></b></div></td><td><div><br></div></td></tr>"
        + "<tr><td><div><ruby>英語<rt>えいご</rt></ruby>の<ruby>本<rt>よみ</rt></ruby></div></td>"
        + '<td><div data-s="r1"><ruby>中国<rt>よみ</rt></ruby></div></td></tr></tbody></table>'
        + "<div><ruby>漢字<rt>よみ</rt></ruby></div>"
    )
    # Same structure: the editor pairs the paragraphs one by one.
    strip = re.compile(r"<ruby>(.*?)<rt>.*?</rt></ruby>")
    assert strip.sub(r"\1", out) == strip.sub(r"\1", html)


def test_add_furigana_keeps_the_table_of_a_cell_selection():
    html = table([["日本", "中国"], ["英語", "仏語"]])
    assert render.furiganize_html(html, fake_analyzer) == table(
        [[f"<ruby>{w}<rt>よみ</rt></ruby>" for w in row] for row in [["日本", "中国"], ["英語", "仏語"]]]
    )


def test_a_document_from_version_0_1_0_opens_and_saves_without_changes(tmp_path):
    html = '<div class="e-titulo1">題</div><div>私は<ruby>元気<rt>げんき</rt></ruby>です。</div><div><br></div>'
    path = tmp_path / "v010.html"
    document.save(str(path), html, None)
    reopened, data = document.load(str(path))
    document.save(str(path), reopened, data)
    again, data_again = document.load(str(path))
    assert again == html
    assert data_again == data


def test_document_with_a_table_reopens_with_the_same_html_and_its_rules(tmp_path):
    html = (
        "<div>前</div><table><tbody><tr>"
        '<td><div class="n-cifras">一</div><div><b>二</b></div></td><td><div><br></div></td></tr><tr>'
        '<td><div><ruby>日本<rt>にほん</rt></ruby></div></td><td><div><a href="https://example.com/">三</a></div></td>'
        "</tr></tbody></table><div><br></div>"
    )
    path = tmp_path / "doc.html"
    document.save(str(path), html, None)
    reopened, _data = document.load(str(path))
    assert reopened == html
    assert "#editor table {" in path.read_text(encoding="utf-8")


# --- Names shared with the editor ---


def test_table_names_and_limits_are_the_same_as_the_editors():
    schema = (FRONTEND / "esquema.ts").read_text(encoding="utf-8")
    assert f"export const FILAS_MAX = {TABLE_MAX_ROWS};" in schema
    assert f"export const COLUMNAS_MAX = {TABLE_MAX_COLUMNS};" in schema
    block = re.search(r"export const ACCIONES_TABLA = \[(.*?)\];", schema, re.S)
    assert block is not None
    assert tuple(re.findall(r'"([a-z-]+)"', block.group(1))) == TABLE_ACTIONS
    assert (TABLE_MAX_ROWS, TABLE_MAX_COLUMNS, len(TABLE_ACTIONS)) == (50, 10, 7)


def test_the_bridge_has_the_two_table_functions():
    assert {"insertarTabla", "editarTabla"} <= set(EDITOR_COMMANDS)
    assert len(EDITOR_COMMANDS) == 76


def test_the_page_break_notice_in_a_cell_is_an_editor_text_in_three_languages():
    assert all(TEXTS["editor.saltoEnTabla"].values())
    assert "saltoEnTabla" in editor_texts()
    assert "saltoEnTabla:" in (FRONTEND / "textos.ts").read_text(encoding="utf-8")


# --- The window: TablePresenter and the notices ---


def test_insert_table_asks_rows_and_columns_and_inserts_the_table():
    s = Setup(insert_table="ok")
    s.view.table = (4, 2)
    s.table.insert_table()
    assert ("tabla", ()) in s.view.dialogs
    assert s.editor.arguments("insert_table") == [(4, 2)]
    assert not s.view.notices()
    assert "format_state" in s.editor.names()


def test_cancelling_the_table_dialog_does_nothing():
    s = Setup()
    s.table.insert_table()
    assert not s.editor.arguments("insert_table") and "focus_editor" in s.view.names()


@pytest.mark.parametrize(("answer", "notice"), [
    ("en-tabla", texts.t("aviso.tabla_en_tabla")),
    ("componiendo", texts.t("aviso.termina_ime")),
    ("no-valida", texts.t("aviso.tabla_no_valida", filas=TABLE_MAX_ROWS, columnas=TABLE_MAX_COLUMNS)),
])
def test_inserting_a_table_explains_why_it_could_not(answer, notice):
    s = Setup(insert_table=answer)
    s.view.table = (3, 3)
    s.table.insert_table()
    assert s.view.notices() == [notice]


@pytest.mark.parametrize("action", TABLE_ACTIONS)
def test_each_edit_table_action_goes_to_the_editor(action):
    s = Setup(edit_table="ok")
    s.table.edit_table(action)
    assert s.editor.arguments("edit_table") == [(action,)]
    assert not s.view.notices()


@pytest.mark.parametrize(("answer", "notice"), [
    ("sin-tabla", texts.t("aviso.sin_tabla")),
    ("componiendo", texts.t("aviso.termina_ime")),
    ("no-valida", texts.t("aviso.tabla_columnas_max", columnas=TABLE_MAX_COLUMNS)),
])
def test_editing_a_table_explains_why_it_could_not(answer, notice):
    s = Setup(edit_table=answer)
    s.table.edit_table("columna-despues")
    assert s.view.notices() == [notice]


def test_the_not_valid_notices_give_the_limits():
    assert "50" in texts.t("aviso.tabla_no_valida", filas=TABLE_MAX_ROWS, columnas=TABLE_MAX_COLUMNS)
    assert "10" in texts.t("aviso.tabla_columnas_max", columnas=TABLE_MAX_COLUMNS)


def test_a_page_break_in_a_table_gives_a_notice():
    s = Setup(insert_break="en-tabla")
    s.style.insert_page_break()
    assert s.view.notices() == [texts.t("aviso.salto_en_tabla")]


def test_an_image_in_a_table_gives_a_notice():
    s = Setup(insert_image="en-tabla")
    s.codec.clipboard = LoadedImage("clipboard", 10, 10)
    s.image.paste_from_clipboard()
    s.jobs.finish("imagen")
    assert s.view.notices() == [texts.t("aviso.imagen_en_tabla")]


def test_the_table_texts_are_in_three_languages():
    keys = ["accion.tabla", "pista.tabla", "menu.editar_tabla", "pista.editar_tabla", "dialogo.tabla.titulo",
            "dialogo.tabla.filas", "dialogo.tabla.columnas", "aviso.tabla_en_tabla", "aviso.sin_tabla",
            "aviso.tabla_no_valida", "aviso.tabla_columnas_max", "aviso.salto_en_tabla", "aviso.imagen_en_tabla",
            "atajos.tab", "atajos.celda_siguiente", "atajos.mayus_tab", "atajos.celda_anterior"]
    keys += [f"accion.tabla.{action}" for action in TABLE_ACTIONS]
    for key in keys:
        assert set(texts.TEXTS[key]) == set(texts.LANGUAGES) and all(texts.TEXTS[key].values()), key


def test_each_edit_table_action_has_its_own_shortcut_letter():
    for language in texts.LANGUAGES:
        letters = [re.search(r"&(\w)", texts.TEXTS[f"accion.tabla.{a}"][language]).group(1).lower() for a in TABLE_ACTIONS]
        assert len(set(letters)) == len(letters), (language, letters)
