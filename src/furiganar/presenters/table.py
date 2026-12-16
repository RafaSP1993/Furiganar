"""Table presenter: insert a table and run the "Edit table" actions. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..schemas import TABLE_MAX_COLUMNS, TABLE_MAX_ROWS
from ..texts import t
from .ports import EditorTable, TableView

NOTICES = {
    "en-tabla": "aviso.tabla_en_tabla",
    "sin-tabla": "aviso.sin_tabla",
    "componiendo": "aviso.termina_ime",
}


class TablePresenter:
    """Opens the table dialog, calls the editor and turns its answers into notices."""

    def __init__(self, editor: EditorTable, view: TableView, request_format: Callable[[], None]) -> None:
        self.editor = editor
        self.view = view
        self.request_format = request_format

    def insert_table(self) -> None:
        """Insert → Table…: the dialog with rows and columns, then insert the table at the cursor."""
        answer = self.view.ask_table()
        self.view.focus_editor()
        if answer is None:
            return
        rows, columns = answer
        self.editor.insert_table(rows, columns, lambda result: self._after(result, "aviso.tabla_no_valida"))

    def edit_table(self, action: str) -> None:
        """Run an "Edit table" action on the table at the cursor."""
        self.view.focus_editor()
        self.editor.edit_table(action, lambda result: self._after(result, "aviso.tabla_columnas_max"))

    def _after(self, result: Any, invalid_key: str) -> None:
        """Show the notice of an answer that is not "ok"; ``invalid_key`` is the one for "no-valida"."""
        if result in NOTICES:
            self.view.show_notice(t(NOTICES[result]))
        elif result == "no-valida":
            self.view.show_notice(t(invalid_key, filas=TABLE_MAX_ROWS, columnas=TABLE_MAX_COLUMNS))
        self.request_format()
