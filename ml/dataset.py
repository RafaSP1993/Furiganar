"""Lee el corpus Tanaka: las palabras con lectura de cada frase (lo usa ml/candidatas.py).

Corpus: ml/datos/examples.utf.gz (Tanaka/Tatoeba, CC BY), descargado de
http://ftp.edrdg.org/pub/Nihongo/examples.utf.gz
"""
import gzip
import re
from collections.abc import Iterator
from pathlib import Path

KANJI = re.compile(r"[㐀-鿿々]")
ENT = re.compile(r"^(?P<hw>[^(\[{~]+)(?:\((?P<r>[^)]*)\))?(?:\[(?P<s>[^\]]*)\])?(?:\{(?P<f>[^}]*)\})?(?P<c>~)?$")

CORPUS = Path(__file__).parent / "datos" / "examples.utf.gz"


def ejemplos(ruta: Path = CORPUS) -> Iterator[tuple[str, str, str, int, int]]:
    """Genera (palabra, lectura, frase, inicio, fin) para cada entrada con lectura en kana."""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        frase = None
        for linea in f:
            if linea.startswith("A: "):
                frase = linea[3:].split("\t")[0]
            elif linea.startswith("B: ") and frase:
                pos = 0
                for e in linea[3:].split():
                    m = ENT.match(e)
                    if not m: continue
                    hw, r, forma = m["hw"], m["r"], m["f"] or m["hw"]
                    i = frase.find(forma, pos)
                    if i == -1: continue
                    pos = i + len(forma)
                    if r and not r.startswith("#") and KANJI.search(forma):
                        yield hw, r, frase, i, i + len(forma)
