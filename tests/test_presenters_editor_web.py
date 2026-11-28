"""`EditorWeb` manda al editor exactamente el JS que mandaba MainWindow antes de F3.1 (refactor sin cambios).

Las cadenas esperadas están copiadas del código anterior. Si la 6i.3 cambia el puente (QWebChannel), este archivo se
sustituye por las pruebas del adaptador nuevo; los presentadores no cambian.
"""
import json

import pytest
from vistas_falsas import METODOS_EDITOR

from furiedit.render import ruby_html
from furiedit.ui.adaptadores import EditorWeb


class Pagina:
    """Anota el JS: `js` (sin respuesta) y `js_json` (con la respuesta que se le da)."""

    def __init__(self):
        self.js = []
        self.json = []
        self.valor = []  # runJavaScript directo (el documento entero, F3.3)
        self.respuesta = None

    def lanzar_js(self, codigo):
        self.js.append(codigo)

    def lanzar_json(self, expresion, callback):
        self.json.append(expresion)
        callback(self.respuesta)

    def lanzar_valor(self, codigo, callback):
        self.valor.append(codigo)
        callback(self.respuesta)


@pytest.fixture
def pagina():
    return Pagina()


@pytest.fixture
def editor(pagina):
    return EditorWeb(pagina.lanzar_js, pagina.lanzar_json, pagina.lanzar_valor)


def nada(_valor):
    pass


# (método, argumentos, "js" | "json", JS que mandaba MainWindow)
CASOS = [
    ("activar_furigana_al_escribir", (True,), "js", "activarAutoFurigana(true)"),
    ("activar_furigana_al_escribir", (False,), "js", "activarAutoFurigana(false)"),
    ("pedir_seleccion_para_furigana", (nada,), "json", "pedirSeleccionFurigana()"),
    ("terminar_pedido_furigana", (4, None, nada), "json", "terminarPedidoFurigana(4, null)"),
    ("terminar_pedido_furigana", (4, "<b>日</b>", nada), "json", 'terminarPedidoFurigana(4, "<b>\\u65e5</b>")'),
    ("pedir_texto_pendiente", (3, nada), "json", "textoPendiente(3)"),
    ("lectura_de_la_palabra", (nada,), "json", "infoRuby()"),
    ("texto_seleccionado", (nada,), "json", "textoSeleccion()"),
    ("quitar_furigana", (nada,), "json", "quitarFurigana()"),
    ("aplicar_vertical", (True,), "js", "aplicarVista(true)"),
    ("modo_pagina", (False,), "js", "modoPagina(false)"),
    ("poner_zoom_vista", (1,), "js", "ponerZoomVista(1)"),
    ("poner_zoom_vista", (1.5,), "js", "ponerZoomVista(1.5)"),
    ("mostrar_marcas", (True,), "js", "mostrarMarcas(true)"),
    ("info_paginas", (nada,), "json", "infoPaginas()"),
    ("ir_a_pagina", (4, nada), "json", "irAPagina(4)"),
    ("datos_estadisticas", (nada,), "json", "datosEstadisticas()"),
    ("datos_estadisticas_con_paginas", (nada,), "json", "Object.assign(datosEstadisticas(), {paginas: infoPaginas()})"),
    ("alternar_formato", ("negrita", nada), "json", 'formatear("negrita", null)'),
    ("quitar_formato", (nada,), "json", "quitarFormato()"),
    ("resaltar", ("rojo", nada), "json", 'resaltar("rojo")'),
    ("quitar_resaltado", (nada,), "json", "formatear('resaltado', '')"),
    ("colorear", ("azul", nada), "json", 'colorear("azul")'),
    ("quitar_color", (nada,), "json", "formatear('color', '')"),
    ("poner_espaciado", ("0.1em", nada), "json", 'formatear(\'espaciado\', "0.1em")'),
    ("poner_espaciado", ("", nada), "json", "formatear('espaciado', \"\")"),
    ("poner_fuente", ("Yu Mincho", nada), "json", 'formatear(\'fuente\', "\\"Yu Mincho\\"")'),
    ("poner_tamano", (12, nada), "json", 'formatear(\'tamano\', "12pt")'),
    ("aplicar_estilo", ("titulo1", nada), "json", 'aplicarEstilo("titulo1")'),
    ("estado_formato", (nada,), "json", "formatoSeleccion()"),
    ("estado_y_usos", (nada,), "json", "({estado: formatoSeleccion(), usos: usosDatos()})"),
    ("usos_datos", (nada,), "json", "usosDatos()"),
    ("formato_para_estilo", (nada,), "json", "formatoParaEstilo()"),
    ("textos_para_convertir", (nada,), "json", "textosParaConvertir()"),
    ("aplicar_conversion", (["ａ", "b"], nada), "json", 'aplicarConversion(["\\uff41", "b"])'),
    ("cifras_en_horizontal", (nada,), "json", "cifrasEnHorizontal()"),
    ("insertar_simbolo", ("「", "」"), "js", 'insertarSimbolo("\\u300c", "\\u300d")'),
    ("insertar_salto", (nada,), "json", "insertarSalto()"),
    ("aplicar_css_datos", ("p{}",), "js", 'aplicarCSSDatos("p{}")'),
    ("configurar_numeracion", ({"activa": True},), "js", 'configurarNumeracion({"activa": true})'),
    ("olvidar_datos", (["a"], [], ["b"]), "js", 'olvidarDatos(["a"], [], ["b"])'),
    ("aplicar_css_analisis", ("x{}",), "js", 'aplicarCSSAnalisis("x{}")'),
    ("modo_analisis", ("fondo",), "js", 'modoAnalisis("fondo")'),
    ("mostrar_categorias", (["verbo"],), "js", 'mostrarCategorias(["verbo"])'),
    ("analisis_disponible", (nada,), "json", "analisisDisponible()"),
    ("datos_analisis", (nada,), "json", "datosAnalisis()"),
    ("pintar_analisis", (7, [[0, 3, "verbo"]], nada), "json", 'pintarAnalisis(7, [[0, 3, "verbo"]])'),
    ("borrar_analisis", (), "js", "borrarAnalisis()"),
    ("esquema", (nada,), "json", "esquema()"),
    ("ir_a_titulo", (3, "Cap"), "json", None),  # lleva respuesta: se prueba aparte
]


# F3.3: el documento entero, por el runJavaScript directo de antes («valor»), y el foco tras el PDF
CASOS += [
    ("html_documento", (nada,), "valor", "htmlDocumento()"),
    ("html_actual", (nada,), "valor", "htmlActual()"),
    ("quitar_foco", (nada,), "valor", "editor.blur()"),
    ("dar_foco", (), "js", "editor.focus()"),
    # Lo que hacía MainWindow._set_content (copiado de antes)
    ("poner_contenido", ("<div>日<b>x</b></div>", nada), "valor",
     "(function(){var e=document.getElementById('editor');"
     f"e.innerHTML={json.dumps('<div>日<b>x</b></div>')};anclarRubies();pedirMarcas();e.focus();}})()"),
]


@pytest.mark.parametrize(("metodo", "args", "via", "js"), [c for c in CASOS if c[3] is not None])
def test_el_editor_web_manda_el_mismo_js_que_antes(editor, pagina, metodo, args, via, js):
    getattr(editor, metodo)(*args)
    caminos = {"js": pagina.js, "json": pagina.json, "valor": pagina.valor}
    assert caminos.pop(via) == [js]
    assert all(otros == [] for otros in caminos.values())


def test_ir_a_titulo_manda_el_mismo_js_que_antes(editor, pagina):
    editor.ir_a_titulo(3, "Capítulo", nada)
    assert pagina.json == ['irATitulo(3, "Cap\\u00edtulo")']


def test_poner_lectura_manda_el_ruby_de_render_ruby_html(editor, pagina):
    editor.poner_lectura("辛", "つら")
    assert pagina.js == [f"reemplazarRuby({json.dumps(ruby_html('辛', 'つら'))})"]


def test_poner_lectura_a_la_seleccion_manda_el_ruby_de_render_ruby_html(editor, pagina):
    editor.poner_lectura_a_seleccion(" 日本 ", "にほん")
    assert pagina.js == [f"reemplazarSeleccion({json.dumps(ruby_html(' 日本 ', 'にほん'))})"]


def test_poner_furigana_pendiente_manda_el_contenido_ya_hecho(editor, pagina):
    editor.poner_furigana_pendiente(9, "<ruby>日<rt>ひ</rt></ruby>")
    assert pagina.js == [f"aplicarPendiente(9, {json.dumps('<ruby>日<rt>ひ</rt></ruby>')})"]


def test_tablas_y_pagina_se_mandan_como_json(editor, pagina):
    editor.tablas_busqueda({"a": {"ａ": "a"}})
    editor.configurar_pagina({"ancho": 210})
    assert pagina.js == [f"tablasBusqueda({json.dumps({'a': {'ａ': 'a'}})})", 'configurarPagina({"ancho": 210})']


def test_la_respuesta_del_js_llega_decodificada_a_quien_la_pidio(editor, pagina):
    pagina.respuesta = {"html": "x", "version": 1}
    recibido = []
    editor.pedir_seleccion_para_furigana(recibido.append)
    assert recibido == [{"html": "x", "version": 1}]


def test_el_editor_web_implementa_todo_el_puerto_del_editor():
    from furiedit.ui.adaptadores import EditorWeb as E

    propios = {n for n in dir(E) if not n.startswith("_")}
    assert METODOS_EDITOR <= propios, METODOS_EDITOR - propios
