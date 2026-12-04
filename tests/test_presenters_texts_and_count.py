"""Window title, "Saved", counts, and statistics texts, without Qt."""
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar.presenters.texts import (
    count_text,
    format_number,
    page_text,
    saved_text,
    statistics_table,
    window_title,
)


@pytest.mark.parametrize(
    ("n", "expected"), [(0, "0"), (999, "999"), (1234, "1.234"), (1234567, "1.234.567")]
)
def test_numbers_use_thousands_separator(n, expected):
    """Check that numbers are formatted with a thousands separator."""
    assert format_number(n) == expected


@pytest.mark.parametrize(
    ("path", "dirty", "titulo", "guardado"),
    [
        (None, False, "Sin título - Furiganar", ""),
        (None, True, "Sin título* - Furiganar", "Sin guardar"),
        (Path("a/novela.html"), False, "novela.html - Furiganar", "Guardado"),
        (Path("a/novela.html"), True, "novela.html* - Furiganar", "Sin guardar"),
    ],
)
def test_title_and_saved_status(path, dirty, titulo, guardado):
    """Check window title and saved status for clean and dirty documents."""
    assert window_title(path, dirty) == titulo
    assert saved_text(path, dirty) == guardado


@pytest.mark.parametrize(
    ("n", "selection", "expected"),
    [
        (1, None, "1 carácter"),
        (418, None, "418 caracteres"),
        (1418, 12, "12 de 1.418 caracteres"),
        (1, 1, "1 de 1 carácter"),
    ],
)
def test_character_count_with_and_without_selection(n, selection, expected):
    """Check character count text with and without a selection."""
    assert count_text(n, selection) == expected


def test_page_text_only_in_page_mode_and_with_sheets():
    """Check page text is returned only in page mode and when sheets exist."""
    assert page_text({"activo": True, "paginas": 12, "actual": 3}) == "Página 3 de 12"
    assert page_text({"activo": True, "paginas": 1500}) == "Página 1 de 1.500"
    assert page_text({"activo": False, "paginas": 12}) is None
    assert page_text({"activo": True, "paginas": 0}) is None
    assert page_text(None) is None


def test_statistics_table_has_selection_column_only_with_selection():
    """Check the statistics table adds a selection column only when there is a selection."""
    doc = {"caracteres": 1500, "caracteres_con_espacios": 1600, "parrafos": 4, "paginas_400": 4,
           "lineas_400": 75, "paginas_a4": 3}
    sel = {"caracteres": 12, "caracteres_con_espacios": 13, "parrafos": 1, "paginas_400": 1, "lineas_400": 1}
    without_selection = statistics_table(doc, None)
    with_selection = statistics_table(doc, sel)
    assert "Selección" not in without_selection and "Selección" in with_selection
    assert "1.500" in without_selection and "4 (75 líneas)" in without_selection
    assert "— (activa el modo página)" not in without_selection


def test_a4_sheets_without_page_mode_ask_to_enable_it():
    """Check A4 sheets outside page mode prompt to enable it."""
    doc = {"caracteres": 1, "caracteres_con_espacios": 1, "parrafos": 1, "paginas_400": 1, "lineas_400": 1,
           "paginas_a4": None}
    assert "— (activa el modo página)" in statistics_table(doc, None)


def test_count_requests_content_and_sets_selection_count():
    """Check counting fetches the content and sets the count with the selection."""
    m = Setup(statistics_data={"documento": "<div>日本語です</div>", "seleccion": "日本"})
    m.main.count()
    assert m.state.characters == 5
    assert m.view.arguments("set_count") == [("2 de 5 caracteres",)]


def test_count_without_selection_shows_only_the_total():
    """Check counting without a selection shows only the total."""
    m = Setup(statistics_data={"documento": "<div>日</div>", "seleccion": ""})
    m.main.count()
    assert m.view.arguments("set_count") == [("1 carácter",)]


def test_count_on_empty_page_does_not_fail():
    """Check counting on an empty page does not fail."""
    m = Setup(statistics_data=None)
    m.main.count()
    assert m.view.arguments("set_count") == [("0 caracteres",)]


def test_statistics_merges_editor_a4_sheets():
    """Check statistics merge the editor's A4 sheets."""
    m = Setup(statistics_data_with_pages={
        "documento": "<div>日本語</div>", "seleccion": "", "paginas": {"activo": True, "paginas": 2}})
    m.main.show_statistics()
    (table,) = m.view.arguments("show_statistics")[0]
    assert "Páginas A4" in table and "<td style='padding:2px 0 2px 18px' align='right'>2</td>" in table
