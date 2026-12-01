"""Presentador de los archivos de la ventana principal (F3.3): Nuevo, Abrir, Abrir reciente, Guardar, Guardar como,
Importar texto, Exportar (HTML, texto y PDF), los cambios sin guardar y la autorrecuperación. No importa Qt (RNF-03).

Decide qué hacer y en qué orden; la vista abre los diálogos y el editor da o pone el documento entero
(`EditorDocumento`, contenido opaco). Las reglas de los archivos están en `document`, `export` y `recuperacion`; lo que
es de una ventana (la lista de recientes, sus copias y su candado), en `services/`.

**RNF-08, no perder datos:** se guarda con `document.save` (escritura atómica); un error al escribir no deja el
documento como guardado ni sigue con lo que esperaba (Nuevo, Abrir, cerrar…); la copia de esta ventana solo se borra
cuando el documento está guardado o se ha descartado a propósito; al cerrar con cambios se pregunta.
"""

from __future__ import annotations

import copy
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import document, export
from ..log import get_logger
from ..services.autorrecuperacion import AutoRecoveryService
from ..services.recientes import RecentFilesService
from ..textos import t
from .estado import EstadoDocumento
from .puertos import EditorDocumento, Programador, VistaArchivo

logger = get_logger(__name__)



# Los filtros y los títulos de los diálogos de archivo se piden al abrirlos, en el idioma de la interfaz (RF-43, 6j).
def filtro() -> str:
    return t("archivo.filtro_documentos")


def filtro_texto() -> str:
    return t("archivo.filtro_texto")


def _exportar_html() -> tuple[str, str, str]:
    """Exportar: (título del diálogo, filtro, sufijo)."""
    return (t("archivo.exportar_html"), t("archivo.filtro_html"), ".html")


def _exportar_texto() -> tuple[str, str, str]:
    return (t("archivo.exportar_texto"), t("archivo.filtro_txt"), ".txt")


def _exportar_pdf() -> tuple[str, str, str]:
    return (t("archivo.exportar_pdf"), t("archivo.filtro_pdf"), ".pdf")


Despues = Callable[[], None] | None  # lo que se hace tras guardar (Nuevo, Abrir, cerrar…), si se guarda bien


def _nada() -> None:
    pass


class FilePresenter:
    def __init__(
        self,
        editor: EditorDocumento,
        vista: VistaArchivo,
        estado: EstadoDocumento,
        recientes: RecentFilesService,
        copias: AutoRecoveryService,
        programar: Programador,
        *,
        aplicar_datos: Callable[[], None] = _nada,
        al_cambiar_de_documento: Callable[[], None] = _nada,
        tras_cargar: Callable[[], None] = _nada,
        actualizar_titulo: Callable[[], None] = _nada,
        marcar_modificado: Callable[[], None] = _nada,
    ) -> None:
        """Las funciones de palabra clave son de los otros presentadores (la ventana las conecta):
        `aplicar_datos` (los datos del documento al editor y a los menús), `al_cambiar_de_documento` (se borra el
        análisis y se descarta el furigana en marcha), `tras_cargar` (recuento y paneles), `actualizar_titulo` y
        `marcar_modificado`."""
        self.editor, self.vista, self.estado = editor, vista, estado
        self.recientes, self.copias, self.programar = recientes, copias, programar
        self._aplicar_datos = aplicar_datos
        self._al_cambiar_de_documento = al_cambiar_de_documento
        self._tras_cargar = tras_cargar
        self._actualizar_titulo = actualizar_titulo
        self._marcar_modificado = marcar_modificado
        self._recuperacion_ofrecida = False

    # ---------- el documento en el editor ----------

    def poner_contenido(self, html: str, path: Path | None, datos: dict[str, Any] | None = None) -> None:
        """Vuelca `html` en el editor y deja el documento como «limpio»."""
        self.estado.datos = copy.deepcopy(datos) if datos else document.datos_nuevos()
        self._aplicar_datos()
        self._al_cambiar_de_documento()  # el análisis y el furigana en marcha eran del documento anterior
        self.editor.poner_contenido(html, lambda _r: self._tras_cargar())
        self.estado.path = path
        self.estado.dirty = False
        self._actualizar_titulo()
        # La copia de autorrecuperación era del documento de antes (ya guardado o descartado).
        self.borrar_copia()

    # ---------- cambios sin guardar (RF-17) ----------

    def confirmar_descartar(self, despues: Callable[[], None]) -> None:
        """Ejecuta `despues()` si no hay cambios, o tras guardar o descartar si los hay (Cancelar: nada)."""
        if not self.estado.dirty:
            despues()
            return
        respuesta = self.vista.preguntar_guardar_cambios()
        if respuesta == "guardar":
            self.guardar(despues)
        elif respuesta == "descartar":
            despues()

    def al_cerrar(self) -> None:
        """Cierre bien hecho (sin cambios o ya descartados): la copia sobra y el candado se suelta."""
        self.borrar_copia()
        self.copias.soltar_candado()

    # ---------- Nuevo, Abrir, Abrir reciente e Importar (RF-16, RF-18, RF-20) ----------

    def nuevo(self) -> None:
        self.confirmar_descartar(lambda: self.poner_contenido("", None))

    def abrir(self) -> None:
        self.confirmar_descartar(self._abrir_con_dialogo)

    def _abrir_con_dialogo(self) -> None:
        nombre = self.vista.pedir_ruta_abrir(t("archivo.abrir"), filtro())
        if nombre:
            self.abrir_ruta(Path(nombre))

    def abrir_ruta(self, ruta: Path) -> bool:
        """Abre un documento (sin preguntar: quien llama ya lo ha hecho)."""
        try:
            html, datos = document.load(str(ruta))
        except (OSError, ValueError) as e:
            self.vista.mostrar_error(t("error.abrir"), e)
            return False
        self.poner_contenido(html, ruta, datos)
        self.recientes.anadir(ruta)
        return True

    def abrir_reciente(self, ruta: str) -> None:
        """Abre un documento de la lista; si ya no existe, se quita de ella (con un aviso)."""

        def abrir() -> None:
            if not Path(ruta).is_file():
                self.recientes.quitar(ruta)
                self.vista.mostrar_advertencia(
                    t("archivo.no_encontrado"), t("archivo.no_encontrado_texto", ruta=ruta)
                )
                return
            self.abrir_ruta(Path(ruta))

        self.confirmar_descartar(abrir)

    def lista_recientes(self) -> list[str]:
        return self.recientes.lista()

    def importar(self) -> None:
        """Archivo → Importar texto…: un .txt (UTF-8 o Shift-JIS) como documento nuevo."""
        self.confirmar_descartar(self._importar_con_dialogo)

    def _importar_con_dialogo(self) -> None:
        nombre = self.vista.pedir_ruta_abrir(t("archivo.importar"), filtro_texto())
        if nombre:
            self.importar_ruta(Path(nombre))

    def importar_ruta(self, ruta: Path) -> None:
        """Sin diálogo. Es un documento nuevo, sin nombre y sin guardar: el .txt no se toca ni va a recientes."""
        try:
            html, codificacion = document.importar_texto(str(ruta))
        except OSError as e:
            self.vista.mostrar_error(t("error.importar"), e)
            return
        self.poner_contenido(html, None, None)
        self._marcar_modificado()
        self.vista.mostrar_aviso(
            t("aviso.importado", nombre=ruta.name, codificacion=codificacion),
            10000,
        )

    # ---------- Guardar y Guardar como (RF-16) ----------

    def guardar(self, despues: Despues = None) -> None:
        if self.estado.path is None:
            self.guardar_como(despues)
        else:
            self.escribir(self.estado.path, despues)

    def guardar_como(self, despues: Despues = None) -> None:
        nombre = self.vista.pedir_ruta_guardar(t("archivo.guardar_como"), "", filtro())
        if not nombre:
            return
        path = Path(nombre)
        if not path.suffix:
            path = path.with_suffix(".html")
        self.escribir(path, despues)

    def escribir(self, path: Path, despues: Despues) -> None:
        """Pide el documento al editor (asíncrono) y lo guarda en `path`. Solo si se guarda bien, sigue."""

        def al_recibir(html: Any) -> None:
            try:
                document.save(str(path), html or "", self.estado.datos)
            except OSError as e:
                self.vista.mostrar_error(t("error.guardar"), e)
                return
            self.estado.path = path
            self.estado.dirty = False
            self._actualizar_titulo()
            self.borrar_copia()  # ya está guardado: la copia sobra
            self.recientes.anadir(path)
            if despues:
                despues()

        self.editor.html_documento(al_recibir)

    # ---------- Exportar (RF-21): no cambia el documento abierto ----------

    def _ruta_exportar(self, titulo: str, filtro: str, sufijo: str) -> Path | None:
        """Pide dónde exportar, proponiendo el nombre del documento actual."""
        path = self.estado.path
        base = path.with_suffix(sufijo) if path else Path(t("archivo.nombre_propuesto") + sufijo)
        nombre = self.vista.pedir_ruta_guardar(titulo, str(base), filtro)
        if not nombre:
            return None
        ruta = Path(nombre)
        return ruta if ruta.suffix else ruta.with_suffix(sufijo)

    def _exportar_con(self, ruta: Path, escribir: Callable[[str, str, dict[str, Any]], None]) -> None:
        def al_recibir(html: Any) -> None:
            try:
                escribir(str(ruta), html or "", self.estado.datos)
            except OSError as e:
                self.vista.mostrar_error(t("error.exportar"), e)
                return
            self.vista.mostrar_aviso(t("aviso.exportado", ruta=ruta))

        self.editor.html_documento(al_recibir)

    def exportar_html(self) -> None:
        if ruta := self._ruta_exportar(*_exportar_html()):
            self._exportar_con(ruta, export.export_html)

    def exportar_texto(self) -> None:
        if ruta := self._ruta_exportar(*_exportar_texto()):
            self._exportar_con(ruta, export.export_text)

    def exportar_pdf(self) -> None:
        """PDF en A4 tal como se ve el editor (furigana, fuente, vertical, saltos de página…)."""
        if ruta := self._ruta_exportar(*_exportar_pdf()):
            self.exportar_pdf_a(ruta)

    def exportar_pdf_a(self, ruta: Path) -> None:
        """El PDF en `ruta`, sin diálogo: tema claro, al 100 % y sin cursor; la vista avisa al terminar."""
        self.vista.mostrar_aviso(t("aviso.generando_pdf"))
        self.vista.preparar_pdf()
        self.editor.quitar_foco(lambda _r: self.vista.imprimir_pdf(str(ruta)))

    def pdf_terminado(self, ruta: str, ok: bool) -> None:
        self.vista.restaurar_tras_pdf()
        self.editor.dar_foco()
        if ok:
            self.vista.mostrar_aviso(t("aviso.exportado", ruta=ruta))
        else:
            self.vista.mostrar_advertencia(t("error.exportar"), t("error.crear", ruta=ruta))

    # ---------- autorrecuperación (RF-19) ----------

    def autoguardar(self) -> None:
        """Cada 60 s (lo cuenta la vista): si hay cambios desde la última copia, deja otra.

        Se pide el contenido tal como está (`html_actual`), que no toca el documento."""
        if not self.vista.editor_cargado() or not self.estado.dirty or self.estado.cambios == self.estado.cambios_copia:
            return
        cambios = self.estado.cambios
        ruta = str(self.estado.path) if self.estado.path else None

        def al_recibir(html: Any) -> None:
            try:
                self.copias.guardar(html or "", self.estado.datos, ruta)
            except OSError as err:
                logger.warning("No se pudo guardar la copia de autorrecuperación: %s", err)
                return  # se reintenta en el siguiente minuto
            self.estado.cambios_copia = cambios

        self.editor.html_actual(al_recibir)

    def borrar_copia(self) -> None:
        self.copias.borrar()
        self.estado.cambios_copia = self.estado.cambios

    def ventana_abierta(self, ident: str) -> bool:
        return self.copias.ventana_abierta(ident)

    def al_cargar_editor(self) -> None:
        """¿Quedaron copias de un cierre brusco? Se ofrecen una vez, y fuera de la señal de carga."""
        if not self._recuperacion_ofrecida:
            self._recuperacion_ofrecida = True
            self.programar(0, self.ofrecer_recuperacion)

    def ofrecer_recuperacion(self) -> None:
        """Si hay copias de un cierre brusco, se ofrece recuperarlas (la más nueva primero; en esta ventana cabe
        una). «Descartar» la borra y pasa a la siguiente; «Ahora no» la deja para la próxima vez."""
        for copia in self.copias.pendientes():
            nombre = Path(copia["ruta"]).name if copia["ruta"] else t("titulo.sin_titulo")
            fecha = time.strftime(t("formato.fecha_copia"), time.localtime(copia["fecha"]))
            respuesta = self.vista.preguntar_recuperacion(nombre, fecha)
            if respuesta == "recuperar":
                self.recuperar(copia)
                return
            if respuesta != "descartar":
                return
            self.copias.descartar(copia["id"])

    def recuperar(self, copia: dict[str, Any]) -> None:
        """Pone la copia en el editor, sin guardar y con el nombre del original (que no se toca hasta Guardar)."""
        try:
            html, datos = self.copias.cargar(copia["id"])
        except (OSError, ValueError) as e:
            self.vista.mostrar_error(t("error.recuperar"), e)
            return
        ruta = Path(copia["ruta"]) if copia["ruta"] else None
        self.poner_contenido(html, ruta, datos)
        self._marcar_modificado()
        # La copia pasa a ser de esta ventana: si se volviera a caer, seguiría ahí.
        try:
            self.copias.guardar(html, datos, copia["ruta"])
            self.estado.cambios_copia = self.estado.cambios
            self.copias.descartar(copia["id"])
        except OSError as err:
            logger.warning("No se pudo reasignar la copia de autorrecuperación: %s", err)
        self.vista.mostrar_aviso(t("aviso.recuperado"), 10000)


__all__ = ["FilePresenter", "filtro", "filtro_texto"]
