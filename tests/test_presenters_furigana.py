"""Tests for the furigana presenters."""
from fake_views import Setup

from furiganar.presenters import WAIT_LIMIT


def _request(html="<div>日</div>", version=4):
    return {"html": html, "version": version}


def test_add_furigana_requests_selection_from_editor():
    m = Setup()
    m.main.add_furigana()
    assert m.editor.names() == ["request_furigana_selection"]


def test_add_furigana_without_selection_launches_nothing():
    m = Setup(request_furigana_selection={"html": "", "version": 1})
    m.main.add_furigana()
    assert m.jobs.launched == {}


def test_add_furigana_runs_in_background_and_returns_to_editor_with_version():
    m = Setup(request_furigana_selection=_request(), finish_furigana_request=True)
    m.main.add_furigana()
    assert list(m.jobs.launched) == ["furigana"]
    m.jobs.finish("furigana")
    assert m.editor.arguments("finish_furigana_request") == [(4, "<div><ruby>日<rt>ひ</rt></ruby></div>")]
    assert m.view.notices() == []


def test_add_furigana_without_changes_sends_none_to_avoid_marking_document():
    m = Setup(request_furigana_selection=_request("<div>abc</div>"), finish_furigana_request=True)
    m.main.add_furigana()
    m.jobs.finish("furigana")
    assert m.editor.arguments("finish_furigana_request") == [(4, None)]
    assert m.view.notices() == []


def test_add_furigana_warns_if_text_changed_meanwhile():
    m = Setup(request_furigana_selection=_request(), finish_furigana_request=False)
    m.main.add_furigana()
    m.jobs.finish("furigana")
    assert "vuelve a pulsar Añadir furigana" in m.view.notices()[0]


def test_add_furigana_shows_wait_only_for_long_texts():
    short = Setup(request_furigana_selection=_request("<div>日</div>"), finish_furigana_request=True)
    short.main.add_furigana()
    assert "start_wait" not in short.view.names()
    short.jobs.finish("furigana")
    assert short.view.arguments("end_wait") == [(False,)]

    long = Setup(request_furigana_selection=_request("日" * (WAIT_LIMIT + 1)), finish_furigana_request=True)
    long.main.add_furigana()
    assert long.view.arguments("start_wait") == [("Añadiendo furigana…",)]
    long.jobs.finish("furigana")
    assert long.view.arguments("end_wait") == [(True,)]


def test_add_furigana_that_fails_clears_wait_and_shows_error():
    m = Setup(request_furigana_selection=_request("日" * (WAIT_LIMIT + 1)))

    def broken(_html):
        raise RuntimeError("falló el análisis")

    m.main._furiganize = broken
    m.main.add_furigana()
    m.jobs.finish("furigana")
    assert m.view.arguments("end_wait") == [(True,)]
    title, error = m.view.arguments("show_error")[0]
    assert title == "No se pudo añadir el furigana" and "falló el análisis" in str(error)


def test_opening_another_document_discards_running_furigana_and_clears_wait():
    m = Setup(request_furigana_selection=_request())
    m.main.add_furigana()
    m.main.discard_furigana()
    assert m.jobs.discarded == ["furigana"]
    assert m.view.arguments("end_wait") == [(True,)]


def test_discarding_without_running_furigana_does_not_touch_cursor():
    m = Setup()
    m.main.discard_furigana()
    assert "end_wait" not in m.view.names()


def test_ime_commits_text_and_applies_typed_reading():
    m = Setup(request_pending_text={"texto": "日本", "kana": "にほん"})
    m.main.on_furigana_requested(9)
    assert m.editor.arguments("set_pending_furigana") == [(9, "<ruby>日本<rt>にほん</rt></ruby>")]


def test_ime_without_pending_text_does_nothing():
    m = Setup(request_pending_text=None)
    m.main.on_furigana_requested(9)
    assert "set_pending_furigana" not in m.editor.names()


def test_ime_without_reading_to_apply_does_not_touch_text():
    m = Setup(request_pending_text={"texto": "abc", "kana": ""})
    m.main.on_furigana_requested(9)
    assert "set_pending_furigana" not in m.editor.names()


def test_enabling_furigana_on_write_sends_and_remembers_setting():
    m = Setup()
    m.main.set_furigana_on_type(True)
    assert m.editor.arguments("set_furigana_on_type") == [(True,)]
    assert m.settings.values["furigana/auto"] is True


def test_f2_without_word_with_furigana_warns():
    m = Setup(word_reading=None)
    m.main.edit_reading()
    assert "junto a una palabra con furigana" in m.view.notices()[0]


BOX = {"x": 10, "y": 20, "ancho": 30, "alto": 40}
WORD = {"base": "辛", "lectura": "から", "caja": BOX}


def test_f2_shows_the_list_with_the_current_reading_first():
    m = Setup(word_reading=WORD)
    m.main.edit_reading()
    assert m.view.dialogs == [("lista", (["から", "つら"], "から", BOX))]


def test_the_list_has_six_readings_at_most():
    m = Setup(word_reading=WORD)
    readings = ["から", "あ", "い", "う", "え", "お", "か"]
    m.main._candidate_readings = lambda base, current="": readings
    m.main.edit_reading()
    assert m.view.dialogs[0][1][0] == readings[:6]


def test_choosing_a_reading_applies_it():
    m = Setup(word_reading=WORD)
    m.view.listed_reading = "つら"
    m.main.edit_reading()
    assert [name for name, _args in m.view.dialogs] == ["lista"]
    assert m.editor.arguments("set_reading") == [("辛", "つら")]


def test_choosing_the_current_reading_changes_nothing():
    m = Setup(word_reading=WORD)
    m.view.listed_reading = "から"
    m.main.edit_reading()
    assert "set_reading" not in m.editor.names()


def test_cancelling_the_list_changes_nothing():
    m = Setup(word_reading=WORD)
    m.main.edit_reading()
    assert [name for name, _args in m.view.dialogs] == ["lista"]
    assert "set_reading" not in m.editor.names()


def test_a_typed_reading_is_applied_without_opening_the_dialog():
    m = Setup(word_reading=WORD)
    m.view.listed_reading = "しん"
    m.main.edit_reading()
    assert [name for name, _args in m.view.dialogs] == ["lista"]
    assert m.editor.arguments("set_reading") == [("辛", "しん")]


def test_manual_furigana_without_selection_warns():
    m = Setup(selected_text={"texto": "  ", "multilinea": False})
    m.main.manual_furigana()
    assert "Selecciona primero el texto" in m.view.notices()[0]


def test_manual_furigana_with_multiple_lines_warns():
    m = Setup(selected_text={"texto": "日\n本", "multilinea": True})
    m.main.manual_furigana()
    assert "una sola línea" in m.view.notices()[0]


def test_manual_furigana_applies_reading_to_selection_without_trimming_text():
    m = Setup(selected_text={"texto": " 日本 ", "multilinea": False})
    m.view.reading = "にほん"
    m.main.manual_furigana()
    assert m.view.dialogs[0] == ("lectura", ("Furigana manual", "日本", ["から", "つら"]))
    assert m.editor.arguments("set_selection_reading") == [(" 日本 ", "にほん")]


def test_manual_furigana_with_empty_reading_does_nothing():
    m = Setup(selected_text={"texto": "日本", "multilinea": False})
    m.view.reading = ""
    m.main.manual_furigana()
    assert "set_selection_reading" not in m.editor.names()


def test_remove_furigana_warns_if_nothing_to_remove():
    m = Setup(remove_furigana=False)
    m.main.remove_furigana()
    assert m.view.notices() == ["No hay furigana que quitar aquí."]


def test_remove_furigana_does_not_warn_if_something_removed():
    m = Setup(remove_furigana=True)
    m.main.remove_furigana()
    assert m.view.notices() == []
