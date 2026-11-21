"""Informe de calidad de las lecturas, comparando analizadores.

Para cada caso de tests/datos/lecturas_contexto.tsv mira qué lectura da cada
analizador a la palabra dentro de la frase entera. Si SudachiPy está
instalado, lo compara con unidic-lite (modos C y A). Escribe el resultado en
tests/datos/lecturas_informe.txt.

Uso:  python tests/informe_lecturas.py   (o desde el panel Testing)
"""
from pathlib import Path
from typing import Callable

from furiedit.readings import Segment, add_furigana, kata_to_hira, split_okurigana, tiene_kanji

DATOS = Path(__file__).parent / "datos"
Analizador = Callable[[str], list[Segment]]


def _sudachi(modo: str) -> Analizador | None:
    """Analizador con SudachiPy (modo 'A' corto, 'C' largo), o None si no está instalado."""
    try:
        from sudachipy import Dictionary, SplitMode
    except ImportError:
        return None
    tokenizer = Dictionary(dict="core").create()
    split = getattr(SplitMode, modo)

    def analizar(texto: str) -> list[Segment]:
        segs: list[Segment] = []
        for m in tokenizer.tokenize(texto, split):
            surface, lectura = m.surface(), m.reading_form()
            if lectura and tiene_kanji(surface):
                segs += [Segment(t, r) for t, r in split_okurigana(surface, lectura)]
            else:
                segs.append(Segment(surface))
        return segs

    return analizar


def lectura_de(frase: str, palabra: str, analizar: Analizador) -> str:
    """Lectura que da el analizador a palabra dentro de frase ('?' si no se puede aislar)."""
    ini = frase.index(palabra)
    return lectura_en(frase, ini, ini + len(palabra), analizar)


def lectura_en(frase: str, ini: int, fin: int, analizar: Analizador) -> str:
    """Lectura que da el analizador a frase[ini:fin] ('?' si no se puede aislar)."""
    pos, partes = 0, []
    for seg in analizar(frase):
        a, b = pos, pos + len(seg.text)
        pos = b
        if b <= ini or a >= fin:
            continue
        if a < ini or b > fin:  # el segmento sobresale de la palabra
            if seg.ruby is None:  # texto sin lectura: se toma la parte que cae dentro
                partes.append(kata_to_hira(seg.text[max(ini, a) - a: min(fin, b) - a]))
                continue
            return "?(" + seg.text + "=" + seg.ruby + ")"
        partes.append(seg.ruby if seg.ruby else kata_to_hira(seg.text))
    return "".join(partes)


def analizadores() -> dict[str, Analizador]:
    out: dict[str, Analizador] = {
        "unidic-lite": lambda t: add_furigana(t, usar_modelo=False),
        "unidic+modelo": add_furigana,
    }
    for modo in ("C", "A"):
        if (a := _sudachi(modo)) is not None:
            out[f"sudachi-{modo}"] = a
    return out


def main() -> dict[str, int]:
    """Escribe el informe y devuelve los aciertos por analizador."""
    casos = []
    for linea in (DATOS / "lecturas_contexto.tsv").read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            frase, palabra, _trozo, aceptadas = linea.split("\t")
            casos.append((frase, palabra, aceptadas.split("|")))

    analiz = analizadores()
    aciertos = {nombre: 0 for nombre in analiz}
    filas = []
    for frase, palabra, validas in casos:
        celdas = []
        for nombre, analizar in analiz.items():
            r = lectura_de(frase, palabra, analizar)
            ok = r in validas
            aciertos[nombre] += ok
            celdas.append(f"{'OK ' if ok else 'MAL'} {r:<10}")
        filas.append(" | ".join(celdas) + f" | {palabra} en «{frase}» (correcto: {'|'.join(validas)})")

    cabecera = " | ".join(f"{n:<14}" for n in analiz)
    resumen = "\n".join(f"{n}: {a}/{len(casos)} aciertos (frase entera)" for n, a in aciertos.items())
    (DATOS / "lecturas_informe.txt").write_text(
        resumen + "\n\n" + cabecera + "\n" + "\n".join(filas) + "\n", encoding="utf-8"
    )
    print(resumen)
    return aciertos


if __name__ == "__main__":
    main()
