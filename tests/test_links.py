"""Links: valid addresses, the link presenter with fake views, the CSS, and links in counts and plain text."""

import re
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar import document, export, texts
from furiganar.links import MAX_LINK_LENGTH, complete_link, valid_link
from furiganar.services.css_builder import data_css

LINK = "https://example.com/a?b=1#c"


@pytest.mark.parametrize("address", [LINK, "http://a.b", "mailto:ana@example.com", "HTTPS://EXAMPLE.COM",
                                     "https://a.b/" + "x" * (MAX_LINK_LENGTH - 12)])
def test_valid_link_accepts_http_https_and_mailto(address):
    assert valid_link(address)


@pytest.mark.parametrize("address", [
    "javascript:alert(1)", "file:///C:/x.html", "data:text/html,x", "ftp://a.b", "https://", "http:foo",
    "https://a b.com", "https://a.b/\x07", "https://a.b/\u3000x", "example.com", "",
    "https://a.b/" + "x" * (MAX_LINK_LENGTH - 11),
])
def test_valid_link_rejects_other_schemes_spaces_controls_and_long_addresses(address):
    assert not valid_link(address)


def test_the_rule_is_the_same_as_the_editors():
    schema = (Path(__file__).parents[1] / "frontend/src/esquema.ts").read_text(encoding="utf-8")
    assert "export const ENLACE_MAX = 2048;" in schema and MAX_LINK_LENGTH == 2048
    rule = re.search(r"const ENLACE = /\^\(\?:(.*?)\)\$/i;", schema).group(1)
    assert rule == r"https?:\/\/[^\s\x00-\x1f\x7f]+|mailto:[^\s\x00-\x1f\x7f]+"


@pytest.mark.parametrize(("typed", "address"), [
    ("example.com/x", "https://example.com/x"),
    ("  https://a.b  ", "https://a.b"),
    ("ana@example.com", "mailto:ana@example.com"),
    ("javascript:alert(1)", "javascript:alert(1)"),
    ("", ""),
])
def test_complete_link_adds_the_scheme_only_when_there_is_none(typed, address):
    assert complete_link(typed) == address


# --- Presenter ---


def test_edit_link_opens_the_dialog_with_the_selection_and_puts_the_link():
    m = Setup(link_info={"texto": "今日", "href": "", "seleccion": True, "varios": False}, set_link="ok",
              format_state={})
    m.view.link = ("今日", LINK)
    m.style.edit_link()
    assert m.view.dialogs == [("enlace", ("今日", "", True))]
    assert m.editor.arguments("set_link") == [("今日", LINK)]
    assert "format_state" in m.editor.names()


def test_edit_link_over_several_paragraphs_does_not_let_the_text_change():
    m = Setup(link_info={"texto": "一\n二", "href": LINK, "seleccion": True, "varios": True}, format_state={})
    m.style.edit_link()
    assert m.view.dialogs == [("enlace", ("一\n二", LINK, False))]


def test_cancelling_the_link_dialog_changes_nothing():
    m = Setup(link_info={"texto": "", "href": "", "seleccion": False, "varios": False})
    m.style.edit_link()
    assert m.editor.arguments("set_link") == []
    assert m.view.names() == ["focus_editor"]


@pytest.mark.parametrize(("result", "notice"), [("componiendo", "IME"), ("no-valida", "http")])
def test_link_tool_warns_when_the_ime_composes_or_the_address_is_not_valid(result, notice):
    m = Setup(link_info={"texto": "", "href": ""}, set_link=result, format_state={})
    m.view.link = ("x", LINK)
    m.style.edit_link()
    assert notice in m.view.notices()[0]


def test_remove_link_warns_when_there_is_no_link():
    m = Setup(remove_link="sin-enlace", format_state={})
    m.style.remove_link()
    assert m.view.notices() == [texts.t("aviso.sin_enlace")]
    m = Setup(remove_link="ok", format_state={})
    m.style.remove_link()
    assert m.view.notices() == []


def test_ctrl_click_opens_only_a_valid_address():
    m = Setup(link_info={"texto": "x", "href": LINK})
    m.style.open_link()
    assert m.view.arguments("open_link") == [(LINK,)]
    m = Setup(link_info={"texto": "x", "href": "javascript:alert(1)"})
    m.style.open_link()
    assert m.view.arguments("open_link") == []
    assert m.view.notices() == [texts.t("aviso.enlace_no_valido")]
    m = Setup(link_info={"texto": "", "href": ""})
    m.style.open_link()
    assert m.view.arguments("open_link") == [] and m.view.notices() == []


# --- File, CSS and text ---


def test_links_are_underlined_in_a_readable_color_and_lighter_only_on_the_dark_screen():
    css = data_css(None)
    outside, screen = css.split("@media screen {", 1)
    assert "#editor a { color: #1a5fb4; text-decoration: underline; }" in outside
    assert ":root.tema-oscuro #editor a { color: #8ab4f8; }" in screen
    assert "tema-oscuro #editor a" not in outside


def test_the_address_is_not_text_for_counts_and_plain_text():
    html = f'<div>前<a href="{LINK}"><ruby>今日<rt>きょう</rt></ruby>は</a></div>'
    assert export.count_characters(html) == 4
    assert export.to_text(html).strip("\n") == "前今日は"


def test_document_with_a_link_reopens_with_the_same_html(tmp_path):
    html = f'<div>前<a href="{LINK}"><b><ruby>今日<rt>きょう</rt></ruby></b>は</a></div>'
    path = tmp_path / "doc.html"
    document.save(str(path), html, None)
    reopened, _data = document.load(str(path))
    assert reopened == html
    assert "#editor a {" in path.read_text(encoding="utf-8")


def test_links_have_their_texts_in_three_languages():
    for key in ("accion.enlace", "pista.enlace", "accion.quitar_enlace", "pista.quitar_enlace", "dialogo.enlace.titulo",
                "dialogo.enlace.titulo_editar", "dialogo.enlace.texto", "dialogo.enlace.direccion",
                "dialogo.enlace.pista", "dialogo.enlace.no_valida", "aviso.sin_enlace", "aviso.enlace_no_valido",
                "atajos.ctrl_k", "atajos.enlace", "atajos.ctrl_clic", "atajos.abrir_enlace"):
        assert len(texts.TEXTS[key]) == 3
    assert all(text.endswith("\tCtrl+K") for text in texts.TEXTS["accion.enlace"].values())
