"""Inserting images: size limit, format, default width, data URI, and the image presenter with fake views."""

import base64
import re
from pathlib import Path

import pytest
from fake_views import Setup

from furiganar import images, texts
from furiganar.images import (
    JPEG_QUALITY,
    MAX_SIDE,
    WARNING_BYTES,
    ImageError,
    LoadedImage,
    default_width,
    output_format,
    prepare,
    target_size,
)


def encode(image, size, image_format, quality):
    return f"{image_format}:{size[0]}x{size[1]}:{quality}".encode()


# --- Rules ---


@pytest.mark.parametrize(("size", "expected"), [
    ((2000, 1500), None), ((800, 2000), None), ((4000, 3000), (2000, 1500)), ((3000, 4000), (1500, 2000)),
    ((2001, 10), (2000, 10)), ((100000, 1), (2000, 1)),
])
def test_only_an_image_with_a_side_over_2000_px_is_reduced(size, expected):
    assert target_size(*size) == expected


@pytest.mark.parametrize(("image_format", "reduced", "expected"), [
    ("png", False, "png"), ("png", True, "png"), ("jpeg", False, "jpeg"), ("jpeg", True, "jpeg"),
    ("gif", False, "gif"), ("gif", True, "png"), ("webp", False, "webp"), ("webp", True, "png"),
    ("clipboard", False, "png"), ("bmp", True, "png"),
])
def test_png_and_jpeg_keep_their_format_and_a_reduced_gif_or_webp_becomes_png(image_format, reduced, expected):
    assert output_format(image_format, reduced) == expected


@pytest.mark.parametrize(("pixels", "width"), [(2000, "100"), (681, "100"), (600, "75"), (400, "50"), (200, "25"),
                                               (40, "25")])
def test_the_default_width_does_not_enlarge_the_image(pixels, width):
    assert default_width(pixels) == width


def test_the_image_src_rule_is_the_same_as_the_editors():
    schema = (Path(__file__).parents[1] / "frontend/src/esquema.ts").read_text(encoding="utf-8")
    rule = re.search(r"export const SRC_IMAGEN = /(.*)/;", schema).group(1)
    assert rule.replace("\\/", "/") == images.VALID_SRC.pattern.removesuffix("\\Z") + "$"
    assert images.VALID_SRC.match(images.data_uri("png", b"\x89PNG"))


def test_an_image_that_fits_keeps_the_file_bytes():
    data = b"\x89PNG original"
    prepared = prepare(LoadedImage("png", 800, 600, data), encode, from_file=True)
    assert prepared.src == "data:image/png;base64," + base64.b64encode(data).decode()
    assert not prepared.reduced and prepared.width == "100" and prepared.size == len(data)


def test_a_large_photo_is_reduced_in_jpeg_at_quality_90():
    prepared = prepare(LoadedImage("jpeg", 4000, 3000, b"original"), encode, from_file=True)
    assert prepared.reduced
    assert base64.b64decode(prepared.src.split(",", 1)[1]) == f"jpeg:2000x1500:{JPEG_QUALITY}".encode()
    assert prepared.src.startswith("data:image/jpeg;base64,")


def test_a_reduced_gif_becomes_png_and_the_clipboard_is_always_encoded():
    assert prepare(LoadedImage("gif", 3000, 100, b"GIF"), encode, from_file=True).src.startswith("data:image/png;")
    prepared = prepare(LoadedImage("clipboard", 300, 200), encode, from_file=False)
    assert base64.b64decode(prepared.src.split(",", 1)[1]) == b"png:300x200:90"


def test_a_file_in_another_format_or_without_pixels_is_refused():
    with pytest.raises(ImageError) as error:
        prepare(LoadedImage("bmp", 10, 10, b"BM"), encode, from_file=True)
    assert error.value.key == "error.imagen_formato"
    with pytest.raises(ImageError):
        prepare(LoadedImage("png", 0, 10, b"x"), encode, from_file=True)


def test_an_image_over_5_mb_is_heavy():
    assert prepare(LoadedImage("png", 10, 10, b"x" * (WARNING_BYTES + 1)), encode, from_file=True).heavy
    assert not prepare(LoadedImage("png", 10, 10, b"x" * WARNING_BYTES), encode, from_file=True).heavy
    assert MAX_SIDE == 2000


# --- Presenter ---


def test_insert_from_file_reads_reduces_in_the_background_and_inserts():
    s = Setup(insert_image="ok")
    s.view.image_file = "C:/fotos/gato.jpg"
    s.codec.files["C:/fotos/gato.jpg"] = LoadedImage("jpeg", 4000, 3000, b"original")
    s.image.insert_from_file()
    assert "imagen" in s.jobs.launched and not s.editor.arguments("insert_image")
    s.jobs.finish("imagen")
    (src, alt, width), = s.editor.arguments("insert_image")
    assert src.startswith("data:image/jpeg;base64,") and alt == "" and width == "100"
    assert s.codec.encoded == [((2000, 1500), "jpeg", JPEG_QUALITY)]
    assert "format_state" in s.editor.names()


def test_cancelling_the_file_dialog_does_nothing():
    s = Setup()
    s.image.insert_from_file()
    assert not s.jobs.launched and not s.editor.arguments("insert_image")


@pytest.mark.parametrize(("loaded", "key"), [
    (None, "error.imagen_leer"),
    (LoadedImage("bmp", 10, 10, b"BM"), "error.imagen_formato"),
])
def test_an_image_that_cannot_be_inserted_shows_an_error(loaded, key):
    s = Setup()
    s.view.image_file = "C:/x"
    if loaded:
        s.codec.files["C:/x"] = loaded
    s.image.insert_from_file()
    s.jobs.finish("imagen")
    assert s.view.arguments("show_error") == [(texts.t("error.imagen"), texts.t(key))]
    assert not s.editor.arguments("insert_image")


def test_a_heavy_image_is_inserted_with_a_notice():
    s = Setup(insert_image="ok")
    s.view.image_file = "C:/captura.png"
    s.codec.files["C:/captura.png"] = LoadedImage("png", 1900, 1000, b"x" * (6 * 1024 * 1024))
    s.image.insert_from_file()
    s.jobs.finish("imagen")
    assert s.editor.arguments("insert_image")
    assert s.view.notices() == [texts.t("aviso.imagen_pesada", mb="6.0")]


def test_inserting_while_the_ime_composes_says_so():
    s = Setup(insert_image="componiendo")
    s.view.image_file = "C:/a.png"
    s.codec.files["C:/a.png"] = LoadedImage("png", 10, 10, b"x")
    s.image.insert_from_file()
    s.jobs.finish("imagen")
    assert s.view.notices() == [texts.t("aviso.termina_ime")]


def test_paste_reads_the_clipboard_and_warns_when_it_has_no_image():
    s = Setup(insert_image="ok")
    s.image.paste_from_clipboard()
    assert s.view.notices() == [texts.t("aviso.sin_imagen_portapapeles")] and not s.jobs.launched
    s.codec.clipboard = LoadedImage("clipboard", 1200, 800)
    s.image.paste_from_clipboard()
    s.jobs.finish("imagen")
    (src, _alt, width), = s.editor.arguments("insert_image")
    assert src.startswith("data:image/png;base64,") and width == "100"


def test_edit_image_opens_the_dialog_with_the_selected_image_and_changes_it():
    s = Setup(image_info={"ancho": "50", "alineacion": "centro", "alt": "猫"}, set_image="ok")
    s.view.image = ("75", "derecha", "犬")
    s.image.edit_image()
    assert ("imagen", ("50", "centro", "猫")) in s.view.dialogs
    assert s.editor.arguments("set_image") == [("75", "derecha", "犬")]


def test_edit_image_without_an_image_or_cancelled_changes_nothing():
    s = Setup(image_info=None)
    s.image.edit_image()
    assert s.view.notices() == [texts.t("aviso.sin_imagen")] and not s.view.dialogs
    s = Setup(image_info={"ancho": "50", "alineacion": "centro", "alt": ""})
    s.image.edit_image()
    assert not s.editor.arguments("set_image")


def test_images_have_their_texts_in_three_languages():
    keys = [key for key in texts.TEXTS if "imagen" in key]
    assert len(keys) >= 20
    for key in keys:
        assert len(texts.TEXTS[key]) == 3
