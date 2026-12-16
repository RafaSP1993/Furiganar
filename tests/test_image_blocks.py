"""Image blocks in the file: CSS rules, large files, furigana, counts, plain text and auto-recovery."""

import base64
import os
import re
from pathlib import Path

import pytest

from furiganar import document, export, recovery, render
from furiganar.schemas import EDITOR_COMMANDS, IMAGE_ALIGNMENTS, IMAGE_WIDTHS
from furiganar.services.css_builder import data_css

SMALL = "data:image/png;base64,iVBORw0KGgo="


def image(src: str = SMALL, width: str = "50", alignment: str = "centro", alt: str = "") -> str:
    return f'<div class="imagen a-{alignment}"><img class="w-{width}" src="{src}" alt="{alt}"></div>'


def large_src(size: int) -> str:
    """Return a data URI of about ``size`` bytes of base64."""
    return "data:image/png;base64," + base64.b64encode(os.urandom(size * 3 // 4)).decode()


# --- CSS ---


def test_image_rules_set_the_width_the_alignment_and_a_one_page_limit():
    css = data_css(None)
    for width in IMAGE_WIDTHS:
        assert f"#editor .imagen img.w-{width} {{ inline-size: {width}%; }}" in css
    assert "max-block-size: calc(267mm - 2px); object-fit: contain;" in css
    assert "#editor.vertical .imagen img { max-block-size: 180mm; }" in css
    assert "#editor .imagen.a-centro img { margin-inline: auto; }" in css
    assert "#editor .imagen.a-derecha img { margin-inline-start: auto; object-position: right; }" in css
    assert "break-inside: avoid" in css.split("#editor .imagen {", 1)[1].split("}", 1)[0]


def test_an_image_does_not_restart_the_list_numbering():
    rule = next(line for line in data_css(None).splitlines() if "counter-reset: furiganar-n" in line)
    assert ":not(.salto):not(.imagen)" in rule


def test_image_names_are_the_same_as_the_editors():
    schema = (Path(__file__).parents[1] / "frontend/src/esquema.ts").read_text(encoding="utf-8")
    assert f'export const ANCHOS = [{", ".join(chr(34) + w + chr(34) for w in IMAGE_WIDTHS)}];' in schema
    assert f'export const ALINEACIONES_IMAGEN = [{", ".join(chr(34) + a + chr(34) for a in IMAGE_ALIGNMENTS)}];' in schema


def test_the_bridge_has_the_image_functions():
    assert {"insertarImagen", "infoImagen", "ponerImagen"} <= set(EDITOR_COMMANDS)


# --- Files over 10 MB ---


@pytest.mark.parametrize("sizes", [[11_000_000], [5_000_000] * 8], ids=["one image of 11 MB", "8 images of 5 MB"])
def test_a_file_with_large_images_opens_complete(tmp_path, sizes):
    sources = [large_src(size) for size in sizes]
    html = "<div>前</div>" + "".join(image(src) + "<div>後</div>" for src in sources)
    path = tmp_path / "grande.html"
    document.save(str(path), html, None)
    assert path.stat().st_size > 10_000_000
    reopened, _data = document.load(str(path))
    assert reopened == html


def test_auto_recovery_keeps_the_images(tmp_path):
    html = "<div>前</div>" + image(large_src(11_000_000), "75", "derecha", "猫") + "<div>後</div>"
    recovery.save(tmp_path, "abc", html, None, None)
    reopened, _data = recovery.load(tmp_path, "abc")
    assert reopened == html


def test_add_furigana_keeps_the_images():
    src = large_src(11_000_000)
    html = "<div>前</div>" + image(src) + "<div>後</div>"
    out = render.furiganize_html(html, analyze=lambda text: [])
    assert out.count(src) == 1
    assert re.search(r'<div class="imagen a-centro"><img class="w-50" src="data:image/png;base64,[^"]+" alt=""></div>',
                     out)


# --- Counts and plain text ---


def test_an_image_is_not_text_for_counts_statistics_and_plain_text():
    html = "<div>前</div>" + image(alt="猫の写真") + "<div>後</div>"
    assert export.count_characters(html) == 2
    assert export.to_text(html).strip("\n") == "前\n後"
    assert export.statistics(html)["parrafos"] == 2


def test_document_with_an_image_reopens_with_the_same_html(tmp_path):
    html = "<div>前</div>" + image(SMALL, "25", "izquierda", "猫 &amp; 犬") + "<div><br></div>"
    path = tmp_path / "doc.html"
    document.save(str(path), html, None)
    reopened, _data = document.load(str(path))
    assert reopened == html
    assert "#editor .imagen img" in path.read_text(encoding="utf-8")
