"""Tests for the furigana presenters."""
from fake_views import Setup

from furiedit.presenters import WAIT_LIMIT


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
        raise RuntimeError("falta el diccionario")

    m.main._furiganize = broken
    m.main.add_furigana()
    m.jobs.finish("furigana")
    assert m.view.arguments("end_wait") == [(True,)]
    title, error = m.view.arguments("show_error")[0]
    assert title == "No se pudo añadir el furigana" and "falta el diccionario" in str(error)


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


def test_f2_offers_known_readings_and_applies_chosen_one_to_word():
    m = Setup(word_reading={"base": "辛", "lectura": "から"})
    m.view.reading = ("つら", False)
    m.main.edit_reading()
    assert m.view.dialogs == [("lectura", ("Editar lectura", "辛", ["から", "つら"], True))]
    assert m.editor.arguments("set_reading") == [("辛", "つら")]
    assert m.dictionary.saved == []


def test_f2_cancelled_changes_nothing():
    m = Setup(word_reading={"base": "辛", "lectura": "から"})
    m.view.reading = None
    m.main.edit_reading()
    assert "set_reading" not in m.editor.names()


def test_f2_when_remembering_reading_saves_it_to_personal_dictionary():
    m = Setup(word_reading={"base": "辛", "lectura": "から"})
    m.view.reading = ("ツラ", True)
    m.main.edit_reading()
    assert m.dictionary.saved == [{"辛": "つら"}]
    assert m.view.notices() == ["Diccionario personal guardado."]
    assert m.view.arguments("show_notice")[0][1] == 3000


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
    m.view.reading = ("にほん", False)
    m.main.manual_furigana()
    assert m.view.dialogs[0] == ("lectura", ("Furigana manual", "日本", ["から", "つら"], False))
    assert m.editor.arguments("set_selection_reading") == [(" 日本 ", "にほん")]


def test_manual_furigana_with_empty_reading_does_nothing():
    m = Setup(selected_text={"texto": "日本", "multilinea": False})
    m.view.reading = ("", True)
    m.main.manual_furigana()
    assert "set_selection_reading" not in m.editor.names()
    assert m.dictionary.saved == []


def test_remove_furigana_warns_if_nothing_to_remove():
    m = Setup(remove_furigana=False)
    m.main.remove_furigana()
    assert m.view.notices() == ["No hay furigana que quitar aquí."]


def test_remove_furigana_does_not_warn_if_something_removed():
    m = Setup(remove_furigana=True)
    m.main.remove_furigana()
    assert m.view.notices() == []


def test_remember_with_empty_reading_removes_entry():
    m = Setup()
    m.dictionary._entries = {"辛": "つら", "日": "ひ"}
    m.main.remember("辛", "  ")
    assert m.dictionary.saved == [{"日": "ひ"}]


def test_remember_does_not_modify_entries_returned_by_service():
    m = Setup()
    m.dictionary._entries = {"日": "ひ"}
    m.main.remember("辛", "つら")
    assert m.dictionary.entries() == {"日": "ひ", "辛": "つら"}


def test_edit_dictionary_saves_what_dialog_returns():
    m = Setup()
    m.dictionary._entries = {"日": "ひ"}
    m.view.dictionary = {"月": "つき"}
    m.main.edit_dictionary()
    assert m.view.dialogs == [("diccionario", ({"日": "ひ"},))]
    assert m.dictionary.saved == [{"月": "つき"}]


def test_edit_dictionary_cancelled_does_not_save():
    m = Setup()
    m.view.dictionary = None
    m.main.edit_dictionary()
    assert m.dictionary.saved == []


def test_dictionary_save_failure_shows_error_and_does_not_claim_saved():
    m = Setup()
    m.dictionary.fails = True
    m.main.save_dictionary({"日": "ひ"})
    title, error = m.view.arguments("show_error")[0]
    assert title == "No se pudo guardar el diccionario personal" and isinstance(error, OSError)
    assert m.view.notices() == []
