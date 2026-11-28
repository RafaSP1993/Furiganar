"""Presentador de la ventana principal: decide qué hacer; la ventana (vista) pinta. No importa Qt.

Cubre los avisos del editor, el título y el recuento, la vista y la página, el furigana y el diccionario personal.
Los archivos y la autorrecuperación están en `FilePresenter` (`archivo.py`, F3.3); los menús, en `ui/actions.py`
(F3.2).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import conversion, export, pagina
from ..log import get_logger
from ..readings import kata_to_hira, lecturas_candidatas
from ..render import furigana_ime, furiganize_html
from .avisos import Aviso, parsear_aviso
from .estado import EstadoDocumento
from .puertos import (
    Ajustes,
    EditorPrincipal,
    Programador,
    PuertoDiccionario,
    PuertoTrabajos,
    VistaPrincipal,
)
from .textos import tabla_estadisticas, texto_guardado, texto_pagina, texto_recuento, titulo_ventana

logger = get_logger(__name__)

# A partir de este tamaño (caracteres de contenido) Añadir furigana muestra el cursor de espera: por debajo tarda
# tan poco que solo sería un parpadeo.
LIMITE_ESPERA = 3000
# Zoom de la vista (no toca el documento), como el de Word.
ZOOM_MIN, ZOOM_MAX, ZOOM_PASO = 0.5, 3.0, 0.1


class MainPresenter:
    def __init__(
        self,
        editor: EditorPrincipal,
        vista: VistaPrincipal,
        estado: EstadoDocumento,
        ajustes: Ajustes,
        trabajos: PuertoTrabajos,
        diccionario: PuertoDiccionario,
        programar: Programador,
        *,
        zoom: float = 1.0,
        pedir_formato: Callable[[], None] = lambda: None,
        paneles_al_dia: Callable[[], bool] = lambda: False,
        furiganizar: Callable[[str], str] = furiganize_html,
        furigana_del_ime: Callable[[str, str | None], str | None] = furigana_ime,
        candidatas: Callable[..., list[str]] = lecturas_candidatas,
    ) -> None:
        """`pedir_formato` y `paneles_al_dia` son de los otros presentadores (la ventana los conecta);
        el resto de funciones son los servicios de lectura (se cambian por falsos en los tests)."""
        self.editor, self.vista, self.estado = editor, vista, estado
        self.ajustes, self.trabajos, self.diccionario = ajustes, trabajos, diccionario
        self.programar = programar
        self.zoom = zoom
        self._pedir_formato = pedir_formato
        self._paneles_al_dia = paneles_al_dia
        self._furiganizar = furiganizar
        self._furigana_del_ime = furigana_del_ime
        self._candidatas = candidatas

    # ---------- avisos del editor ----------

    def al_cambiar_titulo(self, titulo: str) -> None:
        """Los avisos de hoy llegan por el título del editor; en la 6i.3 llegarán por el puente."""
        aviso = parsear_aviso(titulo)
        if aviso is not None:
            self.al_avisar(aviso)

    def al_avisar(self, aviso: Aviso) -> None:
        if aviso.tipo == "furi" and aviso.valor is not None:
            self.al_pedir_furigana(aviso.valor)
        elif aviso.tipo == "f2":  # doble clic sobre una palabra con furigana
            self.programar(0, self.editar_lectura)  # fuera de la señal de la página
        elif aviso.tipo == "sel":
            self.al_mover_seleccion()
        elif aviso.tipo == "pag":  # ha cambiado el número de hojas del modo página
            self.actualizar_pagina()
        elif aviso.tipo == "marcas":  # Ctrl+Mayús+8 en el editor
            self.vista.alternar_marcas()
        elif aviso.tipo == "mod":
            self.al_cambiar_documento()

    def al_mover_seleccion(self) -> None:
        self._pedir_formato()
        self.vista.reiniciar_recuento()  # el recuento enseña también el de la selección
        self.actualizar_pagina()  # «Página X de Y» sigue al cursor

    def al_cambiar_documento(self) -> None:
        self.vista.reiniciar_recuento()  # reinicia la espera de 300 ms
        if self._paneles_al_dia():
            self.vista.reiniciar_paneles()  # y la de los paneles (600 ms)
        self.marcar_modificado()

    # ---------- título y recuento ----------

    def marcar_modificado(self) -> None:
        if self.estado.marcar_modificado():
            self.actualizar_titulo()

    def actualizar_titulo(self) -> None:
        self.vista.poner_titulo(
            titulo_ventana(self.estado.path, self.estado.dirty),
            texto_guardado(self.estado.path, self.estado.dirty),
        )

    def contar(self) -> None:
        """Pide el contenido al editor y muestra cuántos caracteres tiene (y la selección)."""

        def al_recibir(info: Any) -> None:
            info = info or {}
            seleccion = info.get("seleccion") or ""
            self.estado.caracteres = export.contar_caracteres(info.get("documento") or "")
            self.vista.poner_recuento(
                texto_recuento(self.estado.caracteres, export.contar_caracteres(seleccion) if seleccion else None)
            )

        self.editor.datos_estadisticas(al_recibir)

    def mostrar_estadisticas(self) -> None:
        """Estadísticas del documento y, si hay, de la selección (Fase 6f)."""

        def al_recibir(info: Any) -> None:
            info = info or {}
            doc: dict[str, Any] = dict(export.estadisticas(info.get("documento") or ""))
            seleccion = info.get("seleccion") or ""
            sel = export.estadisticas(seleccion) if seleccion else None
            # Las hojas A4 del modo página (RF-42): el mismo cálculo que la pantalla.
            hojas = info.get("paginas") or {}
            doc["paginas_a4"] = hojas.get("paginas") if hojas.get("activo") else None
            self.vista.mostrar_estadisticas(tabla_estadisticas(doc, sel))

        self.editor.datos_estadisticas_con_paginas(al_recibir)

    # ---------- vista y página ----------

    def aplicar_vista(self) -> None:
        """Aplica la orientación del texto al editor y la recuerda. La fuente y el tamaño son del documento."""
        vertical = self.vista.es_vertical()
        self.editor.aplicar_vertical(vertical)
        self.ajustes.guardar("vista/vertical", vertical)
        # El modo página es solo horizontal (6h): en vertical, desactivado (el editor ya se ve continuo; se
        # recuerda lo elegido para volver).
        self.vista.permitir_modo_pagina(not vertical)
        if vertical and self.vista.modo_pagina_marcado() and self.vista.editor_cargado():
            self.vista.mostrar_aviso("El modo página solo está en horizontal: en vertical el texto se ve continuo.")
        self.aplicar_zoom()  # en vertical el modo página no se ve: el zoom vuelve a Qt
        self.actualizar_pagina()

    def aplicar_pagina(self) -> None:
        """Ver → Modo página o continuo (6h). Es de la vista: se recuerda, no se guarda en el documento."""
        activo = self.vista.modo_pagina_marcado()
        self.editor.modo_pagina(activo)
        self.ajustes.guardar("vista/pagina", activo)
        self.aplicar_zoom()  # en modo página el zoom lo hace el editor
        self.actualizar_pagina()

    def aplicar_marcas(self, visibles: bool) -> None:
        """Ver → Mostrar marcas de formato (es de la vista: se recuerda, no se guarda)."""
        self.editor.mostrar_marcas(visibles)
        self.ajustes.guardar("vista/marcas", bool(visibles))

    def cambiar_zoom(self, paso: int) -> None:
        """Zoom de la vista: paso > 0 acerca, < 0 aleja, 0 vuelve al 100 %."""
        nuevo = 1.0 if paso == 0 else self.zoom + paso * ZOOM_PASO
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(nuevo, 2)))
        self.aplicar_zoom()
        self.ajustes.guardar("vista/zoom", self.zoom)
        self.vista.mostrar_aviso(f"Zoom: {round(self.zoom * 100)} %")

    def aplicar_zoom(self) -> None:
        """En modo página el zoom lo hace el editor ampliando la vista entera (el texto se maqueta al 100 %, como
        en el PDF; con el zoom de Qt alguna hoja cambiaba de línea); en modo continuo, Qt."""
        en_pagina = self.vista.modo_pagina_marcado() and not self.vista.es_vertical()
        self.vista.poner_zoom_qt(1.0 if en_pagina else self.zoom)
        self.editor.poner_zoom_vista(self.zoom if en_pagina else 1)

    def actualizar_pagina(self) -> None:
        """«Página X de Y» (RF-42): X es la hoja del cursor. Solo en modo página; lo pide el editor al cambiar el
        número de hojas («pag:») y al moverse el cursor («sel:»)."""
        if not (self.vista.modo_pagina_marcado() and self.vista.modo_pagina_permitido()):
            self.vista.poner_pagina(None)
            return
        self.editor.info_paginas(lambda info: self.vista.poner_pagina(texto_pagina(info)))

    def ir_a_pagina(self) -> None:
        """Editar → Ir a página (Ctrl+G, RF-42): el cursor al principio de la hoja pedida. Fuera del modo página,
        primero lo activa (en vertical no puede)."""
        if self.vista.es_vertical():
            self.vista.mostrar_aviso(
                "El modo página solo está en horizontal: pasa a horizontal (Ctrl+Alt+V) para ir a una página."
            )
            return
        if not self.vista.modo_pagina_marcado():
            self.vista.activar_modo_pagina()  # el editor pone las hojas antes de responder a lo de abajo

        def al_recibir(info: Any) -> None:
            info = info or {}
            total = info.get("paginas") or 0
            if not total:
                return
            n = self.vista.pedir_pagina(total, info.get("actual") or 1)
            if n is not None:
                self.editor.ir_a_pagina(int(n), self._tras_ir_a_pagina)

        self.editor.info_paginas(al_recibir)

    def _tras_ir_a_pagina(self, hoja: Any) -> None:
        if not hoja:
            self.vista.mostrar_aviso("Termina primero la palabra que estás escribiendo con el IME.")
        self.actualizar_pagina()

    def preparar_editor(self) -> None:
        """Al cargar el editor: las tablas de búsqueda (6f) y la página fija (6g), la misma que usa el PDF."""
        self.editor.tablas_busqueda(conversion.tablas_busqueda())
        self.editor.configurar_pagina(pagina.para_editor())

    # ---------- furigana ----------

    def aplicar_furigana_al_escribir(self, activo: bool) -> None:
        self.editor.activar_furigana_al_escribir(activo)
        self.ajustes.guardar("furigana/auto", activo)

    def anadir_furigana(self) -> None:
        """Pide al editor la selección, le añade furigana en segundo plano y la reinserta.

        El editor guarda la versión del documento y la selección del pedido: si el usuario escribe o mueve el
        cursor mientras tanto, el resultado no se aplica (`terminar_pedido_furigana` contesta False).
        """
        self.editor.pedir_seleccion_para_furigana(self._al_recibir_seleccion_para_furigana)

    def _al_recibir_seleccion_para_furigana(self, pedido: Any) -> None:
        if not pedido or not pedido.get("html"):
            return
        contenido, version = pedido["html"], int(pedido["version"])
        espera = len(contenido) > LIMITE_ESPERA
        if espera:
            self.vista.empezar_espera("Añadiendo furigana…")

        def al_terminar(nuevo: str) -> None:
            # Nada que cambiar (None): no se marca como modificado y se quita la selección automática para no
            # dejar todo el texto resaltado.
            cambio = nuevo if nuevo != contenido else None

            def al_aplicar(aplicado: Any) -> None:
                self.vista.terminar_espera(espera)
                if not aplicado and nuevo != contenido:
                    self.vista.mostrar_aviso(
                        "El texto cambió mientras se añadía el furigana: vuelve a pulsar Añadir furigana."
                    )

            self.editor.terminar_pedido_furigana(version, cambio, al_aplicar)

        def al_fallar(error: Exception) -> None:
            self.vista.terminar_espera(espera)
            self.vista.mostrar_error("No se pudo añadir el furigana", error)

        self.trabajos.lanzar("furigana", lambda: self._furiganizar(contenido), al_terminar, al_fallar)

    def descartar_furigana(self) -> None:
        """Al abrir otro documento: el furigana en marcha era del anterior y ya no se aplica."""
        if self.trabajos.descartar("furigana"):
            self.vista.terminar_espera(True)

    def al_pedir_furigana(self, ident: int) -> None:
        """El IME acaba de confirmar un texto con kanji (aviso `furi:N`): se le pone furigana.

        Es también la entrada de la lectura nueva que pida el editor tras Retroceso (6i.4)."""

        def al_recibir(pendiente: Any) -> None:
            if not pendiente:
                return
            # kana = lo tecleado en el IME antes de convertir (lectura exacta).
            contenido = self._furigana_del_ime(pendiente["texto"], pendiente["kana"])
            if contenido:
                self.editor.poner_furigana_pendiente(ident, contenido)

        self.editor.pedir_texto_pendiente(ident, al_recibir)

    def editar_lectura(self) -> None:
        """Cambia la lectura del furigana junto al cursor (o bajo el clic derecho).

        Ofrece las lecturas conocidas de la palabra (辛 -> から, つら) y permite recordarla en el diccionario."""

        def al_recibir(info: Any) -> None:
            if not info:
                self.vista.mostrar_aviso(
                    "Coloca el cursor junto a una palabra con furigana o haz doble clic sobre ella."
                )
                return
            base = info["base"]
            elegida = self.vista.pedir_lectura(
                "Editar lectura", base, self._candidatas(base, info["lectura"]), True
            )
            if elegida is None:
                return
            lectura, recordar = elegida
            self.editor.poner_lectura(base, lectura)
            if recordar:
                self.recordar(base, lectura)

        self.editor.lectura_de_la_palabra(al_recibir)

    def furigana_manual(self) -> None:
        """Pone a mano la lectura del texto seleccionado."""

        def al_recibir(info: Any) -> None:
            if not info or not info["texto"].strip():
                self.vista.mostrar_aviso("Selecciona primero el texto al que quieres poner furigana.")
                return
            if info["multilinea"]:
                self.vista.mostrar_aviso("Selecciona texto de una sola línea.")
                return
            texto = info["texto"].strip()
            elegida = self.vista.pedir_lectura("Furigana manual", texto, self._candidatas(texto), False)
            if elegida is None or not elegida[0]:
                return
            lectura, recordar = elegida
            self.editor.poner_lectura_a_seleccion(info["texto"], lectura)
            if recordar:
                self.recordar(texto, lectura)

        self.editor.texto_seleccionado(al_recibir)

    def quitar_furigana(self) -> None:
        """Quita el furigana de la selección, o el de la palabra junto al cursor."""

        def al_recibir(quitado: Any) -> None:
            if not quitado:
                self.vista.mostrar_aviso("No hay furigana que quitar aquí.")

        self.editor.quitar_furigana(al_recibir)

    # ---------- diccionario personal ----------

    def recordar(self, palabra: str, lectura: str) -> None:
        """Guarda (o, con lectura vacía, quita) una lectura del diccionario personal."""
        entradas = self.diccionario.entradas()
        if lectura.strip():
            entradas[palabra] = kata_to_hira(lectura.strip())
        else:
            entradas.pop(palabra, None)
        self.guardar_diccionario(entradas)

    def editar_diccionario(self) -> None:
        nuevas = self.vista.pedir_diccionario(self.diccionario.entradas())
        if nuevas is not None:
            self.guardar_diccionario(nuevas)

    def guardar_diccionario(self, entradas: dict[str, str]) -> None:
        try:
            self.diccionario.guardar(entradas)
        except OSError as e:
            self.vista.mostrar_error("No se pudo guardar el diccionario personal", e)
            return
        self.vista.mostrar_aviso("Diccionario personal guardado.", 3000)
