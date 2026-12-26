"""The presenters' ports and state."""
import ast
import inspect
import subprocess
import sys
from pathlib import Path

import pytest

from furiganar import document
from furiganar.presenters import DocumentState, ports

ROOT = Path(__file__).resolve().parent.parent
PRESENTADORES = ROOT / "src" / "furiganar" / "presenters"
SERVICIOS = ROOT / "src" / "furiganar" / "services"
UI = ROOT / "src" / "furiganar" / "ui"
WINDOW = UI / "main_window.py"
DELEGATES = UI / "delegates.py"
WINDOW_FILES = [WINDOW, DELEGATES, *(UI / f"{m}.py" for m in ("appearance", "help", "message_boxes", "panels",
                                                                  "editor_view"))]


def test_presenters_do_not_import_qt():
    for file in sorted([*PRESENTADORES.glob("*.py"), *SERVICIOS.glob("*.py")]):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module or ""]
            for modulo in modules:
                assert not modulo.startswith(("PySide6", "PyQt", "shiboken")), f"{file.name} importa {modulo}"


def test_importing_presenters_works_even_without_qt_installed():
    code = (
        "import sys\n"
        "for m in ('PySide6', 'PyQt5', 'PyQt6', 'shiboken6'):\n"
        "    sys.modules[m] = None\n"
        "import furiganar.presenters as p\n"
        "assert p.MainPresenter and p.StylePresenter and p.AnalysisPresenter and p.FilePresenter\n"
        "import furiganar.services.recent_files, furiganar.services.autorecovery\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""} | _minimal_env(),
    )
    assert result.returncode == 0, result.stderr


def _minimal_env() -> dict[str, str]:
    import os

    return {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE"}}


def _class_def(file: Path, name: str) -> ast.ClassDef:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    return next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)


def _window_class() -> ast.ClassDef:
    return _class_def(WINDOW, "MainWindow")


def _window_classes() -> list[ast.ClassDef]:
    """Return `MainWindow` and the mixin it inherits its delegation names from."""
    return [_window_class(), _class_def(DELEGATES, "Delegates")]


def _methods(classes: list[ast.ClassDef]) -> dict[str, ast.FunctionDef]:
    return {n.name: n for c in classes for n in c.body if isinstance(n, ast.FunctionDef)}


def _window_methods() -> dict[str, ast.FunctionDef]:
    return _methods(_window_classes())


def _class_attributes() -> set[str]:
    return {
        t.id for c in _window_classes() for n in c.body if isinstance(n, ast.Assign)
        for t in n.targets if isinstance(t, ast.Name)
    }


def test_window_inherits_names_from_delegates():
    assert "Delegates" in [ast.unparse(b) for b in _window_class().bases]


def test_main_window_has_fewer_than_400_lines():
    assert len(WINDOW.read_text(encoding="utf-8").splitlines()) < 400


@pytest.mark.parametrize(
    "view", [ports.MainView, ports.StyleView, ports.AnalysisView, ports.FileView, ports.ImageView, ports.TableView]
)
def test_window_implements_each_view_method_with_the_same_parameters(view):
    methods = _methods([_window_class()])
    for name in (n for n in dir(view) if not n.startswith("_")):
        assert name in methods, f"MainWindow no tiene {name}()"
        esperados = list(inspect.signature(getattr(view, name)).parameters)[1:]
        reales = [a.arg for a in methods[name].args.args[1:]]
        assert reales == esperados, f"{name}: la ventana tiene {reales}, el puerto {esperados}"


NOMBRES_DE_LAS_PRUEBAS_QT = [
    "_set_content", "_change_table", "_count", "_set_count",
    "change_zoom", "show_statistics", "convert_chars", "set_tcy", "apply_format", "clear_format", "set_text_color",
    "set_spacing", "set_paragraph_style", "insert_page_break", "update_style_from_selection", "clear_analysis",
    "set_font_selection", "set_size_selection", "highlight", "go_to_page", "add_furigana", "edit_reading",
    "manual_furigana", "remove_furigana", "analyze_grammar", "update_outline", "go_to_heading",
    "_update_title", "_mark_modified", "_apply_data", "_apply_view",
    "_apply_page", "_apply_zoom", "_apply_marks", "_request_format",
    "_autosave", "_write", "_export_pdf_to", "_open_path", "_import_path", "_recent_items",
    "new", "open", "save", "save_as", "import_text", "export_html", "export_text", "export_pdf", "open_recent",
    "_fill_recent", "_is_window_open", "_pdf_finished", "closeEvent", "_close_now",
]
STATE_ATTRIBUTES = ["path", "dirty", "data", "current_highlight", "current_color", "_characters"]


@pytest.mark.parametrize("name", NOMBRES_DE_LAS_PRUEBAS_QT)
def test_window_keeps_methods_used_by_qt_tests(name):
    assert name in _window_methods()


@pytest.mark.parametrize("name", STATE_ATTRIBUTES)
def test_window_still_exposes_state_with_its_name(name):
    assert name in _class_attributes()


@pytest.mark.parametrize("name", ["zoom", "analysis_count", "recovery_id"])
def test_zoom_and_analysis_count_are_window_properties(name):
    assert name in _window_methods()


def test_translation_panel_implements_its_port():
    from furiganar.presenters.ports import TranslationView

    methods = _methods([_class_def(UI / "translation_panel.py", "TranslationPanel")])
    for name in (n for n in dir(TranslationView) if not n.startswith("_")):
        esperados = list(inspect.signature(getattr(TranslationView, name)).parameters)[1:]
        assert [a.arg for a in methods[name].args.args[1:]] == esperados, name


def test_window_no_longer_opens_or_deletes_files_itself():
    used = {
        f"{n.value.id}.{n.attr}" for file in WINDOW_FILES for n in ast.walk(ast.parse(file.read_text("utf-8")))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
    }
    forbidden = {"document.load", "document.save", "document.import_text", "export.export_html",
                 "export.export_text", "recovery.save", "recovery.delete", "recovery.load",
                 "recovery.pending", "recent_files.add", "recent_files.remove", "recent_files.clean"}
    assert not (used & forbidden), used & forbidden


def test_window_no_longer_builds_js_for_what_presenters_cover():
    text = "\n".join(file.read_text(encoding="utf-8") for file in WINDOW_FILES)
    for fragment in ("formatear(", "pintarAnalisis(", "terminarPedidoFurigana(", "aplicarPendiente(", "olvidarDatos(",
                     "aplicarCSSDatos(", "activarAutoFurigana(", "infoPaginas()", "irAPagina(",
                     "htmlDocumento()", "htmlActual()", "anclarRubies()", "editor.blur()", "editor.focus()"):
        assert fragment not in text, fragment


def test_new_state_is_a_clean_document_with_default_data():
    e = DocumentState()
    assert e.path is None and not e.dirty and e.changes == 0 and e.characters == 0
    assert e.data == document.DEFAULT_DATA
    assert e.current_highlight == e.data["resaltados"][0]["id"]
    assert e.current_color == e.data["colores"][0]["id"]


def test_default_data_is_not_shared_between_states():
    a, b = DocumentState(), DocumentState()
    a.data["furigana"] = 1
    assert b.data["furigana"] == document.DEFAULT_DATA["furigana"]


def test_mark_modified_counts_each_change_and_reports_only_the_first():
    e = DocumentState()
    assert e.mark_modified() is True
    assert e.mark_modified() is False
    assert (e.dirty, e.changes) == (True, 2)
