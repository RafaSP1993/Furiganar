"""Reading and encoding images with Qt: photo orientation, reduction, formats and the clipboard."""
import base64

import pytest

pytest.importorskip("PySide6.QtGui")

from furiganar.images import JPEG_QUALITY, LoadedImage, prepare  # noqa: E402

pytestmark = pytest.mark.qt


@pytest.fixture
def codec(bot):
    from furiganar.ui.images import QtImageCodec

    return QtImageCodec()


def picture(width: int, height: int, alpha: bool = False):
    from PySide6.QtGui import QImage

    image = QImage(width, height, QImage.Format.Format_ARGB32 if alpha else QImage.Format.Format_RGB32)
    image.fill(0x80336699 if alpha else 0xFF336699)
    return image


def write(tmp_path, name: str, image, image_format: str, rotate: bool = False) -> str:
    """Save the image; with ``rotate``, the JPEG carries the photo orientation «turned 90 degrees»."""
    from PySide6.QtGui import QImageIOHandler, QImageWriter

    path = str(tmp_path / name)
    writer = QImageWriter(path, image_format.encode())
    if rotate:
        writer.setTransformation(QImageIOHandler.Transformation.TransformationRotate90)
    assert writer.write(image), writer.errorString()
    return path


def decoded(src: str):
    from PySide6.QtGui import QImage

    return QImage.fromData(base64.b64decode(src.split(",", 1)[1]))


def test_qt_reads_the_four_formats():
    from PySide6.QtGui import QImageReader

    formats = {bytes(f.data()).decode() for f in QImageReader.supportedImageFormats()}
    assert {"png", "jpeg", "gif", "webp"} <= formats


def test_a_12_mp_photo_turned_by_its_orientation_is_reduced_and_upright(codec, tmp_path):
    path = write(tmp_path, "foto.jpg", picture(4000, 3000), "jpeg", rotate=True)
    image = codec.read_file(path)
    assert (image.image_format, image.width, image.height) == ("jpeg", 3000, 4000)
    prepared = prepare(image, codec.encode, from_file=True)
    out = decoded(prepared.src)
    assert prepared.src.startswith("data:image/jpeg;") and (out.width(), out.height()) == (1500, 2000)


def test_a_png_that_fits_keeps_its_bytes(codec, tmp_path):
    path = write(tmp_path, "a.png", picture(300, 200, alpha=True), "png")
    prepared = prepare(codec.read_file(path), codec.encode, from_file=True)
    with open(path, "rb") as file:
        assert base64.b64decode(prepared.src.split(",", 1)[1]) == file.read()


def test_a_reduced_webp_becomes_png(codec, tmp_path):
    path = write(tmp_path, "a.webp", picture(2400, 1200), "webp")
    prepared = prepare(codec.read_file(path), codec.encode, from_file=True)
    out = decoded(prepared.src)
    assert prepared.src.startswith("data:image/png;") and (out.width(), out.height()) == (2000, 1000)


def test_a_gif_that_fits_keeps_its_bytes(codec, tmp_path):
    # Qt reads GIF but does not write it: a 1 × 1 GIF.
    gif = base64.b64decode("R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw==")
    path = tmp_path / "a.gif"
    path.write_bytes(gif)
    image = codec.read_file(str(path))
    assert (image.image_format, image.width, image.height) == ("gif", 1, 1)
    prepared = prepare(image, codec.encode, from_file=True)
    assert prepared.src == "data:image/gif;base64," + base64.b64encode(gif).decode()


def test_a_reduced_jpeg_keeps_jpeg(codec):
    data = codec.encode(LoadedImage("jpeg", 2500, 100, b"", picture(2500, 100)), (2000, 80), "jpeg", JPEG_QUALITY)
    assert data[:2] == b"\xff\xd8"


def test_a_file_that_is_not_an_image_is_not_read(codec, tmp_path):
    path = tmp_path / "x.png"
    path.write_bytes(b"not an image")
    assert codec.read_file(str(path)) is None
    assert codec.read_file(str(tmp_path / "missing.png")) is None


def test_the_clipboard_image_is_read_and_becomes_png(codec):
    from PySide6.QtGui import QGuiApplication

    QGuiApplication.clipboard().setImage(picture(120, 80))
    loaded = codec.read_clipboard()
    assert (loaded.width, loaded.height) == (120, 80)
    prepared = prepare(loaded, codec.encode, from_file=False)
    out = decoded(prepared.src)
    assert prepared.src.startswith("data:image/png;") and (out.width(), out.height()) == (120, 80)
    QGuiApplication.clipboard().clear()
    assert codec.read_clipboard() is None
