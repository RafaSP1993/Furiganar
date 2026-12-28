"""Presenters: they decide what each window action does. They do not import Qt."""

from .analysis import PANEL_LIMIT, AnalysisPresenter
from .file import FilePresenter, document_filter, text_filter
from .image import ImagePresenter
from .main import WAIT_LIMIT, ZOOM_MAX, ZOOM_MIN, ZOOM_STEP, MainPresenter
from .state import DocumentState
from .style import FormatState, StylePresenter
from .table import TablePresenter
from .translation import TranslationPresenter

__all__ = [
    "PANEL_LIMIT",
    "WAIT_LIMIT",
    "ZOOM_MAX",
    "ZOOM_MIN",
    "ZOOM_STEP",
    "AnalysisPresenter",
    "DocumentState",
    "FilePresenter",
    "FormatState",
    "ImagePresenter",
    "MainPresenter",
    "StylePresenter",
    "TablePresenter",
    "TranslationPresenter",
    "document_filter",
    "text_filter",
]
