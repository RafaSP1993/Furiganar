"""`FilePresenter`: New, Open, Open recent, Save, Import, Export, unsaved changes, and auto-recovery, without Qt. Files are real (in `tmp_path`); the view, the editor, the settings, and the locks are fakes (`fake_views.py`)."""
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar import document, recovery
from furiganar.presenters import document_filter, text_filter
from furiganar.services.recent_files import SETTINGS_KEY

HTML = "<div>日本<b>語</b></div>"


@pytest.fixture
def m(tmp_path):
    setup = Setup(document_html=HTML, current_html=HTML, set_content=None, remove_focus=None)
    return setup.with_file(tmp_path / "copias")


def copy_path(m) -> Path:
    return m.copies.folder / f"{m.copies.ident}.html"


def impossible_path(tmp_path) -> Path:
    """Return a path that cannot be written because its folder is a file."""
    path = tmp_path / "soy_un_archivo"
    path.write_text("x")
    return path / "doc.html"


def make_changes(m):
    m.main.mark_modified()
    assert m.state.dirty


def test_set_content_leaves_document_clean_with_its_data_and_name(m, tmp_path):
    make_changes(m)
    data = document.normalize({"furigana": 55})
    m.file.set_content("<div>x</div>", tmp_path / "a.html", data)
    assert m.editor.arguments("set_content") == [("<div>x</div>",)]
    assert m.state.path == tmp_path / "a.html" and not m.state.dirty
    assert m.state.data == data and m.state.data is not data
    assert m.view.arguments("set_title")[-1] == ("a.html - Furiganar", "Guardado")


def test_set_content_without_data_uses_defaults(m):
    m.state.data = document.normalize({"furigana": 60})
    m.file.set_content("", None, None)
    assert m.state.data == document.DEFAULT_DATA


def test_opening_another_document_discards_analysis_and_running_furigana(m):
    m.jobs.launched["furigana"] = (lambda: "", lambda _r: None, lambda _e: None)
    m.jobs.launched["analisis"] = (lambda: "", lambda _r: None, lambda _e: None)
    m.file.set_content("<div>x</div>", None)
    assert {"analisis", "furigana"} <= set(m.jobs.discarded)
    assert not m.jobs.launched
    names = m.editor.names()
    assert names.index("apply_data_css") < names.index("clear_analysis") < names.index("set_content")


def test_with_content_set_it_is_counted_and_open_panel_comes_out_analyzed(m):
    m.view.panel_analysis_open = True
    m.view.navigation_panel_open = True
    m.file.set_content("<div>x</div>", None)
    assert {"statistics_data", "analysis_data", "outline"} <= set(m.editor.names())


def test_set_content_deletes_previous_document_copy(m):
    make_changes(m)
    m.file.autosave()
    assert copy_path(m).exists()
    m.file.set_content("", None)
    assert not copy_path(m).exists() and m.state.copy_changes == m.state.changes


def test_without_changes_it_does_not_ask(m):
    done = []
    m.file.confirm_discard(lambda: done.append(1))
    assert done == [1] and not m.view.dialogs


@pytest.mark.parametrize(("response", "continues"), [(None, False), ("descartar", True)])
def test_with_changes_cancel_does_nothing_and_discard_continues(m, response, continues):
    make_changes(m)
    m.view.save_changes = response
    done = []
    m.file.confirm_discard(lambda: done.append(1))
    assert m.view.dialogs == [("cambios", ())]
    assert done == ([1] if continues else []) and m.state.dirty


def test_with_changes_save_saves_and_then_continues(m, tmp_path):
    make_changes(m)
    m.state.path = tmp_path / "doc.html"
    m.view.save_changes = "guardar"
    done = []
    m.file.confirm_discard(lambda: done.append(not m.state.dirty))
    assert done == [True]
    assert document.load(str(tmp_path / "doc.html"))[0] == HTML


def test_if_save_fails_it_neither_continues_nor_counts_as_saved(m, tmp_path):
    make_changes(m)
    m.state.path = impossible_path(tmp_path)
    m.view.save_changes = "guardar"
    done = []
    m.file.confirm_discard(lambda: done.append(1))
    assert done == [] and m.state.dirty
    assert m.view.arguments("show_error")[0][0] == "No se pudo guardar el archivo"


def test_if_save_as_is_cancelled_it_does_not_continue(m):
    make_changes(m)
    m.view.save_changes = "guardar"
    done = []
    m.file.confirm_discard(lambda: done.append(1))
    assert done == [] and m.state.dirty and ("guardar", ("Guardar como", "", document_filter())) in m.view.dialogs


def test_closing_cleanly_deletes_copy_and_releases_lock(m):
    make_changes(m)
    m.file.autosave()
    m.file.on_close()
    assert not copy_path(m).exists()
    assert m.locks.events[-1] == ("soltar", str(m.copies.folder / "estaventana.lock"))


def test_new_sets_empty_document_without_name(m, tmp_path):
    m.state.path = tmp_path / "a.html"
    m.file.new()
    assert m.editor.arguments("set_content") == [("",)] and m.state.path is None


def test_new_with_changes_and_cancel_leaves_document_untouched(m):
    make_changes(m)
    m.file.new()
    assert "set_content" not in m.editor.names()


def test_open_reads_file_and_puts_it_first_in_recent(m, tmp_path):
    path = tmp_path / "doc.html"
    data = document.normalize({"furigana": 45})
    document.save(str(path), "<div>abierto</div>", data)
    m.settings.values[SETTINGS_KEY] = [str(tmp_path / "otro.html")]
    m.view.open_path = str(path)
    m.file.open()
    assert m.view.dialogs == [("abrir", ("Abrir", document_filter()))]
    assert m.editor.arguments("set_content") == [("<div>abierto</div>",)]
    assert m.state.path == path and m.state.data["furigana"] == 45
    assert m.file.recent_items() == [str(path), str(tmp_path / "otro.html")]


def test_open_and_cancel_does_nothing(m):
    m.file.open()
    assert "set_content" not in m.editor.names()


def test_unreadable_file_warns_and_leaves_document_as_it_was(m, tmp_path):
    assert m.file.open_path(tmp_path / "no_existe.html") is False
    assert m.view.arguments("show_error")[0][0] == "No se pudo abrir el archivo"
    assert "set_content" not in m.editor.names() and m.file.recent_items() == []


def test_open_recent_that_no_longer_exists_removes_it_from_list_with_a_warning(m, tmp_path):
    missing, other = str(tmp_path / "perdido.html"), str(tmp_path / "otro.html")
    m.settings.values[SETTINGS_KEY] = [missing, other]
    m.file.open_recent(missing)
    assert m.file.recent_items() == [other]
    title, text = m.view.arguments("show_warning")[0]
    assert title == "No se encuentra el archivo" and text.startswith(missing) and "No existe" in text
    assert "set_content" not in m.editor.names()


def test_open_recent_that_exists_opens_it(m, tmp_path):
    path = tmp_path / "doc.html"
    document.save(str(path), "<div>r</div>")
    m.file.open_recent(str(path))
    assert m.state.path == path and m.file.recent_items() == [str(path)]


def test_open_recent_with_changes_asks_first(m, tmp_path):
    path = tmp_path / "doc.html"
    document.save(str(path), "<div>r</div>")
    make_changes(m)
    m.file.open_recent(str(path))
    assert m.view.dialogs == [("cambios", ())] and m.state.path is None


def test_importing_text_is_a_new_unsaved_document_not_added_to_recent(m, tmp_path):
    text_file = tmp_path / "notas.txt"
    text_file.write_bytes("一行目\n二行目\n".encode("cp932"))
    m.view.open_path = str(text_file)
    m.file.import_text()
    assert m.view.dialogs == [("abrir", ("Importar texto", text_filter()))]
    assert m.editor.arguments("set_content") == [("<div>一行目</div><div>二行目</div>",)]
    assert m.state.path is None and m.state.dirty and m.file.recent_items() == []
    notice = [a for n, a in m.view.events if n == "show_notice"][-1]
    assert "notas.txt" in notice[0] and "Shift-JIS" in notice[0] and notice[1] == 10000


def test_importing_missing_file_warns(m, tmp_path):
    m.file.import_path(tmp_path / "no.txt")
    assert m.view.arguments("show_error")[0][0] == "No se pudo importar el archivo"
    assert "set_content" not in m.editor.names()


def test_save_as_without_extension_adds_html_and_leaves_document_saved(m, tmp_path):
    make_changes(m)
    m.file.autosave()
    m.view.save_path = str(tmp_path / "nuevo")
    done = []
    m.file.save(lambda: done.append(1))
    path = tmp_path / "nuevo.html"
    saved_html, data = document.load(str(path))
    assert saved_html == HTML and data == m.state.data
    assert m.state.path == path and not m.state.dirty and done == [1]
    assert not copy_path(m).exists()
    assert m.file.recent_items() == [str(path)]
    assert m.view.arguments("set_title")[-1] == ("nuevo.html - Furiganar", "Guardado")


def test_save_with_name_does_not_ask_where(m, tmp_path):
    m.state.path = tmp_path / "doc.html"
    m.file.save()
    assert m.view.dialogs == [] and (tmp_path / "doc.html").exists()


def test_save_asks_editor_for_clean_document(m, tmp_path):
    m.file.write(tmp_path / "doc.html", None)
    assert "document_html" in m.editor.names() and "current_html" not in m.editor.names()


def test_if_saving_fails_it_warns_and_copy_stays(m, tmp_path):
    make_changes(m)
    m.file.autosave()
    m.file.write(impossible_path(tmp_path), None)
    assert m.state.dirty and m.state.path is None and copy_path(m).exists()


@pytest.mark.parametrize(("metodo", "titulo", "sufijo"), [
    ("export_html", "Exportar a HTML", ".html"),
    ("export_text", "Exportar a texto plano", ".txt"),
])
def test_export_proposes_document_name_and_does_not_change_it(m, tmp_path, metodo, titulo, sufijo):
    m.state.path = tmp_path / "doc.html"
    make_changes(m)
    m.view.save_path = str(tmp_path / "salida")
    getattr(m.file, metodo)()
    proposal = m.view.dialogs[0][1]
    assert proposal[0] == titulo and proposal[1] == str(tmp_path / f"doc{sufijo}")
    path = tmp_path / f"salida{sufijo}"
    assert path.exists() and m.view.notices()[-1] == f"Exportado: {path}"
    assert m.state.path == tmp_path / "doc.html" and m.state.dirty


def test_export_without_name_proposes_document(m):
    m.file.export_html()
    assert m.view.dialogs[0][1][1] == "documento.html" and "document_html" not in m.editor.names()


def test_export_text_strips_readings(m, tmp_path):
    m.editor.responses["document_html"] = "<div><ruby>日<rt>ひ</rt></ruby>本</div>"
    m.view.save_path = str(tmp_path / "t.txt")
    m.file.export_text()
    assert (tmp_path / "t.txt").read_text(encoding="utf-8").strip() == "日本"


def test_if_export_fails_it_warns(m, tmp_path):
    m.view.save_path = str(impossible_path(tmp_path))
    m.file.export_html()
    assert m.view.arguments("show_error")[0][0] == "No se pudo exportar"


def test_pdf_comes_out_light_at_100_and_without_cursor(m, tmp_path):
    m.view.save_path = str(tmp_path / "libro")
    m.file.export_pdf()
    assert m.view.names()[-3:] == ["show_notice", "prepare_pdf", "print_pdf"]
    assert m.view.notices()[-1] == "Generando PDF…"
    assert m.editor.names()[-1] == "remove_focus"
    assert m.view.arguments("print_pdf") == [(str(tmp_path / "libro.pdf"),)]


def test_when_pdf_finishes_theme_zoom_and_focus_return(m):
    m.file.pdf_finished("a.pdf", True)
    assert "restore_after_pdf" in m.view.names() and m.editor.names() == ["focus"]
    assert m.view.notices() == ["Exportado: a.pdf"]
    m.file.pdf_finished("b.pdf", False)
    assert m.view.arguments("show_warning") == [("No se pudo exportar", "No se pudo crear b.pdf")]


def test_without_changes_or_without_editor_no_copy_is_left(m):
    m.file.autosave()
    assert not copy_path(m).exists()
    make_changes(m)
    m.view.loaded = False
    m.file.autosave()
    assert not copy_path(m).exists()


def test_with_changes_a_copy_is_left_with_content_as_it_is(m, tmp_path):
    make_changes(m)
    m.state.path = tmp_path / "doc.html"
    m.file.autosave()
    assert "current_html" in m.editor.names() and "document_html" not in m.editor.names()
    assert document.load(str(copy_path(m)))[0] == HTML
    assert recovery.pending(m.copies.folder, lambda _i: False)[0]["ruta"] == str(tmp_path / "doc.html")
    assert m.state.copy_changes == m.state.changes


def test_without_new_changes_there_is_no_write_again(m):
    make_changes(m)
    m.file.autosave()
    m.editor.calls.clear()
    m.file.autosave()
    assert m.editor.names() == []


def test_copy_that_arrives_late_counts_changes_from_when_it_was_requested(m):
    make_changes(m)
    del m.editor.responses["current_html"]
    m.file.autosave()
    m.main.mark_modified()
    m.editor.answer("current_html", HTML)
    assert m.state.copy_changes == m.state.changes - 1


def test_if_copy_cannot_be_written_it_retries_later(m, monkeypatch):
    make_changes(m)

    def fail(*_a):
        raise OSError("disco lleno")

    monkeypatch.setattr(m.copies, "save", fail)
    m.file.autosave()
    assert m.state.copy_changes != m.state.changes


def test_recovery_is_offered_only_once_and_outside_loading(m):
    m.file.on_editor_loaded()
    m.file.on_editor_loaded()
    assert [ms for ms, _f in m.scheduler.pending] == [0]


def leave_copy(m, ident, path=None, html="<div>perdido</div>", data=None):
    recovery.save(m.copies.folder, ident, html, data, path)


def test_recover_sets_unsaved_copy_with_original_name(m, tmp_path):
    leave_copy(m, "rota", str(tmp_path / "perdido.html"), data=document.normalize({"furigana": 55}))
    m.view.recoveries = ["recuperar"]
    m.file.offer_recovery()
    name, date = m.view.dialogs[0][1]
    assert name == "perdido.html" and " a las " in date
    assert m.editor.arguments("set_content") == [("<div>perdido</div>",)]
    assert m.state.path == tmp_path / "perdido.html" and m.state.dirty and m.state.data["furigana"] == 55
    assert not (tmp_path / "perdido.html").exists()
    assert not (m.copies.folder / "rota.html").exists() and copy_path(m).exists()
    assert m.state.copy_changes == m.state.changes
    assert m.view.events[-1] == ("show_notice", ("Documento recuperado: guárdalo para no perder los cambios.",
                                                     10000))


def test_discard_deletes_it_and_moves_to_the_next(m):
    leave_copy(m, "una")
    leave_copy(m, "dos")
    m.view.recoveries = ["descartar", None]
    m.file.offer_recovery()
    assert [d[1][0] for d in m.view.dialogs] == ["Sin título", "Sin título"]
    assert len(list(m.copies.folder.glob("*.html"))) == 1
    assert "set_content" not in m.editor.names()


def test_not_now_leaves_it_for_next_time(m):
    leave_copy(m, "una")
    m.file.offer_recovery()
    assert (m.copies.folder / "una.html").exists() and len(m.view.dialogs) == 1


def test_copy_from_a_window_still_open_is_not_offered(tmp_path):
    folder = tmp_path / "copias"
    m = Setup().with_file(folder, busy={str(folder / "abierta.lock")})
    recovery.save(folder, "abierta", "<div>a</div>", None, None)
    recovery.save(folder, "estaventana", "<div>mia</div>", None, None)
    m.file.offer_recovery()
    assert m.view.dialogs == []


def test_a_copy_that_cannot_be_read_warns(m, tmp_path):
    m.file.recover({"id": "no_esta", "ruta": "", "fecha": 0})
    assert m.view.arguments("show_error")[0][0] == "No se pudo recuperar la copia"
    assert "set_content" not in m.editor.names()
