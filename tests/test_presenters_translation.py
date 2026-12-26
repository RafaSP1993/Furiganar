"""The translation presenter with a fake editor, panel and background jobs."""

import pytest
from fake_views import Setup

from furiganar.presenters.translation import JOB
from furiganar.texts import t
from furiganar.translation import MissingModelError


@pytest.fixture
def setup():
    return Setup(texts_to_translate=["一", "二", "三"])


def finish_all(setup):
    while JOB in setup.jobs.launched:
        setup.jobs.finish(JOB)


def test_keeps_one_translated_paragraph_per_source_paragraph(setup):
    setup.translation.translate("es")
    assert (setup.panel.language, setup.panel.total, setup.panel.translating) == ("es", 3, True)
    setup.jobs.finish(JOB)
    assert setup.panel.paragraphs == ["es:一"]
    finish_all(setup)
    assert setup.panel.paragraphs == ["es:一", "es:二", "es:三"]
    assert not setup.panel.translating


def test_new_request_cancels_previous_translation(setup):
    setup.translation.translate("es")
    setup.jobs.finish(JOB)
    setup.translation.translate("en")
    assert JOB in setup.jobs.discarded
    finish_all(setup)
    assert (setup.panel.language, setup.panel.paragraphs) == ("en", ["en:一", "en:二", "en:三"])


def test_only_the_last_of_two_requests_waiting_for_the_editor_starts():
    setup = Setup()
    setup.translation.translate("es")
    first = setup.editor.pending.pop("texts_to_translate")
    setup.translation.translate("en")
    first(["一"])
    assert setup.panel.language is None
    setup.editor.answer("texts_to_translate", ["一"])
    assert setup.panel.language == "en"


def test_cancel_keeps_the_translated_paragraphs_and_starts_no_more(setup):
    setup.translation.translate("es")
    setup.jobs.finish(JOB)
    setup.translation.cancel()
    assert JOB not in setup.jobs.launched
    assert setup.panel.paragraphs == ["es:一"] and not setup.panel.translating


def test_document_change_marks_translation_outdated(setup):
    setup.translation.on_document_changed()
    assert not setup.panel.outdated
    setup.translation.translate("es")
    setup.translation.on_document_changed()
    assert setup.panel.outdated
    finish_all(setup)
    assert setup.panel.outdated and len(setup.panel.paragraphs) == 3
    setup.translation.translate("es")
    assert not setup.panel.outdated


def test_translating_does_not_mark_document_modified(setup):
    setup.translation.translate("es")
    finish_all(setup)
    setup.translation.copy()
    assert not setup.state.dirty and setup.state.changes == 0
    assert setup.editor.names() == ["texts_to_translate"]


def test_loading_another_document_clears_the_panel(setup, tmp_path):
    setup.with_file(tmp_path)
    setup.translation.translate("es")
    setup.jobs.finish(JOB)
    setup.file.set_content("<div>別</div>", None)
    assert JOB not in setup.jobs.launched
    assert setup.panel.language is None and setup.panel.paragraphs == [] and not setup.panel.translating
    setup.translation.on_document_changed()
    assert not setup.panel.outdated


def test_loading_another_document_ignores_the_text_of_the_previous_one(tmp_path):
    setup = Setup().with_file(tmp_path)
    setup.translation.translate("es")
    setup.file.set_content("", None)
    setup.editor.answer("texts_to_translate", ["一"])
    assert setup.panel.language is None


def test_nothing_to_translate_shows_a_notice_and_keeps_the_panel():
    setup = Setup(texts_to_translate=[])
    setup.translation.translate("es")
    assert setup.view.notices() == [t("aviso.nada_que_traducir")]
    assert setup.panel.language is None


def test_missing_model_shows_error_and_app_keeps_working(setup):
    def translate(language, text):
        if language == "es":
            raise MissingModelError(language)
        return text

    setup.translation._translate = translate
    setup.translation.translate("es")
    setup.jobs.finish(JOB)
    assert setup.view.arguments("show_error") == [(t("error.traducir"), t("error.falta_modelo"))]
    assert not setup.panel.translating and JOB not in setup.jobs.launched
    setup.translation.translate("en")
    finish_all(setup)
    assert setup.panel.paragraphs == ["一", "二", "三"]


def test_a_failure_while_translating_stops_and_keeps_what_was_translated(setup):
    def translate(language, text):
        if text == "二":
            raise RuntimeError("model")
        return text

    setup.translation._translate = translate
    setup.translation.translate("es")
    finish_all(setup)
    assert setup.panel.paragraphs == ["一"] and not setup.panel.translating
    assert setup.view.arguments("show_error") == [(t("error.traducir"), t("error.traducir_detalle"))]


def test_copy_gives_plain_text_with_one_line_per_paragraph(setup):
    setup.translation.copy()
    assert setup.panel.copied is None
    setup.translation.translate("es")
    finish_all(setup)
    setup.translation.copy()
    assert setup.panel.copied == "es:一\nes:二\nes:三"
    assert setup.view.notices() == [t("aviso.traduccion_copiada")]
