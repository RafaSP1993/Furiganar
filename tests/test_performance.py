"""Performance of autofurigana on a long text."""
import html
import time
from pathlib import Path

import pytest

TEXT = Path(__file__).parent / "datos" / "texto_largo.txt"
LIMITE_S = 3.0


@pytest.mark.mecab
@pytest.mark.slow
def test_autofurigana_performance():
    pytest.importorskip("fugashi")
    from furiganar.render import furiganize_html

    lines = TEXT.read_text(encoding="utf-8").split("\n") * 20
    src = html.escape(lines[0], quote=False) + "".join(
        f"<div>{html.escape(l, quote=False) or '<br>'}</div>" for l in lines[1:]
    )
    t0 = time.perf_counter()
    furiganize_html(src)
    seconds = time.perf_counter() - t0
    print(f"\nRendimiento: {sum(len(l) for l in lines)} caracteres en {seconds:.2f} s (límite {LIMITE_S} s)")
    assert seconds < LIMITE_S
