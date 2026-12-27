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
    setup.translation.translate()
    assert (setup.panel.total, setup.panel.translating) == (3, True)
    setup.jobs.finish(JOB)
    assert setup.panel.paragraphs == ["en:一"]
    finish_all(setup)
    assert setup.panel.paragraphs == ["en:一", "en:二", "en:三"]
    assert not setup.panel.translating


def test_new_request_cancels_previous_translation(setup):
    setup.translation.translate()
    setup.jobs.finish(JOB)
    setup.translation.translate()
    assert JOB in setup.jobs.discarded
    finish_all(setup)
    assert setup.panel.paragraphs == ["en:一", "en:二", "en:三"]


def test_only_the_last_of_two_requests_waiting_for_the_editor_starts():
    setup = Setup()
    setup.translation.translate()
    first = setup.editor.pending.pop("texts_to_translate")
    setup.translation.translate()
    first(["一", "二"])
    assert setup.panel.total == 0
    setup.editor.answer("texts_to_translate", ["一"])
    assert setup.panel.total == 1


def test_cancel_keeps_the_translated_paragraphs_and_starts_no_more(setup):
    setup.translation.translate()
    setup.jobs.finish(JOB)
    setup.translation.cancel()
    assert JOB not in setup.jobs.launched
    assert setup.panel.paragraphs == ["en:一"] and not setup.panel.translating


def test_document_change_marks_translation_outdated(setup):
    setup.translation.on_document_changed()
    assert not setup.panel.outdated
    setup.translation.translate()
    setup.translation.on_document_changed()
    assert setup.panel.outdated
    finish_all(setup)
    assert setup.panel.outdated and len(setup.panel.paragraphs) == 3
    setup.translation.translate()
    assert not setup.panel.outdated


def test_translating_does_not_mark_document_modified(setup):
    setup.translation.translate()
    finish_all(setup)
    setup.translation.copy()
    assert not setup.state.dirty and setup.state.changes == 0
    assert setup.editor.names() == ["texts_to_translate"]


def test_loading_another_document_clears_the_panel(setup, tmp_path):
    setup.with_file(tmp_path)
    setup.translation.translate()
    setup.jobs.finish(JOB)
    setup.file.set_content("<div>別</div>", None)
    assert JOB not in setup.jobs.launched
    assert setup.panel.total == 0 and setup.panel.paragraphs == [] and not setup.panel.translating
    setup.translation.on_document_changed()
    assert not setup.panel.outdated


def test_loading_another_document_ignores_the_text_of_the_previous_one(tmp_path):
    setup = Setup().with_file(tmp_path)
    setup.translation.translate()
    setup.file.set_content("", None)
    setup.editor.answer("texts_to_translate", ["一"])
    assert setup.panel.total == 0


def test_nothing_to_translate_shows_a_notice_and_keeps_the_panel():
    setup = Setup(texts_to_translate=[])
    setup.translation.translate()
    assert setup.view.notices() == [t("aviso.nada_que_traducir")]
    assert setup.panel.total == 0


def test_missing_model_shows_error_and_app_keeps_working(setup):
    def missing(_text):
        raise MissingModelError

    works, setup.translation._translate = setup.translation._translate, missing
    setup.translation.translate()
    setup.jobs.finish(JOB)
    assert setup.view.arguments("show_error") == [(t("error.traducir"), t("error.falta_modelo"))]
    assert not setup.panel.translating and JOB not in setup.jobs.launched
    setup.translation._translate = works
    setup.translation.translate()
    finish_all(setup)
    assert setup.panel.paragraphs == ["en:一", "en:二", "en:三"]


def test_a_failure_while_translating_stops_and_keeps_what_was_translated(setup):
    def translate(text):
        if text == "二":
            raise RuntimeError("model")
        return text

    setup.translation._translate = translate
    setup.translation.translate()
    finish_all(setup)
    assert setup.panel.paragraphs == ["一"] and not setup.panel.translating
    assert setup.view.arguments("show_error") == [(t("error.traducir"), t("error.traducir_detalle"))]


def test_copy_gives_plain_text_with_one_line_per_paragraph(setup):
    setup.translation.copy()
    assert setup.panel.copied is None
    setup.translation.translate()
    finish_all(setup)
    setup.translation.copy()
    assert setup.panel.copied == "en:一\nen:二\nen:三"
    assert setup.view.notices() == [t("aviso.traduccion_copiada")]
