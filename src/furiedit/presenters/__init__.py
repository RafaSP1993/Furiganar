"""Presentadores de la interfaz (MVP, ADR-20): deciden qué hacer; no importan Qt (RNF-03).

Cada presentador habla con su vista y con el editor por `Protocol` (`puertos.py`), de modo que se prueban con
una vista y un editor falsos, sin `QWebEngineView`:

- `MainPresenter`: avisos del editor, título y recuento, vista y página, furigana y diccionario personal.
- `StylePresenter`: formato, estilos, resaltados, colores, tamaño del furigana y numeración de páginas.
- `AnalysisPresenter`: análisis gramatical y esquema de navegación.
- `FilePresenter` (F3.3): Nuevo, Abrir, Abrir reciente, Guardar, Importar, Exportar, cambios sin guardar y
  autorrecuperación, con los servicios de `services/` (recientes y copias).

El estado que comparten (ruta, cambios sin guardar, datos del documento…) está en `EstadoDocumento`.
"""

from .analisis import LIMITE_PANELES, AnalysisPresenter
from .archivo import FILTRO, FILTRO_TEXTO, FilePresenter
from .avisos import Aviso, parsear_aviso
from .estado import EstadoDocumento
from .estilo import EstadoFormato, StylePresenter
from .principal import LIMITE_ESPERA, ZOOM_MAX, ZOOM_MIN, ZOOM_PASO, MainPresenter

__all__ = [
    "FILTRO",
    "FILTRO_TEXTO",
    "LIMITE_ESPERA",
    "LIMITE_PANELES",
    "ZOOM_MAX",
    "ZOOM_MIN",
    "ZOOM_PASO",
    "AnalysisPresenter",
    "Aviso",
    "EstadoDocumento",
    "EstadoFormato",
    "FilePresenter",
    "MainPresenter",
    "StylePresenter",
    "parsear_aviso",
]
