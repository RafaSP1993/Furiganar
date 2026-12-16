"""Image presenter: insert from a file or the clipboard, and change the selected image. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import images
from ..images import ImageError, PreparedImage
from ..texts import t
from .ports import EditorImage, ImageCodec, ImageView, JobsPort

JOB = "imagen"


class ImagePresenter:
    """Reads and reduces the image in the background, then inserts it in the editor."""

    def __init__(
        self,
        editor: EditorImage,
        view: ImageView,
        codec: ImageCodec,
        jobs: JobsPort,
        request_format: Callable[[], None],
    ) -> None:
        self.editor = editor
        self.view = view
        self.codec = codec
        self.jobs = jobs
        self.request_format = request_format

    def insert_from_file(self) -> None:
        """Insert → Image…: the file dialog, then read, reduce and insert the image."""
        path = self.view.ask_image_file()
        self.view.focus_editor()
        if not path:
            return

        def work() -> PreparedImage:
            image = self.codec.read_file(path)
            if image is None:
                raise ImageError("error.imagen_leer")
            return images.prepare(image, self.codec.encode, from_file=True)

        self.jobs.run_job(JOB, work, self._insert, self._failed)

    def paste_from_clipboard(self) -> None:
        """Paste an image: the clipboard is read here, on the window thread; reducing it goes in the background."""
        image = self.codec.read_clipboard()
        if image is None:
            self.view.show_notice(t("aviso.sin_imagen_portapapeles"))
            return
        self.jobs.run_job(JOB, lambda: images.prepare(image, self.codec.encode, from_file=False),
                          self._insert, self._failed)

    def edit_image(self) -> None:
        """Insert → Image Properties… or a double click: the dialog with the selected image, then change it."""

        def on_info(info: Any) -> None:
            if not info:
                self.view.show_notice(t("aviso.sin_imagen"))
                return
            answer = self.view.ask_image(str(info.get("ancho") or "100"), str(info.get("alineacion") or "centro"),
                                         str(info.get("alt") or ""))
            self.view.focus_editor()
            if answer is None:
                return
            width, alignment, alt = answer
            self.editor.set_image(width, alignment, alt, self._after)

        self.editor.image_info(on_info)

    def _insert(self, prepared: PreparedImage) -> None:
        def after(result: Any) -> None:
            if result == "ok" and prepared.heavy:
                self.view.show_notice(t("aviso.imagen_pesada", mb=f"{prepared.size / 1024 / 1024:.1f}"), 8000)
            self._after(result)

        self.view.focus_editor()
        self.editor.insert_image(prepared.src, "", prepared.width, after)

    def _failed(self, error: Exception) -> None:
        key = error.key if isinstance(error, ImageError) else "error.imagen_leer"
        self.view.show_error(t("error.imagen"), t(key))

    def _after(self, result: Any) -> None:
        if result == "componiendo":
            self.view.show_notice(t("aviso.termina_ime"))
        elif result == "en-tabla":
            self.view.show_notice(t("aviso.imagen_en_tabla"))
        elif result == "no-valida":
            self.view.show_error(t("error.imagen"), t("error.imagen_leer"))
        self.request_format()
