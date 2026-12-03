"""View (vertical, page mode, zoom, marks) and page decisions, without Qt."""
import pytest
from fake_views import Setup

from furiedit.presenters import ZOOM_MAX, ZOOM_MIN, ZOOM_STEP


def test_vertical_is_sent_to_editor_remembered_and_disables_page_mode():
    m = Setup()
    m.view.vertical = True
    m.main.apply_view()
    assert m.editor.arguments("apply_vertical") == [(True,)]
    assert m.settings.values["vista/vertical"] is True
    assert m.view.arguments("allow_page_mode") == [(False,)]


def test_vertical_with_page_mode_checked_warns_about_continuous_view():
    m = Setup()
    m.view.vertical, m.view.page_marked = True, True
    m.main.apply_view()
    assert any("solo está en horizontal" in a for a in m.view.notices())


def test_vertical_before_editor_load_does_not_warn():
    m = Setup()
    m.view.vertical, m.view.page_marked, m.view.loaded = True, True, False
    m.main.apply_view()
    assert m.view.notices() == []


def test_horizontal_without_page_mode_zoom_is_handled_by_qt():
    m = Setup()
    m.main.change_zoom(+1)
    assert m.main.zoom == pytest.approx(1 + ZOOM_STEP)
    assert m.view.arguments("set_qt_zoom")[-1] == (pytest.approx(1.1),)
    assert m.editor.arguments("set_view_zoom")[-1] == (1,)
    assert m.settings.values["vista/zoom"] == pytest.approx(1.1)
    assert m.view.notices()[-1] == "Zoom: 110 %"


def test_page_mode_zoom_is_handled_by_editor_and_qt_stays_at_one():
    m = Setup()
    m.view.page_marked = True
    m.main.change_zoom(+1)
    assert m.view.arguments("set_qt_zoom")[-1] == (1.0,)
    assert m.editor.arguments("set_view_zoom")[-1] == (pytest.approx(1.1),)


def test_zoom_has_limits_and_zero_returns_to_one_hundred_percent():
    m = Setup()
    for _ in range(100):
        m.main.change_zoom(+1)
    assert m.main.zoom == ZOOM_MAX
    for _ in range(100):
        m.main.change_zoom(-1)
    assert m.main.zoom == ZOOM_MIN
    m.main.change_zoom(0)
    assert m.main.zoom == 1.0
    assert m.view.notices()[-1] == "Zoom: 100 %"


def test_initial_zoom_comes_from_saved_setting():
    from furiedit.presenters import MainPresenter

    m = Setup()
    p = MainPresenter(m.editor, m.view, m.state, m.settings, m.jobs, m.dictionary, m.scheduler, zoom=1.5)
    p.apply_zoom()
    assert m.view.arguments("set_qt_zoom") == [(1.5,)]


def test_page_mode_is_sent_to_editor_and_remembered():
    m = Setup()
    m.view.page_marked = True
    m.main.apply_page()
    assert m.editor.arguments("page_mode") == [(True,)]
    assert m.settings.values["vista/pagina"] is True


def test_format_marks_are_sent_and_remembered():
    m = Setup()
    m.main.apply_marks(True)
    assert m.editor.arguments("show_marks") == [(True,)]
    assert m.settings.values["vista/marcas"] is True


def test_page_x_of_y_hidden_outside_page_mode_without_asking_editor():
    m = Setup()
    m.main.update_page()
    assert m.view.arguments("set_page") == [(None,)]
    assert m.editor.names() == []


def test_page_x_of_y_requested_from_editor_in_page_mode():
    m = Setup(page_info={"activo": True, "paginas": 5, "actual": 2})
    m.view.page_marked = True
    m.main.update_page()
    assert m.view.arguments("set_page") == [("Página 2 de 5",)]


def test_go_to_page_in_vertical_warns_and_does_nothing_else():
    m = Setup()
    m.view.vertical = True
    m.main.go_to_page()
    assert "Ctrl+Alt+V" in m.view.notices()[0]
    assert m.editor.calls == []


def test_go_to_page_enables_page_mode_asks_and_sends_to_editor():
    m = Setup(page_info={"activo": True, "paginas": 9, "actual": 2}, go_to_page=True)
    m.view.page = 4
    m.main.go_to_page()
    assert "enable_page_mode" in m.view.names()
    assert m.view.arguments("ask_page") == [(9, 2)]
    assert m.editor.arguments("go_to_page") == [(4,)]


def test_cancelled_go_to_page_does_not_move_cursor():
    m = Setup(page_info={"activo": True, "paginas": 9, "actual": 2})
    m.view.page = None
    m.main.go_to_page()
    assert "go_to_page" not in m.editor.names()


def test_go_to_page_without_pages_does_not_ask():
    m = Setup(page_info={"activo": True, "paginas": 0})
    m.main.go_to_page()
    assert "ask_page" not in m.view.names()


def test_go_to_page_with_ime_running_asks_to_finish_word():
    m = Setup(page_info={"activo": True, "paginas": 3, "actual": 1}, go_to_page=False)
    m.view.page = 2
    m.main.go_to_page()
    assert "IME" in m.view.notices()[0]


def test_editor_load_receives_search_tables_and_fixed_page():
    m = Setup()
    m.main.prepare_editor()
    assert m.editor.names() == ["search_tables", "configure_page"]
