"""Los puertos de los presentadores: `Protocol` hacia el editor, hacia cada vista y hacia lo que hay detrás de Qt.

No importa Qt (RNF-03). Los implementan:
- el editor, `ui.adaptadores.EditorPuente` (desde la 6i.3, por el puente `QWebChannel` de ADR-22);
- las vistas, `MainWindow` (F3.4 la deja delgada);
- `Ajustes`, `PuertoTrabajos` y `PuertoDiccionario`, adaptadores de `QSettings`, `ui.trabajos.Trabajos` y el
  diccionario personal en disco.

**Los presentadores no suponen cómo está hecho el editor.** En la 6i.4 el ruby será una marca de ProseMirror con un
plugin propio que mantiene la palabra como unidad (RF-03). Por eso las operaciones van por **selección** o por
**palabra** («la lectura de la palabra junto al cursor», «poner lectura», «quitar el furigana de la selección»),
nunca por nodos ni por HTML interno. Dos puntos donde hoy cruza HTML, con su salida prevista:
- `pedir_seleccion_para_furigana` / `terminar_pedido_furigana` y `poner_furigana_pendiente` llevan un `contenido`
  opaco: los presentadores no lo miran (solo su tamaño y si cambió) y se lo pasan al servicio que lo entiende
  (`furiganize_html`, `furigana_ime`). La 6i.4 decide si sigue así o pasa a lecturas por palabra.
- El HTML de `<ruby>` de `poner_lectura` y `poner_lectura_a_seleccion` lo construye el adaptador, no el presentador.
- `EditorDocumento` (F3.3) da y pone **el documento entero** para guardar, exportar, la copia de autorrecuperación y
  abrir: también es contenido opaco para el presentador, que se lo pasa a `document`, `export` o `recuperacion`. En la
  6i.4, el serializador de ProseMirror da el mismo HTML (ADR-23).

**La lectura nueva tras Retroceso** (6i.4) pide la lectura por el mismo camino que el IME: el editor avisa con la
identificación del pendiente (señal `furigana_pedido` del puente) y se llama a `MainPresenter.al_pedir_furigana(ident)`.

Las consultas llevan un `respuesta` (`Callable[[Json], None]`): el puente es asíncrono. **Siguen como callback en la
6i.3** (ADR-22): con un solo bucle (qasync), un `await` no da nada que el callback no dé, y obligaría a los
presentadores y a sus tests a montar un bucle de asyncio. Lo que el editor contesta es JSON (dict, list, bool, None);
por eso `Json` es `Any`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

if TYPE_CHECKING:
    from .estilo import EstadoFormato

Json: TypeAlias = Any
Respuesta: TypeAlias = Callable[[Json], None]
# Hace algo dentro de `ms` milisegundos, en el hilo de la interfaz (QTimer.singleShot en la ventana).
Programador: TypeAlias = Callable[[int, Callable[[], None]], None]


# ---------------------------------------------------------------------------------------------------------
# El editor, por áreas (ADR-20, `AUDITORIA_CODIGO.md` §C.4)
# ---------------------------------------------------------------------------------------------------------


class EditorFurigana(Protocol):
    def activar_furigana_al_escribir(self, activo: bool) -> None: ...

    # Añadir furigana: el editor da el contenido seleccionado (todo el documento si no hay selección) con la
    # versión del documento; solo se reemplaza si la versión y la selección siguen igual.
    def pedir_seleccion_para_furigana(self, respuesta: Respuesta) -> None:
        """Contesta {contenido, version} o None. El contenido es opaco para el presentador."""
        ...

    def terminar_pedido_furigana(self, version: int, contenido: str | None, respuesta: Respuesta) -> None:
        """Pone el contenido nuevo (None = no hay nada que cambiar) y contesta si se aplicó."""
        ...

    # Furigana al escribir con el IME (señal `furigana_pedido`; en la 6i.4, también la lectura nueva tras Retroceso).
    def pedir_texto_pendiente(self, ident: int, respuesta: Respuesta) -> None:
        """Contesta {texto, kana} del pendiente `ident` o None."""
        ...

    def poner_furigana_pendiente(self, ident: int, contenido: str) -> None: ...

    # Por palabra y por selección.
    def lectura_de_la_palabra(self, respuesta: Respuesta) -> None:
        """La palabra con furigana junto al cursor (o bajo el clic): {base, lectura} o None."""
        ...

    def poner_lectura(self, palabra: str, lectura: str) -> None:
        """Cambia la lectura de la palabra junto al cursor (lectura vacía = sin furigana)."""
        ...

    def texto_seleccionado(self, respuesta: Respuesta) -> None:
        """Contesta {texto, multilinea} de la selección o None."""
        ...

    def poner_lectura_a_seleccion(self, texto: str, lectura: str) -> None: ...

    def quitar_furigana(self, respuesta: Respuesta) -> None:
        """Quita el furigana de la selección o de la palabra junto al cursor; contesta si quitó algo."""
        ...


class EditorVista(Protocol):
    """Vista y página: lo que no cambia el documento."""

    def aplicar_vertical(self, vertical: bool) -> None: ...

    def modo_pagina(self, activo: bool) -> None: ...

    def poner_zoom_vista(self, zoom: float) -> None: ...

    def mostrar_marcas(self, visibles: bool) -> None: ...

    def tablas_busqueda(self, tablas: dict[str, dict[str, str]]) -> None: ...

    def configurar_pagina(self, medidas: dict[str, int | float]) -> None: ...

    def info_paginas(self, respuesta: Respuesta) -> None:
        """Contesta {activo, paginas, actual} o None."""
        ...

    def ir_a_pagina(self, n: int, respuesta: Respuesta) -> None:
        """El cursor al principio de la hoja `n`; contesta False si el IME está componiendo."""
        ...

    def datos_estadisticas(self, respuesta: Respuesta) -> None:
        """Contesta {documento, seleccion}."""
        ...

    def datos_estadisticas_con_paginas(self, respuesta: Respuesta) -> None:
        """Lo mismo, con {paginas: info de las hojas}."""
        ...


class EditorFormato(Protocol):
    """Formato de la selección. Todas las consultas contestan un código de resultado o un estado."""

    def alternar_formato(self, clave: str, respuesta: Respuesta) -> None: ...

    def quitar_formato(self, respuesta: Respuesta) -> None: ...

    def resaltar(self, ident: str, respuesta: Respuesta) -> None: ...

    def quitar_resaltado(self, respuesta: Respuesta) -> None: ...

    def colorear(self, ident: str, respuesta: Respuesta) -> None: ...

    def quitar_color(self, respuesta: Respuesta) -> None: ...

    def poner_espaciado(self, valor: str, respuesta: Respuesta) -> None:
        """`valor` en CSS («0.1em»); vacío = sin espaciado propio."""
        ...

    def poner_fuente(self, familia: str, respuesta: Respuesta) -> None: ...

    def poner_tamano(self, puntos: int, respuesta: Respuesta) -> None: ...

    def aplicar_estilo(self, ident: str, respuesta: Respuesta) -> None: ...

    def estado_formato(self, respuesta: Respuesta) -> None:
        """El formato de la selección: negrita, subrayado, bouten, tachado, tcy, espaciado, fuente, tamano, estilo."""
        ...

    def estado_y_usos(self, respuesta: Respuesta) -> None:
        """Contesta {estado: formato de la selección, usos: veces que se usa cada dato del documento}."""
        ...

    def usos_datos(self, respuesta: Respuesta) -> None: ...

    def formato_para_estilo(self, respuesta: Respuesta) -> None:
        """Lo que la selección tiene distinto de su estilo: {estilo, cambios} o None."""
        ...

    def textos_para_convertir(self, respuesta: Respuesta) -> None:
        """Los trozos de texto de la selección, sin las palabras con furigana: {textos, rubies} o None."""
        ...

    def aplicar_conversion(self, nuevos: list[str], respuesta: Respuesta) -> None: ...

    def cifras_en_horizontal(self, respuesta: Respuesta) -> None: ...

    def insertar_simbolo(self, abre: str, cierra: str) -> None: ...

    def insertar_salto(self, respuesta: Respuesta) -> None: ...


class EditorDatos(Protocol):
    """Datos del documento: resaltados, colores, estilos, tamaño del furigana y numeración."""

    def aplicar_css_datos(self, css: str) -> None: ...

    def configurar_numeracion(self, numeracion: dict[str, Any]) -> None: ...

    def olvidar_datos(self, resaltados: list[str], colores: list[str], estilos: list[str]) -> None:
        """Quita del texto lo que usaba un dato que se ha borrado."""
        ...


class EditorAnalisis(Protocol):
    """Análisis gramatical y esquema de navegación."""

    def aplicar_css_analisis(self, css: str) -> None: ...

    def modo_analisis(self, modo: str) -> None: ...

    def mostrar_categorias(self, visibles: list[str]) -> None: ...

    def analisis_disponible(self, respuesta: Respuesta) -> None: ...

    def datos_analisis(self, respuesta: Respuesta) -> None:
        """Contesta {texto, cortes, version} o None."""
        ...

    def pintar_analisis(self, version: int, tramos: list[Any], respuesta: Respuesta) -> None:
        """Pinta los tramos; contesta False si el texto cambió desde `version`."""
        ...

    def borrar_analisis(self) -> None: ...

    def esquema(self, respuesta: Respuesta) -> None:
        """Contesta la lista de títulos."""
        ...

    def ir_a_titulo(self, linea: int, texto: str, respuesta: Respuesta) -> None: ...


class EditorDocumento(Protocol):
    """El documento entero (F3.3): abrir, guardar, exportar y la copia de autorrecuperación. No se omite antes de que
    cargue el editor (salvo `dar_foco`), como antes."""

    def html_documento(self, respuesta: Respuesta) -> None:
        """El contenido para guardar o exportar (sin lo que no es del documento: anclas, marcas, hojas)."""
        ...

    def html_actual(self, respuesta: Respuesta) -> None:
        """El contenido tal como está, sin tocar el documento: para la copia (no molesta al IME a media palabra)."""
        ...

    def poner_contenido(self, contenido: str, respuesta: Respuesta) -> None:
        """Sustituye el documento entero y pone el foco en el editor; contesta cuando ya está puesto."""
        ...

    def quitar_foco(self, respuesta: Respuesta) -> None:
        """Antes de imprimir el PDF, para que no salga el cursor; contesta cuando ya no tiene el foco."""
        ...

    def dar_foco(self) -> None: ...


class EditorPrincipal(EditorFurigana, EditorVista, Protocol):
    """Lo que necesita `MainPresenter`."""


class EditorEstilo(EditorFormato, EditorDatos, Protocol):
    """Lo que necesita `StylePresenter`."""


class Editor(EditorPrincipal, EditorEstilo, EditorAnalisis, EditorDocumento, Protocol):
    """El editor entero: lo implementa un solo adaptador (`ui.adaptadores.EditorPuente`)."""


# ---------------------------------------------------------------------------------------------------------
# Lo que hay detrás de Qt
# ---------------------------------------------------------------------------------------------------------


class Ajustes(Protocol):
    """Preferencias de la vista (`QSettings`): solo se guardan; se leen al construir la ventana."""

    def guardar(self, clave: str, valor: object) -> None: ...


class PuertoTrabajos(Protocol):
    """Trabajos en segundo plano con turno (`ui.trabajos.Trabajos`): de cada clave solo vale el último."""

    def lanzar(
        self,
        clave: str,
        funcion: Callable[[], Any],
        al_terminar: Callable[[Any], None],
        al_fallar: Callable[[Exception], None],
    ) -> int: ...

    def descartar(self, clave: str) -> bool: ...


class PuertoDiccionario(Protocol):
    """El diccionario personal (RF-13): copia de las entradas activas y guardar + activar."""

    def entradas(self) -> dict[str, str]: ...

    def guardar(self, entradas: dict[str, str]) -> None:
        """Escribe el archivo y activa las entradas. Lanza OSError si no puede escribir."""
        ...


# ---------------------------------------------------------------------------------------------------------
# Las vistas
# ---------------------------------------------------------------------------------------------------------


class VistaBase(Protocol):
    def enfocar_editor(self) -> None: ...

    def editor_cargado(self) -> bool:
        """Hasta que carga `editor.html` no hay funciones del editor que llamar."""
        ...

    def mostrar_aviso(self, texto: str, ms: int = 4000) -> None:
        """Mensaje temporal en la barra de estado."""
        ...

    def mostrar_error(self, titulo: str, error: Exception) -> None: ...


class VistaDeModo(Protocol):
    """Lo que se lee de los interruptores de Ver (vertical, modo página)."""

    def es_vertical(self) -> bool: ...

    def modo_pagina_marcado(self) -> bool: ...

    def modo_pagina_permitido(self) -> bool:
        """El modo página es solo horizontal: en vertical el interruptor está desactivado."""
        ...


class VistaPrincipal(VistaBase, VistaDeModo, Protocol):
    def poner_titulo(self, titulo: str, guardado: str) -> None: ...

    def poner_recuento(self, texto: str) -> None: ...

    def mostrar_estadisticas(self, tabla: str) -> None: ...

    def poner_pagina(self, texto: str | None) -> None:
        """«Página X de Y» en la barra de estado; None = ocultarlo."""
        ...

    def pedir_pagina(self, total: int, actual: int) -> int | None:
        """Diálogo «Ir a página». Devuelve la hoja, o None si se cancela. Devuelve el foco al editor."""
        ...

    def activar_modo_pagina(self) -> None: ...

    def permitir_modo_pagina(self, permitido: bool) -> None: ...

    def alternar_marcas(self) -> None: ...

    def poner_zoom_qt(self, factor: float) -> None: ...

    def empezar_espera(self, mensaje: str) -> None:
        """Cursor de espera y mensaje: un trabajo largo en segundo plano."""
        ...

    def terminar_espera(self, habia_espera: bool) -> None: ...

    def reiniciar_recuento(self) -> None:
        """Vuelve a empezar la espera de 300 ms antes de contar los caracteres."""
        ...

    def reiniciar_paneles(self) -> None:
        """Vuelve a empezar la espera de 600 ms antes de rehacer los paneles."""
        ...

    def pedir_lectura(
        self, titulo: str, palabra: str, candidatas: list[str], vacia_quita: bool
    ) -> tuple[str, bool] | None:
        """Diálogo de lectura. Devuelve (lectura, recordar), o None si se cancela."""
        ...

    def pedir_diccionario(self, entradas: dict[str, str]) -> dict[str, str] | None: ...


class VistaEstilo(VistaBase, VistaDeModo, Protocol):
    def llenar_menu_resaltados(self) -> None: ...

    def llenar_menu_colores(self) -> None: ...

    def refrescar_datos(self) -> None:
        """Rehace los menús de resaltados y colores, el desplegable de estilos y las marcas del tamaño del furigana."""
        ...

    def mostrar_formato(self, formato: EstadoFormato) -> None:
        """Pone la barra de formato tal como está la selección."""
        ...

    def pedir_estilos(
        self, estilos: list[dict[str, Any]], base: dict[str, Any], usos: dict[str, int]
    ) -> list[dict[str, Any]] | None: ...

    def pedir_resaltados(
        self, filas: list[dict[str, Any]], usos: dict[str, int] | None
    ) -> list[dict[str, Any]] | None: ...

    def pedir_colores(
        self, filas: list[dict[str, Any]], usos: dict[str, int] | None
    ) -> list[dict[str, Any]] | None: ...

    def pedir_numeracion(self, numeracion: dict[str, Any]) -> dict[str, Any] | None: ...


class VistaArchivo(VistaBase, Protocol):
    """Los diálogos de archivo y el PDF (F3.3): la vista los abre; qué hacer con la respuesta lo decide
    `FilePresenter`."""

    def pedir_ruta_abrir(self, titulo: str, filtro: str) -> str | None:
        """Diálogo Abrir. Devuelve la ruta elegida, o None si se cancela."""
        ...

    def pedir_ruta_guardar(self, titulo: str, propuesta: str, filtro: str) -> str | None:
        """Diálogo Guardar (`propuesta`: nombre y carpeta de partida; vacío = el de siempre). None = cancelar."""
        ...

    def preguntar_guardar_cambios(self) -> str | None:
        """Cambios sin guardar (RF-17): «guardar», «descartar», o None si se cancela."""
        ...

    def preguntar_recuperacion(self, nombre: str, fecha: str) -> str | None:
        """Una copia de un cierre brusco (RF-19): «recuperar», «descartar», o None («Ahora no»)."""
        ...

    def mostrar_advertencia(self, titulo: str, texto: str) -> None: ...

    def preparar_pdf(self) -> None:
        """El PDF sale en tema claro y al 100 % (RF-21): fondo blanco y zoom de Qt a 1."""
        ...

    def imprimir_pdf(self, ruta: str) -> None:
        """Imprime el editor en `ruta` (A4 de `pagina.py`); la vista avisa al terminar (`pdf_terminado`)."""
        ...

    def restaurar_tras_pdf(self) -> None:
        """Devuelve a la vista el fondo del tema y su zoom."""
        ...


class VistaAnalisis(VistaBase, Protocol):
    def analisis_habilitado(self) -> bool:
        """¿Admite el motor web el análisis (CSS.highlights)?"""
        ...

    def analisis_abierto(self) -> bool: ...

    def navegacion_abierta(self) -> bool: ...

    def modo_analisis(self) -> str: ...

    def categorias_visibles(self) -> list[str]: ...

    def terminaciones(self) -> bool: ...

    def poner_recuento_analisis(self, recuento: dict[str, int] | None) -> None: ...

    def desactivar_analisis(self, motivo: str) -> None: ...

    def poner_esquema(self, titulos: list[Any]) -> None: ...
