"""Rendimiento del autofurigana con un texto largo.

Referencia medida (Windows, 2026-11): texto_largo.txt x20 (~124.000 caracteres)
-> ~0,45 s de análisis. El test falla si algún cambio lo vuelve mucho más lento.
"""
import html
import time
from pathlib import Path

import pytest

TEXTO = Path(__file__).parent / "datos" / "texto_largo.txt"
LIMITE_S = 3.0


@pytest.mark.mecab
@pytest.mark.lento
def test_rendimiento_autofurigana():
    pytest.importorskip("fugashi")
    from furiedit.render import furiganize_html

    lineas = TEXTO.read_text(encoding="utf-8").split("\n") * 20
    src = html.escape(lineas[0], quote=False) + "".join(
        f"<div>{html.escape(l, quote=False) or '<br>'}</div>" for l in lineas[1:]
    )
    t0 = time.perf_counter()
    furiganize_html(src)
    segundos = time.perf_counter() - t0
    print(f"\nRNF-02, criterio 3: {sum(len(l) for l in lineas)} caracteres en {segundos:.2f} s (límite {LIMITE_S} s)")
    assert segundos < LIMITE_S
