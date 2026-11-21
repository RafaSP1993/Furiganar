"""Diagnóstico: cómo corta MeCab cada frase y qué furigana sale.

Uso (desde la carpeta del proyecto, con el .venv activo):
    python tests/ver_tokens.py              -> frases de tests/datos/frases_contadores.txt
    python tests/ver_tokens.py "12日、…"    -> una frase concreta
El resultado se escribe en tests/datos/tokens_mecab.txt (UTF-8).
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from furiedit.readings import add_furigana, tokens  # noqa: E402

FRASES = RAIZ / "tests" / "datos" / "frases_contadores.txt"
SALIDA = RAIZ / "tests" / "datos" / "tokens_mecab.txt"


def informe(frase: str) -> str:
    lineas = [frase]
    for t in tokens(frase):
        lineas.append(f"  {t.texto}\t{t.lectura}\t{t.base}\t{t.tipo}")
    furigana = " ".join(f"{s.text}({s.ruby})" if s.ruby else s.text for s in add_furigana(frase))
    lineas.append("  => " + furigana)
    return "\n".join(lineas)


def main() -> None:
    frases = sys.argv[1:] or [
        f for f in FRASES.read_text(encoding="utf-8").splitlines() if f.strip()
    ]
    SALIDA.write_text("\n\n".join(informe(f) for f in frases) + "\n", encoding="utf-8")
    print(f"Escrito: {SALIDA}")


if __name__ == "__main__":
    main()
