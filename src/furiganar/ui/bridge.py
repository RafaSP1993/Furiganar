"""Typed bridge between Python and the editor: a ``QObject`` registered in a ``QWebChannel``."""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import ValidationError
from PySide6.QtCore import QObject, Signal, Slot

from ..log import get_logger
from ..schemas import EditorCall, EditorCommand, EditorResponse

logger = get_logger(__name__)

Response = Callable[[Any], None]


def _as_json(value: Any) -> Any:
    """Convert tuples to lists (what ``json.dumps`` did with arguments): analysis spans are tuples."""
    if isinstance(value, tuple | list):
        return [_as_json(item) for item in value]
    if isinstance(value, dict):
        return {key: _as_json(item) for key, item in value.items()}
    return value


class EditorBridge(QObject):
    """The editor's ``puente`` object in the ``QWebChannel``."""

    comando = Signal(str)
    document_changed = Signal()
    furigana_requested = Signal(int)
    reading_requested = Signal()
    selection_moved = Signal()
    pages_changed = Signal()
    marks_requested = Signal()
    link_dialog_requested = Signal()
    link_open_requested = Signal()
    image_paste_requested = Signal()
    image_dialog_requested = Signal()
    connected = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._ready = False
        self._ids = itertools.count(1)
        self._responses: dict[int, Response] = {}
        self._pending_calls: list[str] = []

    @property
    def is_ready(self) -> bool:
        return self._ready


    def call(self, function: EditorCommand, args: Sequence[Any] = (), response: Response | None = None) -> None:
        """Call ``function(*args)`` in the editor; if ``response`` is given, pass it the returned value."""
        if response is None and not self._ready:
            return
        ident = 0 if response is None else next(self._ids)
        call = EditorCall(id=ident, function=function, args=_as_json(list(args)))
        text = json.dumps(call.model_dump(mode="python", by_alias=True))
        if response is not None:
            self._responses[ident] = response
        if self._ready:
            self.comando.emit(text)
        else:
            self._pending_calls.append(text)

    def disconnect(self) -> None:
        """The page is reloading: wait until the editor connects again."""
        self._ready = False


    @Slot()
    def listo(self) -> None:
        self._ready = True
        waiting, self._pending_calls = self._pending_calls, []
        for text in waiting:
            self.comando.emit(text)
        self.connected.emit()

    @Slot(str)
    def responder(self, text: str) -> None:
        try:
            editor_response = EditorResponse.model_validate(json.loads(text))
        except (ValueError, ValidationError) as err:
            logger.error("The editor replied with something that is not a response: %s", err)
            return
        response = self._responses.pop(editor_response.id, None)
        if response is None:
            logger.warning("Editor response with no one waiting for it (id %d).", editor_response.id)
            return
        response(editor_response.value)

    @Slot()
    def cambio(self) -> None:
        self.document_changed.emit()

    @Slot(int)
    def furigana(self, ident: int) -> None:
        self.furigana_requested.emit(int(ident))

    @Slot()
    def lectura(self) -> None:
        self.reading_requested.emit()

    @Slot()
    def seleccion(self) -> None:
        self.selection_moved.emit()

    @Slot()
    def paginas(self) -> None:
        self.pages_changed.emit()

    @Slot()
    def marcas(self) -> None:
        self.marks_requested.emit()

    @Slot()
    def pedirEnlace(self) -> None:
        self.link_dialog_requested.emit()

    @Slot()
    def abrirEnlace(self) -> None:
        self.link_open_requested.emit()

    @Slot()
    def pegarImagen(self) -> None:
        self.image_paste_requested.emit()

    @Slot()
    def pedirImagen(self) -> None:
        self.image_dialog_requested.emit()
