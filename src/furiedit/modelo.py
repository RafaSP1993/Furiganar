"""Modelo de lecturas: elige la lectura de una palabra ambigua según el contexto. No importa Qt.

Es una regresión logística por palabra (entrenada en ml/modelo.py con el corpus
Tanaka). Aquí solo se aplica: los pesos están en modelo_lecturas.json y la
predicción es un producto escalar en Python puro (sin scikit-learn en la app).

Las características son los caracteres que rodean al núcleo de la palabra (sus
kanjis, sin el okurigana): así no dependen de cómo corte la frase el analizador.
"""
import json
import math
import re
from pathlib import Path

RUTA = Path(__file__).with_name("modelo_lecturas.json")
_KANA = "ぁ-ゟ゠-ヿー"
_BORDE_KANA = re.compile(rf"^[{_KANA}]*(.*?)[{_KANA}]*$", re.S)

_modelo: dict | None = None  # se carga al primer uso


def nucleo(texto: str, ini: int, fin: int) -> tuple[int, int]:
    """Posiciones del núcleo de texto[ini:fin] (sin kana al principio ni al final).

    開いた -> 開 · 通り -> 通 · １日 -> １日
    """
    m = _BORDE_KANA.fullmatch(texto[ini:fin])
    i = ini + m.start(1)
    return (i, i + len(m.group(1))) if m.group(1) else (ini, fin)


def caracteristicas(texto: str, ini: int, fin: int, n: int = 3) -> list[str]:
    """Contexto de caracteres alrededor del núcleo de texto[ini:fin]."""
    ini, fin = nucleo(texto, ini, fin)
    izq = texto[max(0, ini - n):ini]
    der = texto[fin:fin + n]
    izq = "⟨" * (n - len(izq)) + izq  # relleno al principio del texto
    der = der + "⟩" * (n - len(der))  # relleno al final
    f = ["forma=" + texto[ini:fin]]
    for k in range(1, n + 1):
        f.append(f"I{k}={izq[-k]}")  # carácter k a la izquierda
        f.append(f"D{k}={der[k - 1]}")  # carácter k a la derecha
    f.append("I12=" + izq[-2:])  # pares contiguos
    f.append("D12=" + der[:2])
    f.append("ID=" + izq[-1] + "_" + der[0])  # lo que rodea a la palabra
    return f


def cargar(ruta: Path = RUTA) -> dict:
    """Contenido del modelo ({} si no hay archivo de modelo)."""
    global _modelo
    if _modelo is None:
        _modelo = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    return _modelo


def palabras() -> set[str]:
    """Palabras (forma de diccionario) a las que se aplica el modelo."""
    return set(cargar().get("palabras", {}))


def clases(palabra: str) -> list[str]:
    """Lecturas entre las que elige el modelo para una palabra."""
    return list(cargar().get("palabras", {}).get(palabra, {}).get("clases", []))


def candidatas(base: str) -> list[str]:
    """Lecturas conocidas de un kanji o grupo de kanjis (開 -> あ, ひら), para F2."""
    return list(cargar().get("candidatas", {}).get(base, []))


def predecir(palabra: str, texto: str, ini: int, fin: int) -> tuple[str, float] | None:
    """(lectura del núcleo en hiragana, probabilidad) o None si la palabra no está en el modelo."""
    m = cargar().get("palabras", {}).get(palabra)
    if m is None:
        return None
    pesos = m["pesos"]
    filas = len(m["sesgo"])
    puntos = list(m["sesgo"])
    for f in caracteristicas(texto, ini, fin):
        w = pesos.get(f)
        if w:
            for k in range(filas):
                puntos[k] += w[k]
    clases = m["clases"]
    if filas == 1:  # binaria: un solo vector; positivo = segunda clase
        p = 1 / (1 + math.exp(-puntos[0]))
        return (clases[1], p) if p >= 0.5 else (clases[0], 1 - p)
    tope = max(puntos)
    exps = [math.exp(s - tope) for s in puntos]
    k = exps.index(max(exps))
    return clases[k], exps[k] / sum(exps)
