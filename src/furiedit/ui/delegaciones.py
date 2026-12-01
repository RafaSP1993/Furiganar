"""Los nombres de siempre de la ventana (H-27): lo que llaman los menús (`actions.py`) y los tests de Qt
`test_*_qt.py`, cada uno delegado en su presentador (ADR-20) o en un módulo de vista de `ui/`.

Sale de `main_window.py` en F3.4 tal como estaba: mismos nombres y mismos parámetros. `MainWindow` hereda de
`Delegaciones` y le da lo que usan estas funciones (`_principal`, `_estilo`, `_analisis`, `_archivo`, `_copias`,
`_estado`, `_editor`, `view` y los controles que crea `actions.py`). En F3.5 se quitaron los que ya no usaba nadie;
`tests/test_presenters_puertos_y_estado.py` vigila los que usan los tests de Qt. En la 6i.3 (ADR-22) se fueron
`_js`, `_js_json`, `_js_valor` y `_on_title_changed`: los avisos del editor son señales del puente
(`_conectar_avisos`) y lo que pide la vista va por el adaptador del puente (`_editor`).
"""
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import textos
from ..presenters.textos import texto_recuento
from . import actions, apariencia, ayuda, traduccion

if TYPE_CHECKING:
    from ..presenters import AnalysisPresenter, EstadoDocumento, FilePresenter, MainPresenter, StylePresenter
    from ..services.autorrecuperacion import AutoRecoveryService
    from .adaptadores import EditorPuente
    from .editor_view import EditorView


def _del_estado(nombre: str) -> property:
    """Un campo del estado del documento (`EstadoDocumento`) con el nombre de siempre de la ventana."""
    return property(
        lambda self: getattr(self._estado, nombre),
        lambda self, valor: setattr(self._estado, nombre, valor),
    )


class Delegaciones:
    """Mezcla de `MainWindow`: solo delegaciones, sin estado propio (los atributos los pone la ventana)."""

    _estado: "EstadoDocumento"
    _principal: "MainPresenter"
    _estilo: "StylePresenter"
    _analisis: "AnalysisPresenter"
    _archivo: "FilePresenter"
    _copias: "AutoRecoveryService"
    _editor: "EditorPuente"
    view: "EditorView"
    tema: str
    find_bar: Any
    combo_fuente: Any
    combo_tamano: Any
    acc_auto: Any

    # El estado del documento vive en `EstadoDocumento` (lo comparten los presentadores); la ventana lo ve con
    # los nombres de siempre, para no tocar menús, diálogos ni pruebas (H-27).
    path = _del_estado("path")
    dirty = _del_estado("dirty")
    datos = _del_estado("datos")  # datos del documento (se guardan con él): resaltados, colores, estilos…
    resaltado_actual = _del_estado("resaltado_actual")
    color_actual = _del_estado("color_actual")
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
    def recuento_analisis(self) -> dict[str, int] | None:  # None = no hay análisis
        return self._analisis.recuento_analisis

    @recuento_analisis.setter
    def recuento_analisis(self, valor: dict[str, int] | None) -> None:
        self._analisis.recuento_analisis = valor

    @property
    def _cargado(self) -> bool:  # hasta que carga editor.html y conecta el puente no hay a quién llamar
        return self.view.cargado

    # Vista: tema y concentración (apariencia.py), Ayuda (ayuda.py), buscar, menú contextual y el editor JS.
    def set_theme(self, tema: str) -> None:
        self.tema = tema
        self._aplicar_tema()

    def _aplicar_tema(self) -> None:
        apariencia.aplicar_tema(self)

    def _modo_concentracion(self, activo: bool) -> None:
        apariencia.modo_concentracion(self, activo)

    def show_shortcuts(self) -> None:
        ayuda.mostrar_atajos(self)

    def show_about(self) -> None:
        ayuda.mostrar_acerca_de(self)

    def show_find(self, con_reemplazo: bool) -> None:
        """Muestra la barra de búsqueda con el texto seleccionado (si lo hay)."""
        self._editor.texto_seleccionado(
            lambda info: self.find_bar.mostrar(con_reemplazo, (info or {}).get("texto", ""))
        )

    def _menu_contextual(self, pos) -> None:
        actions.mostrar_menu_contextual(self, pos)

    # Menús y listas que se rehacen (actions.py).
    def _llenar_combo_estilos(self) -> None:
        actions.llenar_combo_estilos(self)

    def _llenar_recientes(self) -> None:
        actions.llenar_recientes(self)

    def _resaltado(self, ident: str) -> dict | None:
        return next((r for r in self.datos["resaltados"] if r["id"] == ident), None)

    def _poner_recuento(self, n: int, en_seleccion: int | None = None) -> None:
        self.poner_recuento(texto_recuento(n, en_seleccion))

    # MainPresenter: avisos del editor, título, recuento, vista, página, zoom y furigana.
    def _conectar_avisos(self) -> None:
        """Los avisos del editor, señales del puente (6i.3, ADR-22; antes, en el título), van a `MainPresenter`."""
        puente, principal = self.view.puente, self._principal
        puente.documento_cambiado.connect(principal.al_cambiar_documento)
        puente.furigana_pedido.connect(principal.al_pedir_furigana)
        puente.lectura_pedida.connect(principal.al_pedir_lectura)
        puente.seleccion_movida.connect(principal.al_mover_seleccion)
        puente.paginas_cambiadas.connect(principal.actualizar_pagina)
        puente.marcas_pedidas.connect(principal.al_pedir_marcas)

    def _update_title(self) -> None:
        self._principal.actualizar_titulo()

    def _marcar_modificado(self) -> None:
        self._principal.marcar_modificado()

    def _contar(self) -> None:
        self._principal.contar()

    def show_statistics(self) -> None:
        self._principal.mostrar_estadisticas()

    def _aplicar_auto(self) -> None:
        self._principal.aplicar_furigana_al_escribir(self.acc_auto.isChecked())

    def _aplicar_vista(self) -> None:
        self._principal.aplicar_vista()

    def _aplicar_pagina(self) -> None:
        self._principal.aplicar_pagina()

    def go_to_page(self) -> None:
        self._principal.ir_a_pagina()

    def _aplicar_marcas(self, visibles: bool) -> None:
        self._principal.aplicar_marcas(visibles)

    def change_zoom(self, paso: int) -> None:
        self._principal.cambiar_zoom(paso)

    def _aplicar_zoom(self) -> None:
        self._principal.aplicar_zoom()

    def add_furigana(self) -> None:
        self._principal.anadir_furigana()

    def edit_reading(self) -> None:
        self._principal.editar_lectura()

    def manual_furigana(self) -> None:
        self._principal.furigana_manual()

    def remove_furigana(self) -> None:
        self._principal.quitar_furigana()

    def edit_dictionary(self) -> None:
        self._principal.editar_diccionario()

    # StylePresenter: formato, estilos, colores, resaltados, escritura en japonés y datos del documento.
    def apply_format(self, clave: str) -> None:
        self._estilo.aplicar_formato(clave)

    def clear_format(self) -> None:
        self._estilo.quitar_formato()

    def highlight(self, ident: str) -> None:
        self._estilo.resaltar(ident)

    def set_text_color(self, ident: str) -> None:
        self._estilo.colorear(ident)

    def set_spacing(self, em: float) -> None:
        self._estilo.poner_espaciado(em)

    def set_font_selection(self) -> None:
        self._estilo.poner_fuente(self.combo_fuente.currentFont().family())

    def set_size_selection(self) -> None:
        self._estilo.poner_tamano(self.combo_tamano.currentText())

    def _pedir_formato(self) -> None:
        self._estilo.pedir_formato()

    def set_paragraph_style(self, ident: str) -> None:
        self._estilo.aplicar_estilo(ident)

    def update_style_from_selection(self) -> None:
        self._estilo.actualizar_estilo_desde_seleccion()

    def edit_styles(self) -> None:
        self._estilo.editar_estilos()

    def edit_highlights(self) -> None:
        self._estilo.editar_resaltados()

    def edit_colors(self) -> None:
        self._estilo.editar_colores()

    def _cambiar_tabla(self, clave: str, filas: list[dict]) -> None:
        self._estilo.cambiar_tabla(clave, filas)

    def _aplicar_datos(self) -> None:
        self._estilo.aplicar_datos()

    def convert_chars(self, tipo: str) -> None:
        self._estilo.convertir_caracteres(tipo)

    def set_tcy(self) -> None:
        self._estilo.cifras_en_horizontal()

    def insert_symbol(self, abre: str, cierra: str = "") -> None:
        self._estilo.insertar_simbolo(abre, cierra)

    def insert_page_break(self) -> None:
        self._estilo.insertar_salto_de_pagina()

    def set_furigana_size(self, pct: int) -> None:
        self._estilo.poner_tamano_furigana(pct)

    def edit_page_numbers(self) -> None:
        self._estilo.editar_numeracion()

    # AnalysisPresenter: análisis gramatical y navegación (los paneles los construye paneles.py).
    def _preparar_analisis(self) -> None:
        self._analisis.preparar()

    def analizar_gramatica(self) -> None:
        self._analisis.analizar()

    def borrar_analisis(self) -> None:
        self._analisis.borrar()

    def _categorias_analisis(self, visibles: list[str]) -> None:
        self._analisis.categorias_cambiadas(visibles)

    def _modo_analisis(self, modo: str) -> None:
        self._analisis.modo_cambiado(modo)

    def _terminaciones_analisis(self, incluir: bool) -> None:
        self._analisis.terminaciones_cambiadas(incluir)

    def actualizar_esquema(self) -> None:
        self._analisis.actualizar_esquema()

    def ir_a_titulo(self, linea: int, texto: str) -> None:
        self._analisis.ir_a_titulo(linea, texto)

    def _actualizar_paneles(self) -> None:
        self._analisis.actualizar_paneles()

    # FilePresenter (F3.3): archivos, recientes y autorrecuperación.
    def new(self) -> None:
        self._archivo.nuevo()

    def open(self) -> None:
        self._archivo.abrir()

    def _abrir_ruta(self, ruta: Path) -> bool:
        return self._archivo.abrir_ruta(ruta)

    def open_recent(self, ruta: str) -> None:
        self._archivo.abrir_reciente(ruta)

    def _lista_recientes(self) -> list[str]:
        return self._archivo.lista_recientes()

    def import_text(self) -> None:
        self._archivo.importar()

    def _importar_ruta(self, ruta: Path) -> None:
        self._archivo.importar_ruta(ruta)

    def _set_content(self, html: str, path: Path | None, datos: dict | None = None) -> None:
        self._archivo.poner_contenido(html, path, datos)

    def save(self, then=None) -> None:
        self._archivo.guardar(then)

    def save_as(self, then=None) -> None:
        self._archivo.guardar_como(then)

    def _write(self, path: Path, then) -> None:
        self._archivo.escribir(path, then)

    def export_html(self) -> None:
        self._archivo.exportar_html()

    def export_text(self) -> None:
        self._archivo.exportar_texto()

    def export_pdf(self) -> None:
        self._archivo.exportar_pdf()

    def _exportar_pdf(self, ruta: Path) -> None:
        self._archivo.exportar_pdf_a(ruta)

    def _pdf_terminado(self, ruta: str, ok: bool) -> None:
        self._archivo.pdf_terminado(ruta, ok)

    def _autoguardar(self) -> None:
        self._archivo.autoguardar()

    def _ventana_abierta(self, ident: str) -> bool:
        return self._archivo.ventana_abierta(ident)

    # Idioma de la interfaz (6j, RF-43; ADR-12): Ver → Idioma y la retraducción al momento, sin rehacer los menús
    # ni tocar el documento, el cursor o el historial de deshacer.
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

