"""The bridge to the editor, without Qt."""
import re
from pathlib import Path

import pytest
from fake_views import EDITOR_METHODS
from pydantic import ValidationError

from furiganar.render import ruby_html
from furiganar.schemas import EDITOR_COMMANDS, EditorCall, EditorResponse
from furiganar.ui.adapters import EditorAdapter

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "src" / "furiganar"
FRONTEND = ROOT / "frontend" / "src"
PUENTE_TS = FRONTEND / "puente.ts"
MAIN_TS = FRONTEND / "main.ts"


class FakeBridge:
    """Record calls (function, arguments, whether a reply is expected) and answer with `respuesta`."""

    def __init__(self):
        self.calls = []
        self.response = None

    def call(self, function, args, response):
        self.calls.append((function, list(args), response is not None))
        if response is not None:
            response(self.response)


@pytest.fixture
def bridge():
    return FakeBridge()


@pytest.fixture
def editor(bridge):
    return EditorAdapter(bridge.call)


def nada(_value):
    pass


CASOS = [
    ("set_furigana_on_type", (True,), "activarAutoFurigana", [True], False),
    ("set_furigana_on_type", (False,), "activarAutoFurigana", [False], False),
    ("request_furigana_selection", (), "pedirSeleccionFurigana", [], True),
    ("finish_furigana_request", (4, None), "terminarPedidoFurigana", [4, None], True),
    ("finish_furigana_request", (4, "<b>日</b>"), "terminarPedidoFurigana", [4, "<b>日</b>"], True),
    ("request_pending_text", (3,), "textoPendiente", [3], True),
    ("set_pending_furigana", (9, "<ruby>日<rt>ひ</rt></ruby>"), "aplicarPendiente",
     [9, "<ruby>日<rt>ひ</rt></ruby>"], False),
    ("word_reading", (), "infoRuby", [], True),
    ("set_reading", ("辛", "つら"), "reemplazarRuby", [ruby_html("辛", "つら")], False),
    ("selected_text", (), "textoSeleccion", [], True),
    ("set_selection_reading", (" 日本 ", "にほん"), "reemplazarSeleccion", [ruby_html(" 日本 ", "にほん")], False),
    ("remove_furigana", (), "quitarFurigana", [], True),
    ("document_html", (), "htmlDocumento", [], True),
    ("current_html", (), "htmlActual", [], True),
    ("set_content", ("<div>日<b>x</b></div>",), "ponerContenido", ["<div>日<b>x</b></div>"], True),
    ("remove_focus", (), "quitarFoco", [], True),
    ("focus", (), "darFoco", [], False),
    ("undo", (), "deshacer", [], False),
    ("redo", (), "rehacer", [], False),
    ("apply_vertical", (True,), "aplicarVista", [True], False),
    ("page_mode", (False,), "modoPagina", [False], False),
    ("set_view_zoom", (1,), "ponerZoomVista", [1], False),
    ("set_view_zoom", (1.5,), "ponerZoomVista", [1.5], False),
    ("show_marks", (True,), "mostrarMarcas", [True], False),
    ("search_tables", ({"a": {"ａ": "a"}},), "tablasBusqueda", [{"a": {"ａ": "a"}}], False),
    ("configure_page", ({"ancho": 210},), "configurarPagina", [{"ancho": 210}], False),
    ("page_info", (), "infoPaginas", [], True),
    ("go_to_page", (4,), "irAPagina", [4], True),
    ("statistics_data", (), "datosEstadisticas", [], True),
    ("statistics_data_with_pages", (), "estadisticasConPaginas", [], True),
    ("toggle_format", ("negrita",), "formatear", ["negrita", None], True),
    ("remove_format", (), "quitarFormato", [], True),
    ("highlight", ("rojo",), "resaltar", ["rojo"], True),
    ("remove_highlight", (), "formatear", ["resaltado", ""], True),
    ("color_text", ("azul",), "colorear", ["azul"], True),
    ("remove_color", (), "formatear", ["color", ""], True),
    ("set_spacing", ("0.1em",), "formatear", ["espaciado", "0.1em"], True),
    ("set_spacing", ("",), "formatear", ["espaciado", ""], True),
    ("set_font", ("Yu Mincho",), "formatear", ["fuente", '"Yu Mincho"'], True),
    ("set_size", (12,), "formatear", ["tamano", "12pt"], True),
    ("apply_style", ("titulo1",), "aplicarEstilo", ["titulo1"], True),
    ("format_state", (), "formatoSeleccion", [], True),
    ("state_and_uses", (), "estadoYUsos", [], True),
    ("data_uses", (), "usosDatos", [], True),
    ("format_for_style", (), "formatoParaEstilo", [], True),
    ("texts_to_convert", (), "textosParaConvertir", [], True),
    ("apply_conversion", (["ａ", "b"],), "aplicarConversion", [["ａ", "b"]], True),
    ("horizontal_digits", (), "cifrasEnHorizontal", [], True),
    ("insert_symbol", ("「", "」"), "insertarSimbolo", ["「", "」"], False),
    ("insert_break", (), "insertarSalto", [], True),
    ("align", ("centro",), "alinear", ["centro"], True),
    ("indent", (-1,), "sangrar", [-1], True),
    ("toggle_first_line", (), "primeraLinea", [], True),
    ("set_line_spacing", ("23",), "interlinear", ["23"], True),
    ("set_list", ("cifras",), "listar", ["cifras"], True),
    ("set_list", ("",), "listar", [""], True),
    ("set_border", ("caja",), "bordear", ["caja"], True),
    ("set_shading", ("r1",), "sombrear", ["r1"], True),
    ("link_info", (), "infoEnlace", [], True),
    ("set_link", ("ここ", "https://example.com"), "ponerEnlace", ["ここ", "https://example.com"], True),
    ("remove_link", (), "quitarEnlace", [], True),
    ("insert_image", ("data:image/png;base64,AAAA", "猫", "50"), "insertarImagen",
     ["data:image/png;base64,AAAA", "猫", "50"], True),
    ("image_info", (), "infoImagen", [], True),
    ("set_image", ("75", "derecha", "犬"), "ponerImagen", ["75", "derecha", "犬"], True),
    ("insert_table", (3, 4), "insertarTabla", [3, 4], True),
    ("edit_table", ("fila-despues",), "editarTabla", ["fila-despues"], True),
    ("apply_data_css", ("p{}",), "aplicarCSSDatos", ["p{}"], False),
    ("configure_numbering", ({"activa": True},), "configurarNumeracion", [{"activa": True}], False),
    ("forget_data", (["a"], [], ["b"]), "olvidarDatos", [["a"], [], ["b"]], False),
    ("apply_analysis_css", ("x{}",), "aplicarCSSAnalisis", ["x{}"], False),
    ("analysis_mode", ("fondo",), "modoAnalisis", ["fondo"], False),
    ("show_categories", (["verbo"],), "mostrarCategorias", [["verbo"]], False),
    ("analysis_available", (), "analisisDisponible", [], True),
    ("analysis_data", (), "datosAnalisis", [], True),
    ("paint_analysis", (7, [[0, 3, "verbo"]]), "pintarAnalisis", [7, [[0, 3, "verbo"]]], True),
    ("clear_analysis", (), "borrarAnalisis", [], False),
    ("outline", (), "esquema", [], True),
    ("go_to_heading", (3, "Capítulo"), "irATitulo", [3, "Capítulo"], True),
    ("texts_to_translate", (), "textosParaTraducir", [], True),
    ("show_furigana", (False,), "mostrarFurigana", [False], False),
    ("menu_state", (), "estadoMenu", [], True),
    ("apply_theme", ("oscuro",), "aplicarTema", ["oscuro"], False),
    ("temporary_notice", ("F11 o Esc",), "avisoTemporal", ["F11 o Esc"], False),
    ("set_texts", ({"pistaLectura": "F2"},), "ponerTextos", [{"pistaLectura": "F2"}], False),
    ("find", ("ガ", True, {"ancho": True, "kana": False}), "buscar", ["ガ", True, {"ancho": True, "kana": False}],
     True),
    ("replace", ("a", "b", {"ancho": False, "kana": False}), "reemplazar",
     ["a", "b", {"ancho": False, "kana": False}], True),
    ("replace_all", ("a", "b", {"ancho": False, "kana": True}), "reemplazarTodo",
     ["a", "b", {"ancho": False, "kana": True}], True),
]


@pytest.mark.parametrize(("method", "args", "function", "expected", "with_response"), CASOS)
def test_editor_adapter_sends_the_function_and_arguments_used_before(
    editor, bridge, method, args, function, expected, with_response
):
    getattr(editor, method)(*args, *((nada,) if with_response else ()))
    assert bridge.calls == [(function, expected, with_response)]
    EditorCall(id=1 if with_response else 0, function=function, args=expected)


def test_editor_response_reaches_the_caller(editor, bridge):
    bridge.response = {"html": "x", "version": 1}
    received = []
    editor.request_furigana_selection(received.append)
    assert received == [{"html": "x", "version": 1}]


def test_editor_adapter_implements_the_whole_editor_port():
    own = {n for n in dir(EditorAdapter) if not n.startswith("_")}
    assert EDITOR_METHODS <= own, EDITOR_METHODS - own


def _editor_commands() -> list[str]:
    """Return the editor functions declared as `COMANDOS_PUENTE` in `frontend/src/puente.ts`."""
    text = PUENTE_TS.read_text(encoding="utf-8")
    block = re.search(r"export const COMANDOS_PUENTE = \[(.*?)\] as const;", text, re.S)
    assert block, "puente.ts no tiene COMANDOS_PUENTE"
    return re.findall(r'"([A-Za-z]+)"', block.group(1))


def _editor_functions() -> set[str]:
    """Return the keys of the editor's `comandos` object in `frontend/src/main.ts`."""
    text = MAIN_TS.read_text(encoding="utf-8")
    block = re.search(r"const comandos: Comandos = \{(.*?)\} as Comandos;", text, re.S)
    assert block, "main.ts no tiene el objeto comandos"
    return set(re.findall(r"(?:^|[{,\s])([A-Za-z]+)\s*(?=[:,}]|$)", block.group(1)))


def test_bridge_functions_match_between_python_and_the_editor():
    from_editor = _editor_commands()
    assert len(from_editor) == len(set(from_editor))
    assert sorted(from_editor) == sorted(EDITOR_COMMANDS)


@pytest.mark.parametrize("funcion", EDITOR_COMMANDS)
def test_every_bridge_function_exists_in_the_editor(funcion):
    assert funcion in _editor_functions(), funcion


def test_every_case_uses_a_bridge_function():
    used = {c[2] for c in CASOS}
    assert used <= set(EDITOR_COMMANDS)
    assert set(EDITOR_COMMANDS) <= used, set(EDITOR_COMMANDS) - used


def test_editor_call_rejects_functions_that_are_not_bridge_functions_and_arguments_that_are_not_json():
    with pytest.raises(ValidationError):
        EditorCall(id=1, function="eval", args=["1"])
    with pytest.raises(ValidationError):
        EditorCall(id=1, function="formatear", args=[object()])
    with pytest.raises(ValidationError):
        EditorCall(id=-1, function="formatear")


def test_editor_response_accepts_any_json_and_a_text_with_a_lone_surrogate():
    assert EditorResponse.model_validate({"id": 2, "valor": {"a": [1, None, True]}}).value == {"a": [1, None, True]}
    assert EditorResponse.model_validate({"id": 3}).value is None
    assert EditorResponse.model_validate({"id": 4, "valor": "\ud800"}).value == "\ud800"
    with pytest.raises(ValidationError):
        EditorResponse.model_validate({"id": 0, "valor": None})


def test_no_part_of_the_app_calls_run_javascript_or_notifies_through_the_title():
    for file in sorted(APP.rglob("*.py")):
        code = re.sub(r'"""(?:.|\n)*?"""|#.*', "", file.read_text(encoding="utf-8"))
        assert ".runJavaScript(" not in code, file.name
        assert "titleChanged" not in code, file.name
    sources = {ts.name: ts.read_text(encoding="utf-8") for ts in sorted(FRONTEND.glob("*.ts"))}
    assert sum(t.count("document.title =") for t in sources.values()) == 1
    assert "(t) => (document.title = t)" in sources["puente.ts"]
