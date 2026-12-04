"""Selection formatting, paragraph styles, highlights, colors, and document data."""
import pytest
from fake_views import Setup

from furiganar import document
from furiganar.presenters import FormatState
from furiganar.presenters.style import (
    MAX_FONT_SIZE_PT,
    MIN_FONT_SIZE_PT,
    can_remove_row,
    is_base_style,
    new_id,
    paragraphs_text,
    sites_text,
)


def test_new_id_does_not_clash_with_table_or_text_ids():
    assert new_id("estilo", set()) == "estilo1"
    assert new_id("estilo", {"estilo1", "estilo2"}) == "estilo3"
    assert new_id("resaltado", {"resaltado1", "resaltado3"}) == "resaltado2"


def test_at_least_one_highlight_or_color_row_always_remains():
    assert not can_remove_row(1)
    assert can_remove_row(2)


def test_normal_style_is_the_base_and_cannot_be_removed():
    assert is_base_style("normal")
    assert not is_base_style("titulo1")


def test_site_and_paragraph_count_texts():
    assert (sites_text(1), sites_text(3)) == ("1 sitio", "3 sitios")
    assert (paragraphs_text(1), paragraphs_text(2)) == ("1 párrafo", "2 párrafos")


def test_format_state_from_editor_response():
    f = FormatState({"negrita": True, "tcy": 1, "espaciado": 0.1, "fuente": "Meiryo", "tamano": 10.5,
                       "estilo": "titulo1"})
    assert f.is_marked("negrita") and not f.is_marked("cursiva") and f.tcy
    assert f.has_spacing(0.1) and f.has_spacing(0.1004) and not f.has_spacing(0.2)
    assert (f.font, f.size, f.style) == ("Meiryo", "10.5", "titulo1")


def test_empty_format_state_shows_normal_and_nothing_marked():
    f = FormatState({})
    assert not f.is_marked("negrita") and not f.tcy and not f.has_spacing(0)
    assert (f.font, f.size, f.style) == ("", "", "normal")


def test_format_state_with_mixed_styles_leaves_style_blank():
    assert FormatState({"estilo": None}).style is None


def test_whole_size_is_written_without_decimals():
    assert FormatState({"tamano": 12.0}).size == "12"


def test_request_format_shows_it_in_the_view():
    m = Setup(format_state={"negrita": True})
    m.style.request_format()
    (format_state,) = m.view.arguments("show_format")[0]
    assert isinstance(format_state, FormatState) and format_state.is_marked("negrita")


def test_request_format_on_empty_page_shows_default_format():
    m = Setup(format_state=None)
    m.style.request_format()
    (format_state,) = m.view.arguments("show_format")[0]
    assert format_state.style == "normal"


def test_format_returns_focus_to_editor_and_refreshes_bar():
    m = Setup(toggle_format="ok", format_state={})
    m.style.apply_format("negrita")
    assert m.view.names()[0] == "focus_editor"
    assert m.editor.arguments("toggle_format") == [("negrita",)]
    assert "format_state" in m.editor.names()


def test_format_without_selection_warns():
    m = Setup(toggle_format="sin-seleccion", format_state={})
    m.style.apply_format("negrita")
    assert "Selecciona primero el texto al que quieres dar formato" in m.view.notices()[0]


def test_highlight_remembers_last_one_and_rebuilds_menu():
    m = Setup(highlight="ok", format_state={})
    m.style.highlight("rojo")
    assert m.state.current_highlight == "rojo"
    assert "fill_highlight_menu" in m.view.names()
    assert m.editor.arguments("highlight") == [("rojo",)]


def test_removing_highlight_keeps_last_chosen_one():
    m = Setup(remove_highlight="ok", format_state={})
    previous = m.state.current_highlight
    m.style.highlight("")
    assert m.state.current_highlight == previous
    assert m.editor.names()[0] == "remove_highlight"


def test_coloring_remembers_last_one_and_rebuilds_menu():
    m = Setup(color_text="ok", format_state={})
    m.style.color_text("azul")
    assert m.state.current_color == "azul"
    assert "fill_color_menu" in m.view.names()


def test_removing_color_sends_remove_order():
    m = Setup(remove_color="ok", format_state={})
    m.style.color_text("")
    assert m.editor.names()[0] == "remove_color"


@pytest.mark.parametrize(("em", "css"), [(0, ""), (0.1, "0.1em"), (0.05, "0.05em"), (1, "1em")])
def test_spacing_is_sent_as_css_value_and_zero_removes_it(em, css):
    m = Setup(set_spacing="ok", format_state={})
    m.style.set_spacing(em)
    assert m.editor.arguments("set_spacing") == [(css,)]


def test_empty_font_does_nothing():
    m = Setup()
    m.style.set_font("")
    assert m.editor.calls == [] and m.view.events == []


def test_font_is_sent_to_editor():
    m = Setup(set_font="ok", format_state={})
    m.style.set_font("Yu Mincho")
    assert m.editor.arguments("set_font") == [("Yu Mincho",)]


@pytest.mark.parametrize(
    ("escrito", "puntos"),
    [("12", 12), (" 12 ", 12), ("1", MIN_FONT_SIZE_PT), ("500", MAX_FONT_SIZE_PT), ("6", 6), ("200", 200)],
)
def test_size_is_clamped_to_limits(escrito, puntos):
    m = Setup(set_size="ok", format_state={})
    m.style.set_size(escrito)
    assert m.editor.arguments("set_size") == [(puntos,)]


@pytest.mark.parametrize("escrito", ["", "abc", "10,5", "-3", "1e3"])
def test_size_that_is_not_an_integer_is_ignored(escrito):
    m = Setup()
    m.style.set_size(escrito)
    assert m.editor.calls == []


def test_paragraph_style_without_selection_warns():
    m = Setup(apply_style="sin-seleccion", format_state={})
    m.style.apply_style("titulo1")
    assert "Coloca el cursor en el párrafo" in m.view.notices()[0]


def test_convert_characters_sends_converted_chunks_and_warns_about_skipped_ruby():
    m = Setup(texts_to_convert={"textos": ["ＡＢＣ", "１２３"], "rubies": 2}, apply_conversion="ok",
                format_state={})
    m.style.convert_characters("medio")
    (converted,) = m.editor.arguments("apply_conversion")[0]
    assert converted == ["ABC", "123"]
    assert "Se han saltado 2 palabras con furigana" in m.view.notices()[0]


def test_convert_characters_without_selection_warns():
    m = Setup(texts_to_convert=None)
    m.style.convert_characters("medio")
    assert "Selecciona primero el texto que quieres convert" in m.view.notices()[0]


def test_convert_says_if_text_changed_or_nothing_to_convert():
    m = Setup(texts_to_convert={"textos": ["a"], "rubies": 0}, apply_conversion="cambiado",
                format_state={})
    m.style.convert_characters("medio")
    assert "ha cambiado mientras se convertía" in m.view.notices()[0]
    n = Setup(texts_to_convert={"textos": ["a"], "rubies": 0}, apply_conversion="sin-cambio",
                format_state={})
    n.style.convert_characters("medio")
    assert "No había nada que convert" in n.view.notices()[0]


@pytest.mark.parametrize(
    ("resultado", "fragmento"),
    [("no-cifras", "de 2 a 4 cifras (por ejemplo, 12)"), ("sin-seleccion", "Selecciona primero las cifras")],
)
def test_horizontal_digits_explains_why_it_failed(resultado, fragmento):
    m = Setup(horizontal_digits=resultado, format_state={})
    m.style.horizontal_digits()
    assert fragmento in m.view.notices()[0]


def test_horizontal_digits_in_horizontal_text_warns_they_show_in_vertical():
    m = Setup(horizontal_digits="ok", format_state={})
    m.style.horizontal_digits()
    assert "las cifras se verán en horizontal con el texto vertical" in m.view.notices()[0]


def test_horizontal_digits_in_vertical_text_needs_no_warning():
    m = Setup(horizontal_digits="ok", format_state={})
    m.view.vertical = True
    m.style.horizontal_digits()
    assert m.view.notices() == []


def test_insert_symbol_or_pair():
    m = Setup()
    m.style.insert_symbol("「", "」")
    m.style.insert_symbol("→")
    assert m.editor.arguments("insert_symbol") == [("「", "」"), ("→", "")]


def test_page_break_without_cursor_warns():
    m = Setup(insert_break="sin-cursor")
    m.style.insert_page_break()
    assert "Coloca el cursor donde quieres que acabe la página" in m.view.notices()[0]


def test_changing_a_table_updates_data_marks_dirty_and_refreshes_bar():
    m = Setup(format_state={})
    rows = [dict(r) for r in m.state.data["resaltados"]]
    rows[0]["nombre"] = "Otro nombre"
    m.style.change_table("resaltados", rows)
    assert m.state.data["resaltados"][0]["nombre"] == "Otro nombre"
    assert m.state.dirty is True
    assert "apply_data_css" in m.editor.names() and "refresh_data" in m.view.names()
    assert "forget_data" not in m.editor.names()


def test_removing_a_row_also_removes_it_from_text():
    m = Setup(format_state={})
    rows = [dict(r) for r in m.state.data["resaltados"]]
    removed_id = rows.pop()["id"]
    m.style.change_table("resaltados", rows)
    assert m.editor.arguments("forget_data") == [([removed_id], [], [])]


def test_removed_style_is_sent_in_style_list():
    m = Setup(format_state={})
    styles = [dict(e) for e in document.styles(m.state.data)]
    removed_id = next(e for e in styles if e["id"] != "normal")["id"]
    styles = [e for e in styles if e["id"] != removed_id]
    m.style.change_table("estilos", styles)
    assert m.editor.arguments("forget_data") == [([], [], [removed_id])]


def test_apply_data_sends_css_and_numbering_to_editor():
    m = Setup()
    m.style.apply_data()
    assert m.editor.names() == ["apply_data_css", "configure_numbering"]
    assert m.editor.arguments("apply_data_css")[0] == (document.data_css(m.state.data),)
    assert m.view.names() == ["refresh_data"]


def test_furigana_size_changes_data_and_warns():
    m = Setup()
    m.style.set_furigana_size(60)
    assert m.state.data["furigana"] == 60 and m.state.dirty
    assert m.view.notices()[-1] == "Furigana al 60 % de la letra."


def test_furigana_size_equal_to_current_does_nothing():
    m = Setup()
    m.style.set_furigana_size(m.state.data["furigana"])
    assert not m.state.dirty and m.view.events == []


def test_cancelled_or_unchanged_numbering_does_not_mark_document():
    m = Setup()
    m.view.numbering = None
    m.style.edit_numbering()
    m.view.numbering = dict(m.state.data["numeracion"])
    m.style.edit_numbering()
    assert not m.state.dirty


def test_enabled_numbering_explains_where_it_is_visible():
    m = Setup()
    new_numbering = dict(m.state.data["numeracion"], activa=True)
    m.view.numbering = new_numbering
    m.style.edit_numbering()
    assert m.state.dirty
    assert "los números se ven en modo página (Ctrl+Alt+P) y en el PDF" in m.view.notices()[-1]
    m.view.page_marked = True
    m.view.numbering = dict(new_numbering, inicio=2)
    m.style.edit_numbering()
    assert m.view.notices()[-1] == "Páginas numeradas."


def test_disabled_numbering_warns():
    m = Setup()
    m.state.data["numeracion"] = dict(m.state.data["numeracion"], activa=True)
    m.view.numbering = dict(m.state.data["numeracion"], activa=False)
    m.style.edit_numbering()
    assert m.view.notices()[-1] == "Páginas sin numerar."


def test_dialogs_receive_data_and_uses_from_editor():
    m = Setup(state_and_uses={"estado": {"negrita": True}, "usos": {"estilos": {"normal": 3}}}, data_uses={
        "resaltados": {"amarillo": 2}, "colores": {"rojo": 1}})
    m.style.edit_styles()
    m.style.edit_highlights()
    m.style.edit_colors()
    styles, state, uses = m.view.dialogs[0][1]
    assert state == {"negrita": True} and uses == {"normal": 3}
    assert m.view.dialogs[1] == ("resaltados", (m.state.data["resaltados"], {"amarillo": 2}))
    assert m.view.dialogs[2][1][1] == {"rojo": 1}


def test_cancelled_dialog_does_not_change_data():
    m = Setup(state_and_uses={}, data_uses={})
    m.style.edit_styles()
    m.style.edit_highlights()
    m.style.edit_colors()
    assert not m.state.dirty and "apply_data_css" not in m.editor.names()


def test_accepting_style_dialog_changes_the_table():
    m = Setup(state_and_uses={"estado": {}, "usos": {}}, format_state={})
    styles = [dict(e) for e in document.styles(m.state.data)]
    styles[0]["nombre"] = "Cambiado"
    m.view.styles = styles
    m.style.edit_styles()
    assert document.styles(m.state.data)[0]["nombre"] == "Cambiado" and m.state.dirty


@pytest.mark.parametrize(
    ("info", "notice"),
    [
        (None, "Selecciona el texto con el formato que quieres para su estilo"),
        ({"estilo": None, "cambios": {"negrita": True}}, "estilos distintos"),
        ({"estilo": "normal", "cambios": {}}, "formato distinto del de su estilo"),
    ],
)
def test_update_style_explains_why_it_failed(info, notice):
    m = Setup(format_for_style=info)
    m.style.update_style_from_selection()
    assert notice in m.view.notices()[0]
    assert not m.state.dirty


def test_update_style_passes_selection_differences_to_style():
    m = Setup(format_for_style={"estilo": "normal", "cambios": {"negrita": True}}, format_state={})
    m.style.update_style_from_selection()
    normal = next(e for e in document.styles(m.state.data) if e["id"] == "normal")
    assert normal["negrita"] is True and m.state.dirty
    assert m.view.notices()[-1] == f"Estilo «{normal['nombre']}» actualizado."
