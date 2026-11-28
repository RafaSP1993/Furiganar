"""Presentador del formato y de los datos del documento: decide qué hacer; la ventana pinta. No importa Qt.

Cubre el formato de la selección, el tipo de carácter, 縦中横, los símbolos, el salto de página, los estilos de
párrafo, los resaltados, los colores, el tamaño del furigana y la numeración de páginas (RF-22 a RF-25, RF-41).
También las reglas que estaban dentro de los diálogos (H-30): ids nuevos, «siempre queda al menos uno» (RF-23,
criterio 4) y «Normal no se elimina» (RF-24, criterio 5).
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Any

from .. import conversion, document
from .estado import EstadoDocumento
from .puertos import EditorEstilo, VistaEstilo

# Tamaños del texto, en puntos, que acepta el cuadro de la barra (6 pt es el mínimo de Word).
TAMANO_MIN_PT, TAMANO_MAX_PT = 6, 200
ESTILO_BASE = "normal"  # el estilo del que parten todos: no se elimina (RF-24, criterio 5)


# ---------- reglas que antes estaban en los diálogos (H-30) ----------


def nuevo_id(prefijo: str, usados: Collection[str]) -> str:
    """Un id que no esté usado (ni en la tabla ni en el texto): los del texto tienen que seguir valiendo."""
    n = 1
    while f"{prefijo}{n}" in usados:
        n += 1
    return f"{prefijo}{n}"


def puede_quitar_fila(filas: int) -> bool:
    """Siempre queda al menos un resaltado y un color (RF-23, criterio 4)."""
    return filas > 1


def es_estilo_base(ident: str) -> bool:
    return ident == ESTILO_BASE


def texto_sitios(veces: int) -> str:
    return "1 sitio" if veces == 1 else f"{veces} sitios"


def texto_parrafos(veces: int) -> str:
    return "1 párrafo" if veces == 1 else f"{veces} párrafos"


# ---------- el formato de la selección, ya interpretado ----------


@dataclass(frozen=True)
class EstadoFormato:
    """Lo que contesta `formatoSeleccion()`, con las reglas de la barra de formato."""

    crudo: dict[str, Any]

    def marcado(self, clave: str) -> bool:
        return bool(self.crudo.get(clave))

    @property
    def tcy(self) -> bool:
        return bool(self.crudo.get("tcy"))

    def espaciado_es(self, valor: float) -> bool:
        espaciado = self.crudo.get("espaciado")
        return espaciado is not None and abs(espaciado - valor) < 0.005

    @property
    def fuente(self) -> str:
        return str(self.crudo.get("fuente") or "")

    @property
    def tamano(self) -> str:
        """El texto del cuadro de tamaño: «12», «10.5» o vacío."""
        puntos = self.crudo.get("tamano") or 0
        return f"{puntos:g}" if puntos else ""

    @property
    def estilo(self) -> Any:
        """El id del estilo. Normal es el predeterminado: es lo que se enseña mientras no haya nada que mirar.
        None (en blanco) solo si los párrafos seleccionados tienen estilos distintos."""
        return self.crudo.get("estilo", ESTILO_BASE)


class StylePresenter:
    def __init__(
        self,
        editor: EditorEstilo,
        vista: VistaEstilo,
        estado: EstadoDocumento,
        al_modificar: Callable[[], None],
    ) -> None:
        """`al_modificar` marca el documento como cambiado (la ventana lo conecta a `MainPresenter`)."""
        self.editor, self.vista, self.estado = editor, vista, estado
        self._al_modificar = al_modificar

    # ---------- formato de la selección ----------

    def aplicar_formato(self, clave: str) -> None:
        """Pone o quita un formato en la selección (lo aplica el editor)."""
        self.vista.enfocar_editor()  # el foco puede estar en la barra
        self.editor.alternar_formato(clave, self._tras_formato)

    def quitar_formato(self) -> None:
        self.vista.enfocar_editor()
        self.editor.quitar_formato(self._tras_formato)

    def resaltar(self, ident: str) -> None:
        """Resalta la selección con ese resaltado («» = quitar el resaltado)."""
        self.vista.enfocar_editor()
        if not ident:
            self.editor.quitar_resaltado(self._tras_formato)
            return
        self.estado.resaltado_actual = ident
        self.vista.llenar_menu_resaltados()
        self.editor.resaltar(ident, self._tras_formato)

    def colorear(self, ident: str) -> None:
        """Color con nombre para la selección («» = el del texto)."""
        self.vista.enfocar_editor()
        if not ident:
            self.editor.quitar_color(self._tras_formato)
            return
        self.estado.color_actual = ident
        self.vista.llenar_menu_colores()
        self.editor.colorear(ident, self._tras_formato)

    def poner_espaciado(self, em: float) -> None:
        """Espaciado entre caracteres de la selección (0 = sin espaciado propio)."""
        self.vista.enfocar_editor()
        self.editor.poner_espaciado(f"{em:g}em" if em else "", self._tras_formato)

    def poner_fuente(self, familia: str) -> None:
        """Fuente del texto seleccionado."""
        if not familia:
            return
        self.vista.enfocar_editor()
        self.editor.poner_fuente(familia, self._tras_formato)

    def poner_tamano(self, texto: str) -> None:
        """Tamaño en puntos del texto seleccionado, tal como está escrito en el cuadro."""
        texto = texto.strip()
        if not texto.isdigit():
            return
        puntos = max(TAMANO_MIN_PT, min(TAMANO_MAX_PT, int(texto)))
        self.vista.enfocar_editor()
        self.editor.poner_tamano(puntos, self._tras_formato)

    def _tras_formato(self, resultado: Any) -> None:
        if resultado == "sin-seleccion":
            self.vista.mostrar_aviso("Selecciona primero el texto al que quieres dar formato.")
        self.pedir_formato()

    def pedir_formato(self) -> None:
        self.editor.estado_formato(lambda estado: self.vista.mostrar_formato(EstadoFormato(estado or {})))

    # ---------- escritura en japonés (6f) ----------

    def convertir_caracteres(self, tipo: str) -> None:
        """Formato → Tipo de carácter: convierte la selección (conversion.py).

        El editor da los trozos de texto de la selección, sin las palabras con furigana; Python los convierte y el
        editor los sustituye por copia, en un paso de deshacer. Las palabras con furigana se saltan y se avisa.
        """
        self.vista.enfocar_editor()

        def al_recibir(info: Any) -> None:
            if not info:
                self.vista.mostrar_aviso("Selecciona primero el texto que quieres convertir.")
                return
            nuevos = [conversion.convertir(t, tipo) for t in info["textos"]]
            saltadas = int(info.get("rubies") or 0)

            def tras(resultado: Any) -> None:
                avisos = []
                if resultado == "cambiado":
                    avisos.append("El texto ha cambiado mientras se convertía: vuelve a intentarlo.")
                elif resultado == "sin-cambio":
                    avisos.append("No había nada que convertir.")
                if saltadas:
                    palabras = "palabra" if saltadas == 1 else "palabras"
                    avisos.append(f"Se han saltado {saltadas} {palabras} con furigana (cambia la lectura con F2).")
                if avisos:
                    self.vista.mostrar_aviso(" ".join(avisos))
                self.pedir_formato()

            self.editor.aplicar_conversion(nuevos, tras)

        self.editor.textos_para_convertir(al_recibir)

    def cifras_en_horizontal(self) -> None:
        """Formato → Cifras en horizontal (縦中横): pone o quita, de 2 a 4 cifras."""
        self.vista.enfocar_editor()

        def tras(resultado: Any) -> None:
            if resultado == "no-cifras":
                self.vista.mostrar_aviso("Selecciona de 2 a 4 cifras (por ejemplo, 12) para ponerlas en horizontal.")
            elif resultado == "sin-seleccion":
                self.vista.mostrar_aviso("Selecciona primero las cifras (de 2 a 4) que quieres en horizontal.")
            elif resultado == "ok" and not self.vista.es_vertical():
                self.vista.mostrar_aviso("Hecho: las cifras se verán en horizontal con el texto vertical.")
            self.pedir_formato()

        self.editor.cifras_en_horizontal(tras)

    def insertar_simbolo(self, abre: str, cierra: str = "") -> None:
        """Insertar → un símbolo (o una pareja, que envuelve la selección si la hay)."""
        self.vista.enfocar_editor()
        self.editor.insertar_simbolo(abre, cierra)

    def insertar_salto_de_pagina(self) -> None:
        """Insertar → Salto de página (Ctrl+Intro lo recoge el editor)."""
        self.vista.enfocar_editor()

        def tras(resultado: Any) -> None:
            if resultado == "sin-cursor":
                self.vista.mostrar_aviso("Coloca el cursor donde quieres que acabe la página.")

        self.editor.insertar_salto(tras)

    # ---------- estilos de párrafo ----------

    def aplicar_estilo(self, ident: str) -> None:
        """Estilo del párrafo donde está el cursor (o de los seleccionados)."""
        self.vista.enfocar_editor()
        self.editor.aplicar_estilo(ident, self._tras_estilo)

    def _tras_estilo(self, resultado: Any) -> None:
        if resultado == "sin-seleccion":
            self.vista.mostrar_aviso("Coloca el cursor en el párrafo al que quieres dar estilo.")
        self.pedir_formato()

    def editar_estilos(self) -> None:
        """Diálogo «Estilos…». El formato de la selección sirve de base para uno nuevo."""

        def al_recibir(info: Any) -> None:
            info = info or {}
            usos = (info.get("usos") or {}).get("estilos", {})
            filas = self.vista.pedir_estilos(document.estilos(self.estado.datos), info.get("estado") or {}, usos)
            if filas is not None:
                self.cambiar_tabla("estilos", filas)

        self.editor.estado_y_usos(al_recibir)

    def editar_resaltados(self) -> None:
        """Nombre y color de los resaltados: cambia el documento, no el texto."""

        def al_recibir(usos: Any) -> None:
            filas = self.vista.pedir_resaltados(self.estado.datos["resaltados"], (usos or {}).get("resaltados"))
            if filas is not None:
                self.cambiar_tabla("resaltados", filas)

        self.editor.usos_datos(al_recibir)

    def editar_colores(self) -> None:
        """Nombre y tonos (claro y oscuro) de los colores del texto."""

        def al_recibir(usos: Any) -> None:
            filas = self.vista.pedir_colores(document.colores(self.estado.datos), (usos or {}).get("colores"))
            if filas is not None:
                self.cambiar_tabla("colores", filas)

        self.editor.usos_datos(al_recibir)

    def cambiar_tabla(self, clave: str, filas: list[dict[str, Any]]) -> None:
        """Pone la tabla nueva (resaltados, colores o estilos) en los datos del documento y, si se ha quitado
        alguno, se lo quita también al texto: si no, quedarían marcas huérfanas. Lo del texto se deshace con
        Ctrl+Z."""
        quedan = {f["id"] for f in filas}
        quitados = [f["id"] for f in self.estado.datos[clave] if f["id"] not in quedan]
        self.estado.datos = document.normalizar({**self.estado.datos, clave: filas})
        self.aplicar_datos()
        if quitados:
            listas: dict[str, list[str]] = {"resaltados": [], "colores": [], "estilos": []}
            listas[clave] = quitados
            self.editor.olvidar_datos(listas["resaltados"], listas["colores"], listas["estilos"])
        self._al_modificar()
        self.pedir_formato()

    def actualizar_estilo_desde_seleccion(self) -> None:
        """Lo que la selección tiene distinto de su párrafo pasa a su estilo (como en Word)."""

        def al_recibir(info: Any) -> None:
            if not info:
                self.vista.mostrar_aviso("Selecciona el texto con el formato que quieres para su estilo.")
                return
            if not info.get("estilo"):
                self.vista.mostrar_aviso("La selección abarca párrafos con estilos distintos.")
                return
            cambios = info.get("cambios") or {}
            if not cambios:
                self.vista.mostrar_aviso("Selecciona texto con un formato distinto del de su estilo.")
                return
            estilos = copy.deepcopy(document.estilos(self.estado.datos))
            estilo = next((e for e in estilos if e["id"] == info["estilo"]), None)
            if estilo is None:
                return
            estilo.update(cambios)
            self.cambiar_tabla("estilos", estilos)
            self.vista.mostrar_aviso(f"Estilo «{estilo['nombre']}» actualizado.")

        self.vista.enfocar_editor()
        self.editor.formato_para_estilo(al_recibir)

    # ---------- datos del documento ----------

    def aplicar_datos(self) -> None:
        """Pasa al editor el CSS de los datos y rehace la lista de resaltados.

        El CSS lo genera la misma función que escribe el <style> del archivo guardado, así que lo que se ve y lo
        que se guarda no se separan."""
        self.editor.aplicar_css_datos(document.css_de_datos(self.estado.datos))
        # Los números de las hojas del modo página (RF-41); no toca el texto.
        self.editor.configurar_numeracion(self.estado.datos["numeracion"])
        self.vista.refrescar_datos()

    def poner_tamano_furigana(self, pct: int) -> None:
        """Formato → Tamaño del furigana: cambia los datos del documento, no el texto."""
        if pct == self.estado.datos.get("furigana"):
            return
        self.estado.datos = document.normalizar({**self.estado.datos, "furigana": pct})
        self.aplicar_datos()
        self._al_modificar()
        self.vista.mostrar_aviso(f"Furigana al {self.estado.datos['furigana']} % de la letra.")

    def editar_numeracion(self) -> None:
        """Formato → Numeración de páginas… (RF-41): cambia los datos del documento, no el texto. Como el tamaño
        del furigana, marca el documento como modificado y no entra en Ctrl+Z."""
        elegida = self.vista.pedir_numeracion(self.estado.datos["numeracion"])
        if elegida is None:
            return
        nuevos = document.normalizar({**self.estado.datos, "numeracion": elegida})
        if nuevos["numeracion"] == self.estado.datos["numeracion"]:
            return
        self.estado.datos = nuevos
        self.aplicar_datos()
        self._al_modificar()
        if not nuevos["numeracion"]["activa"]:
            self.vista.mostrar_aviso("Páginas sin numerar.")
        elif self.vista.modo_pagina_marcado() and self.vista.modo_pagina_permitido():
            self.vista.mostrar_aviso("Páginas numeradas.")
        else:
            self.vista.mostrar_aviso("Páginas numeradas: los números se ven en modo página (Ctrl+Alt+P) y en el PDF.")
