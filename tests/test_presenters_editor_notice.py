"""Tests for the editor notices and their effect on `MainPresenter`."""
from fake_views import Setup


def test_furigana_notice_requests_pending_text_with_its_id():
    m = Setup()
    m.main.on_furigana_requested(3)
    assert m.editor.arguments("request_pending_text") == [(3,)]


def test_read_notice_opens_reading_edit_outside_the_signal():
    m = Setup()
    m.main.on_read_requested()
    assert m.editor.names() == []
    assert [ms for ms, _f in m.scheduler.pending] == [0]
    m.scheduler.run()
    assert m.editor.names() == ["word_reading"]


def test_selection_notice_refreshes_format_count_and_page():
    m = Setup()
    m.main.on_selection_moved()
    assert m.editor.names() == ["format_state"]
    assert m.view.names() == ["restart_count", "set_page"]


def test_marks_notice_toggles_format_marks():
    m = Setup()
    m.main.on_marks_requested()
    assert m.view.names() == ["toggle_marks"]


def test_change_notice_marks_document_dirty_once_and_restarts_count():
    m = Setup()
    m.main.on_document_changed()
    m.main.on_document_changed()
    assert m.state.dirty is True
    assert m.state.changes == 2
    assert m.view.names().count("set_title") == 1
    assert m.view.names().count("restart_count") == 2
    assert m.view.arguments("set_title") == [("Sin título* - Furiganar", "Sin guardar")]


def test_change_notice_restarts_panels_only_if_some_is_up_to_date():
    m = Setup()
    m.main.on_document_changed()
    assert "restart_panels" not in m.view.names()
    m.view.navigation_panel_open = True
    m.main.on_document_changed()
    assert "restart_panels" in m.view.names()
