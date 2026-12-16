"""Direct paragraph format: CSS rules, the format presenter, and toolbar state (alignment, indent, spacing, lists,
borders, and shading)."""

import re
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar import export
from furiganar.presenters import FormatState
from furiganar.schemas import BORDERS, BULLETS, EDITOR_COMMANDS, INDENT_MAX, LINE_SPACINGS, NUMBERINGS
from furiganar.services.css_builder import data_css


def _rule(css: str, selector: str) -> str:
    return next(line for line in css.splitlines() if line.strip().startswith(selector + " {"))


def test_direct_paragraph_rules_come_after_the_style_rules():
    css = data_css(None)
    lines = css.splitlines()
    last_style = max(i for i, line in enumerate(lines) if "#editor .e-" in line)
    first_direct = min(i for i, line in enumerate(lines) if "#editor .a-" in line)
    assert first_direct > last_style


def test_alignment_classes_use_logical_values_that_also_work_in_vertical():
    css = data_css(None)
    assert "text-align: start" in _rule(css, "#editor .a-izquierda")
    assert "text-align: center" in _rule(css, "#editor .a-centro")
    assert "text-align: end" in _rule(css, "#editor .a-derecha")
    assert "text-align: justify" in _rule(css, "#editor .a-justificado")


def test_indent_goes_from_zero_to_ten_em_as_a_margin():
    css = data_css(None)
    for em in range(INDENT_MAX + 1):
        assert f"margin-inline-start: {em}em" in _rule(css, f"#editor .s-{em}")
    assert "#editor .s-11" not in css


def test_first_line_indent_can_be_switched_on_and_off_against_the_style():
    css = data_css(None)
    assert "text-indent: 1em" in _rule(css, "#editor .p-1")
    assert "text-indent: 0" in _rule(css, "#editor .p-0")


def test_line_spacing_never_goes_below_the_furigana_minimum():
    at_60 = data_css({"furigana": 60})
    assert "line-height: 2;" in _rule(at_60, "#editor .il-18")
    assert "line-height: 2;" in _rule(at_60, "#editor .il-20")
    assert "line-height: 2.3;" in _rule(at_60, "#editor .il-23")
    at_50 = data_css({"furigana": 50})
    assert "line-height: 1.8;" in _rule(at_50, "#editor .il-18")
    assert set(LINE_SPACINGS) == {"18", "20", "23", "25", "30"}


def test_style_indent_is_a_margin_so_lists_and_boxes_can_use_the_padding():
    css = data_css({"estilos": [{"id": "normal", "nombre": "Normal"}, {"id": "cita", "nombre": "Cita", "sangria": 2}]})
    rule = _rule(css, "#editor .e-cita")
    assert "margin-inline-start: 2em" in rule
    assert "padding" not in rule


def test_paragraph_functions_are_bridge_functions():
    assert {"alinear", "sangrar", "primeraLinea", "interlinear"} <= set(EDITOR_COMMANDS)


def test_format_state_reads_the_paragraph_state():
    f = FormatState({"parrafo": {"alineacion": "centro", "sangria": 2, "primera": 1, "interlineado": "23"}})
    assert (f.alignment, f.first_line, f.line_spacing) == ("centro", True, "23")


def test_format_state_with_mixed_paragraphs_marks_nothing():
    f = FormatState({"parrafo": {"alineacion": "", "sangria": None, "primera": None, "interlineado": None}})
    assert (f.alignment, f.first_line, f.line_spacing) == ("", False, None)


def test_format_state_without_paragraph_shows_the_style_line_spacing():
    f = FormatState({})
    assert (f.alignment, f.first_line, f.line_spacing) == ("", False, "")


@pytest.mark.parametrize(
    ("call", "args", "editor_method", "sent"),
    [
        ("align", ("centro",), "align", ("centro",)),
        ("indent", (1,), "indent", (1,)),
        ("indent", (-1,), "indent", (-1,)),
        ("toggle_first_line", (), "toggle_first_line", ()),
        ("set_line_spacing", ("25",), "set_line_spacing", ("25",)),
        ("set_line_spacing", ("",), "set_line_spacing", ("",)),
    ],
)
def test_paragraph_tools_return_focus_send_to_the_editor_and_refresh_the_bar(call, args, editor_method, sent):
    m = Setup(**{editor_method: "ok", "format_state": {}})
    getattr(m.style, call)(*args)
    assert m.view.names()[0] == "focus_editor"
    assert m.editor.arguments(editor_method) == [sent]
    assert "format_state" in m.editor.names()
    assert not m.view.notices()


def test_paragraph_tool_while_the_ime_composes_warns_to_finish_the_word():
    m = Setup(align="componiendo", format_state={})
    m.style.align("derecha")
    assert "IME" in m.view.notices()[0]


def test_paragraph_class_names_match_the_editor_schema():
    schema = (Path(__file__).parents[1] / "frontend/src/esquema.ts").read_text(encoding="utf-8")
    alignments = re.search(r"ALINEACIONES = \[(.*?)\]", schema).group(1)
    spacings = re.search(r"INTERLINEADOS = \[(.*?)\]", schema).group(1)
    assert re.findall(r'"(\w+)"', alignments) == ["izquierda", "centro", "derecha", "justificado"]
    assert re.findall(r'"(\w+)"', spacings) == list(LINE_SPACINGS)
    assert f"SANGRIA_MAX = {INDENT_MAX};" in schema


def test_every_alignment_has_its_texts_in_three_languages_also_in_vertical():
    from furiganar import texts

    for value in ("izquierda", "centro", "derecha", "justificado"):
        assert f"accion.alinear.{value}" in texts.TEXTS
    for value in ("izquierda", "derecha"):
        assert f"accion.alinear.{value}.vertical" in texts.TEXTS


# --- Lists, borders, and shading ---


@pytest.mark.parametrize(("css_class", "indent"), [
    ("l-disco", "2em"), ("l-punto", "2em"), ("n-cifras", "2em"), ("n-circulo", "2em"), ("n-kanji", "3.5em"),
])
def test_lists_put_the_marker_inside_with_a_tab_and_a_hanging_indent(css_class, indent):
    css = data_css(None)
    rule = _rule(css, f"#editor .{css_class}")
    for part in ("display: list-item", "list-style-position: inside", f"padding-inline-start: {indent}",
                 f"text-indent: -{indent}", f"tab-size: {indent}"):
        assert part in rule
    assert _rule(css, f"#editor .{css_class}::marker").rstrip(" }").endswith('\\9";')


def test_list_markers_are_bullets_digits_circled_numbers_and_kanji():
    css = data_css(None)
    assert '"\\2022\\9"' in _rule(css, "#editor .l-disco::marker")
    assert '"\\30FB\\9"' in _rule(css, "#editor .l-punto::marker")
    assert 'counter(furiganar-n) ".\\9"' in _rule(css, "#editor .n-cifras::marker")
    assert "counter(furiganar-n, furiganar-circulo)" in _rule(css, "#editor .n-circulo::marker")
    assert 'counter(furiganar-n, japanese-informal) "\\3001\\9"' in _rule(css, "#editor .n-kanji::marker")
    circled = _rule(css, "@counter-style furiganar-circulo")
    assert '"①"' in circled and '"⑳"' in circled and "fallback: decimal" in circled


def test_numbering_shares_one_counter_restarted_by_anything_but_a_numbered_paragraph_a_page_break_or_an_image():
    css = data_css(None)
    assert "counter-increment: furiganar-n" in _rule(css, "#editor .n-cifras, #editor .n-circulo, #editor .n-kanji")
    reset = _rule(css, "#editor > :not(.n-cifras):not(.n-circulo):not(.n-kanji):not(.salto):not(.imagen)")
    assert "counter-reset: furiganar-n" in reset


def test_list_rules_come_after_the_first_line_indent_so_a_list_item_has_no_jisage():
    lines = data_css(None).splitlines()
    first_line = max(i for i, line in enumerate(lines) if "#editor .p-1 " in line)
    assert all(i > first_line for i, line in enumerate(lines) if "#editor .l-" in line or "#editor .n-" in line)


def test_box_and_bottom_line_borders_use_the_text_color_and_a_box_widens_the_list_indent():
    css = data_css(None)
    box = _rule(css, "#editor .b-caja")
    assert "border: 1px solid var(--tinta, #1f1f1f)" in box and "padding-inline: 0.5em" in box
    assert "border-block-end: 1px solid var(--tinta, #1f1f1f)" in _rule(css, "#editor .b-abajo")
    assert "padding-inline-start: 2.5em" in _rule(css, "#editor .b-caja.n-cifras")
    assert "padding-inline-start: 4em" in _rule(css, "#editor .b-caja.n-kanji")


@pytest.mark.parametrize("border", BORDERS)
def test_paragraphs_in_a_row_with_the_same_border_share_the_box(border):
    css = data_css(None)
    after = _rule(css, f"#editor .b-{border} + .b-{border}")
    before = _rule(css, f"#editor .b-{border}:has(+ .b-{border})")
    for rule, side in ((after, "start"), (before, "end")):
        assert f"border-block-{side}: 0" in rule
        assert f"padding-block-{side}: 0" in rule
        assert f"margin-block-{side}: 0" in rule


def test_shading_uses_the_highlight_color_prints_and_has_a_dark_variant_on_screen_only():
    css = data_css({"resaltados": [{"id": "r9", "nombre": "Gris", "color": "#dddddd"}]})
    outside, screen = css.split("@media screen {", 1)
    rule = _rule(outside, '#editor [data-s="r9"]')
    assert "background: #dddddd" in rule and "print-color-adjust: exact" in rule
    assert '#editor [data-s="r9"] { background: color-mix(in srgb, #dddddd 32%, transparent); }' in screen
    assert '[data-s="r1"]' not in css


def test_list_border_and_shading_functions_are_bridge_functions():
    assert {"listar", "bordear", "sombrear"} <= set(EDITOR_COMMANDS)


def test_format_state_reads_list_border_and_shading():
    f = FormatState({"parrafo": {"lista": "kanji", "borde": "caja", "sombreado": "r2"}})
    assert (f.list_kind, f.border, f.shading) == ("kanji", "caja", "r2")
    assert (FormatState({}).list_kind, FormatState({}).border, FormatState({}).shading) == ("", "", "")


@pytest.mark.parametrize(
    ("call", "args", "editor_method", "sent"),
    [
        ("set_list", ("punto",), "set_list", ("punto",)),
        ("set_list", ("",), "set_list", ("",)),
        ("set_border", ("abajo",), "set_border", ("abajo",)),
        ("set_shading", ("r2",), "set_shading", ("r2",)),
    ],
)
def test_list_border_and_shading_tools_send_to_the_editor_and_refresh_the_bar(call, args, editor_method, sent):
    m = Setup(**{editor_method: "ok", "format_state": {}})
    getattr(m.style, call)(*args)
    assert m.view.names()[0] == "focus_editor"
    assert m.editor.arguments(editor_method) == [sent]
    assert "format_state" in m.editor.names()


def test_bullets_button_removes_the_bullets_shown_or_puts_the_last_one_chosen():
    m = Setup(set_list="ok", format_state={"parrafo": {"lista": ""}})
    m.style.toggle_bullets()
    m.style.set_list("punto")
    m.style.request_format()
    m.style.toggle_bullets()
    assert m.editor.arguments("set_list") == [("disco",), ("punto",), ("punto",)]
    m.editor.responses["format_state"] = {"parrafo": {"lista": "punto"}}
    m.style.request_format()
    m.style.toggle_bullets()
    assert m.editor.arguments("set_list")[-1] == ("punto",)


def test_numbering_button_over_bullets_switches_to_numbering():
    m = Setup(set_list="ok", format_state={"parrafo": {"lista": "disco"}})
    m.style.request_format()
    m.style.toggle_numbering()
    assert m.editor.arguments("set_list") == [("cifras",)]
    m.editor.responses["format_state"] = {"parrafo": {"lista": "circulo"}}
    m.style.request_format()
    m.style.toggle_numbering()
    assert m.editor.arguments("set_list")[-1] == ("circulo",)


def test_list_tool_while_the_ime_composes_warns_to_finish_the_word():
    m = Setup(set_list="componiendo", format_state={})
    m.style.set_list("cifras")
    assert "IME" in m.view.notices()[0]


def test_list_and_border_names_match_the_editor_schema():
    schema = (Path(__file__).parents[1] / "frontend/src/esquema.ts").read_text(encoding="utf-8")
    for name, values in (("VINETAS", BULLETS), ("NUMERACIONES", NUMBERINGS), ("BORDES", BORDERS)):
        found = re.search(rf"export const {name} = \[(.*?)\]", schema).group(1)
        assert tuple(re.findall(r'"(\w+)"', found)) == values


def test_lists_borders_and_shading_have_their_texts_in_three_languages():
    from furiganar import texts

    keys = ["menu.vinetas", "menu.lista_numerada", "menu.borde", "menu.sombreado", "pista.vinetas",
            "pista.lista_numerada", "pista.borde", "pista.sombreado", "accion.lista.ninguna",
            "accion.borde.ninguno", "accion.sombreado.ninguno"]
    keys += [f"accion.lista.{v}" for v in (*BULLETS, *NUMBERINGS)] + [f"accion.borde.{v}" for v in BORDERS]
    for key in keys:
        assert key in texts.TEXTS


def test_markers_are_not_text_so_counts_and_plain_text_ignore_them():
    html = '<div class="n-cifras b-caja" data-s="r1">今日</div><div class="l-disco">雨</div>'
    assert export.count_characters(html) == 3
    assert export.to_text(html).strip("\n") == "今日\n雨"


def test_document_with_lists_borders_and_shading_reopens_with_the_same_html_and_its_rules(tmp_path):
    from furiganar import document

    html = (
        '<div class="e-titulo1 a-centro il-20 l-disco b-caja" data-s="r1">見出し</div>'
        '<div class="n-cifras b-caja" data-s="r1">一</div><div class="n-kanji b-abajo">二</div><div class="salto"></div>'
        '<div class="n-circulo" data-s="r2"><ruby>今日<rt>きょう</rt></ruby></div>'
    )
    path = tmp_path / "doc.html"
    document.save(str(path), html, None)
    reopened, _data = document.load(str(path))
    assert reopened == html
    saved = path.read_text(encoding="utf-8")
    assert "#editor .n-kanji::marker" in saved and '#editor [data-s="r1"]' in saved and "#editor .b-caja +" in saved
