"""Grammar analysis and navigation outline presenters, without Qt."""
from fake_views import Setup

from furiganar.presenters import PANEL_LIMIT

DATA = {"texto": "日本語", "cortes": [3], "version": 7}


def test_loading_editor_applies_colors_mode_and_categories():
    m = Setup(analysis_available=True)
    m.analysis.prepare()
    assert m.editor.arguments("apply_analysis_css") == [("/* css */",)]
    assert m.editor.arguments("analysis_mode") == [("fondo",)]
    assert m.editor.arguments("show_categories") == [(["a", "b"],)]
    assert "disable_analysis" not in m.view.names()


def test_analysis_disabled_when_web_engine_lacks_css_highlights():
    m = Setup(analysis_available=False)
    m.analysis.prepare()
    assert "CSS.highlights" in m.view.arguments("disable_analysis")[0][0]


def test_analyze_requests_text_only_with_editor_loaded_and_panel_enabled():
    for loaded, enabled in [(False, True), (True, False)]:
        m = Setup()
        m.view.loaded, m.view.analysis_on = loaded, enabled
        m.analysis.analyze()
        assert m.editor.calls == []
    m = Setup()
    m.analysis.analyze()
    assert m.editor.names() == ["analysis_data"]


def test_analyze_runs_in_background_and_paints_with_request_version():
    m = Setup(analysis_data=DATA, paint_analysis=True)
    m.analysis.analyze()
    assert list(m.jobs.launched) == ["analisis"]
    assert m.editor.arguments("paint_analysis") == []
    m.jobs.finish("analisis")
    assert m.editor.arguments("paint_analysis") == [(7, [(0, 3, "sustantivo")])]
    assert m.analysis.analysis_count == {"sustantivo": 1}
    assert m.view.arguments("set_analysis_count") == [({"sustantivo": 1},)]


def test_analyze_without_text_launches_nothing():
    m = Setup(analysis_data=None)
    m.analysis.analyze()
    assert m.jobs.launched == {}


def test_typed_while_analyzing_reanalyzes_up_to_three_times():
    m = Setup(analysis_data=DATA, paint_analysis=False)
    for _ in range(3):
        m.analysis.analyze()
        m.jobs.finish("analisis")
        assert [ms for ms, _f in m.scheduler.pending] == [200]
        m.scheduler.run()
        m.jobs.launched.clear()
    m.analysis.analyze()
    m.jobs.finish("analisis")
    assert m.scheduler.pending == []
    assert m.analysis.analysis_count is None


def test_painted_analysis_resets_retries():
    m = Setup(analysis_data=DATA, paint_analysis=False)
    m.analysis.analyze()
    m.jobs.finish("analisis")
    m.editor.responses["paint_analysis"] = True
    m.analysis.analyze()
    m.jobs.finish("analisis")
    assert m.analysis._retries == 0


def test_analysis_failure_is_shown_with_its_title():
    m = Setup(analysis_data=DATA)
    m.analysis._analyze_document = lambda *_a: (_ for _ in ()).throw(RuntimeError("sin MeCab"))
    m.analysis.analyze()
    m.jobs.finish("analisis")
    title, error = m.view.arguments("show_error")[0]
    assert title == "No se pudo analizar el texto" and "sin MeCab" in str(error)


def test_clear_discards_running_analysis_and_clears_editor_and_panel():
    m = Setup(analysis_data=DATA)
    m.analysis.analyze()
    m.analysis.analysis_count = {"x": 1}
    m.analysis.clear()
    assert m.jobs.discarded == ["analisis"] and m.jobs.launched == {}
    assert m.editor.names()[-1] == "clear_analysis"
    assert m.analysis.analysis_count is None
    assert m.view.arguments("set_analysis_count") == [(None,)]


def test_categories_mode_and_endings_are_sent_and_remembered():
    m = Setup()
    m.analysis.categories_changed(["verbo"])
    m.analysis.mode_changed("subrayado")
    m.analysis.endings_changed(False)
    assert m.editor.arguments("show_categories") == [(["verbo"],)]
    assert m.editor.arguments("analysis_mode") == [("subrayado",)]
    assert m.settings.values == {"analisis/visibles": ["verbo"], "analisis/modo": "subrayado",
                                 "analisis/endings": False}


def test_changing_endings_reanalyzes_only_when_analysis_existed():
    m = Setup()
    m.analysis.endings_changed(True)
    assert m.editor.names() == []
    m.analysis.analysis_count = {"x": 1}
    m.analysis.endings_changed(True)
    assert m.editor.names() == ["analysis_data"]


def test_opening_analysis_panel_analyzes_only_without_analysis():
    m = Setup()
    m.analysis.on_analysis_panel_opened(False)
    assert m.editor.names() == []
    m.analysis.on_analysis_panel_opened(True)
    assert m.editor.names() == ["analysis_data"]
    m.analysis.analysis_count = {"x": 1}
    m.analysis.on_analysis_panel_opened(True)
    assert m.editor.names() == ["analysis_data"]


def test_outline_requested_with_editor_loaded_and_passed_to_panel():
    m = Setup(outline=[{"nivel": 1, "texto": "Capítulo 1", "linea": 0}])
    m.view.loaded = False
    m.analysis.update_outline()
    assert m.editor.calls == []
    m.view.loaded = True
    m.analysis.update_outline()
    assert m.view.arguments("set_outline") == [([{"nivel": 1, "texto": "Capítulo 1", "linea": 0}],)]


def test_empty_outline_arrives_as_empty_list():
    m = Setup(outline=None)
    m.analysis.update_outline()
    assert m.view.arguments("set_outline") == [([],)]


def test_opening_navigation_panel_requests_outline():
    m = Setup(outline=[])
    m.analysis.on_navigation_panel_opened(False)
    assert m.editor.names() == []
    m.analysis.on_navigation_panel_opened(True)
    assert m.editor.names() == ["outline"]


def test_go_to_missing_heading_warns_and_rebuilds_outline():
    m = Setup(go_to_heading=False, outline=[])
    m.analysis.go_to_heading(3, "Capítulo 2")
    assert m.editor.arguments("go_to_heading") == [(3, "Capítulo 2")]
    assert m.view.names()[0] == "focus_editor"
    assert m.view.notices() == ["Ese título ya no está en el documento."]
    assert "outline" in m.editor.names()


def test_go_to_existing_heading_does_not_warn():
    m = Setup(go_to_heading=True)
    m.analysis.go_to_heading(3, "Capítulo 2")
    assert m.view.notices() == []


def test_panels_up_to_date_only_with_some_panel_open_to_rebuild():
    m = Setup()
    assert not m.analysis.panels_up_to_date()
    m.view.panel_analysis_open = True
    assert not m.analysis.panels_up_to_date()
    m.analysis.analysis_count = {"x": 1}
    assert m.analysis.panels_up_to_date()
    m.analysis.analysis_count = None
    m.view.navigation_panel_open = True
    assert m.analysis.panels_up_to_date()


def test_update_panels_rebuilds_outline_and_analysis_when_up_to_date():
    m = Setup(outline=[])
    m.view.navigation_panel_open = m.view.panel_analysis_open = True
    m.analysis.analysis_count = {"x": 1}
    m.analysis.update_panels()
    assert m.editor.names() == ["outline", "analysis_data"]


def test_above_limit_panels_are_not_rebuilt_automatically():
    m = Setup()
    m.view.navigation_panel_open = m.view.panel_analysis_open = True
    m.analysis.analysis_count = {"x": 1}
    m.state.characters = PANEL_LIMIT + 1
    m.analysis.update_panels()
    assert m.editor.calls == []
    m.state.characters = PANEL_LIMIT
    m.analysis.update_panels()
    assert m.editor.calls != []
