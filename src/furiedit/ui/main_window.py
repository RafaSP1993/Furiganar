"""Ventana principal: el editor (`editor_view.py`), los menús y barras (`actions.py`) y los paneles (`paneles.py`).

Es la vista de los presentadores (ADR-20): decide `presenters/`; aquí se crea todo, se conecta y se pinta (los
métodos de los puertos de `presenters/puertos.py`). Desde F3.4, lo que es solo vista vive en módulos de `ui/`: el tema
y el modo concentración (`apariencia.py`), la Ayuda (`ayuda.py`), los cuadros del sistema (`cuadros.py`) y los iconos
(`iconos.py`); y los nombres de siempre que llaman los menús y las pruebas, en `delegaciones.py` (H-27). Desde la
6i.3 el editor se habla solo por el puente `QWebChannel` (`puente.py`, ADR-22).

Desde la 6j (RF-43, ADR-12) la ventana cambia de idioma al momento: `cambiar_idioma()` (Ver → Idioma) y
`retraducir()`, que vuelve a poner los textos de los menús, las barras, los paneles, la barra de estado y los avisos
del editor sin tocar el documento, el cursor ni el historial de deshacer.
"""
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMainWindow, QMessageBox

from .. import diccionario, recuperacion, textos
from ..presenters import (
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
from ..services.autorrecuperacion import AutoRecoveryService
from ..services.recientes import RecentFilesService
from . import actions, cuadros, paneles, traduccion
from .actions import FORMATOS
from .adaptadores import AjustesQt, DiccionarioPersonalEnDisco, EditorPuente
from .candado import CandadoQt
from .delegaciones import Delegaciones
from .dialogos import (
    DialogoColoresTexto,
    DialogoDiccionario,
    DialogoEstilos,
    DialogoLectura,
    DialogoNumeracion,
    DialogoResaltados,
)
from .editor_view import EditorView
from .find_bar import FindBar
from .trabajos import Trabajos

# Autorrecuperación (Fase 6g): cada cuánto se deja una copia si hay cambios.
AUTOGUARDADO_MS = 60_000

# Los paneles que se rehacen solos al escribir (análisis y navegación) esperan esto tras el último cambio; el
# límite de tamaño (LIMITE_PANELES) es del presentador.
PAUSA_PANELES_MS = 600


class MainWindow(QMainWindow, Delegaciones):
    def __init__(self, carpeta_recuperacion: Path | None = None) -> None:
        """carpeta_recuperacion: dónde dejar las copias de autorrecuperación (por
        defecto, la carpeta de datos de la app; las pruebas ponen otra)."""
        super().__init__()
        # Los textos fijos de la ventana (menús, barras, pistas): se vuelven a poner al cambiar de idioma (6j).
        self.rotulos = traduccion.Rotulos()
        self._estado = EstadoDocumento()
        # MeCab, el modelo y el análisis gramatical van en segundo plano (Fase 2).
        self._trabajos = Trabajos(self)
        self._espera_activa = False  # cursor de espera puesto por un trabajo largo

        self.view = EditorView(self)
        # El editor, por su puente (ADR-22): lo usan los presentadores y la vista (tema, menú, buscar).
        self._editor = EditorPuente(self.view.puente.llamar)
        self.view.cargar_editor()
        self.view.menu_pedido.connect(self._menu_contextual)
        self.view.page().pdfPrintingFinished.connect(self._pdf_terminado)
        self.setCentralWidget(self.view)

        self.find_bar = FindBar(self, self._editor)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.find_bar)

        # Preferencias de la vista (no se guardan en el documento).
        self.ajustes = QSettings("FuriEdit", "FuriEdit")
        zoom_inicial = float(self.ajustes.value("vista/zoom", 1.0))
        self.tema = str(self.ajustes.value("vista/tema", "sistema"))
        self.view.editor_listo.connect(self._al_cargar_editor)  # cargado y con el puente conectado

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
        self._timer_copia = self._temporizador(AUTOGUARDADO_MS, self._autoguardar, repetir=True)
        self._timer_copia.start()
        # Análisis gramatical y navegación: se rehacen tras una pausa al escribir.
        self._timer_paneles = self._temporizador(PAUSA_PANELES_MS, self._actualizar_paneles)
        # Recuento de caracteres: se pide ~300 ms después del último cambio, no en cada tecla.
        self._timer_recuento = self._temporizador(300, self._contar)

        # Presentadores (ADR-20): deciden; esta ventana pinta. El editor se les da por el puerto `EditorPuente`.
        editor, ajustes = self._editor, AjustesQt(self.ajustes)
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
        self._conectar_avisos()  # los avisos del editor (señales del puente) a MainPresenter

        paneles.construir_panel_analisis(self)
        paneles.construir_panel_navegacion(self)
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

    def _temporizador(self, ms: int, al_vencer, repetir: bool = False) -> QTimer:
        timer = QTimer(self)
        if not repetir:
            timer.setSingleShot(True)
        timer.setInterval(ms)
        timer.timeout.connect(al_vencer)
        return timer

    def _al_cargar_editor(self) -> None:
        self._editor.poner_textos(textos.textos_del_editor())  # los avisos del editor, en el idioma de la interfaz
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
        if paneles.abierto(self.panel_navegacion):
            self.actualizar_esquema()
        self._archivo.al_cargar_editor()  # ¿quedaron copias de un cierre brusco? (una vez)

    def closeEvent(self, event) -> None:
        if self.dirty:  # RF-17: se pregunta; si se guarda o se descarta, _close_now vuelve a cerrar
            event.ignore()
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

    # ---------- idioma de la interfaz (6j, RF-43) ----------

    def cambiar_idioma(self, codigo: str) -> None:
        """Ver → Idioma: cambia el idioma al momento y lo recuerda (QSettings), sin reiniciar."""
        if codigo != textos.idioma():
            traduccion.cambiar_idioma(self.ajustes, codigo)
            self.retraducir()
        for accion, de in self.acciones_idioma:
            accion.setChecked(de == codigo)

    def retraducir(self) -> None:
        """Vuelve a poner todos los textos de la ventana en el idioma actual (ADR-12, ADR-20: en la vista).

        No toca el documento, el cursor, la selección ni el historial de deshacer, y no marca cambios (RF-43,
        criterio 4): solo cambian rótulos. Los diálogos se abren ya en el idioma nuevo (leen `t()` al crearse)."""
        # Primero los paneles: su título cambia también el texto de su acción (toggleViewAction), que los rótulos
        # vuelven a poner después con su & y su atajo (Ver → Análisis gramatical, Ver → Panel de navegación).
        self.panel_analisis.retraducir()
        self.panel_navegacion.retraducir()
        self.find_bar.retraducir()
        self.rotulos.retraducir()
        self.llenar_menu_resaltados()  # «Quitar resaltado», «Editar resaltados…» y la pista del botón
        self.llenar_menu_colores()
        self.permitir_modo_pagina(self.acc_pagina.isEnabled())  # la pista del botón Página/Continuo
        self._update_title()
        self._principal.actualizar_pagina()
        if self._cargado:
            self._contar()
            self._editor.poner_textos(textos.textos_del_editor())  # los avisos del editor, por el puente (ADR-22)

    def _al_cambiar_de_documento(self) -> None:
        self.borrar_analisis()  # el análisis era del documento anterior
        self._principal.descartar_furigana()  # y el furigana en marcha, también

    def _tras_cargar_contenido(self) -> None:
        self._contar()
        self._analisis.al_cargar_documento()  # con el panel abierto, el documento nuevo sale analizado

    # ---------- la ventana como vista de los presentadores (presenters/puertos.py): solo pinta o pregunta ----------
    # VistaBase y VistaDeModo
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

    # VistaPrincipal
    def activar_modo_pagina(self) -> None:
        self.acc_pagina.setChecked(True)

    def permitir_modo_pagina(self, permitido: bool) -> None:
        self.acc_pagina.setEnabled(permitido)
        self.boton_pagina.setToolTip(
            textos.t("pista.interruptor_pagina") if permitido else textos.t("pista.pagina_solo_horizontal"))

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
        if texto is not None:
            self.lbl_pagina.setText(texto)
        self.lbl_pagina.setVisible(texto is not None)

    def pedir_pagina(self, total: int, actual: int) -> int | None:
        titulo = textos.t("dialogo.ir_a_pagina.titulo")
        texto = textos.t("dialogo.ir_a_pagina.texto", total=textos.cifra(total))
        n, aceptado = QInputDialog.getInt(self, titulo, texto, actual, 1, total)
        self.view.setFocus()
        return n if aceptado else None

    def mostrar_estadisticas(self, tabla: str) -> None:
        cuadros.mostrar_texto(self, textos.t("dialogo.estadisticas.titulo"), tabla)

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
        return (dialogo.lectura(), dialogo.recordar.isChecked()) if dialogo.exec() else None

    def pedir_diccionario(self, entradas: dict[str, str]) -> dict[str, str] | None:
        dialogo = DialogoDiccionario(self, entradas)
        return dialogo.entradas() if dialogo.exec() else None

    # VistaEstilo
    def llenar_menu_resaltados(self) -> None:
        actions.llenar_menu_resaltados(self)

    def llenar_menu_colores(self) -> None:
        actions.llenar_menu_colores(self)

    def refrescar_datos(self) -> None:
        self.llenar_menu_resaltados()
        self.llenar_menu_colores()
        self._llenar_combo_estilos()
        for accion, pct in self.acciones_furigana:
            accion.setChecked(pct == self.datos.get("furigana"))

    def mostrar_formato(self, formato: EstadoFormato) -> None:
        """Pone la barra de formato tal como está la selección."""
        for accion, clave in zip(self.acciones_formato, FORMATOS, strict=True):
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
        dialogo = DialogoNumeracion(self, numeracion)  # se busca aquí: test_modo_pagina_qt lo sustituye (H-27)
        aceptado = dialogo.exec()
        self.view.setFocus()
        return dialogo.numeracion() if aceptado else None

    # VistaAnalisis
    def analisis_habilitado(self) -> bool:
        return self.panel_analisis.widget().isEnabled()

    def analisis_abierto(self) -> bool:
        return paneles.abierto(self.panel_analisis)

    def navegacion_abierta(self) -> bool:
        return paneles.abierto(self.panel_navegacion)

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
        return QFileDialog.getOpenFileName(self, titulo, "", filtro)[0] or None

    def pedir_ruta_guardar(self, titulo: str, propuesta: str, filtro: str) -> str | None:
        return QFileDialog.getSaveFileName(self, titulo, propuesta, filtro)[0] or None

    def preguntar_guardar_cambios(self) -> str | None:
        return cuadros.preguntar_guardar_cambios(self)

    def preguntar_recuperacion(self, nombre: str, fecha: str) -> str | None:
        return cuadros.preguntar_recuperacion(self, nombre, fecha)

    def mostrar_advertencia(self, titulo: str, texto: str) -> None:
        QMessageBox.warning(self, titulo, texto)

    def preparar_pdf(self) -> None:
        # Chromium pinta los márgenes con el fondo de la vista: en blanco mientras se exporta (con tema oscuro
        # saldrían negros). El zoom es de la vista, no del documento: el PDF sale al 100 %.
        self.view.page().setBackgroundColor(QColor("white"))
        self.view.setZoomFactor(1.0)

    def imprimir_pdf(self, ruta: str) -> None:
        hoja = cuadros.hoja_pdf()
        self.view.page().printToPdf(ruta, hoja)

    def restaurar_tras_pdf(self) -> None:
        self._aplicar_tema()  # devuelve a la vista el fondo del tema
        self._aplicar_zoom()
