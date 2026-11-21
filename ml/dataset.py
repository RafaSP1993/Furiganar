"""Construye el conjunto de datos de lecturas ambiguas desde el corpus Tanaka.

Corpus: ml/datos/examples.utf.gz (Tanaka/Tatoeba, CC BY), descargado de
http://ftp.edrdg.org/pub/Nihongo/examples.utf.gz
"""
import gzip, re
from pathlib import Path
from collections import Counter, defaultdict

KANJI = re.compile(r"[㐀-鿿々]")
ENT = re.compile(r"^(?P<hw>[^(\[{~]+)(?:\((?P<r>[^)]*)\))?(?:\[(?P<s>[^\]]*)\])?(?:\{(?P<f>[^}]*)\})?(?P<c>~)?$")

CORPUS = Path(__file__).parent / "datos" / "examples.utf.gz"


def ejemplos(ruta=CORPUS):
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

def caracteristicas(frase, ini, fin, n=3):
    """Contexto de caracteres alrededor de la palabra (no necesita MeCab)."""
    izq, der = frase[max(0, ini - n):ini], frase[fin:fin + n]
    izq = "⟨" * (n - len(izq)) + izq          # relleno al principio de la frase
    der = der + "⟩" * (n - len(der))          # relleno al final
    f = {"forma=" + frase[ini:fin]: 1}
    for k in range(1, n + 1):
        f[f"I{k}={izq[-k]}"] = 1               # carácter k a la izquierda
        f[f"D{k}={der[k-1]}"] = 1              # carácter k a la derecha
    f["I12=" + izq[-2:]] = 1; f["D12=" + der[:2]] = 1   # pares contiguos
    f["ID=" + izq[-1] + "_" + der[0]] = 1               # lo que rodea a la palabra
    return f

def conjunto(min_ej=20):
    """{palabra: [(caracteristicas, lectura)]} para las palabras ambiguas con datos suficientes."""
    datos = defaultdict(list)
    for hw, r, frase, i, j in ejemplos():
        datos[hw].append((caracteristicas(frase, i, j), r))
    out = {}
    for hw, filas in datos.items():
        c = Counter(r for _, r in filas)
        lecturas = [r for r, v in c.items() if v >= min_ej]
        if len(lecturas) >= 2:
            out[hw] = [(x, r) for x, r in filas if r in lecturas]
    return out
