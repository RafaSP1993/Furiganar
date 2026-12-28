"""File presenter: new, open, save, import, export and recovery. Does not import Qt."""

from __future__ import annotations

import copy
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import document, export
from ..html_utils import HtmlError
from ..log import get_logger
from ..services.autorecovery import AutoRecoveryService
from ..services.recent_files import RecentFilesService
from ..texts import t
from .ports import EditorDocument, FileView, Scheduler
from .state import DocumentState

logger = get_logger(__name__)


def document_filter() -> str:
    return t("archivo.filtro_documentos")


def text_filter() -> str:
    return t("archivo.filtro_texto")


def _export_html_target() -> tuple[str, str, str]:
    """Return ``(dialog title, filter, suffix)`` for the HTML export."""
    return (t("archivo.exportar_html"), t("archivo.filtro_html"), ".html")


def _export_text_target() -> tuple[str, str, str]:
    return (t("archivo.exportar_texto"), t("archivo.filtro_txt"), ".txt")


def _export_pdf_target() -> tuple[str, str, str]:
    return (t("archivo.exportar_pdf"), t("archivo.filtro_pdf"), ".pdf")


AfterSave = Callable[[], None] | None


def _nothing() -> None:
    pass


def _error_text(err: Exception) -> str:
    """Return the translated text of an error. An ``OSError`` gets a general text."""
    key = getattr(err, "key", None)
    return t(key) if isinstance(key, str) else t("error.detalle_archivo")


class FilePresenter:
    """Opens, saves, imports and exports the document, and manages its recovery copy."""

    def __init__(
        self,
        editor: EditorDocument,
        view: FileView,
        state: DocumentState,
        recent: RecentFilesService,
        copies: AutoRecoveryService,
        schedule: Scheduler,
        *,
        apply_data: Callable[[], None] = _nothing,
        on_document_change: Callable[[], None] = _nothing,
        after_load: Callable[[], None] = _nothing,
        update_title: Callable[[], None] = _nothing,
        mark_modified: Callable[[], None] = _nothing,
    ) -> None:
        """The keyword callables belong to other presenters. The window connects them."""
        self.editor, self.view, self.state = editor, view, state
        self.recent, self.copies, self.schedule = recent, copies, schedule
        self._apply_data = apply_data
        self._on_document_change = on_document_change
        self._after_load = after_load
        self._update_title = update_title
        self._mark_modified = mark_modified
        self._recovery_offered = False


    def set_content(self, html: str, path: Path | None, data: dict[str, Any] | None = None) -> None:
        """Put a document in the editor, without unsaved changes."""
        self.state.data = copy.deepcopy(data) if data else document.new_data()
        self._apply_data()
        self._on_document_change()
        self.editor.set_content(html, lambda _response: self._after_load())
        self.state.path = path
        self.state.dirty = False
        self._update_title()
        self.delete_copy()


    def confirm_discard(self, after: Callable[[], None]) -> None:
        """Run ``after`` if there are no changes, or once the user saves or discards them. Cancel does nothing."""
        if not self.state.dirty:
            after()
            return
        response = self.view.ask_save_changes()
        if response == "guardar":
            self.save(after)
        elif response == "descartar":
            after()

    def on_close(self) -> None:
        """Delete the recovery copy and release the lock when the window closes normally."""
        self.delete_copy()
        self.copies.release_lock()


    def new(self) -> None:
        self.confirm_discard(lambda: self.set_content("", None))

    def open(self) -> None:
        self.confirm_discard(self._open_with_dialog)

    def _open_with_dialog(self) -> None:
        name = self.view.ask_open_path(t("archivo.abrir"), document_filter())
        if name:
            self.open_path(Path(name))

    def open_path(self, path: Path) -> bool:
        """Open a document without asking about the current changes. Return whether it worked."""
        try:
            html, data = document.load(str(path))
        except (OSError, document.DocumentError, HtmlError) as err:
            logger.warning("Could not open %s: %s", path, err)
            self.view.show_error(t("error.abrir"), _error_text(err))
            return False
        self.set_content(html, path, data)
        self.recent.add(path)
        return True

    def open_recent(self, path: str) -> None:
        """Open a document of the recent list. If the file does not exist, warn and remove it from the list."""

        def open_it() -> None:
            if not Path(path).is_file():
                self.recent.remove(path)
                self.view.show_warning(
                    t("archivo.no_encontrado"), t("archivo.no_encontrado_texto", ruta=path)
                )
                return
            self.open_path(Path(path))

        self.confirm_discard(open_it)

    def recent_items(self) -> list[str]:
        return self.recent.items()

    def import_text(self) -> None:
        """Import a .txt as a new document (File → Import text…)."""
        self.confirm_discard(self._import_with_dialog)

    def _import_with_dialog(self) -> None:
        name = self.view.ask_open_path(t("archivo.importar"), text_filter())
        if name:
            self.import_path(Path(name))

    def import_path(self, path: Path) -> None:
        """Import a .txt as a new document without a name. The .txt does not change or enter the recent list."""
        try:
            html, encoding = document.import_text(str(path))
        except (OSError, HtmlError) as err:
            logger.warning("Could not import %s: %s", path, err)
            self.view.show_error(t("error.importar"), _error_text(err))
            return
        self.set_content(html, None, None)
        self._mark_modified()
        self.view.show_notice(
            t("aviso.importado", nombre=path.name, codificacion=t(f"codificacion.{encoding}")),
            10000,
        )


    def save(self, after: AfterSave = None) -> None:
        if self.state.path is None:
            self.save_as(after)
        else:
            self.write(self.state.path, after)

    def save_as(self, after: AfterSave = None) -> None:
        name = self.view.ask_save_path(t("archivo.guardar_como"), "", document_filter())
        if not name:
            return
        path = Path(name)
        if not path.suffix:
            path = path.with_suffix(".html")
        self.write(path, after)

    def write(self, path: Path, after: AfterSave) -> None:
        """Ask the editor for the document and save it to ``path``. Run ``after`` only if the save works."""

        def on_content(html: Any) -> None:
            try:
                document.save(str(path), html or "", self.state.data)
            except OSError as err:
                logger.warning("Could not save %s: %s", path, err)
                self.view.show_error(t("error.guardar"), t("error.detalle_archivo"))
                return
            self.state.path = path
            self.state.dirty = False
            self._update_title()
            self.delete_copy()
            self.recent.add(path)
            if after:
                after()

        self.editor.document_html(on_content)


    def _export_path(self, title: str, filter_text: str, suffix: str) -> Path | None:
        """Ask where to export, with the name of the document as the proposal. Return None if the user cancels."""
        path = self.state.path
        base = path.with_suffix(suffix) if path else Path(t("archivo.nombre_propuesto") + suffix)
        name = self.view.ask_save_path(title, str(base), filter_text)
        if not name:
            return None
        export_path = Path(name)
        return export_path if export_path.suffix else export_path.with_suffix(suffix)

    def _export_with(self, path: Path, write: Callable[[str, str, dict[str, Any]], None]) -> None:
        def on_content(html: Any) -> None:
            try:
                write(str(path), html or "", self.state.data)
            except OSError as err:
                logger.warning("Could not export %s: %s", path, err)
                self.view.show_error(t("error.exportar"), t("error.detalle_archivo"))
                return
            self.view.show_notice(t("aviso.exportado", ruta=path))

        self.editor.document_html(on_content)

    def export_html(self) -> None:
        if path := self._export_path(*_export_html_target()):
            self._export_with(path, export.export_html)

    def export_text(self) -> None:
        if path := self._export_path(*_export_text_target()):
            self._export_with(path, export.export_text)

    def export_pdf(self) -> None:
        """Export an A4 PDF that looks like the editor (File → Export)."""
        if path := self._export_path(*_export_pdf_target()):
            self.export_pdf_to(path)

    def export_pdf_to(self, path: Path) -> None:
        """Write the PDF to ``path`` with the light theme, at 100 % and without the cursor.

        The view calls ``pdf_finished`` at the end."""
        self.view.show_notice(t("aviso.generando_pdf"))
        self.view.prepare_pdf()
        self.editor.remove_focus(lambda _response: self.view.print_pdf(str(path)))

    def pdf_finished(self, path: str, ok: bool) -> None:
        self.view.restore_after_pdf()
        self.editor.focus()
        if ok:
            self.view.show_notice(t("aviso.exportado", ruta=path))
        else:
            self.view.show_warning(t("error.exportar"), t("error.crear", ruta=path))


    def autosave(self) -> None:
        """Save a recovery copy if the document changed since the last one. The view calls this every 60 s."""
        if not self.view.editor_loaded() or not self.state.dirty or self.state.changes == self.state.copy_changes:
            return
        changes = self.state.changes
        path = str(self.state.path) if self.state.path else None

        def on_content(html: Any) -> None:
            try:
                self.copies.save(html or "", self.state.data, path)
            except OSError as err:
                logger.warning("Could not write the auto-recovery copy: %s", err)
                return
            self.state.copy_changes = changes

        self.editor.current_html(on_content)

    def delete_copy(self) -> None:
        self.copies.delete()
        self.state.copy_changes = self.state.changes

    def is_window_open(self, ident: str) -> bool:
        return self.copies.is_window_open(ident)

    def on_editor_loaded(self) -> None:
        """Offer the copies of a crash, only once and after the load signal ends."""
        if not self._recovery_offered:
            self._recovery_offered = True
            self.schedule(0, self.offer_recovery)

    def offer_recovery(self) -> None:
        """Offer each copy of a crash, newest first, until the user recovers one or decides later."""
        for copy_data in self.copies.pending():
            name = Path(copy_data["ruta"]).name if copy_data["ruta"] else t("titulo.sin_titulo")
            date = time.strftime(t("formato.fecha_copia"), time.localtime(copy_data["fecha"]))
            response = self.view.ask_recovery(name, date)
            if response == "recuperar":
                self.recover(copy_data)
                return
            if response != "descartar":
                return
            self.copies.discard(copy_data["id"])

    def recover(self, copy_data: dict[str, Any]) -> None:
        """Put the copy in the editor with its original path. The file does not change until the user saves."""
        try:
            html, data = self.copies.load(copy_data["id"])
        except (OSError, ValueError) as err:
            logger.warning("Could not recover the copy %s: %s", copy_data["id"], err)
            self.view.show_error(t("error.recuperar"), _error_text(err))
            return
        path = Path(copy_data["ruta"]) if copy_data["ruta"] else None
        self.set_content(html, path, data)
        self._mark_modified()
        try:
            self.copies.save(html, data, copy_data["ruta"])
            self.state.copy_changes = self.state.changes
            self.copies.discard(copy_data["id"])
        except OSError as err:
            logger.warning("Could not reassign the auto-recovery copy: %s", err)
        self.view.show_notice(t("aviso.recuperado"), 10000)


__all__ = ["FilePresenter", "document_filter", "text_filter"]
