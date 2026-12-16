"""Read and encode images with Qt (``QImageReader``), for the image presenter."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QImageReader

from ..images import LoadedImage

# What QImageReader.format() says for each format the app keeps.
_FORMATS = {"png": "png", "jpeg": "jpeg", "jpg": "jpeg", "gif": "gif", "webp": "webp"}
_WRITERS = {"png": "PNG", "jpeg": "JPEG", "gif": "GIF", "webp": "WEBP"}


class QtImageCodec:
    """Implements ``ports.ImageCodec`` with Qt image readers and writers."""

    def read_file(self, path: str) -> LoadedImage | None:
        """Return the image in the file, turned upright from the photo orientation, or None."""
        try:
            with open(path, "rb") as file:
                data = file.read()
        except OSError:
            return None
        buffer = QBuffer()
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        reader = QImageReader(buffer)
        reader.setAutoTransform(True)
        image_format = bytes(reader.format().data()).decode("ascii", "replace").lower()
        image = reader.read()
        if image.isNull():
            return None
        return LoadedImage(_FORMATS.get(image_format, image_format), image.width(), image.height(), data, image)

    def read_clipboard(self) -> LoadedImage | None:
        """Return the image on the clipboard, or None. Qt only reads the clipboard on the window thread."""
        image = QGuiApplication.clipboard().image()
        if image.isNull():
            return None
        return LoadedImage("clipboard", image.width(), image.height(), b"", image)

    def encode(self, image: LoadedImage, size: tuple[int, int], image_format: str, quality: int) -> bytes:
        """Return the image scaled to ``size`` and saved in ``image_format``."""
        picture = image.handle
        if not isinstance(picture, QImage):
            return b""
        if (picture.width(), picture.height()) != size:
            picture = picture.scaled(size[0], size[1], Qt.AspectRatioMode.IgnoreAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not picture.save(buffer, _WRITERS[image_format], quality if image_format == "jpeg" else -1):
            return b""
        return bytes(buffer.data().data())
