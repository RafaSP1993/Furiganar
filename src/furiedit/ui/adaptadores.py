"""Adaptadores entre los presentadores (`presenters/`, sin Qt) y lo que hay detrás: el editor JS, QSettings y el
diccionario personal. No importa Qt: recibe la función `llamar` del puente (`ui.puente.EditorBridge.llamar`) y el
objeto `QSettings`.

`EditorPuente` (6i.3, ADR-22; antes `EditorWeb`) implementa todos los puertos del editor (`presenters.puertos.Editor`)
con llamadas del puente `QWebChannel`: el nombre de la función del editor (`schemas.ComandoEditor`) y sus argumentos,
sin armar JS en cadenas (`tests/test_puente_editor.py` fija cada llamada). Los presentadores no cambian: las
consultas siguen llevando su `respuesta`. Además da a la vista lo que no está en los puertos (mostrar el furigana,
el menú contextual, el tema, el aviso flotante y la búsqueda).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from .. import diccionario, readings
from ..render import ruby_html
from ..schemas import ComandoEditor

Respuesta = Callable[[Any], None]
# `EditorBridge.llamar(funcion, args, respuesta)`: respuesta None = no se espera nada.
Llamar = Callable[[ComandoEditor, Sequence[Any], Respuesta | None], None]


class EditorPuente:
    """El editor de `editor.html`, por el puente de la ventana (`view.puente`)."""

    def __init__(self, llamar: Llamar) -> None:
        self._llamar = llamar

    def _mandar(self, funcion: ComandoEditor, *args: Any) -> None:
        self._llamar(funcion, args, None)

    def _pedir(self, funcion: ComandoEditor, respuesta: Respuesta, *args: Any) -> None:
        self._llamar(funcion, args, respuesta)

    # ---------- furigana ----------

    def activar_furigana_al_escribir(self, activo: bool) -> None:
        self._mandar("activarAutoFurigana", bool(activo))

    def pedir_seleccion_para_furigana(self, respuesta: Respuesta) -> None:
        self._pedir("pedirSeleccionFurigana", respuesta)

    def terminar_pedido_furigana(self, version: int, contenido: str | None, respuesta: Respuesta) -> None:
        self._pedir("terminarPedidoFurigana", respuesta, version, contenido)

    def pedir_texto_pendiente(self, ident: int, respuesta: Respuesta) -> None:
        self._pedir("textoPendiente", respuesta, ident)

    def poner_furigana_pendiente(self, ident: int, contenido: str) -> None:
        self._mandar("aplicarPendiente", ident, contenido)

    def lectura_de_la_palabra(self, respuesta: Respuesta) -> None:
        self._pedir("infoRuby", respuesta)

    def poner_lectura(self, palabra: str, lectura: str) -> None:
        self._mandar("reemplazarRuby", ruby_html(palabra, lectura))

    def texto_seleccionado(self, respuesta: Respuesta) -> None:
        self._pedir("textoSeleccion", respuesta)

    def poner_lectura_a_seleccion(self, texto: str, lectura: str) -> None:
        self._mandar("reemplazarSeleccion", ruby_html(texto, lectura))

    def quitar_furigana(self, respuesta: Respuesta) -> None:
        self._pedir("quitarFurigana", respuesta)

    # ---------- el documento entero ----------

    def html_documento(self, respuesta: Respuesta) -> None:
        self._pedir("htmlDocumento", respuesta)

    def html_actual(self, respuesta: Respuesta) -> None:
        self._pedir("htmlActual", respuesta)

    def poner_contenido(self, contenido: str, respuesta: Respuesta) -> None:
        self._pedir("ponerContenido", respuesta, contenido)

    def quitar_foco(self, respuesta: Respuesta) -> None:
        self._pedir("quitarFoco", respuesta)

    def dar_foco(self) -> None:
        self._mandar("darFoco")

    def deshacer(self) -> None:
        self._mandar("deshacer")

    def rehacer(self) -> None:
        self._mandar("rehacer")

    # ---------- vista y página ----------

    def aplicar_vertical(self, vertical: bool) -> None:
        self._mandar("aplicarVista", bool(vertical))

    def modo_pagina(self, activo: bool) -> None:
        self._mandar("modoPagina", bool(activo))

    def poner_zoom_vista(self, zoom: float) -> None:
        self._mandar("ponerZoomVista", zoom)

    def mostrar_marcas(self, visibles: bool) -> None:
        self._mandar("mostrarMarcas", bool(visibles))

    def tablas_busqueda(self, tablas: dict[str, dict[str, str]]) -> None:
        self._mandar("tablasBusqueda", tablas)

    def configurar_pagina(self, medidas: dict[str, int | float]) -> None:
        self._mandar("configurarPagina", medidas)

    def info_paginas(self, respuesta: Respuesta) -> None:
        self._pedir("infoPaginas", respuesta)

    def ir_a_pagina(self, n: int, respuesta: Respuesta) -> None:
        self._pedir("irAPagina", respuesta, int(n))

    def datos_estadisticas(self, respuesta: Respuesta) -> None:
        self._pedir("datosEstadisticas", respuesta)

    def datos_estadisticas_con_paginas(self, respuesta: Respuesta) -> None:
        self._pedir("estadisticasConPaginas", respuesta)

    # ---------- formato ----------

    def alternar_formato(self, clave: str, respuesta: Respuesta) -> None:
        self._pedir("formatear", respuesta, clave, None)

    def quitar_formato(self, respuesta: Respuesta) -> None:
        self._pedir("quitarFormato", respuesta)

    def resaltar(self, ident: str, respuesta: Respuesta) -> None:
        self._pedir("resaltar", respuesta, ident)

    def quitar_resaltado(self, respuesta: Respuesta) -> None:
        self._pedir("formatear", respuesta, "resaltado", "")

    def colorear(self, ident: str, respuesta: Respuesta) -> None:
        self._pedir("colorear", respuesta, ident)

    def quitar_color(self, respuesta: Respuesta) -> None:
        self._pedir("formatear", respuesta, "color", "")

    def poner_espaciado(self, valor: str, respuesta: Respuesta) -> None:
        self._pedir("formatear", respuesta, "espaciado", valor)

    def poner_fuente(self, familia: str, respuesta: Respuesta) -> None:
        # El editor espera la familia entre comillas dobles (va a un `font-family`).
        self._pedir("formatear", respuesta, "fuente", f'"{familia}"')

    def poner_tamano(self, puntos: int, respuesta: Respuesta) -> None:
        self._pedir("formatear", respuesta, "tamano", f"{puntos}pt")

    def aplicar_estilo(self, ident: str, respuesta: Respuesta) -> None:
        self._pedir("aplicarEstilo", respuesta, ident)

    def estado_formato(self, respuesta: Respuesta) -> None:
        self._pedir("formatoSeleccion", respuesta)

    def estado_y_usos(self, respuesta: Respuesta) -> None:
        self._pedir("estadoYUsos", respuesta)

    def usos_datos(self, respuesta: Respuesta) -> None:
        self._pedir("usosDatos", respuesta)

    def formato_para_estilo(self, respuesta: Respuesta) -> None:
        self._pedir("formatoParaEstilo", respuesta)

    def textos_para_convertir(self, respuesta: Respuesta) -> None:
        self._pedir("textosParaConvertir", respuesta)

    def aplicar_conversion(self, nuevos: list[str], respuesta: Respuesta) -> None:
        self._pedir("aplicarConversion", respuesta, list(nuevos))

    def cifras_en_horizontal(self, respuesta: Respuesta) -> None:
        self._pedir("cifrasEnHorizontal", respuesta)

    def insertar_simbolo(self, abre: str, cierra: str) -> None:
        self._mandar("insertarSimbolo", abre, cierra)

    def insertar_salto(self, respuesta: Respuesta) -> None:
        self._pedir("insertarSalto", respuesta)

    # ---------- datos del documento ----------

    def aplicar_css_datos(self, css: str) -> None:
        self._mandar("aplicarCSSDatos", css)

    def configurar_numeracion(self, numeracion: dict[str, Any]) -> None:
        self._mandar("configurarNumeracion", numeracion)

    def olvidar_datos(self, resaltados: list[str], colores: list[str], estilos: list[str]) -> None:
        self._mandar("olvidarDatos", list(resaltados), list(colores), list(estilos))

    # ---------- análisis y navegación ----------

    def aplicar_css_analisis(self, css: str) -> None:
        self._mandar("aplicarCSSAnalisis", css)

    def modo_analisis(self, modo: str) -> None:
        self._mandar("modoAnalisis", modo)

    def mostrar_categorias(self, visibles: list[str]) -> None:
        self._mandar("mostrarCategorias", list(visibles))

    def analisis_disponible(self, respuesta: Respuesta) -> None:
        self._pedir("analisisDisponible", respuesta)

    def datos_analisis(self, respuesta: Respuesta) -> None:
        self._pedir("datosAnalisis", respuesta)

    def pintar_analisis(self, version: int, tramos: list[Any], respuesta: Respuesta) -> None:
        self._pedir("pintarAnalisis", respuesta, version, tramos)

    def borrar_analisis(self) -> None:
        self._mandar("borrarAnalisis")

    def esquema(self, respuesta: Respuesta) -> None:
        self._pedir("esquema", respuesta)

    def ir_a_titulo(self, linea: int, texto: str, respuesta: Respuesta) -> None:
        self._pedir("irATitulo", respuesta, int(linea), texto)

    # ---------- solo de la vista (fuera de los puertos): antes, JS en cadenas en actions, apariencia y FindBar ---

    def mostrar_furigana(self, visible: bool) -> None:
        self._mandar("mostrarFurigana", bool(visible))

    def estado_menu(self, respuesta: Respuesta) -> None:
        self._pedir("estadoMenu", respuesta)

    def aplicar_tema(self, tema_css: str) -> None:
        self._mandar("aplicarTema", tema_css)

    def aviso_temporal(self, texto: str) -> None:
        self._mandar("avisoTemporal", texto)

    def poner_textos(self, textos_editor: dict[str, str]) -> None:
        """Los textos propios del editor (sus avisos y el rótulo del salto de página) en el idioma de la interfaz
        (6j, RF-43: los avisos del editor llegan desde Python por el puente, ADR-12 y ADR-22)."""
        self._mandar("ponerTextos", textos_editor)

    def buscar(self, texto: str, hacia_atras: bool, opciones: dict[str, bool], respuesta: Respuesta) -> None:
        self._pedir("buscar", respuesta, texto, bool(hacia_atras), opciones)

    def reemplazar(self, texto: str, nuevo: str, opciones: dict[str, bool], respuesta: Respuesta) -> None:
        self._pedir("reemplazar", respuesta, texto, nuevo, opciones)

    def reemplazar_todo(self, texto: str, nuevo: str, opciones: dict[str, bool], respuesta: Respuesta) -> None:
        self._pedir("reemplazarTodo", respuesta, texto, nuevo, opciones)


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


__all__ = ["AjustesQt", "DiccionarioPersonalEnDisco", "EditorPuente"]
