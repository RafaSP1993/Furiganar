"""Ventana principal: QWebEngineView con el editor contenteditable + menús."""
import json
from pathlib import Path

from PySide6.QtCore import (
    QMarginsF,
    QPoint,
    QSettings,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeySequence,
    QPageLayout,
    QPageSize,
)
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
)

from .. import (
    __version__,
    diccionario,
    gramatica,
    pagina,
    recuperacion,
)
from ..log import get_logger
from ..presenters import (
    FILTRO,  # noqa: F401  (se re-exportan: eran de esta ventana)
    FILTRO_TEXTO,  # noqa: F401
    LIMITE_ESPERA,  # noqa: F401  (se re-exporta: lo usan las pruebas)
    LIMITE_PANELES,  # noqa: F401
    ZOOM_MAX,  # noqa: F401
    ZOOM_MIN,  # noqa: F401
    ZOOM_PASO,  # noqa: F401
    AnalysisPresenter,
    EstadoDocumento,
    EstadoFormato,
    FilePresenter,
    MainPresenter,
    StylePresenter,
)
from ..presenters.textos import tabla_estadisticas, texto_recuento
from ..services.autorrecuperacion import AutoRecoveryService
from ..services.recientes import RecentFilesService
from . import actions
from .actions import FORMATOS
from .adaptadores import AjustesQt, DiccionarioPersonalEnDisco, EditorWeb
from .candado import CandadoQt
from .dialogos import (
    DialogoColoresTexto,
    DialogoDiccionario,
    DialogoEstilos,
    DialogoLectura,
    DialogoNumeracion,
    DialogoResaltados,
)
from .find_bar import FindBar
from .panel_analisis import PanelAnalisis
from .panel_navegacion import PanelNavegacion
from .trabajos import Trabajos

logger = get_logger(__name__)

EDITOR_HTML = Path(__file__).parent / "editor.html"
# Autorrecuperación (Fase 6g): cada cuánto se deja una copia si hay cambios.
AUTOGUARDADO_MS = 60_000
# Los paneles que se rehacen solos al escribir (análisis y navegación) esperan esto tras el último cambio; el
# límite de tamaño (LIMITE_PANELES) es del presentador.
PAUSA_PANELES_MS = 600
# Fondo de la vista mientras carga la página (el mismo --fondo del CSS): sin destello blanco.
FONDOS = {"claro": "#eeece7", "sepia": "#e8dfcc", "oscuro": "#1b1b1d"}


def _abierto(panel) -> bool:
    """¿Está abierto el panel (el usuario no lo ha cerrado)?

    No sirve isVisible(): da False si la ventana no se ve (minimizada, o en la
    prueba de Qt, que la abre sin pintarla), y el panel sigue abierto.
    isHidden() solo mira si al panel lo han ocultado (cerrado, o el modo
    concentración)."""
    return not panel.isHidden()


def _cifra(n: int) -> str:
    """1234 -> «1.234», como se escriben los números en español."""
    return f"{n:,}".replace(",", ".")


def _del_estado(nombre: str) -> property:
    """Un campo del estado del documento (`EstadoDocumento`) con el nombre de siempre de la ventana."""
    return property(
        lambda self: getattr(self._estado, nombre),
        lambda self, valor: setattr(self._estado, nombre, valor),
    )


class _EditorPage(QWebEnginePage):
    """Página web que reenvía los mensajes de consola JS al logger de Python."""

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:
        msg = f"JS ({sourceID}:{lineNumber}): {message}"
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            logger.error(msg)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel:
            logger.warning(msg)
        else:
            logger.debug(msg)


class EditorView(QWebEngineView):
    """Vista web que avisa del clic derecho en lugar de mostrar el menú de Chromium.

    contextMenuEvent llega después de que la página haya procesado el clic
    (el JS ya sabe sobre qué palabra se pulsó), a diferencia del modo
    CustomContextMenu de Qt, que lo intercepta antes.
    """

    menu_pedido = Signal(QPoint)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setPage(_EditorPage(self))

    def contextMenuEvent(self, event) -> None:
        self.menu_pedido.emit(event.pos())


class MainWindow(QMainWindow):
    # El estado del documento vive en `EstadoDocumento` (lo comparten los presentadores); la ventana lo ve con
    # los nombres de siempre, para no tocar menús, diálogos ni pruebas (H-27).
    path = _del_estado("path")
    dirty = _del_estado("dirty")
    datos = _del_estado("datos")  # datos del documento (se guardan con él): resaltados, colores, estilos…
    resaltado_actual = _del_estado("resaltado_actual")
    color_actual = _del_estado("color_actual")
    _cambios = _del_estado("cambios")  # sube con cada cambio del documento
    _cambios_copia = _del_estado("cambios_copia")  # los que tenía la última copia
    _caracteres = _del_estado("caracteres")  # los del último recuento (para el umbral de los paneles)

    @property
    def zoom(self) -> float:
        return self._principal.zoom

    @zoom.setter
    def zoom(self, valor: float) -> None:
        self._principal.zoom = valor

    @property
    def id_recuperacion(self) -> str:  # el de esta ventana: da nombre a sus copias y a su candado
        return self._copias.ident

    @property
    def carpeta_recuperacion(self) -> Path:
        return self._copias.carpeta

    @property
    def recuento_analisis(self) -> dict[str, int] | None:  # None = no hay análisis
        return self._analisis.recuento_analisis

    @recuento_analisis.setter
    def recuento_analisis(self, valor: dict[str, int] | None) -> None:
        self._analisis.recuento_analisis = valor

    def __init__(self, carpeta_recuperacion: Path | None = None) -> None:
        """carpeta_recuperacion: dónde dejar las copias de autorrecuperación (por
        defecto, la carpeta de datos de la app; las pruebas ponen otra)."""
        super().__init__()
        self._estado = EstadoDocumento()
        self._cargado = False  # hasta que carga editor.html no hay funciones JS que llamar
        # MeCab, el modelo y el análisis gramatical van en segundo plano (Fase 2).
        self._trabajos = Trabajos(self)
        self._espera_activa = False  # cursor de espera puesto por un trabajo largo

        self.view = EditorView(self)
        # El editor avisa de cada modificación cambiando su título a "mod:N".
        self.view.titleChanged.connect(self._on_title_changed)
        self.view.load(QUrl.fromLocalFile(str(EDITOR_HTML)))
        self.view.menu_pedido.connect(self._menu_contextual)
        self.view.page().pdfPrintingFinished.connect(self._pdf_terminado)
        self.setCentralWidget(self.view)

        self.find_bar = FindBar(self, self._js_json)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.find_bar)

        # Preferencias de la vista (no se guardan en el documento).
        self.ajustes = QSettings("FuriEdit", "FuriEdit")
        zoom_inicial = float(self.ajustes.value("vista/zoom", 1.0))
        self.tema = str(self.ajustes.value("vista/tema", "sistema"))
        self.view.loadFinished.connect(lambda _ok: self._al_cargar_editor())

        # La ventana se abre donde se cerró (tamaño, posición y si estaba maximizada).
        geometria = self.ajustes.value("ventana/geometria")
        if geometria is None or not self.restoreGeometry(geometria):
            self.resize(900, 650)
        self._geometria_previa = None  # la de antes del modo concentración

        # Diccionario personal: lecturas fijas del usuario, en su carpeta de datos.
        carpeta = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        self.ruta_diccionario = Path(carpeta) / "diccionario.json"
        diccionario.activar(diccionario.cargar(self.ruta_diccionario))

        # Autorrecuperación (Fase 6g): esta ventana deja sus copias con su id, y
        # un candado (QLockFile) dice a otro FuriEdit que la ventana sigue abierta (F3.3: en services/).
        carpeta_copias = Path(carpeta_recuperacion or Path(carpeta) / recuperacion.CARPETA)
        self._copias = AutoRecoveryService(carpeta_copias, CandadoQt)
        self._copias.tomar_candado()
        self._timer_copia = QTimer(self)
        self._timer_copia.setInterval(AUTOGUARDADO_MS)
        self._timer_copia.timeout.connect(self._autoguardar)
        self._timer_copia.start()
        # Análisis gramatical y navegación: se rehacen tras una pausa al escribir.
        self._timer_paneles = QTimer(self)
        self._timer_paneles.setSingleShot(True)
        self._timer_paneles.setInterval(PAUSA_PANELES_MS)
        self._timer_paneles.timeout.connect(self._actualizar_paneles)

        # Recuento de caracteres: se pide ~300 ms después del último cambio,
        # no en cada tecla.
        self._timer_recuento = QTimer(self)
        self._timer_recuento.setSingleShot(True)
        self._timer_recuento.setInterval(300)
        self._timer_recuento.timeout.connect(self._contar)

        # Presentadores (ADR-20): deciden; esta ventana pinta. El editor se les da por el puerto `EditorWeb`
        # (hoy JS por runJavaScript; en la 6i.3, el puente QWebChannel).
        editor = EditorWeb(self._js, self._js_json, self._js_valor)
        ajustes = AjustesQt(self.ajustes)
        programar = QTimer.singleShot
        self._analisis = AnalysisPresenter(editor, self, self._estado, ajustes, self._trabajos, programar)
        self._principal = MainPresenter(
            editor, self, self._estado, ajustes, self._trabajos, DiccionarioPersonalEnDisco(self.ruta_diccionario),
            programar, zoom=zoom_inicial,
            pedir_formato=lambda: self._estilo.pedir_formato(),
            paneles_al_dia=lambda: self._analisis.paneles_al_dia(),
        )
        self._estilo = StylePresenter(editor, self, self._estado, self._principal.marcar_modificado)
        # Archivos y autorrecuperación (F3.3): las copias y los recientes son servicios sin Qt (services/).
        self._archivo = FilePresenter(
            editor, self, self._estado, RecentFilesService(ajustes), self._copias, programar,
            aplicar_datos=self._aplicar_datos, al_cambiar_de_documento=self._al_cambiar_de_documento,
            tras_cargar=self._tras_cargar_contenido, actualizar_titulo=self._update_title,
            marcar_modificado=self._marcar_modificado,
        )

        self._build_panel_analisis()
        self._build_panel_navegacion()
        actions.construir_menus(self)
        actions.construir_barra_herramientas(self)
        actions.construir_barra_estado(self)
        # Con la barra de menús oculta (modo concentración) sus atajos dejan de
        # funcionar; añadiendo las acciones también a la ventana siguen activos.
        actions.registrar_atajos(self, self.menuBar())
        QApplication.styleHints().colorSchemeChanged.connect(
            lambda _esquema: self.tema == "sistema" and self._aplicar_tema()
        )
        self._aplicar_tema()
        self._update_title()

    # ---------- menús y barras: se construyen en actions.py (F3.2) ----------

    def _llenar_combo_estilos(self) -> None:
        actions.llenar_combo_estilos(self)

    def llenar_menu_resaltados(self) -> None:
        """Los resaltados del documento, cada uno con su color y su nombre."""
        actions.llenar_menu_resaltados(self)

    def _resaltado(self, ident: str) -> dict | None:
        return next((r for r in self.datos["resaltados"] if r["id"] == ident), None)

    def llenar_menu_colores(self) -> None:
        """Los colores del texto del documento, con su tono claro de muestra."""
        actions.llenar_menu_colores(self)

    # ---------- vista ----------

    def _al_cargar_editor(self) -> None:
        self._cargado = True
        self._aplicar_vista()
        self._aplicar_auto()
        self._aplicar_tema()
        self._aplicar_datos()
        # Tablas para buscar ignorando el ancho o el tipo de kana (6f) y la página fija (6g): las del PDF.
        self._principal.preparar_editor()
        self._aplicar_pagina()  # también el zoom
        self._aplicar_marcas(self.acc_marcas.isChecked())
        self._contar()
        self._pedir_formato()
        self._preparar_analisis()
        if _abierto(self.panel_navegacion):
            self.actualizar_esquema()
        self._archivo.al_cargar_editor()  # ¿quedaron copias de un cierre brusco? (una vez)

    def _aplicar_auto(self) -> None:
        self._principal.aplicar_furigana_al_escribir(self.acc_auto.isChecked())

    def _aplicar_vista(self) -> None:
        """Orientación del texto: lo decide `MainPresenter`; esta ventana solo pinta (ADR-20)."""
        self._principal.aplicar_vista()

    def _aplicar_pagina(self) -> None:
        """Ver → Modo página o continuo (Fase 6h)."""
        self._principal.aplicar_pagina()

    def _actualizar_pagina(self) -> None:
        """«Página X de Y» en la barra de estado (RF-42)."""
        self._principal.actualizar_pagina()

    def go_to_page(self) -> None:
        """Editar → Ir a página (Ctrl+G, RF-42)."""
        self._principal.ir_a_pagina()


    # ---------- formato ----------

    def apply_format(self, clave: str) -> None:
        """Pone o quita un formato en la selección (lo aplica el JS del editor)."""
        self._estilo.aplicar_formato(clave)

    def clear_format(self) -> None:
        self._estilo.quitar_formato()

    def highlight(self, ident: str) -> None:
        """Resalta la selección con ese resaltado ("" = quitar el resaltado)."""
        self._estilo.resaltar(ident)

    def set_text_color(self, ident: str) -> None:
        """Color con nombre para la selección ("" = el del texto)."""
        self._estilo.colorear(ident)

    def set_spacing(self, em: float) -> None:
        """Espaciado entre caracteres de la selección (0 = sin espaciado propio)."""
        self._estilo.poner_espaciado(em)

    # ---------- escritura en japonés (Fase 6f) ----------

    def convert_chars(self, tipo: str) -> None:
        """Formato → Tipo de carácter (conversion.py)."""
        self._estilo.convertir_caracteres(tipo)

    def set_tcy(self) -> None:
        """Formato → Cifras en horizontal (縦中横): pone o quita, de 2 a 4 cifras."""
        self._estilo.cifras_en_horizontal()

    def insert_symbol(self, abre: str, cierra: str = "") -> None:
        """Insertar → un símbolo (o una pareja, que envuelve la selección si la hay)."""
        self._estilo.insertar_simbolo(abre, cierra)

    # ---------- documento y página (Fase 6g) ----------

    def insert_page_break(self) -> None:
        """Insertar → Salto de página (Ctrl+Intro lo recoge el editor)."""
        self._estilo.insertar_salto_de_pagina()

    def set_furigana_size(self, pct: int) -> None:
        """Formato → Tamaño del furigana: cambia los datos del documento, no el texto."""
        self._estilo.poner_tamano_furigana(pct)

    def edit_page_numbers(self) -> None:
        """Formato → Numeración de páginas… (RF-41)."""
        self._estilo.editar_numeracion()

    def _aplicar_marcas(self, visibles: bool) -> None:
        """Ver → Mostrar marcas de formato (es de la vista: se recuerda, no se guarda)."""
        self._principal.aplicar_marcas(visibles)

    def _marcar_modificado(self) -> None:
        self._principal.marcar_modificado()

    def set_paragraph_style(self, ident: str) -> None:
        """Estilo del párrafo donde está el cursor (o de los seleccionados)."""
        self._estilo.aplicar_estilo(ident)


    def edit_styles(self) -> None:
        """Diálogo «Estilos…». El formato de la selección sirve de base para uno nuevo."""
        self._estilo.editar_estilos()

    def edit_highlights(self) -> None:
        """Nombre y color de los resaltados: cambia el documento, no el texto."""
        self._estilo.editar_resaltados()

    def edit_colors(self) -> None:
        """Nombre y tonos (claro y oscuro) de los colores del texto."""
        self._estilo.editar_colores()

    def _cambiar_tabla(self, clave: str, filas: list[dict]) -> None:
        """Pone la tabla nueva (resaltados, colores o estilos) en los datos del documento."""
        self._estilo.cambiar_tabla(clave, filas)

    def update_style_from_selection(self) -> None:
        """Lo que la selección tiene distinto de su párrafo pasa a su estilo (como en Word)."""
        self._estilo.actualizar_estilo_desde_seleccion()

    def _aplicar_datos(self) -> None:
        """Pasa al editor el CSS de los datos y rehace los menús (lo hace `StylePresenter`)."""
        self._estilo.aplicar_datos()

    def set_font_selection(self) -> None:
        """Fuente del texto seleccionado."""
        self._estilo.poner_fuente(self.combo_fuente.currentFont().family())

    def set_size_selection(self) -> None:
        """Tamaño en puntos del texto seleccionado."""
        self._estilo.poner_tamano(self.combo_tamano.currentText())


    def _pedir_formato(self) -> None:
        self._estilo.pedir_formato()

    def mostrar_formato(self, formato: EstadoFormato) -> None:
        """Pone la barra de formato tal como está la selección."""
        for accion, (_texto, clave, _letra, _teclas) in zip(self.acciones_formato, FORMATOS):
            accion.setChecked(formato.marcado(clave))
        self.acc_tcy.setChecked(formato.tcy)
        for accion, valor in self.acciones_espaciado:
            accion.setChecked(formato.espaciado_es(valor))
        familia = formato.fuente
        if familia and familia != self.combo_fuente.currentFont().family():
            self.combo_fuente.blockSignals(True)
            self.combo_fuente.setCurrentFont(QFont(familia))
            self.combo_fuente.blockSignals(False)
        texto = formato.tamano
        if texto != self.combo_tamano.currentText():
            self.combo_tamano.blockSignals(True)
            self.combo_tamano.setCurrentText(texto)
            self.combo_tamano.blockSignals(False)
        fila = self.combo_estilo.findData(formato.estilo)
        if fila != self.combo_estilo.currentIndex():
            self.combo_estilo.blockSignals(True)
            self.combo_estilo.setCurrentIndex(fila)
            self.combo_estilo.blockSignals(False)

    def set_theme(self, tema: str) -> None:
        self.tema = tema
        self._aplicar_tema()

    def _aplicar_tema(self) -> None:
        """Aplica el tema al editor (CSS) y a la ventana Qt, y lo recuerda.

        Sepia usa la ventana clara. «Según el sistema» deja que Qt siga al
        sistema y elige claro u oscuro para el editor.
        """
        E = Qt.ColorScheme
        hints = QApplication.styleHints()
        esquema = {"claro": E.Light, "sepia": E.Light, "oscuro": E.Dark}.get(self.tema, E.Unknown)
        hints.setColorScheme(esquema)
        if self.tema in FONDOS:
            css = self.tema
        else:
            css = "oscuro" if hints.colorScheme() == E.Dark else "claro"
        self.view.page().setBackgroundColor(QColor(FONDOS[css]))
        self._js(f"aplicarTema({json.dumps(css)})")
        self.ajustes.setValue("vista/tema", self.tema)

    def _modo_concentracion(self, activo: bool) -> None:
        """Pantalla completa sin menús ni barras: solo el texto (F11 / Esc)."""
        self.acc_salir_concentracion.setEnabled(activo)
        if activo:
            self._geometria_previa = self.saveGeometry()
            self._estaba_maximizada = self.isMaximized()
            self.menuBar().hide()
            self.barra_formato.hide()
            self.statusBar().hide()
            self._panel_estaba_abierto = self.panel_analisis.isVisible()
            self.panel_analisis.hide()
            self.find_bar.hide()
            self.showFullScreen()
            self._js("avisoTemporal('F11 o Esc: salir del modo concentración')")
        else:
            self.menuBar().show()
            self.barra_formato.show()
            self.statusBar().show()
            if getattr(self, "_panel_estaba_abierto", False):
                self.panel_analisis.show()
            if self._estaba_maximizada:
                self.showMaximized()
            else:
                self.showNormal()
            self._geometria_previa = None
        self.view.setFocus()

    def change_zoom(self, paso: int) -> None:
        """Zoom de la vista: paso > 0 acerca, < 0 aleja, 0 vuelve al 100 %. No toca el documento."""
        self._principal.cambiar_zoom(paso)

    def _aplicar_zoom(self) -> None:
        """El zoom de la vista (en modo página lo hace el editor; en continuo, Qt)."""
        self._principal.aplicar_zoom()

    def show_find(self, con_reemplazo: bool) -> None:
        """Muestra la barra de búsqueda con el texto seleccionado (si lo hay)."""
        self._js_json(
            "textoSeleccion()",
            lambda info: self.find_bar.mostrar(con_reemplazo, (info or {}).get("texto", "")),
        )

    def _menu_contextual(self, pos) -> None:
        """Clic derecho: opciones de furigana según lo que hay bajo el cursor."""
        actions.mostrar_menu_contextual(self, pos)

    # ---------- estado y título ----------

    def _on_title_changed(self, title: str) -> None:
        """Hoy los avisos del editor llegan por su título; en la 6i.3, por el puente (ADR-22)."""
        self._principal.al_cambiar_titulo(title)

    def _update_title(self) -> None:
        self._principal.actualizar_titulo()

    def _contar(self) -> None:
        """Pide el contenido al editor y muestra cuántos caracteres tiene (y la selección)."""
        self._principal.contar()

    def _poner_recuento(self, n: int, en_seleccion: int | None = None) -> None:
        self.poner_recuento(texto_recuento(n, en_seleccion))

    def show_statistics(self) -> None:
        """Estadísticas del documento y, si hay, de la selección (Fase 6f)."""
        self._principal.mostrar_estadisticas()

    @staticmethod
    def _tabla_estadisticas(doc: dict, sel: dict | None) -> str:
        """La tabla del diálogo (la hace `presenters.textos`)."""
        return tabla_estadisticas(doc, sel)

    def _set_content(self, html: str, path: Path | None, datos: dict | None = None) -> None:
        """Vuelca html en el editor y deja el documento como 'limpio' (lo hace `FilePresenter`)."""
        self._archivo.poner_contenido(html, path, datos)

    def _al_cambiar_de_documento(self) -> None:
        self.borrar_analisis()  # el análisis era del documento anterior
        self._principal.descartar_furigana()  # y el furigana en marcha, también

    def _tras_cargar_contenido(self) -> None:
        self._contar()
        self._analisis.al_cargar_documento()  # con el panel abierto, el documento nuevo sale analizado

    def _error(self, titulo: str, error: Exception) -> None:
        self.mostrar_error(titulo, error)

    # ---------- cerrar con cambios sin guardar (RF-17) ----------

    def closeEvent(self, event) -> None:
        if self.dirty:
            event.ignore()  # se pregunta; si se guarda o se descarta, _close_now vuelve a cerrar
            self._archivo.confirmar_descartar(self._close_now)
            return
        # En modo concentración se guarda la ventana de antes (no la pantalla completa).
        self.ajustes.setValue("ventana/geometria", self._geometria_previa or self.saveGeometry())
        self._timer_copia.stop()
        self._archivo.al_cerrar()  # cierre bien hecho: la copia sobra y el candado se suelta
        self._trabajos.esperar()  # que ningún hilo siga con MeCab al cerrar
        event.accept()

    def _close_now(self) -> None:
        self.dirty = False
        self.close()

    # ---------- furigana ----------

    def add_furigana(self) -> None:
        """Pide al editor la selección, le añade furigana en segundo plano y la reinserta."""
        self._principal.anadir_furigana()



    def _furigana_al_escribir(self, id_pendiente: int) -> None:
        """El IME acaba de confirmar un texto con kanji: se le pone furigana."""
        self._principal.al_pedir_furigana(id_pendiente)

    def edit_reading(self) -> None:
        """Cambia la lectura del furigana junto al cursor (o bajo el clic derecho)."""
        self._principal.editar_lectura()

    def manual_furigana(self) -> None:
        """Pone a mano la lectura del texto seleccionado."""
        self._principal.furigana_manual()

    def _recordar(self, palabra: str, lectura: str) -> None:
        """Guarda (o, con lectura vacía, quita) una lectura del diccionario personal."""
        self._principal.recordar(palabra, lectura)

    def edit_dictionary(self) -> None:
        self._principal.editar_diccionario()

    def _guardar_diccionario(self, entradas: dict[str, str]) -> None:
        self._principal.guardar_diccionario(entradas)

    def remove_furigana(self) -> None:
        """Quita el furigana de la selección, o el de la palabra junto al cursor."""
        self._principal.quitar_furigana()

    # ---------- la ventana como vista de los presentadores (presenters/puertos.py) ----------
    # Solo pintan o preguntan: las decisiones están en `presenters/` (ADR-20).

    def enfocar_editor(self) -> None:
        self.view.setFocus()

    def editor_cargado(self) -> bool:
        return self._cargado

    def mostrar_aviso(self, texto: str, ms: int = 4000) -> None:
        self.statusBar().showMessage(texto, ms)

    def mostrar_error(self, titulo: str, error: Exception) -> None:
        QMessageBox.warning(self, titulo, str(error))

    def es_vertical(self) -> bool:
        return self.acc_vertical.isChecked()

    def modo_pagina_marcado(self) -> bool:
        return self.acc_pagina.isChecked()

    def modo_pagina_permitido(self) -> bool:
        return self.acc_pagina.isEnabled()

    def activar_modo_pagina(self) -> None:
        self.acc_pagina.setChecked(True)

    def permitir_modo_pagina(self, permitido: bool) -> None:
        self.acc_pagina.setEnabled(permitido)
        self.boton_pagina.setToolTip(
            "Cambiar entre modo página (hojas A4 con su número) y continuo (Ctrl+Alt+P)" if permitido else
            "El modo página solo está en horizontal")

    def alternar_marcas(self) -> None:
        self.acc_marcas.toggle()

    def poner_zoom_qt(self, factor: float) -> None:
        self.view.setZoomFactor(factor)

    def poner_titulo(self, titulo: str, guardado: str) -> None:
        self.setWindowTitle(titulo)
        self.lbl_guardado.setText(guardado)

    def poner_recuento(self, texto: str) -> None:
        self.lbl_recuento.setText(texto)

    def poner_pagina(self, texto: str | None) -> None:
        if texto is None:
            self.lbl_pagina.setVisible(False)
            return
        self.lbl_pagina.setText(texto)
        self.lbl_pagina.setVisible(True)

    def pedir_pagina(self, total: int, actual: int) -> int | None:
        n, aceptado = QInputDialog.getInt(self, "Ir a página", f"Página (de 1 a {_cifra(total)}):", actual, 1, total)
        self.view.setFocus()
        return n if aceptado else None

    def mostrar_estadisticas(self, tabla: str) -> None:
        caja = QMessageBox(self)
        caja.setWindowTitle("Estadísticas")
        caja.setText(tabla)
        caja.exec()

    def empezar_espera(self, mensaje: str) -> None:
        # El trabajo va en segundo plano: el bucle de eventos sigue y el cursor se ve sin processEvents().
        if not self._espera_activa:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            self._espera_activa = True
        self.statusBar().showMessage(mensaje)

    def terminar_espera(self, habia_espera: bool) -> None:
        if habia_espera and self._espera_activa:
            QApplication.restoreOverrideCursor()
            self._espera_activa = False
            self.statusBar().clearMessage()

    def reiniciar_recuento(self) -> None:
        self._timer_recuento.start()

    def reiniciar_paneles(self) -> None:
        self._timer_paneles.start()

    def pedir_lectura(
        self, titulo: str, palabra: str, candidatas: list[str], vacia_quita: bool
    ) -> tuple[str, bool] | None:
        dialogo = DialogoLectura(self, titulo, palabra, candidatas, vacia_quita)
        if not dialogo.exec():
            return None
        return dialogo.lectura(), dialogo.recordar.isChecked()

    def pedir_diccionario(self, entradas: dict[str, str]) -> dict[str, str] | None:
        dialogo = DialogoDiccionario(self, entradas)
        return dialogo.entradas() if dialogo.exec() else None

    def refrescar_datos(self) -> None:
        self.llenar_menu_resaltados()
        self.llenar_menu_colores()
        self._llenar_combo_estilos()
        for accion, pct in self.acciones_furigana:
            accion.setChecked(pct == self.datos.get("furigana"))

    def pedir_estilos(self, estilos: list[dict], base: dict, usos: dict) -> list[dict] | None:
        dialogo = DialogoEstilos(self, estilos, base, usos)
        return dialogo.resultado() if dialogo.exec() else None

    def pedir_resaltados(self, filas: list[dict], usos: dict | None) -> list[dict] | None:
        dialogo = DialogoResaltados(self, filas, usos)
        return dialogo.resultado() if dialogo.exec() else None

    def pedir_colores(self, filas: list[dict], usos: dict | None) -> list[dict] | None:
        dialogo = DialogoColoresTexto(self, filas, usos)
        return dialogo.resultado() if dialogo.exec() else None

    def pedir_numeracion(self, numeracion: dict) -> dict | None:
        dialogo = DialogoNumeracion(self, numeracion)
        aceptado = dialogo.exec()
        self.view.setFocus()
        return dialogo.numeracion() if aceptado else None

    def analisis_habilitado(self) -> bool:
        return self.panel_analisis.widget().isEnabled()

    def analisis_abierto(self) -> bool:
        return _abierto(self.panel_analisis)

    def navegacion_abierta(self) -> bool:
        return _abierto(self.panel_navegacion)

    def modo_analisis(self) -> str:
        return self.panel_analisis.modo()

    def categorias_visibles(self) -> list[str]:
        return self.panel_analisis.visibles()

    def terminaciones(self) -> bool:
        return self.panel_analisis.terminaciones()

    def poner_recuento_analisis(self, recuento: dict[str, int] | None) -> None:
        self.panel_analisis.poner_recuento(recuento)

    def desactivar_analisis(self, motivo: str) -> None:
        self.panel_analisis.desactivar(motivo)

    def poner_esquema(self, titulos: list) -> None:
        self.panel_navegacion.poner(titulos)

    # VistaArchivo (F3.3)

    def pedir_ruta_abrir(self, titulo: str, filtro: str) -> str | None:
        nombre, _ = QFileDialog.getOpenFileName(self, titulo, "", filtro)
        return nombre or None

    def pedir_ruta_guardar(self, titulo: str, propuesta: str, filtro: str) -> str | None:
        nombre, _ = QFileDialog.getSaveFileName(self, titulo, propuesta, filtro)
        return nombre or None

    def preguntar_guardar_cambios(self) -> str | None:
        B = QMessageBox.StandardButton
        resp = QMessageBox.question(
            self,
            "Cambios sin guardar",
            "El documento tiene cambios sin guardar. ¿Quieres guardarlos?",
            B.Save | B.Discard | B.Cancel,
            B.Save,
        )
        if resp == B.Save:
            return "guardar"
        if resp == B.Discard:
            return "descartar"
        return None  # Cancel

    def preguntar_recuperacion(self, nombre: str, fecha: str) -> str | None:
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setWindowTitle("Recuperar documento")
        caja.setText(f"FuriEdit no se cerró bien la última vez. Hay una copia de «{nombre}» "
                     f"del {fecha} con cambios que no se llegaron a guardar.")
        caja.setInformativeText("¿Quieres recuperarla?")
        si = caja.addButton("Recuperar", QMessageBox.ButtonRole.AcceptRole)
        no = caja.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
        caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(si)
        caja.exec()
        if caja.clickedButton() is si:
            return "recuperar"
        if caja.clickedButton() is no:
            return "descartar"
        return None  # «Ahora no»: se queda para la próxima vez

    def mostrar_advertencia(self, titulo: str, texto: str) -> None:
        QMessageBox.warning(self, titulo, texto)

    def preparar_pdf(self) -> None:
        # Chromium pinta los márgenes de la página con el fondo de la vista:
        # en blanco mientras se exporta (con tema oscuro saldrían negros).
        self.view.page().setBackgroundColor(QColor("white"))
        # El zoom es de la vista, no del documento: el PDF sale al 100 %.
        self.view.setZoomFactor(1.0)

    def imprimir_pdf(self, ruta: str) -> None:
        # La página fija de la v1 (pagina.py): la misma que usa el modo página.
        m = pagina.MARGEN_MM
        hoja = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(m, m, m, m),
            QPageLayout.Unit.Millimeter,
        )
        self.view.page().printToPdf(ruta, hoja)

    def restaurar_tras_pdf(self) -> None:
        self._aplicar_tema()  # devuelve a la vista el fondo del tema
        self._aplicar_zoom()

    # ---------- ayuda ----------

    def show_shortcuts(self) -> None:
        """Tabla de atajos, sacada de los propios menús (siempre al día)."""
        filas = []

        def recorrer(menu, ruta: str) -> None:
            for accion in menu.actions():
                nombre = accion.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
                nombre = nombre.rstrip("…")
                if accion.menu():
                    recorrer(accion.menu(), f"{ruta}{nombre} → ")
                elif accion.shortcuts():
                    teclas = " o ".join(
                        a.toString(QKeySequence.SequenceFormat.NativeText) for a in accion.shortcuts()
                    )
                    filas.append((teclas, ruta + nombre))

        for accion in self.menuBar().actions():
            recorrer(accion.menu(), "")
        # Los del formato los recoge el editor, no Qt: no están en los menús.
        filas += [(teclas, f"Formato → {texto.replace('&', '')}")
                  for texto, _clave, _letra, teclas in FORMATOS]
        filas.append(("Ctrl+Espacio", "Formato → Quitar formato"))
        filas.append(("Ctrl+Intro", "Insertar → Salto de página"))
        filas.append(("Ctrl+Mayús+8", "Ver → Mostrar marcas de formato"))
        filas += [
            ("Doble clic", "Furigana → Editar lectura (sobre una palabra con furigana)"),
            ("Esc", "Salir del modo concentración / cerrar la búsqueda"),
            ("Alt+Mayús", "Cambiar al teclado japonés (Windows)"),
        ]
        tabla = "".join(
            f"<tr><td style='padding:2px 16px 2px 0'><b>{t}</b></td><td>{d}</td></tr>"
            for t, d in filas
        )
        caja = QMessageBox(self)
        caja.setWindowTitle("Atajos de teclado")
        caja.setText(f"<table>{tabla}</table>")
        caja.exec()

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "Acerca de FuriEdit",
            f"<h3>FuriEdit {__version__}</h3>"
            "<p>Editor de texto japonés con furigana sobre los kanjis.<br>"
            "Lo que ves es lo que se guarda: un archivo HTML estándar.</p>"
            "<p>Hecho con PySide6 (Qt, LGPLv3), fugashi (MeCab) y unidic-lite (UniDic).<br>"
            "El modelo de lecturas se entrenó con el corpus Tanaka (CC BY), KWDLC y el corpus anotado de "
            "Wikipedia (CC BY-SA 4.0) de ku-nlp.</p>",
        )

    # ---------- análisis gramatical (Fase 6d) ----------

    def _build_panel_analisis(self) -> None:
        """Panel a la derecha, cerrado al empezar (Ver → Análisis gramatical)."""
        visibles = self.ajustes.value("analisis/visibles", gramatica.CLAVES)
        visibles = [visibles] if isinstance(visibles, str) else list(visibles or [])  # QSettings y listas de 1
        self.panel_analisis = PanelAnalisis(
            self,
            visibles,
            str(self.ajustes.value("analisis/modo", "fondo")),
            self.ajustes.value("analisis/terminaciones", True, type=bool),
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.panel_analisis)
        self.panel_analisis.hide()
        p = self.panel_analisis
        p.analizar.connect(self.analizar_gramatica)
        p.borrar.connect(self.borrar_analisis)
        p.categorias_cambiadas.connect(self._categorias_analisis)
        p.modo_cambiado.connect(self._modo_analisis)
        p.terminaciones_cambiadas.connect(self._terminaciones_analisis)

        self.acc_analisis = p.toggleViewAction()
        actions.rotular_accion_analisis(self.acc_analisis)
        # Al abrir el panel se analiza, si no hay análisis: es lo que se espera ver.
        self.acc_analisis.toggled.connect(self._analisis.al_abrir_panel_analisis)

    def _preparar_analisis(self) -> None:
        """Al cargar el editor: colores, modo y categorías; y si el motor admite CSS.highlights."""
        self._analisis.preparar()

    def analizar_gramatica(self) -> None:
        """Pide el texto al editor, lo analiza y pinta el resultado."""
        self._analisis.analizar()


    def borrar_analisis(self) -> None:
        self._analisis.borrar()

    def _categorias_analisis(self, visibles: list[str]) -> None:
        self._analisis.categorias_cambiadas(visibles)

    def _modo_analisis(self, modo: str) -> None:
        self._analisis.modo_cambiado(modo)

    def _terminaciones_analisis(self, incluir: bool) -> None:
        self._analisis.terminaciones_cambiadas(incluir)

    # ---------- panel de navegación (Fase 6g) ----------

    def _build_panel_navegacion(self) -> None:
        """Panel a la izquierda, cerrado al empezar (Ver → Panel de navegación)."""
        self.panel_navegacion = PanelNavegacion(self)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.panel_navegacion)
        self.panel_navegacion.hide()
        self.panel_navegacion.ir_a.connect(self.ir_a_titulo)
        self.panel_navegacion.actualizar.connect(self.actualizar_esquema)
        self.acc_navegacion = self.panel_navegacion.toggleViewAction()
        actions.rotular_accion_navegacion(self.acc_navegacion)
        self.acc_navegacion.toggled.connect(self._analisis.al_abrir_panel_navegacion)

    def actualizar_esquema(self) -> None:
        self._analisis.actualizar_esquema()

    def ir_a_titulo(self, linea: int, texto: str) -> None:
        self._analisis.ir_a_titulo(linea, texto)

    def _paneles_al_dia(self) -> bool:
        """¿Hay algún panel abierto que se rehaga solo al escribir?"""
        return self._analisis.paneles_al_dia()

    def _actualizar_paneles(self) -> None:
        """Tras una pausa al escribir: rehace el análisis gramatical (si lo hay) y el esquema."""
        self._analisis.actualizar_paneles()

    def _js(self, codigo: str) -> None:
        # Antes de cargar se omite: _al_cargar_editor vuelve a aplicar la vista y el tema.
        if self._cargado:
            self.view.page().runJavaScript(codigo)

    def _js_valor(self, codigo: str, callback) -> None:
        """Evalúa codigo tal cual (sin JSON.stringify ni esperar a la carga): el documento entero (F3.3)."""
        self.view.page().runJavaScript(codigo, callback)

    def _js_json(self, expresion: str, callback) -> None:
        """Evalúa expresion en la página y pasa el resultado a callback.

        El valor viaja como texto JSON: Qt no siempre convierte bien objetos
        y booleanos de JavaScript a Python, pero los textos sí.
        """
        self.view.page().runJavaScript(
            f"JSON.stringify({expresion})",
            lambda texto: callback(json.loads(texto) if texto else None),
        )

    def _aviso(self, texto: str) -> None:
        self.mostrar_aviso(texto)

    # ---------- archivos: los decide `FilePresenter` (F3.3); aquí, los nombres de siempre (H-27) ----------

    def new(self) -> None:
        self._archivo.nuevo()

    def open(self) -> None:
        self._archivo.abrir()

    def _abrir_ruta(self, ruta: Path) -> bool:
        """Abre un documento (sin preguntar: quien llama ya lo ha hecho)."""
        return self._archivo.abrir_ruta(ruta)

    def open_recent(self, ruta: str) -> None:
        """Abre un documento de la lista; si ya no existe, se quita de ella."""
        self._archivo.abrir_reciente(ruta)

    def _lista_recientes(self) -> list[str]:
        return self._archivo.lista_recientes()

    def _llenar_recientes(self) -> None:
        """Archivo → Abrir reciente: se rehace cada vez que se abre el submenú."""
        actions.llenar_recientes(self)

    def import_text(self) -> None:
        """Archivo → Importar texto…: un .txt (UTF-8 o Shift-JIS) como documento nuevo."""
        self._archivo.importar()

    def _importar_ruta(self, ruta: Path) -> None:
        """Sin diálogo (lo usa también tests/prueba_6g_qt.py)."""
        self._archivo.importar_ruta(ruta)

    def save(self, then=None) -> None:
        self._archivo.guardar(then)

    def save_as(self, then=None) -> None:
        self._archivo.guardar_como(then)

    def _write(self, path: Path, then) -> None:
        """Pide el documento al editor (asíncrono) y lo guarda en path."""
        self._archivo.escribir(path, then)

    def export_html(self) -> None:
        self._archivo.exportar_html()

    def export_text(self) -> None:
        self._archivo.exportar_texto()

    def export_pdf(self) -> None:
        self._archivo.exportar_pdf()

    def _exportar_pdf(self, ruta: Path) -> None:
        """El PDF en ruta, sin diálogo (lo usan también los prueba_*_qt.py)."""
        self._archivo.exportar_pdf_a(ruta)

    def _pdf_terminado(self, ruta: str, ok: bool) -> None:
        self._archivo.pdf_terminado(ruta, ok)

    # ---------- autorrecuperación (Fase 6g) ----------

    def _autoguardar(self) -> None:
        """Cada 60 s: si hay cambios desde la última copia, deja otra."""
        self._archivo.autoguardar()

    def _ventana_abierta(self, ident: str) -> bool:
        """¿Sigue abierta la ventana de esa copia (en este u otro FuriEdit)?"""
        return self._archivo.ventana_abierta(ident)
