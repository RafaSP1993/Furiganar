"""El puente con el editor, sin Qt (6i.3, ADR-22; H-23).

- `EditorPuente` manda, por cada método de los puertos, la función del editor y los argumentos que mandaba
  `EditorWeb` en sus cadenas de JS (los casos salen de `test_presenters_editor_web.py`, al que sustituye).
- La lista de funciones de Python (`schemas.ComandoEditor`) es la del editor (`COMANDOS_PUENTE` en
  `frontend/src/puente.ts`) y cada una está en los `comandos` del editor (`frontend/src/main.ts`; 6i.4, T11).
- Las llamadas y las respuestas se validan con pydantic (`LlamadaAlEditor`, `RespuestaDelEditor`).
- Ninguna parte de la app vuelve a `runJavaScript()` ni a los avisos por `document.title`.

El puente de verdad (`ui/puente.py`, con Qt) se prueba en `test_puente_qt.py`.
"""
import re
from pathlib import Path

import pytest
from pydantic import ValidationError
from vistas_falsas import METODOS_EDITOR

from furiedit.render import ruby_html
from furiedit.schemas import COMANDOS_EDITOR, LlamadaAlEditor, RespuestaDelEditor
from furiedit.ui.adaptadores import EditorPuente

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ / "src" / "furiedit"
FRONTEND = RAIZ / "frontend" / "src"
PUENTE_TS = FRONTEND / "puente.ts"
MAIN_TS = FRONTEND / "main.ts"


class Puente:
    """Anota las llamadas (función, argumentos, si espera respuesta) y contesta con `respuesta`."""

    def __init__(self):
        self.llamadas = []
        self.respuesta = None

    def llamar(self, funcion, args, respuesta):
        self.llamadas.append((funcion, list(args), respuesta is not None))
        if respuesta is not None:
            respuesta(self.respuesta)


@pytest.fixture
def puente():
    return Puente()


@pytest.fixture
def editor(puente):
    return EditorPuente(puente.llamar)


def nada(_valor):
    pass


# (método, argumentos sin la respuesta, función del editor, argumentos que le llegan, ¿espera respuesta?)
CASOS = [
    ("activar_furigana_al_escribir", (True,), "activarAutoFurigana", [True], False),
    ("activar_furigana_al_escribir", (False,), "activarAutoFurigana", [False], False),
    ("pedir_seleccion_para_furigana", (), "pedirSeleccionFurigana", [], True),
    ("terminar_pedido_furigana", (4, None), "terminarPedidoFurigana", [4, None], True),
    ("terminar_pedido_furigana", (4, "<b>日</b>"), "terminarPedidoFurigana", [4, "<b>日</b>"], True),
    ("pedir_texto_pendiente", (3,), "textoPendiente", [3], True),
    ("poner_furigana_pendiente", (9, "<ruby>日<rt>ひ</rt></ruby>"), "aplicarPendiente",
     [9, "<ruby>日<rt>ひ</rt></ruby>"], False),
    ("lectura_de_la_palabra", (), "infoRuby", [], True),
    ("poner_lectura", ("辛", "つら"), "reemplazarRuby", [ruby_html("辛", "つら")], False),
    ("texto_seleccionado", (), "textoSeleccion", [], True),
    ("poner_lectura_a_seleccion", (" 日本 ", "にほん"), "reemplazarSeleccion", [ruby_html(" 日本 ", "にほん")], False),
    ("quitar_furigana", (), "quitarFurigana", [], True),
    # el documento entero (F3.3; antes por el runJavaScript directo y un fragmento para poner el contenido)
    ("html_documento", (), "htmlDocumento", [], True),
    ("html_actual", (), "htmlActual", [], True),
    ("poner_contenido", ("<div>日<b>x</b></div>",), "ponerContenido", ["<div>日<b>x</b></div>"], True),
    ("quitar_foco", (), "quitarFoco", [], True),
    ("dar_foco", (), "darFoco", [], False),
    ("deshacer", (), "deshacer", [], False),
    ("rehacer", (), "rehacer", [], False),
    # vista y página
    ("aplicar_vertical", (True,), "aplicarVista", [True], False),
    ("modo_pagina", (False,), "modoPagina", [False], False),
    ("poner_zoom_vista", (1,), "ponerZoomVista", [1], False),
    ("poner_zoom_vista", (1.5,), "ponerZoomVista", [1.5], False),
    ("mostrar_marcas", (True,), "mostrarMarcas", [True], False),
    ("tablas_busqueda", ({"a": {"ａ": "a"}},), "tablasBusqueda", [{"a": {"ａ": "a"}}], False),
    ("configurar_pagina", ({"ancho": 210},), "configurarPagina", [{"ancho": 210}], False),
    ("info_paginas", (), "infoPaginas", [], True),
    ("ir_a_pagina", (4,), "irAPagina", [4], True),
    ("datos_estadisticas", (), "datosEstadisticas", [], True),
    ("datos_estadisticas_con_paginas", (), "estadisticasConPaginas", [], True),
    # formato
    ("alternar_formato", ("negrita",), "formatear", ["negrita", None], True),
    ("quitar_formato", (), "quitarFormato", [], True),
    ("resaltar", ("rojo",), "resaltar", ["rojo"], True),
    ("quitar_resaltado", (), "formatear", ["resaltado", ""], True),
    ("colorear", ("azul",), "colorear", ["azul"], True),
    ("quitar_color", (), "formatear", ["color", ""], True),
    ("poner_espaciado", ("0.1em",), "formatear", ["espaciado", "0.1em"], True),
    ("poner_espaciado", ("",), "formatear", ["espaciado", ""], True),
    ("poner_fuente", ("Yu Mincho",), "formatear", ["fuente", '"Yu Mincho"'], True),
    ("poner_tamano", (12,), "formatear", ["tamano", "12pt"], True),
    ("aplicar_estilo", ("titulo1",), "aplicarEstilo", ["titulo1"], True),
    ("estado_formato", (), "formatoSeleccion", [], True),
    ("estado_y_usos", (), "estadoYUsos", [], True),
    ("usos_datos", (), "usosDatos", [], True),
    ("formato_para_estilo", (), "formatoParaEstilo", [], True),
    ("textos_para_convertir", (), "textosParaConvertir", [], True),
    ("aplicar_conversion", (["ａ", "b"],), "aplicarConversion", [["ａ", "b"]], True),
    ("cifras_en_horizontal", (), "cifrasEnHorizontal", [], True),
    ("insertar_simbolo", ("「", "」"), "insertarSimbolo", ["「", "」"], False),
    ("insertar_salto", (), "insertarSalto", [], True),
    # datos del documento
    ("aplicar_css_datos", ("p{}",), "aplicarCSSDatos", ["p{}"], False),
    ("configurar_numeracion", ({"activa": True},), "configurarNumeracion", [{"activa": True}], False),
    ("olvidar_datos", (["a"], [], ["b"]), "olvidarDatos", [["a"], [], ["b"]], False),
    # análisis y navegación
    ("aplicar_css_analisis", ("x{}",), "aplicarCSSAnalisis", ["x{}"], False),
    ("modo_analisis", ("fondo",), "modoAnalisis", ["fondo"], False),
    ("mostrar_categorias", (["verbo"],), "mostrarCategorias", [["verbo"]], False),
    ("analisis_disponible", (), "analisisDisponible", [], True),
    ("datos_analisis", (), "datosAnalisis", [], True),
    ("pintar_analisis", (7, [[0, 3, "verbo"]]), "pintarAnalisis", [7, [[0, 3, "verbo"]]], True),
    ("borrar_analisis", (), "borrarAnalisis", [], False),
    ("esquema", (), "esquema", [], True),
    ("ir_a_titulo", (3, "Capítulo"), "irATitulo", [3, "Capítulo"], True),
    # solo de la vista: antes en ui/actions.py, ui/apariencia.py y FindBar
    ("mostrar_furigana", (False,), "mostrarFurigana", [False], False),
    ("estado_menu", (), "estadoMenu", [], True),
    ("aplicar_tema", ("oscuro",), "aplicarTema", ["oscuro"], False),
    ("aviso_temporal", ("F11 o Esc",), "avisoTemporal", ["F11 o Esc"], False),
    ("poner_textos", ({"pistaLectura": "F2"},), "ponerTextos", [{"pistaLectura": "F2"}], False),
    ("buscar", ("ガ", True, {"ancho": True, "kana": False}), "buscar", ["ガ", True, {"ancho": True, "kana": False}],
     True),
    ("reemplazar", ("a", "b", {"ancho": False, "kana": False}), "reemplazar",
     ["a", "b", {"ancho": False, "kana": False}], True),
    ("reemplazar_todo", ("a", "b", {"ancho": False, "kana": True}), "reemplazarTodo",
     ["a", "b", {"ancho": False, "kana": True}], True),
]


@pytest.mark.parametrize(("metodo", "args", "funcion", "esperados", "con_respuesta"), CASOS)
def test_el_editor_del_puente_manda_la_funcion_y_los_argumentos_de_antes(
    editor, puente, metodo, args, funcion, esperados, con_respuesta
):
    getattr(editor, metodo)(*args, *((nada,) if con_respuesta else ()))
    assert puente.llamadas == [(funcion, esperados, con_respuesta)]
    LlamadaAlEditor(id=1 if con_respuesta else 0, funcion=funcion, args=esperados)  # y pydantic la acepta


def test_la_respuesta_del_editor_llega_a_quien_la_pidio(editor, puente):
    puente.respuesta = {"html": "x", "version": 1}
    recibido = []
    editor.pedir_seleccion_para_furigana(recibido.append)
    assert recibido == [{"html": "x", "version": 1}]


def test_el_editor_del_puente_implementa_todo_el_puerto_del_editor():
    propios = {n for n in dir(EditorPuente) if not n.startswith("_")}
    assert METODOS_EDITOR <= propios, METODOS_EDITOR - propios


def _comandos_del_editor() -> list[str]:
    texto = PUENTE_TS.read_text(encoding="utf-8")
    bloque = re.search(r"export const COMANDOS_PUENTE = \[(.*?)\] as const;", texto, re.S)
    assert bloque, "puente.ts no tiene COMANDOS_PUENTE"
    return re.findall(r'"([A-Za-z]+)"', bloque.group(1))


def _funciones_del_editor() -> set[str]:
    # Las claves del objeto `comandos` de main.ts (`nombre,` o `nombre: modulo.funcion,`): las que van en `window`.
    texto = MAIN_TS.read_text(encoding="utf-8")
    bloque = re.search(r"const comandos: Comandos = \{(.*?)\} as Comandos;", texto, re.S)
    assert bloque, "main.ts no tiene el objeto comandos"
    return set(re.findall(r"(?:^|[{,\s])([A-Za-z]+)\s*(?=[:,}]|$)", bloque.group(1)))


def test_las_funciones_del_puente_son_las_mismas_en_python_y_en_el_editor():
    del_editor = _comandos_del_editor()
    assert len(del_editor) == len(set(del_editor))
    assert sorted(del_editor) == sorted(COMANDOS_EDITOR)


@pytest.mark.parametrize("funcion", COMANDOS_EDITOR)
def test_cada_funcion_del_puente_existe_en_el_editor(funcion):
    # En el objeto `comandos` de main.ts: así está en `window` y el puente la encuentra (las que falten contestan null).
    assert funcion in _funciones_del_editor(), funcion


def test_cada_caso_usa_una_funcion_del_puente():
    usadas = {c[2] for c in CASOS}
    assert usadas <= set(COMANDOS_EDITOR)
    assert set(COMANDOS_EDITOR) <= usadas, set(COMANDOS_EDITOR) - usadas  # ninguna sin su caso


def test_la_llamada_al_editor_rechaza_funciones_que_no_son_del_puente_y_argumentos_que_no_son_json():
    with pytest.raises(ValidationError):
        LlamadaAlEditor(id=1, funcion="eval", args=["1"])
    with pytest.raises(ValidationError):
        LlamadaAlEditor(id=1, funcion="formatear", args=[object()])
    with pytest.raises(ValidationError):
        LlamadaAlEditor(id=-1, funcion="formatear")


def test_la_respuesta_del_editor_admite_cualquier_json_y_un_texto_con_una_sustituta_suelta():
    assert RespuestaDelEditor.model_validate({"id": 2, "valor": {"a": [1, None, True]}}).valor == {"a": [1, None, True]}
    assert RespuestaDelEditor.model_validate({"id": 3}).valor is None
    assert RespuestaDelEditor.model_validate({"id": 4, "valor": "\ud800"}).valor == "\ud800"
    with pytest.raises(ValidationError):
        RespuestaDelEditor.model_validate({"id": 0, "valor": None})


def test_ninguna_parte_de_la_app_llama_a_run_javascript_ni_avisa_por_el_titulo():
    # H-23: el puente sustituye a runJavaScript() y a los avisos por document.title (solo los usa el puente falso
    # del editor, para las pruebas de Chrome).
    for archivo in sorted(APP.rglob("*.py")):
        codigo = re.sub(r'"""(?:.|\n)*?"""|#.*', "", archivo.read_text(encoding="utf-8"))  # sin comentarios
        assert ".runJavaScript(" not in codigo, archivo.name
        assert "titleChanged" not in codigo, archivo.name
    fuentes = {ts.name: ts.read_text(encoding="utf-8") for ts in sorted(FRONTEND.glob("*.ts"))}
    assert sum(t.count("document.title =") for t in fuentes.values()) == 1  # el del puente falso
    assert "(t) => (document.title = t)" in fuentes["puente.ts"]
