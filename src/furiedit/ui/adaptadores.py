"""Adaptadores entre los presentadores (`presenters/`, sin Qt) y lo que hay detrás: el editor JS, QSettings y el
diccionario personal. No importa Qt: recibe las funciones de la ventana (`_js`, `_js_json`) y el objeto `QSettings`.

`EditorWeb` implementa todos los puertos del editor (`presenters.puertos.Editor`) con las mismas llamadas a
`runJavaScript` que hacía `MainWindow` (mismas cadenas: `tests/test_presenters_editor_web.py` las fija).
Desde F3.3 también el documento entero (`EditorDocumento`): abrir, guardar, exportar y la copia de
autorrecuperación. En la 6i.3 lo sustituye un adaptador del puente `QWebChannel` (ADR-22) y los presentadores no
cambian.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import diccionario, readings
from ..render import ruby_html

Respuesta = Callable[[Any], None]


def _bool(valor: bool) -> str:
    return "true" if valor else "false"


class EditorWeb:
    """El editor de `editor.html`, por los dos caminos de la ventana.

    `js(codigo)`: sin respuesta, se omite hasta que carga el editor. `js_json(expresion, respuesta)`: evalúa la
    expresión y pasa su resultado (JSON ya decodificado) a `respuesta`. `js_valor(codigo, respuesta)` (F3.3): el
    `runJavaScript` directo de antes para el documento entero, sin `JSON.stringify` y sin esperar a que cargue.
    """

    def __init__(
        self,
        js: Callable[[str], None],
        js_json: Callable[[str, Respuesta], None],
        js_valor: Callable[[str, Respuesta], None],
    ) -> None:
        self._js = js
        self._js_json = js_json
        self._js_valor = js_valor

    # ---------- furigana ----------

    def activar_furigana_al_escribir(self, activo: bool) -> None:
        self._js(f"activarAutoFurigana({_bool(activo)})")

    def pedir_seleccion_para_furigana(self, respuesta: Respuesta) -> None:
        self._js_json("pedirSeleccionFurigana()", respuesta)

    def terminar_pedido_furigana(self, version: int, contenido: str | None, respuesta: Respuesta) -> None:
        cambio = "null" if contenido is None else json.dumps(contenido)
        self._js_json(f"terminarPedidoFurigana({version}, {cambio})", respuesta)

    def pedir_texto_pendiente(self, ident: int, respuesta: Respuesta) -> None:
        self._js_json(f"textoPendiente({ident})", respuesta)

    def poner_furigana_pendiente(self, ident: int, contenido: str) -> None:
        self._js(f"aplicarPendiente({ident}, {json.dumps(contenido)})")

    def lectura_de_la_palabra(self, respuesta: Respuesta) -> None:
        self._js_json("infoRuby()", respuesta)

    def poner_lectura(self, palabra: str, lectura: str) -> None:
        self._js(f"reemplazarRuby({json.dumps(ruby_html(palabra, lectura))})")

    def texto_seleccionado(self, respuesta: Respuesta) -> None:
        self._js_json("textoSeleccion()", respuesta)

    def poner_lectura_a_seleccion(self, texto: str, lectura: str) -> None:
        self._js(f"reemplazarSeleccion({json.dumps(ruby_html(texto, lectura))})")

    def quitar_furigana(self, respuesta: Respuesta) -> None:
        self._js_json("quitarFurigana()", respuesta)

    # ---------- el documento entero ----------

    def html_documento(self, respuesta: Respuesta) -> None:
        self._js_valor("htmlDocumento()", respuesta)

    def html_actual(self, respuesta: Respuesta) -> None:
        self._js_valor("htmlActual()", respuesta)

    def poner_contenido(self, contenido: str, respuesta: Respuesta) -> None:
        js = (
            "(function(){var e=document.getElementById('editor');"
            f"e.innerHTML={json.dumps(contenido)};anclarRubies();pedirMarcas();e.focus();}})()"
        )
        self._js_valor(js, respuesta)

    def quitar_foco(self, respuesta: Respuesta) -> None:
        self._js_valor("editor.blur()", respuesta)

    def dar_foco(self) -> None:
        self._js("editor.focus()")

    # ---------- vista y página ----------

    def aplicar_vertical(self, vertical: bool) -> None:
        self._js(f"aplicarVista({_bool(vertical)})")

    def modo_pagina(self, activo: bool) -> None:
        self._js(f"modoPagina({_bool(activo)})")

    def poner_zoom_vista(self, zoom: float) -> None:
        self._js(f"ponerZoomVista({zoom})")

    def mostrar_marcas(self, visibles: bool) -> None:
        self._js(f"mostrarMarcas({_bool(visibles)})")

    def tablas_busqueda(self, tablas: dict[str, dict[str, str]]) -> None:
        self._js(f"tablasBusqueda({json.dumps(tablas)})")

    def configurar_pagina(self, medidas: dict[str, int | float]) -> None:
        self._js(f"configurarPagina({json.dumps(medidas)})")

    def info_paginas(self, respuesta: Respuesta) -> None:
        self._js_json("infoPaginas()", respuesta)

    def ir_a_pagina(self, n: int, respuesta: Respuesta) -> None:
        self._js_json(f"irAPagina({int(n)})", respuesta)

    def datos_estadisticas(self, respuesta: Respuesta) -> None:
        self._js_json("datosEstadisticas()", respuesta)

    def datos_estadisticas_con_paginas(self, respuesta: Respuesta) -> None:
        self._js_json("Object.assign(datosEstadisticas(), {paginas: infoPaginas()})", respuesta)

    # ---------- formato ----------

    def alternar_formato(self, clave: str, respuesta: Respuesta) -> None:
        self._js_json(f"formatear({json.dumps(clave)}, null)", respuesta)

    def quitar_formato(self, respuesta: Respuesta) -> None:
        self._js_json("quitarFormato()", respuesta)

    def resaltar(self, ident: str, respuesta: Respuesta) -> None:
        self._js_json(f"resaltar({json.dumps(ident)})", respuesta)

    def quitar_resaltado(self, respuesta: Respuesta) -> None:
        self._js_json("formatear('resaltado', '')", respuesta)

    def colorear(self, ident: str, respuesta: Respuesta) -> None:
        self._js_json(f"colorear({json.dumps(ident)})", respuesta)

    def quitar_color(self, respuesta: Respuesta) -> None:
        self._js_json("formatear('color', '')", respuesta)

    def poner_espaciado(self, valor: str, respuesta: Respuesta) -> None:
        self._js_json(f"formatear('espaciado', {json.dumps(valor)})", respuesta)

    def poner_fuente(self, familia: str, respuesta: Respuesta) -> None:
        # El editor espera la familia entre comillas dobles (va a un `font-family`).
        self._js_json(f"formatear('fuente', {json.dumps(chr(34) + familia + chr(34))})", respuesta)

    def poner_tamano(self, puntos: int, respuesta: Respuesta) -> None:
        self._js_json(f"formatear('tamano', {json.dumps(f'{puntos}pt')})", respuesta)

    def aplicar_estilo(self, ident: str, respuesta: Respuesta) -> None:
        self._js_json(f"aplicarEstilo({json.dumps(ident)})", respuesta)

    def estado_formato(self, respuesta: Respuesta) -> None:
        self._js_json("formatoSeleccion()", respuesta)

    def estado_y_usos(self, respuesta: Respuesta) -> None:
        self._js_json("({estado: formatoSeleccion(), usos: usosDatos()})", respuesta)

    def usos_datos(self, respuesta: Respuesta) -> None:
        self._js_json("usosDatos()", respuesta)

    def formato_para_estilo(self, respuesta: Respuesta) -> None:
        self._js_json("formatoParaEstilo()", respuesta)

    def textos_para_convertir(self, respuesta: Respuesta) -> None:
        self._js_json("textosParaConvertir()", respuesta)

    def aplicar_conversion(self, nuevos: list[str], respuesta: Respuesta) -> None:
        self._js_json(f"aplicarConversion({json.dumps(nuevos)})", respuesta)

    def cifras_en_horizontal(self, respuesta: Respuesta) -> None:
        self._js_json("cifrasEnHorizontal()", respuesta)

    def insertar_simbolo(self, abre: str, cierra: str) -> None:
        self._js(f"insertarSimbolo({json.dumps(abre)}, {json.dumps(cierra)})")

    def insertar_salto(self, respuesta: Respuesta) -> None:
        self._js_json("insertarSalto()", respuesta)

    # ---------- datos del documento ----------

    def aplicar_css_datos(self, css: str) -> None:
        self._js(f"aplicarCSSDatos({json.dumps(css)})")

    def configurar_numeracion(self, numeracion: dict[str, Any]) -> None:
        self._js(f"configurarNumeracion({json.dumps(numeracion)})")

    def olvidar_datos(self, resaltados: list[str], colores: list[str], estilos: list[str]) -> None:
        self._js(f"olvidarDatos({json.dumps(resaltados)}, {json.dumps(colores)}, {json.dumps(estilos)})")

    # ---------- análisis y navegación ----------

    def aplicar_css_analisis(self, css: str) -> None:
        self._js(f"aplicarCSSAnalisis({json.dumps(css)})")

    def modo_analisis(self, modo: str) -> None:
        self._js(f"modoAnalisis({json.dumps(modo)})")

    def mostrar_categorias(self, visibles: list[str]) -> None:
        self._js(f"mostrarCategorias({json.dumps(visibles)})")

    def analisis_disponible(self, respuesta: Respuesta) -> None:
        self._js_json("analisisDisponible()", respuesta)

    def datos_analisis(self, respuesta: Respuesta) -> None:
        self._js_json("datosAnalisis()", respuesta)

    def pintar_analisis(self, version: int, tramos: list[Any], respuesta: Respuesta) -> None:
        self._js_json(f"pintarAnalisis({version}, {json.dumps(tramos)})", respuesta)

    def borrar_analisis(self) -> None:
        self._js("borrarAnalisis()")

    def esquema(self, respuesta: Respuesta) -> None:
        self._js_json("esquema()", respuesta)

    def ir_a_titulo(self, linea: int, texto: str, respuesta: Respuesta) -> None:
        self._js_json(f"irATitulo({int(linea)}, {json.dumps(texto)})", respuesta)


class AjustesQt:
    """`Ajustes` sobre un `QSettings`. Casi todo se lee al construir la ventana; `leer` es para lo que cambia
    mientras tanto (la lista de recientes, `services.recientes`)."""

    def __init__(self, ajustes: Any) -> None:
        self._ajustes = ajustes

    def leer(self, clave: str) -> object:
        return self._ajustes.value(clave)

    def guardar(self, clave: str, valor: object) -> None:
        self._ajustes.setValue(clave, valor)


class DiccionarioPersonalEnDisco:
    """`PuertoDiccionario` sobre el servicio de `readings` y el archivo del usuario (RF-13)."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta

    def entradas(self) -> dict[str, str]:
        return readings.diccionario_personal().entradas

    def guardar(self, entradas: dict[str, str]) -> None:
        diccionario.guardar(self.ruta, entradas)  # OSError si no puede escribir: no se activa nada
        diccionario.activar(entradas)


__all__ = ["AjustesQt", "DiccionarioPersonalEnDisco", "EditorWeb"]
