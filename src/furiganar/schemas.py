"""Pydantic schemas that validate the document data, the app files and the editor messages."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError, field_validator, model_validator

LINE_HEIGHT_MIN, LINE_HEIGHT_MAX = 1.8, 4.0
SPACING_MIN, SPACING_MAX = -0.2, 1.0
FURIGANA_MIN, FURIGANA_MAX, FURIGANA_NORMAL = 40, 60, 50
FURIGANA_SIZES = (40, 45, 50, 55, 60)

NUMBER_POSITIONS = ("abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha")
NUMBER_FORMATS = ("arabe", "ancho", "kanji")
NUMBER_START_MAX = 9999
NUMBER_TEXT_MAX = 10

ALIGNMENTS = {
    "izquierda": "start",
    "centro": "center",
    "derecha": "end",
    "justificado": "justify",
}

# Direct paragraph format (classes "a-centro", "s-2", "p-1", "il-23"): line spacing by class suffix, indent in em.
LINE_SPACINGS = {"18": 1.8, "20": 2.0, "23": 2.3, "25": 2.5, "30": 3.0}
INDENT_MAX = 10
# Lists (classes "l-disco" for bullets, "n-cifras" for numbering) and borders ("b-caja"); shading is data-s.
BULLETS = ("disco", "punto")
NUMBERINGS = ("cifras", "circulo", "kanji")
BORDERS = ("caja", "abajo")
# Images (block <div class="imagen a-centro"><img class="w-50">): width in % of the line and alignment.
IMAGE_WIDTHS = ("25", "50", "75", "100")
IMAGE_ALIGNMENTS = ("izquierda", "centro", "derecha")
IMAGE_ALT_MAX = 300
# Tables: at most 50 rows and 10 columns when inserted (Tab and "insert row" can go past 50 rows), and the actions of
# "Edit table". The same names as FILAS_MAX, COLUMNAS_MAX and ACCIONES_TABLA in the editor (esquema.ts).
TABLE_MAX_ROWS = 50
TABLE_MAX_COLUMNS = 10
TABLE_ACTIONS = (
    "fila-antes", "fila-despues", "columna-antes", "columna-despues", "borrar-fila", "borrar-columna", "borrar-tabla",
)

VALID_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}\Z")
VALID_COLOR = re.compile(r"^#[0-9A-Fa-f]{3,8}\Z")
_FORBIDDEN_FONT = re.compile(r'["\'\\{};<>]')

NumberPosition = Literal["abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha"]
NumberFormat = Literal["arabe", "ancho", "kanji"]
Alignment = Literal["izquierda", "centro", "derecha", "justificado"]

DEFAULT_HIGHLIGHTS: list[dict[str, Any]] = [
    {"id": "r1", "nombre": "Amarillo", "color": "#ffe9a8"},
    {"id": "r2", "nombre": "Verde", "color": "#cdebc5"},
    {"id": "r3", "nombre": "Azul", "color": "#cfe2f7"},
    {"id": "r4", "nombre": "Rosa", "color": "#f8d4e0"},
]

DEFAULT_COLORS: list[dict[str, Any]] = [
    {"id": "c1", "nombre": "Rojo", "claro": "#c62828", "oscuro": "#ff8a80"},
    {"id": "c2", "nombre": "Azul", "claro": "#1565c0", "oscuro": "#82b1ff"},
    {"id": "c3", "nombre": "Verde", "claro": "#2e7d32", "oscuro": "#a5d6a7"},
    {"id": "c4", "nombre": "Gris", "claro": "#6d6d6d", "oscuro": "#b5b5b5"},
]

DEFAULT_STYLES: list[dict[str, Any]] = [
    {"id": "normal", "nombre": "Normal", "tamano": 15},
    {"id": "titulo1", "nombre": "Título 1", "tamano": 26, "negrita": True, "antes": 1.2, "despues": 0.5},
    {"id": "titulo2", "nombre": "Título 2", "tamano": 20, "negrita": True, "antes": 1.0, "despues": 0.4},
    {"id": "jisage", "nombre": "Párrafo con 字下げ", "primera": 1.0},
    {"id": "centrado", "nombre": "Centrado", "alineacion": "centro"},
    {"id": "derecha", "nombre": "Derecha", "alineacion": "derecha"},
    {"id": "cita", "nombre": "Cita", "sangria": 2.0, "antes": 0.6, "despues": 0.6},
    {"id": "nota", "nombre": "Nota", "tamano": 12, "antes": 0.4, "despues": 0.4},
]

EMPTY_STYLE: dict[str, Any] = {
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

DEFAULT_NUMBERING: dict[str, Any] = {
    "activa": False,
    "posicion": "abajo-centro",
    "formato": "arabe",
    "inicio": 1,
    "primera": True,
    "prefijo": "",
    "sufijo": "",
    "total": False,
}


def _non_negative_number(value: Any, maximum: float) -> float:
    if isinstance(value, bool):
        return 0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(number) or number < 0:
        return 0
    return round(min(number, maximum), 2)


def _bounded_number(value: Any, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        return 0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(number):
        return 0
    return round(max(minimum, min(number, maximum)), 2)


def _clean_name_text(value: Any, fallback: str) -> str:
    text = str(value if value is not None else "").strip()
    return text or fallback


class Highlight(BaseModel):
    """A highlight of the document, with its name and color."""

    model_config = ConfigDict(extra="allow")

    id: str
    nombre: str = ""
    color: str

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, value: Any) -> str:
        ident = str(value if value is not None else "")
        if not VALID_ID.match(ident):
            raise ValueError(f"Invalid highlight ID: {ident!r}")
        return ident

    @field_validator("color", mode="before")
    @classmethod
    def _validate_color(cls, value: Any) -> str:
        color = str(value if value is not None else "")
        if not VALID_COLOR.match(color):
            raise ValueError(f"Invalid highlight color: {color!r}")
        return color

    @model_validator(mode="after")
    def _normalize_name(self) -> Highlight:
        self.nombre = _clean_name_text(self.nombre, self.id)
        return self


class TextColor(BaseModel):
    """A text color of the document, with its light and dark tones."""

    model_config = ConfigDict(extra="allow")

    id: str
    nombre: str = ""
    claro: str
    oscuro: str = ""

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, value: Any) -> str:
        ident = str(value if value is not None else "")
        if not VALID_ID.match(ident):
            raise ValueError(f"Invalid color ID: {ident!r}")
        return ident

    @field_validator("claro", mode="before")
    @classmethod
    def _validate_light(cls, value: Any) -> str:
        color = str(value if value is not None else "")
        if not VALID_COLOR.match(color):
            raise ValueError(f"Invalid light color: {color!r}")
        return color

    @model_validator(mode="after")
    def _normalize_fields(self) -> TextColor:
        self.nombre = _clean_name_text(self.nombre, self.id)
        if not VALID_COLOR.match(self.oscuro):
            self.oscuro = self.claro
        return self


class ParagraphStyle(BaseModel):
    """A paragraph style of the document."""

    model_config = ConfigDict(extra="allow")

    id: str
    nombre: str = ""
    fuente: str = ""
    tamano: float = 0
    negrita: bool = False
    subrayado: bool = False
    bouten: bool = False
    color: str = ""
    alineacion: Alignment = "izquierda"
    sangria: float = 0
    primera: float = 0
    interlineado: float = 0
    espaciado: float = 0
    antes: float = 0
    despues: float = 0

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, value: Any) -> str:
        ident = str(value if value is not None else "")
        if not VALID_ID.match(ident):
            raise ValueError(f"Invalid style ID: {ident!r}")
        return ident

    @field_validator("nombre", mode="before")
    @classmethod
    def _coerce_name(cls, value: Any) -> str:
        return str(value if value is not None else "").strip()

    @field_validator("fuente", mode="before")
    @classmethod
    def _clean_font(cls, value: Any) -> str:
        cleaned = _FORBIDDEN_FONT.sub("", str(value if value is not None else ""))
        return re.sub(r"\s+", " ", cleaned).strip()[:64].strip()

    @field_validator("negrita", "subrayado", "bouten", mode="before")
    @classmethod
    def _coerce_bool(cls, value: Any) -> bool:
        return bool(value)

    @field_validator("tamano", mode="before")
    @classmethod
    def _validate_size(cls, value: Any) -> float:
        return _non_negative_number(value, 200)

    @field_validator("sangria", "primera", "antes", "despues", mode="before")
    @classmethod
    def _validate_measure(cls, value: Any) -> float:
        return _non_negative_number(value, 20)

    @field_validator("interlineado", mode="before")
    @classmethod
    def _validate_line_height(cls, value: Any) -> float:
        result = _non_negative_number(value, LINE_HEIGHT_MAX)
        return max(result, LINE_HEIGHT_MIN) if result else 0

    @field_validator("espaciado", mode="before")
    @classmethod
    def _validate_spacing(cls, value: Any) -> float:
        return _bounded_number(value, SPACING_MIN, SPACING_MAX)

    @field_validator("color", mode="before")
    @classmethod
    def _validate_color(cls, value: Any) -> str:
        color = str(value if value is not None else "")
        return color if VALID_COLOR.match(color) else ""

    @field_validator("alineacion", mode="before")
    @classmethod
    def _validate_alignment(cls, value: Any) -> Alignment:
        alignment = str(value if value is not None else "")
        if alignment in ALIGNMENTS:
            return alignment  # type: ignore[return-value]
        return "izquierda"

    @model_validator(mode="after")
    def _default_name(self) -> ParagraphStyle:
        if not self.nombre:
            self.nombre = self.id
        return self


class PageNumbering(BaseModel):
    """Page numbering options for page mode and the PDF."""

    model_config = ConfigDict(extra="allow")

    activa: bool = False
    posicion: NumberPosition = "abajo-centro"
    formato: NumberFormat = "arabe"
    inicio: int = 1
    primera: bool = True
    prefijo: str = ""
    sufijo: str = ""
    total: bool = False

    @classmethod
    def from_raw(cls, value: Any) -> PageNumbering:
        """Return valid options from any input. Wrong values take the default, and unknown keys stay."""
        if not isinstance(value, dict):
            return cls()
        cleaned: dict[str, Any] = dict(value)
        for key in ("activa", "primera", "total"):
            if isinstance(value.get(key), bool):
                cleaned[key] = value[key]
            else:
                cleaned.pop(key, None)
        if value.get("posicion") in NUMBER_POSITIONS:
            cleaned["posicion"] = value["posicion"]
        else:
            cleaned.pop("posicion", None)
        if value.get("formato") in NUMBER_FORMATS:
            cleaned["formato"] = value["formato"]
        else:
            cleaned.pop("formato", None)
        start = value.get("inicio")
        if isinstance(start, (int, float)) and not isinstance(start, bool) and math.isfinite(start):
            cleaned["inicio"] = round(max(1, min(start, NUMBER_START_MAX)))
        else:
            cleaned.pop("inicio", None)
        for key in ("prefijo", "sufijo"):
            raw = value.get(key)
            if isinstance(raw, str):
                without_control = "".join(char for char in raw if not unicodedata.category(char).startswith("C"))
                cleaned[key] = without_control[:NUMBER_TEXT_MAX]
            else:
                cleaned.pop(key, None)
        return cls(**cleaned)


class DocumentData(BaseModel):
    """The data of a document, saved in the ``<head>`` of its HTML."""

    model_config = ConfigDict(extra="allow")

    resaltados: list[Highlight] = Field(
        default_factory=lambda: [Highlight.model_validate(item) for item in DEFAULT_HIGHLIGHTS]
    )
    estilos: list[ParagraphStyle] = Field(
        default_factory=lambda: [ParagraphStyle.model_validate(item) for item in DEFAULT_STYLES]
    )
    colores: list[TextColor] = Field(
        default_factory=lambda: [TextColor.model_validate(item) for item in DEFAULT_COLORS]
    )
    furigana: int = FURIGANA_NORMAL
    numeracion: PageNumbering = Field(default_factory=PageNumbering)

    @field_validator("resaltados", mode="before")
    @classmethod
    def _filter_highlights(cls, value: Any) -> list[Highlight]:
        valid: list[Highlight] = []
        seen: set[str] = set()
        if isinstance(value, list):
            for item in value:
                if not isinstance(item, dict):
                    continue
                try:
                    model = Highlight.model_validate(item)
                except ValidationError:
                    continue
                if model.id not in seen:
                    seen.add(model.id)
                    valid.append(model)
        return valid or [Highlight.model_validate(item) for item in DEFAULT_HIGHLIGHTS]

    @field_validator("colores", mode="before")
    @classmethod
    def _filter_colors(cls, value: Any) -> list[TextColor]:
        valid: list[TextColor] = []
        seen: set[str] = set()
        if isinstance(value, list):
            for item in value:
                if not isinstance(item, dict):
                    continue
                try:
                    model = TextColor.model_validate(item)
                except ValidationError:
                    continue
                if model.id not in seen:
                    seen.add(model.id)
                    valid.append(model)
        return valid or [TextColor.model_validate(item) for item in DEFAULT_COLORS]

    @field_validator("estilos", mode="before")
    @classmethod
    def _filter_styles(cls, value: Any) -> list[ParagraphStyle]:
        valid: list[ParagraphStyle] = []
        seen: set[str] = set()
        if isinstance(value, list):
            for item in value:
                if not isinstance(item, dict):
                    continue
                try:
                    model = ParagraphStyle.model_validate(item)
                except ValidationError:
                    continue
                if model.id not in seen:
                    seen.add(model.id)
                    valid.append(model)
        if not valid:
            return [ParagraphStyle.model_validate(item) for item in DEFAULT_STYLES]
        if "normal" not in seen:
            valid.insert(0, ParagraphStyle.model_validate(DEFAULT_STYLES[0]))
        else:
            valid.sort(key=lambda style: style.id != "normal")
        return valid

    @field_validator("furigana", mode="before")
    @classmethod
    def _validate_furigana(cls, value: Any) -> int:
        if isinstance(value, bool):
            return FURIGANA_NORMAL
        try:
            number = float(value)
        except (TypeError, ValueError):
            return FURIGANA_NORMAL
        if not math.isfinite(number):
            return FURIGANA_NORMAL
        return min(FURIGANA_SIZES, key=lambda size: (abs(size - number), size))

    @field_validator("numeracion", mode="before")
    @classmethod
    def _validate_numbering(cls, value: Any) -> PageNumbering:
        return PageNumbering.from_raw(value)

    @classmethod
    def from_raw(cls, data: Any) -> DocumentData:
        """Return valid ``DocumentData`` from any input."""
        if not isinstance(data, dict):
            return cls()
        return cls.model_validate(data)


class ReadingModelData(BaseModel):
    """The content of ``model_readings.json``."""

    tipo: str = ""
    nota: str = ""
    umbral: float
    lexico: dict[str, dict[str, int]]
    pesos: dict[str, float]
    palabras: dict[str, dict[str, int]] = {}
    pesos_palabras: dict[str, float] = {}
    sesgo_palabras: float = 0.0
    umbral_palabras: float = 0.0
    lecturas: dict[str, str] = {}


class RecoveryMeta(BaseModel):
    """The metadata of an auto-recovery copy (``<id>.json``)."""

    ruta: str = ""
    fecha: float = 0.0

    @field_validator("ruta", mode="before")
    @classmethod
    def _coerce_path(cls, value: Any) -> str:
        return str(value or "")


EditorCommand = Literal[
    "activarAutoFurigana", "pedirSeleccionFurigana", "terminarPedidoFurigana", "textoPendiente", "aplicarPendiente",
    "infoRuby", "reemplazarRuby", "textoSeleccion", "reemplazarSeleccion", "quitarFurigana", "mostrarFurigana",
    "estadoMenu",
    "htmlDocumento", "htmlActual", "ponerContenido", "quitarFoco", "darFoco", "deshacer", "rehacer",
    "aplicarTema", "aplicarVista", "mostrarMarcas", "ponerZoomVista", "avisoTemporal", "configurarPagina",
    "modoPagina", "infoPaginas", "irAPagina", "datosEstadisticas", "estadisticasConPaginas", "tablasBusqueda",
    "ponerTextos",
    "formatear", "quitarFormato", "resaltar", "colorear", "aplicarEstilo", "formatoSeleccion", "estadoYUsos",
    "usosDatos", "formatoParaEstilo", "cifrasEnHorizontal", "textosParaConvertir", "aplicarConversion",
    "insertarSimbolo", "insertarSalto",
    "alinear", "sangrar", "primeraLinea", "interlinear", "listar", "bordear", "sombrear",
    "infoEnlace", "ponerEnlace", "quitarEnlace", "insertarImagen", "infoImagen", "ponerImagen",
    "insertarTabla", "editarTabla",
    "aplicarCSSDatos", "configurarNumeracion", "olvidarDatos",
    "buscar", "reemplazar", "reemplazarTodo",
    "analisisDisponible", "aplicarCSSAnalisis", "modoAnalisis", "mostrarCategorias", "datosAnalisis",
    "pintarAnalisis", "borrarAnalisis", "esquema", "irATitulo",
    "textosParaTraducir",
]
EDITOR_COMMANDS: tuple[str, ...] = get_args(EditorCommand)


class EditorCall(BaseModel):
    """A call from Python to the editor: ``funcion(*args)``. With ``id`` 0, Python expects no response."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: int = Field(ge=0)
    function: EditorCommand = Field(alias="funcion")
    args: list[JsonValue] = Field(default_factory=list)


class EditorResponse(BaseModel):
    """The response of the editor to call ``id``. The value is None when the call fails or returns nothing."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: int = Field(ge=1)
    value: JsonValue = Field(default=None, alias="valor")
