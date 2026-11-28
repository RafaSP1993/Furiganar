"""Vistas, editor y servicios falsos para probar los presentadores sin Qt (ADR-20, RNF-03).

El editor falso se construye a partir de los Protocols de `presenters.puertos`: solo acepta métodos que existen
allí, así que un presentador no puede pedirle nada que el puerto no declare. Cada llamada se anota en `llamadas`; si
el método recibe una `respuesta`, se le contesta con lo que haya en `respuestas[nombre]` (o `None`).
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from furiedit.presenters import puertos


def _metodos(*protocolos: type) -> set[str]:
    return {n for p in protocolos for n in dir(p) if not n.startswith("_")}


METODOS_EDITOR = _metodos(puertos.Editor)
METODOS_VISTA_PRINCIPAL = _metodos(puertos.VistaPrincipal)
METODOS_VISTA_ESTILO = _metodos(puertos.VistaEstilo)
METODOS_VISTA_ANALISIS = _metodos(puertos.VistaAnalisis)
METODOS_VISTA_ARCHIVO = _metodos(puertos.VistaArchivo)


class EditorFalso:
    """Cumple `puertos.Editor`: anota las llamadas y contesta las que piden respuesta."""

    def __init__(self, **respuestas: Any) -> None:
        self.llamadas: list[tuple[str, tuple[Any, ...]]] = []
        self.respuestas: dict[str, Any] = dict(respuestas)
        self.pendientes: dict[str, Callable[[Any], None]] = {}  # los que se contestan a mano con `contestar`

    def __getattr__(self, nombre: str) -> Callable[..., None]:
        if nombre not in METODOS_EDITOR:
            raise AttributeError(f"El puerto del editor no tiene «{nombre}»")
        pide_respuesta = "respuesta" in inspect.signature(getattr(puertos.Editor, nombre)).parameters

        def llamar(*args: Any) -> None:
            if pide_respuesta:
                *args_sin, respuesta = args
                self.llamadas.append((nombre, tuple(args_sin)))
                if nombre in self.respuestas:
                    respuesta(self.respuestas[nombre])
                else:
                    self.pendientes[nombre] = respuesta
            else:
                self.llamadas.append((nombre, args))

        return llamar

    def contestar(self, nombre: str, valor: Any) -> None:
        self.pendientes.pop(nombre)(valor)

    def nombres(self) -> list[str]:
        return [n for n, _a in self.llamadas]

    def argumentos(self, nombre: str) -> list[tuple[Any, ...]]:
        return [a for n, a in self.llamadas if n == nombre]


class VistaFalsa:
    """Una sola vista falsa para los tres presentadores (la ventana real también es una sola)."""

    def __init__(self) -> None:
        self.eventos: list[tuple[str, tuple[Any, ...]]] = []
        self.vertical = False
        self.pagina_marcada = False
        self.pagina_permitida = True
        self.cargado = True
        self.analisis_on = True
        self.panel_analisis_abierto = False
        self.panel_navegacion_abierto = False
        self.modo = "fondo"
        self.categorias = ["a", "b"]
        self.con_terminaciones = True
        # Lo que contestan los diálogos (None = cancelar)
        self.lectura: tuple[str, bool] | None = None
        self.diccionario: dict[str, str] | None = None
        self.hoja: int | None = None
        self.estilos: list[dict[str, Any]] | None = None
        self.resaltados: list[dict[str, Any]] | None = None
        self.colores: list[dict[str, Any]] | None = None
        self.numeracion: dict[str, Any] | None = None
        # Los de archivo (F3.3): ruta elegida (None = cancelar) y respuestas de las preguntas
        self.ruta_abrir: str | None = None
        self.ruta_guardar: str | None = None
        self.guardar_cambios: str | None = None  # «guardar», «descartar» o None (Cancelar)
        self.recuperaciones: list[str | None] = []  # una respuesta por copia que se ofrezca
        self.dialogos: list[tuple[str, tuple[Any, ...]]] = []

    def _anotar(self, nombre: str, *args: Any) -> None:
        self.eventos.append((nombre, args))

    def nombres(self) -> list[str]:
        return [n for n, _a in self.eventos]

    def argumentos(self, nombre: str) -> list[tuple[Any, ...]]:
        return [a for n, a in self.eventos if n == nombre]

    def avisos(self) -> list[str]:
        return [a[0] for n, a in self.eventos if n == "mostrar_aviso"]

    # --- VistaBase
    def enfocar_editor(self) -> None:
        self._anotar("enfocar_editor")

    def editor_cargado(self) -> bool:
        return self.cargado

    def mostrar_aviso(self, texto: str, ms: int = 4000) -> None:
        self._anotar("mostrar_aviso", texto, ms)

    def mostrar_error(self, titulo: str, error: Exception) -> None:
        self._anotar("mostrar_error", titulo, error)

    # --- VistaDeModo
    def es_vertical(self) -> bool:
        return self.vertical

    def modo_pagina_marcado(self) -> bool:
        return self.pagina_marcada

    def modo_pagina_permitido(self) -> bool:
        return self.pagina_permitida

    # --- VistaPrincipal
    def poner_titulo(self, titulo: str, guardado: str) -> None:
        self._anotar("poner_titulo", titulo, guardado)

    def poner_recuento(self, texto: str) -> None:
        self._anotar("poner_recuento", texto)

    def mostrar_estadisticas(self, tabla: str) -> None:
        self._anotar("mostrar_estadisticas", tabla)

    def poner_pagina(self, texto: str | None) -> None:
        self._anotar("poner_pagina", texto)

    def pedir_pagina(self, total: int, actual: int) -> int | None:
        self._anotar("pedir_pagina", total, actual)
        return self.hoja

    def activar_modo_pagina(self) -> None:
        self.pagina_marcada = True
        self._anotar("activar_modo_pagina")

    def permitir_modo_pagina(self, permitido: bool) -> None:
        self.pagina_permitida = permitido
        self._anotar("permitir_modo_pagina", permitido)

    def alternar_marcas(self) -> None:
        self._anotar("alternar_marcas")

    def poner_zoom_qt(self, factor: float) -> None:
        self._anotar("poner_zoom_qt", factor)

    def empezar_espera(self, mensaje: str) -> None:
        self._anotar("empezar_espera", mensaje)

    def terminar_espera(self, habia_espera: bool) -> None:
        self._anotar("terminar_espera", habia_espera)

    def reiniciar_recuento(self) -> None:
        self._anotar("reiniciar_recuento")

    def reiniciar_paneles(self) -> None:
        self._anotar("reiniciar_paneles")

    def pedir_lectura(
        self, titulo: str, palabra: str, candidatas: list[str], vacia_quita: bool
    ) -> tuple[str, bool] | None:
        self.dialogos.append(("lectura", (titulo, palabra, candidatas, vacia_quita)))
        return self.lectura

    def pedir_diccionario(self, entradas: dict[str, str]) -> dict[str, str] | None:
        self.dialogos.append(("diccionario", (dict(entradas),)))
        return self.diccionario

    # --- VistaEstilo
    def llenar_menu_resaltados(self) -> None:
        self._anotar("llenar_menu_resaltados")

    def llenar_menu_colores(self) -> None:
        self._anotar("llenar_menu_colores")

    def refrescar_datos(self) -> None:
        self._anotar("refrescar_datos")

    def mostrar_formato(self, formato: Any) -> None:
        self._anotar("mostrar_formato", formato)

    def pedir_estilos(self, estilos: list[dict[str, Any]], estado: dict[str, Any], usos: dict[str, int]):
        self.dialogos.append(("estilos", (estilos, estado, usos)))
        return self.estilos

    def pedir_resaltados(self, filas: list[dict[str, Any]], usos: dict[str, int] | None):
        self.dialogos.append(("resaltados", (filas, usos)))
        return self.resaltados

    def pedir_colores(self, filas: list[dict[str, Any]], usos: dict[str, int] | None):
        self.dialogos.append(("colores", (filas, usos)))
        return self.colores

    def pedir_numeracion(self, numeracion: dict[str, Any]) -> dict[str, Any] | None:
        self.dialogos.append(("numeracion", (numeracion,)))
        return self.numeracion

    # --- VistaAnalisis
    def analisis_habilitado(self) -> bool:
        return self.analisis_on

    def analisis_abierto(self) -> bool:
        return self.panel_analisis_abierto

    def navegacion_abierta(self) -> bool:
        return self.panel_navegacion_abierto

    def modo_analisis(self) -> str:
        return self.modo

    def categorias_visibles(self) -> list[str]:
        return self.categorias

    def terminaciones(self) -> bool:
        return self.con_terminaciones

    def poner_recuento_analisis(self, recuento: dict[str, int] | None) -> None:
        self._anotar("poner_recuento_analisis", recuento)

    def desactivar_analisis(self, motivo: str) -> None:
        self._anotar("desactivar_analisis", motivo)

    def poner_esquema(self, titulos: list[Any]) -> None:
        self._anotar("poner_esquema", titulos)

    # --- VistaArchivo
    def pedir_ruta_abrir(self, titulo: str, filtro: str) -> str | None:
        self.dialogos.append(("abrir", (titulo, filtro)))
        return self.ruta_abrir

    def pedir_ruta_guardar(self, titulo: str, propuesta: str, filtro: str) -> str | None:
        self.dialogos.append(("guardar", (titulo, propuesta, filtro)))
        return self.ruta_guardar

    def preguntar_guardar_cambios(self) -> str | None:
        self.dialogos.append(("cambios", ()))
        return self.guardar_cambios

    def preguntar_recuperacion(self, nombre: str, fecha: str) -> str | None:
        self.dialogos.append(("recuperar", (nombre, fecha)))
        return self.recuperaciones.pop(0) if self.recuperaciones else None

    def mostrar_advertencia(self, titulo: str, texto: str) -> None:
        self._anotar("mostrar_advertencia", titulo, texto)

    def preparar_pdf(self) -> None:
        self._anotar("preparar_pdf")

    def imprimir_pdf(self, ruta: str) -> None:
        self._anotar("imprimir_pdf", ruta)

    def restaurar_tras_pdf(self) -> None:
        self._anotar("restaurar_tras_pdf")


class AjustesFalsos:
    def __init__(self) -> None:
        self.valores: dict[str, object] = {}

    def leer(self, clave: str) -> object:
        return self.valores.get(clave)

    def guardar(self, clave: str, valor: object) -> None:
        self.valores[clave] = valor


class ProgramadorFalso:
    """Cumple `puertos.Programador`: guarda lo programado y lo ejecuta cuando el test lo pide."""

    def __init__(self) -> None:
        self.pendientes: list[tuple[int, Callable[[], None]]] = []

    def __call__(self, ms: int, funcion: Callable[[], None]) -> None:
        self.pendientes.append((ms, funcion))

    def ejecutar(self) -> None:
        pendientes, self.pendientes = self.pendientes, []
        for _ms, f in pendientes:
            f()


class TrabajosFalsos:
    """Cumple `puertos.PuertoTrabajos`: el trabajo se hace al llamar a `terminar` (en el hilo del test)."""

    def __init__(self) -> None:
        self.lanzados: dict[str, tuple[Callable[[], Any], Callable[[Any], None], Callable[[Exception], None]]] = {}
        self.descartados: list[str] = []

    def lanzar(self, clave, funcion, al_terminar, al_fallar) -> int:
        self.lanzados[clave] = (funcion, al_terminar, al_fallar)
        return len(self.lanzados)

    def descartar(self, clave: str) -> bool:
        self.descartados.append(clave)
        return self.lanzados.pop(clave, None) is not None

    def terminar(self, clave: str) -> None:
        funcion, al_terminar, al_fallar = self.lanzados.pop(clave)
        try:
            resultado = funcion()
        except Exception as e:  # noqa: BLE001
            al_fallar(e)
        else:
            al_terminar(resultado)


class DiccionarioFalso:
    def __init__(self, entradas: dict[str, str] | None = None, falla: bool = False) -> None:
        self._entradas = dict(entradas or {})
        self.falla = falla
        self.guardados: list[dict[str, str]] = []

    def entradas(self) -> dict[str, str]:
        return dict(self._entradas)

    def guardar(self, entradas: dict[str, str]) -> None:
        if self.falla:
            raise OSError("disco lleno")
        self._entradas = dict(entradas)
        self.guardados.append(dict(entradas))


class CandadosFalsos:
    """Hace de `QLockFile` (`services.autorrecuperacion.Candado`): `ocupados` son las rutas de ventanas abiertas
    (de otro FuriEdit). Anota cada candado que se toma o se suelta."""

    def __init__(self, ocupados: set[str] | None = None) -> None:
        self.ocupados = set(ocupados or ())
        self.eventos: list[tuple[str, str]] = []

    def __call__(self, ruta: Any) -> CandadoFalso:
        return CandadoFalso(self, str(ruta))


class CandadoFalso:
    def __init__(self, candados: CandadosFalsos, ruta: str) -> None:
        self.candados, self.ruta = candados, ruta

    def tomar(self) -> bool:
        self.candados.eventos.append(("tomar", self.ruta))
        if self.ruta in self.candados.ocupados:
            return False
        self.candados.ocupados.add(self.ruta)
        return True

    def soltar(self) -> None:
        self.candados.eventos.append(("soltar", self.ruta))
        self.candados.ocupados.discard(self.ruta)


class Montaje:
    """Los tres presentadores conectados como en `MainWindow.__init__`, con todo falso."""

    def __init__(self, **respuestas: Any) -> None:
        from furiedit.presenters import AnalysisPresenter, EstadoDocumento, MainPresenter, StylePresenter

        self.editor = EditorFalso(**respuestas)
        self.vista = VistaFalsa()
        self.estado = EstadoDocumento()
        self.ajustes = AjustesFalsos()
        self.trabajos = TrabajosFalsos()
        self.diccionario = DiccionarioFalso()
        self.programar = ProgramadorFalso()
        self.analisis = AnalysisPresenter(
            self.editor, self.vista, self.estado, self.ajustes, self.trabajos, self.programar,
            analizar_documento=lambda texto, cortes, terminaciones: [(0, len(texto), "sustantivo")],
            recuento=lambda tramos: {"sustantivo": len(tramos)},
            css_analisis=lambda: "/* css */",
        )
        self.principal = MainPresenter(
            self.editor, self.vista, self.estado, self.ajustes, self.trabajos, self.diccionario, self.programar,
            pedir_formato=lambda: self.estilo.pedir_formato(),
            paneles_al_dia=lambda: self.analisis.paneles_al_dia(),
            furiganizar=lambda html: html.replace("日", "<ruby>日<rt>ひ</rt></ruby>"),
            furigana_del_ime=lambda texto, kana: f"<ruby>{texto}<rt>{kana}</rt></ruby>" if kana else None,
            candidatas=lambda base, actual=None: ["から", "つら"],
        )
        self.estilo = StylePresenter(self.editor, self.vista, self.estado, self.principal.marcar_modificado)

    def con_archivo(self, carpeta: Any, ocupados: set[str] | None = None) -> Montaje:
        """Añade `FilePresenter` (F3.3) conectado como en `MainWindow.__init__`, con las copias en `carpeta`."""
        from furiedit.presenters import FilePresenter
        from furiedit.services.autorrecuperacion import AutoRecoveryService
        from furiedit.services.recientes import RecentFilesService

        self.candados = CandadosFalsos(ocupados)
        self.copias = AutoRecoveryService(carpeta, self.candados, ident="estaventana")
        self.copias.tomar_candado()
        self.recientes = RecentFilesService(self.ajustes)
        self.archivo = FilePresenter(
            self.editor, self.vista, self.estado, self.recientes, self.copias, self.programar,
            aplicar_datos=self.estilo.aplicar_datos,
            al_cambiar_de_documento=lambda: (self.analisis.borrar(), self.principal.descartar_furigana()),
            tras_cargar=lambda: (self.principal.contar(), self.analisis.al_cargar_documento()),
            actualizar_titulo=self.principal.actualizar_titulo,
            marcar_modificado=self.principal.marcar_modificado,
        )
        return self
