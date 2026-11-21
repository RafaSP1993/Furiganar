"""Comparación del modelo de lecturas con MeCab (unidic-lite), en el PC.

Entradas:
- tests/datos/prueba_modelo.tsv: ejemplos del corpus Tanaka apartados para prueba
  (los genera ml/modelo.py evaluar; el modelo no los ha visto).
- tests/datos/texto_largo.txt: texto real para ver qué cambia el modelo.

Salidas (en tests/datos):
- modelo_comparacion.tsv: por ejemplo, lectura de MeCab, lectura final (con
  modelo) y el token de MeCab (forma base y tipo).
- modelo_informe.txt: exactitud por palabra y global.
- modelo_cambios.txt: lecturas que el modelo cambia en el texto largo.

Uso:  python tests/informe_modelo.py   (o desde el panel Testing)
"""
import csv
from collections import defaultdict
from pathlib import Path

from furiedit import modelo
from furiedit.readings import add_furigana, tokens
from informe_lecturas import lectura_en

DATOS = Path(__file__).parent / "datos"


def solo_mecab(texto):
    return add_furigana(texto, usar_modelo=False)


def comparar() -> dict[str, float]:
    with open(DATOS / "prueba_modelo.tsv", encoding="utf-8") as f:
        filas = list(csv.DictReader(f, delimiter="\t"))
    salida = ["id\tmecab\tfinal\tbase\ttipo"]
    por_palabra = defaultdict(lambda: [0, 0, 0, 0])  # n, mecab, modelo, final
    for fila in filas:
        frase = fila["frase"]
        ini, fin = modelo.nucleo(frase, int(fila["inicio"]), int(fila["fin"]))
        mecab = lectura_en(frase, ini, fin, solo_mecab)
        final = lectura_en(frase, ini, fin, add_furigana)
        tok = next((t for t in tokens(frase) if t.inicio <= ini < t.inicio + len(t.texto)), None)
        salida.append(f"{fila['id']}\t{mecab}\t{final}\t{tok.base if tok else ''}\t{tok.tipo if tok else ''}")
        c = por_palabra[fila["palabra"]]
        c[0] += 1
        c[1] += mecab == fila["lectura"]
        c[2] += fila["modelo"] == fila["lectura"]
        c[3] += final == fila["lectura"]
    (DATOS / "modelo_comparacion.tsv").write_text("\n".join(salida) + "\n", encoding="utf-8")

    lineas = [f"{'palabra':8}{'n':>6}{'MeCab':>8}{'modelo':>8}{'final':>8}"]
    tot = [0, 0, 0, 0]
    for palabra, c in sorted(por_palabra.items(), key=lambda kv: -kv[1][0]):
        tot = [a + b for a, b in zip(tot, c)]
        lineas.append(f"{palabra:8}{c[0]:>6}" + "".join(f"{x / c[0]:>8.3f}" for x in c[1:]))
    resumen = {"mecab": tot[1] / tot[0], "modelo": tot[2] / tot[0], "final": tot[3] / tot[0]}
    lineas.insert(0, f"GLOBAL ({tot[0]} ejemplos): " + " | ".join(f"{k} {v:.3f}" for k, v in resumen.items()) + "\n")
    (DATOS / "modelo_informe.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(lineas[0])
    return resumen


def cambios_texto_largo() -> int:
    """Lista las lecturas del texto largo que el modelo cambia respecto a MeCab."""
    out = []
    for linea in (DATOS / "texto_largo.txt").read_text(encoding="utf-8").splitlines():
        a, b = solo_mecab(linea), add_furigana(linea)
        if [(s.text, s.ruby) for s in a] == [(s.text, s.ruby) for s in b]:
            continue
        pos = 0
        for sa, sb in zip(a, b):
            if sa.ruby != sb.ruby:
                contexto = linea[max(0, pos - 8):pos] + "【" + sa.text + "】" + linea[pos + len(sa.text):pos + len(sa.text) + 8]
                out.append(f"{sa.text}: {sa.ruby} -> {sb.ruby}\t{contexto}")
            pos += len(sa.text)
    (DATOS / "modelo_cambios.txt").write_text(f"{len(out)} cambios\n" + "\n".join(out) + "\n", encoding="utf-8")
    return len(out)


def main() -> dict[str, float]:
    resumen = comparar()
    resumen["cambios"] = cambios_texto_largo()
    return resumen


if __name__ == "__main__":
    main()
