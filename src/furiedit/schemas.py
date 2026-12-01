"""Esquemas Pydantic v2 para validación y normalización de datos (ADR-18).

Centraliza las estructuras de datos del documento, metadatos de recuperación y
modelo de lecturas, reemplazando la validación imperativa manual.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError, field_validator, model_validator

# Límites de estilo y furigana.
INTERLINEADO_MIN, INTERLINEADO_MAX = 1.8, 4.0
ESPACIADO_MIN, ESPACIADO_MAX = -0.2, 1.0
FURIGANA_MIN, FURIGANA_MAX, FURIGANA_NORMAL = 40, 60, 50

POSICIONES_NUMERO = ("abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha")
FORMATOS_NUMERO = ("arabe", "ancho", "kanji")
NUMERO_INICIO_MAX = 9999
NUMERO_TEXTO_MAX = 10

ALINEACIONES = {
    "izquierda": "start",
    "centro": "center",
    "derecha": "end",
    "justificado": "justify",
}

# \Z y no $: $ acepta también un salto de línea al final («a\n» valdría como id o como color).
ID_VALIDO = re.compile(r"^[A-Za-z0-9_-]{1,32}\Z")
COLOR_VALIDO = re.compile(r"^#[0-9A-Fa-f]{3,8}\Z")
_FUENTE_PROHIBIDA = re.compile(r'["\'\\{};<>]')

PosicionNumero = Literal["abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha"]
FormatoNumero = Literal["arabe", "ancho", "kanji"]
Alineacion = Literal["izquierda", "centro", "derecha", "justificado"]

RESALTADOS_POR_DEFECTO: list[dict[str, Any]] = [
    {"id": "r1", "nombre": "Amarillo", "color": "#ffe9a8"},
    {"id": "r2", "nombre": "Verde", "color": "#cdebc5"},
    {"id": "r3", "nombre": "Azul", "color": "#cfe2f7"},
    {"id": "r4", "nombre": "Rosa", "color": "#f8d4e0"},
]

COLORES_POR_DEFECTO: list[dict[str, Any]] = [
    {"id": "c1", "nombre": "Rojo", "claro": "#c62828", "oscuro": "#ff8a80"},
    {"id": "c2", "nombre": "Azul", "claro": "#1565c0", "oscuro": "#82b1ff"},
    {"id": "c3", "nombre": "Verde", "claro": "#2e7d32", "oscuro": "#a5d6a7"},
    {"id": "c4", "nombre": "Gris", "claro": "#6d6d6d", "oscuro": "#b5b5b5"},
]

ESTILOS_POR_DEFECTO: list[dict[str, Any]] = [
    {"id": "normal", "nombre": "Normal", "tamano": 15},
    {"id": "titulo1", "nombre": "Título 1", "tamano": 26, "negrita": True, "antes": 1.2, "despues": 0.5},
    {"id": "titulo2", "nombre": "Título 2", "tamano": 20, "negrita": True, "antes": 1.0, "despues": 0.4},
    {"id": "jisage", "nombre": "Párrafo con 字下げ", "primera": 1.0},
    {"id": "centrado", "nombre": "Centrado", "alineacion": "centro"},
    {"id": "derecha", "nombre": "Derecha", "alineacion": "derecha"},
    {"id": "cita", "nombre": "Cita", "sangria": 2.0, "antes": 0.6, "despues": 0.6},
    {"id": "nota", "nombre": "Nota", "tamano": 12, "antes": 0.4, "despues": 0.4},
]

ESTILO_VACIO: dict[str, Any] = {
    "fuente": "",
    "tamano": 0,
    "negrita": False,
    "subrayado": False,
    "bouten": False,
    "color": "",
    "alineacion": "izquierda",
    "sangria": 0,
    "primera": 0,
    "interlineado": 0,
    "espaciado": 0,
    "antes": 0,
    "despues": 0,
}

NUMERACION_POR_DEFECTO: dict[str, Any] = {
    "activa": False,
    "posicion": "abajo-centro",
    "formato": "arabe",
    "inicio": 1,
    "primera": True,
    "prefijo": "",
    "sufijo": "",
    "total": False,
}


def _numero_no_negativo(valor: Any, maximo: float) -> float:
    if isinstance(valor, bool):
        return 0
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(n) or n < 0:
        return 0
    return round(min(n, maximo), 2)


def _numero_acotado(valor: Any, minimo: float, maximo: float) -> float:
    if isinstance(valor, bool):
        return 0
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(n):
        return 0
    return round(max(minimo, min(n, maximo)), 2)


def _limpiar_texto_nombre(valor: Any, fallback: str) -> str:
    texto = str(valor if valor is not None else "").strip()
    return texto or fallback


class Resaltado(BaseModel):
    """Definición de un resaltado con nombre del documento."""

    id: str
    nombre: str = ""
    color: str

    @field_validator("id", mode="before")
    @classmethod
    def _validar_id(cls, v: Any) -> str:
        ident = str(v if v is not None else "")
        if not ID_VALIDO.match(ident):
            raise ValueError(f"ID de resaltado inválido: {ident!r}")
        return ident

    @field_validator("color", mode="before")
    @classmethod
    def _validar_color(cls, v: Any) -> str:
        color = str(v if v is not None else "")
        if not COLOR_VALIDO.match(color):
            raise ValueError(f"Color de resaltado inválido: {color!r}")
        return color

    @model_validator(mode="after")
    def _normalizar_nombre(self) -> Resaltado:
        self.nombre = _limpiar_texto_nombre(self.nombre, self.id)
        return self


class ColorTexto(BaseModel):
    """Definición de un color de texto con variante clara y oscura."""

    id: str
    nombre: str = ""
    claro: str
    oscuro: str = ""

    @field_validator("id", mode="before")
    @classmethod
    def _validar_id(cls, v: Any) -> str:
        ident = str(v if v is not None else "")
        if not ID_VALIDO.match(ident):
            raise ValueError(f"ID de color inválido: {ident!r}")
        return ident

    @field_validator("claro", mode="before")
    @classmethod
    def _validar_claro(cls, v: Any) -> str:
        color = str(v if v is not None else "")
        if not COLOR_VALIDO.match(color):
            raise ValueError(f"Color claro inválido: {color!r}")
        return color

    @model_validator(mode="after")
    def _normalizar_campos(self) -> ColorTexto:
        self.nombre = _limpiar_texto_nombre(self.nombre, self.id)
        if not COLOR_VALIDO.match(self.oscuro):
            self.oscuro = self.claro
        return self


class EstiloParrafo(BaseModel):
    """Estilo de párrafo del documento."""

    id: str
    nombre: str = ""
    fuente: str = ""
    tamano: float = 0
    negrita: bool = False
    subrayado: bool = False
    bouten: bool = False
    color: str = ""
    alineacion: Alineacion = "izquierda"
    sangria: float = 0
    primera: float = 0
    interlineado: float = 0
    espaciado: float = 0
    antes: float = 0
    despues: float = 0

    @field_validator("id", mode="before")
    @classmethod
    def _validar_id(cls, v: Any) -> str:
        ident = str(v if v is not None else "")
        if not ID_VALIDO.match(ident):
            raise ValueError(f"ID de estilo inválido: {ident!r}")
        return ident

    @field_validator("nombre", mode="before")
    @classmethod
    def _coercer_nombre(cls, v: Any) -> str:
        return str(v if v is not None else "").strip()

    @field_validator("fuente", mode="before")
    @classmethod
    def _limpiar_fuente(cls, v: Any) -> str:
        limpia = _FUENTE_PROHIBIDA.sub("", str(v if v is not None else ""))
        # El último strip(): al cortar en 64 puede quedar un espacio al final y normalizar dejaría de ser idempotente.
        return re.sub(r"\s+", " ", limpia).strip()[:64].strip()

    @field_validator("negrita", "subrayado", "bouten", mode="before")
    @classmethod
    def _coercer_bool(cls, v: Any) -> bool:
        return bool(v)

    @field_validator("tamano", mode="before")
    @classmethod
    def _validar_tamano(cls, v: Any) -> float:
        return _numero_no_negativo(v, 200)

    @field_validator("sangria", "primera", "antes", "despues", mode="before")
    @classmethod
    def _validar_medida(cls, v: Any) -> float:
        return _numero_no_negativo(v, 20)

    @field_validator("interlineado", mode="before")
    @classmethod
    def _validar_interlineado(cls, v: Any) -> float:
        val = _numero_no_negativo(v, INTERLINEADO_MAX)
        return max(val, INTERLINEADO_MIN) if val else 0

    @field_validator("espaciado", mode="before")
    @classmethod
    def _validar_espaciado(cls, v: Any) -> float:
        return _numero_acotado(v, ESPACIADO_MIN, ESPACIADO_MAX)

    @field_validator("color", mode="before")
    @classmethod
    def _validar_color(cls, v: Any) -> str:
        color = str(v if v is not None else "")
        return color if COLOR_VALIDO.match(color) else ""

    @field_validator("alineacion", mode="before")
    @classmethod
    def _validar_alineacion(cls, v: Any) -> Alineacion:
        alin = str(v if v is not None else "")
        if alin in ALINEACIONES:
            return alin  # type: ignore[return-value]
        return "izquierda"

    @model_validator(mode="after")
    def _nombre_por_defecto(self) -> EstiloParrafo:
        if not self.nombre:
            self.nombre = self.id
        return self


class NumeracionPaginas(BaseModel):
    """Opciones de numeración de páginas en modo página y PDF."""

    activa: bool = False
    posicion: PosicionNumero = "abajo-centro"
    formato: FormatoNumero = "arabe"
    inicio: int = 1
    primera: bool = True
    prefijo: str = ""
    sufijo: str = ""
    total: bool = False

    @classmethod
    def desde_bruto(cls, valor: Any) -> NumeracionPaginas:
        """Normaliza tolerando tipos inválidos campo a campo (retrocompatible)."""
        if not isinstance(valor, dict):
            return cls()
        limpio: dict[str, Any] = {}
        for clave in ("activa", "primera", "total"):
            if isinstance(valor.get(clave), bool):
                limpio[clave] = valor[clave]
        if valor.get("posicion") in POSICIONES_NUMERO:
            limpio["posicion"] = valor["posicion"]
        if valor.get("formato") in FORMATOS_NUMERO:
            limpio["formato"] = valor["formato"]
        inicio = valor.get("inicio")
        if isinstance(inicio, (int, float)) and not isinstance(inicio, bool) and math.isfinite(inicio):
            limpio["inicio"] = round(max(1, min(inicio, NUMERO_INICIO_MAX)))
        for clave in ("prefijo", "sufijo"):
            crudo = valor.get(clave)
            if isinstance(crudo, str):
                sin_control = "".join(c for c in crudo if not unicodedata.category(c).startswith("C"))
                limpio[clave] = sin_control[:NUMERO_TEXTO_MAX]
        return cls(**limpio)


class DocumentoDatos(BaseModel):
    """Datos estructurados embebidos en el ``<head>`` del HTML de FuriEdit."""

    model_config = ConfigDict(extra="allow")

    resaltados: list[Resaltado] = Field(
        default_factory=lambda: [Resaltado.model_validate(r) for r in RESALTADOS_POR_DEFECTO]
    )
    estilos: list[EstiloParrafo] = Field(
        default_factory=lambda: [EstiloParrafo.model_validate(e) for e in ESTILOS_POR_DEFECTO]
    )
    colores: list[ColorTexto] = Field(
        default_factory=lambda: [ColorTexto.model_validate(c) for c in COLORES_POR_DEFECTO]
    )
    furigana: int = FURIGANA_NORMAL
    numeracion: NumeracionPaginas = Field(default_factory=NumeracionPaginas)

    @field_validator("resaltados", mode="before")
    @classmethod
    def _filtrar_resaltados(cls, v: Any) -> list[Resaltado]:
        buenos: list[Resaltado] = []
        vistos: set[str] = set()
        if isinstance(v, list):
            for item in v:
                if not isinstance(item, dict):
                    continue
                try:
                    modelo = Resaltado.model_validate(item)
                except ValidationError:
                    continue
                if modelo.id not in vistos:
                    vistos.add(modelo.id)
                    buenos.append(modelo)
        return buenos or [Resaltado.model_validate(r) for r in RESALTADOS_POR_DEFECTO]

    @field_validator("colores", mode="before")
    @classmethod
    def _filtrar_colores(cls, v: Any) -> list[ColorTexto]:
        buenos: list[ColorTexto] = []
        vistos: set[str] = set()
        if isinstance(v, list):
            for item in v:
                if not isinstance(item, dict):
                    continue
                try:
                    modelo = ColorTexto.model_validate(item)
                except ValidationError:
                    continue
                if modelo.id not in vistos:
                    vistos.add(modelo.id)
                    buenos.append(modelo)
        return buenos or [ColorTexto.model_validate(c) for c in COLORES_POR_DEFECTO]

    @field_validator("estilos", mode="before")
    @classmethod
    def _filtrar_estilos(cls, v: Any) -> list[EstiloParrafo]:
        buenos: list[EstiloParrafo] = []
        vistos: set[str] = set()
        if isinstance(v, list):
            for item in v:
                if not isinstance(item, dict):
                    continue
                try:
                    modelo = EstiloParrafo.model_validate(item)
                except ValidationError:
                    continue
                if modelo.id not in vistos:
                    vistos.add(modelo.id)
                    buenos.append(modelo)
        if not buenos:
            return [EstiloParrafo.model_validate(e) for e in ESTILOS_POR_DEFECTO]
        if "normal" not in vistos:
            buenos.insert(0, EstiloParrafo.model_validate(ESTILOS_POR_DEFECTO[0]))
        else:
            buenos.sort(key=lambda e: e.id != "normal")
        return buenos

    @field_validator("furigana", mode="before")
    @classmethod
    def _validar_furigana(cls, v: Any) -> int:
        if isinstance(v, bool):
            return FURIGANA_NORMAL
        try:
            n = float(v)
        except (TypeError, ValueError):
            return FURIGANA_NORMAL
        if not math.isfinite(n):
            return FURIGANA_NORMAL
        return round(max(FURIGANA_MIN, min(n, FURIGANA_MAX)))

    @field_validator("numeracion", mode="before")
    @classmethod
    def _validar_numeracion(cls, v: Any) -> NumeracionPaginas:
        return NumeracionPaginas.desde_bruto(v)

    @classmethod
    def desde_bruto(cls, datos: Any) -> DocumentoDatos:
        """Crea un ``DocumentoDatos`` validado y normalizado a partir de cualquier entrada."""
        if not isinstance(datos, dict):
            return cls()
        return cls.model_validate(datos)


class ModeloLecturasData(BaseModel):
    """Esquema del JSON ``modelo_lecturas.json``."""

    tipo: str = ""
    nota: str = ""
    umbral: float
    lexico: dict[str, dict[str, int]]
    pesos: dict[str, float]


class RecuperacionMeta(BaseModel):
    """Metadatos de una copia de autorrecuperación (``<id>.json``)."""

    ruta: str = ""
    fecha: float = 0.0

    @field_validator("ruta", mode="before")
    @classmethod
    def _coercer_ruta(cls, v: Any) -> str:
        return str(v or "")


# ---------------------------------------------------------------------------
# El puente con el editor (6i.3, ADR-22): lo que cruza el QWebChannel
# ---------------------------------------------------------------------------

# Las funciones del editor (`editor.html`) que Python puede llamar. La misma lista está en `COMANDOS_PUENTE` del
# editor (`tests/test_puente_editor.py` comprueba que coinciden y que cada una existe).
ComandoEditor = Literal[
    # furigana
    "activarAutoFurigana", "pedirSeleccionFurigana", "terminarPedidoFurigana", "textoPendiente", "aplicarPendiente",
    "infoRuby", "reemplazarRuby", "textoSeleccion", "reemplazarSeleccion", "quitarFurigana", "mostrarFurigana",
    "estadoMenu",
    # el documento entero
    "htmlDocumento", "htmlActual", "ponerContenido", "quitarFoco", "darFoco", "deshacer", "rehacer",
    # vista y página
    "aplicarTema", "aplicarVista", "mostrarMarcas", "ponerZoomVista", "avisoTemporal", "configurarPagina",
    "modoPagina", "infoPaginas", "irAPagina", "datosEstadisticas", "estadisticasConPaginas", "tablasBusqueda",
    # idioma de la interfaz (6j, RF-43): los textos propios del editor
    "ponerTextos",
    # formato
    "formatear", "quitarFormato", "resaltar", "colorear", "aplicarEstilo", "formatoSeleccion", "estadoYUsos",
    "usosDatos", "formatoParaEstilo", "cifrasEnHorizontal", "textosParaConvertir", "aplicarConversion",
    "insertarSimbolo", "insertarSalto",
    # datos del documento
    "aplicarCSSDatos", "configurarNumeracion", "olvidarDatos",
    # búsqueda
    "buscar", "reemplazar", "reemplazarTodo",
    # análisis y navegación
    "analisisDisponible", "aplicarCSSAnalisis", "modoAnalisis", "mostrarCategorias", "datosAnalisis",
    "pintarAnalisis", "borrarAnalisis", "esquema", "irATitulo",
]
COMANDOS_EDITOR: tuple[str, ...] = get_args(ComandoEditor)


class LlamadaAlEditor(BaseModel):
    """Python → editor: llamar a `funcion(*args)`. `id` 0: no se espera respuesta."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=0)
    funcion: ComandoEditor
    args: list[JsonValue] = Field(default_factory=list)


class RespuestaDelEditor(BaseModel):
    """Editor → Python: lo que devolvió la llamada `id` (None si la función no existe, falla o no devuelve nada)."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    valor: JsonValue = None
