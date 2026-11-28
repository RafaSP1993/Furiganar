"""Presentador del análisis gramatical y del esquema de navegación (RF-37, RF-38). No importa Qt.

El análisis va en segundo plano con turno (`PuertoTrabajos`): solo se pinta el último pedido y, en el editor, solo
si el texto no ha cambiado desde entonces (`pintar_analisis` compara la versión).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import gramatica
from .estado import EstadoDocumento
from .puertos import Ajustes, EditorAnalisis, Programador, PuertoTrabajos, VistaAnalisis

# Los paneles que se rehacen solos al escribir (análisis y navegación) esperan ~600 ms después del último cambio
# y solo por debajo de este tamaño (en caracteres, como el recuento); por encima, con su botón (sección 8.4).
LIMITE_PANELES = 20_000
REINTENTOS_ANALISIS = 3  # veces que se vuelve a pedir el texto si se escribió mientras se analizaba
ESPERA_REINTENTO_MS = 200


class AnalysisPresenter:
    def __init__(
        self,
        editor: EditorAnalisis,
        vista: VistaAnalisis,
        estado: EstadoDocumento,
        ajustes: Ajustes,
        trabajos: PuertoTrabajos,
        programar: Programador,
        *,
        analizar_documento: Callable[..., list[Any]] = gramatica.analizar_documento,
        recuento: Callable[[list[Any]], dict[str, int]] = gramatica.recuento,
        css_analisis: Callable[[], str] = gramatica.css_analisis,
    ) -> None:
        self.editor, self.vista, self.estado = editor, vista, estado
        self.ajustes, self.trabajos, self.programar = ajustes, trabajos, programar
        self._analizar_documento, self._recuento, self._css_analisis = analizar_documento, recuento, css_analisis
        self.recuento_analisis: dict[str, int] | None = None  # None = no hay análisis
        self._reintentos = 0

    # ---------- análisis gramatical ----------

    def preparar(self) -> None:
        """Al cargar el editor: colores, modo y categorías; y si el motor admite CSS.highlights."""
        self.editor.aplicar_css_analisis(self._css_analisis())
        self.editor.modo_analisis(self.vista.modo_analisis())
        self.editor.mostrar_categorias(self.vista.categorias_visibles())

        def comprobar(disponible: Any) -> None:
            if not disponible:
                self.vista.desactivar_analisis(
                    "Este motor web no admite CSS.highlights: el análisis no está disponible."
                )

        self.editor.analisis_disponible(comprobar)

    def analizar(self) -> None:
        """Pide el texto al editor, lo analiza y pinta el resultado."""
        if self.vista.editor_cargado() and self.vista.analisis_habilitado():
            self.editor.datos_analisis(self._al_recibir_texto)

    def _al_recibir_texto(self, datos: Any) -> None:
        """Analiza en segundo plano; solo se pinta el último pedido (turno) y, en el editor, solo si el texto no
        ha cambiado desde entonces."""
        if not datos:
            return
        texto, cortes, version = datos["texto"], datos["cortes"], int(datos["version"])
        terminaciones = self.vista.terminaciones()

        def analizar() -> tuple[list[Any], dict[str, int]]:  # en el hilo del trabajo: sin Qt
            tramos = self._analizar_documento(texto, cortes, terminaciones)
            return tramos, self._recuento(tramos)

        def al_terminar(resultado: tuple[list[Any], dict[str, int]]) -> None:
            tramos, recuento = resultado

            def al_pintar(ok: Any) -> None:
                if ok:
                    self._reintentos = 0
                    self.recuento_analisis = recuento
                    self.vista.poner_recuento_analisis(recuento)
                elif self._reintentos < REINTENTOS_ANALISIS:
                    # Se escribió algo mientras se analizaba: las posiciones ya no valen. Se vuelve a pedir el
                    # texto enseguida.
                    self._reintentos += 1
                    self.programar(ESPERA_REINTENTO_MS, self.analizar)

            self.editor.pintar_analisis(version, tramos, al_pintar)

        def al_fallar(error: Exception) -> None:  # p. ej. falta el diccionario de MeCab en el ejecutable
            self.vista.mostrar_error("No se pudo analizar el texto", error)

        self.trabajos.lanzar("analisis", analizar, al_terminar, al_fallar)

    def borrar(self) -> None:
        self.trabajos.descartar("analisis")  # un análisis en marcha ya no se pinta
        self.editor.borrar_analisis()
        self.recuento_analisis = None
        self.vista.poner_recuento_analisis(None)

    def categorias_cambiadas(self, visibles: list[str]) -> None:
        self.editor.mostrar_categorias(visibles)
        self.ajustes.guardar("analisis/visibles", visibles)

    def modo_cambiado(self, modo: str) -> None:
        self.editor.modo_analisis(modo)
        self.ajustes.guardar("analisis/modo", modo)

    def terminaciones_cambiadas(self, incluir: bool) -> None:
        self.ajustes.guardar("analisis/terminaciones", incluir)
        if self.recuento_analisis is not None:  # cambia cómo se agrupa: se rehace
            self.analizar()

    def al_abrir_panel_analisis(self, abierto: bool) -> None:
        """Al abrir el panel se analiza, si no hay análisis: es lo que se espera ver."""
        if abierto and self.recuento_analisis is None:
            self.analizar()

    def al_cargar_documento(self) -> None:
        """Con otro documento en el editor: si el panel está abierto, sale analizado; y el esquema, al día."""
        if self.vista.analisis_abierto():
            self.analizar()
        if self.vista.navegacion_abierta():
            self.actualizar_esquema()

    # ---------- esquema de navegación ----------

    def actualizar_esquema(self) -> None:
        if self.vista.editor_cargado():
            self.editor.esquema(lambda titulos: self.vista.poner_esquema(titulos or []))

    def al_abrir_panel_navegacion(self, abierto: bool) -> None:
        if abierto:
            self.actualizar_esquema()

    def ir_a_titulo(self, linea: int, texto: str) -> None:
        def tras(encontrado: Any) -> None:
            if not encontrado:
                self.vista.mostrar_aviso("Ese título ya no está en el documento.")
                self.actualizar_esquema()

        self.vista.enfocar_editor()
        self.editor.ir_a_titulo(int(linea), texto, tras)

    # ---------- los dos paneles al escribir ----------

    def paneles_al_dia(self) -> bool:
        """¿Hay algún panel abierto que se rehaga solo al escribir?"""
        analisis = self.vista.analisis_abierto() and self.recuento_analisis is not None
        return analisis or self.vista.navegacion_abierta()

    def actualizar_paneles(self) -> None:
        """Tras una pausa al escribir: rehace el análisis gramatical (si lo hay) y el esquema. Por encima de
        LIMITE_PANELES caracteres no se hace solo: cada panel tiene su botón (Analizar, Actualizar)."""
        if self.estado.caracteres > LIMITE_PANELES:
            return
        if self.vista.navegacion_abierta():
            self.actualizar_esquema()
        if self.vista.analisis_abierto() and self.recuento_analisis is not None:
            self.analizar()
