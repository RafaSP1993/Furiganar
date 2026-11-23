"""Modelo de lecturas: SVM lineal de candidatas (RF-11; ADR-16). No importa Qt ni scikit-learn.

Un solo juego de pesos para todas las palabras. Para cada trozo de kanji que deja MeCab, las **candidatas** son las
lecturas del trozo en el léxico del modelo (con el número en kanji, ADR-14) más la de MeCab. Cada par (trozo,
candidata) recibe una puntuación (la suma de los pesos de sus rasgos); gana la de más puntos y, si no es la de MeCab y
su probabilidad (softmax entre las candidatas) llega al umbral, cambia la lectura. MeCab decide primero y el modelo
corrige.

Se entrena en `ml/candidatas_modelo.py` (scikit-learn solo allí), que importa de aquí `caracteristicas`, `contexto`,
`contexto_mecab`, `rasgos_par`, `puntuar`, `frenado` y `Modelo`: **una sola fuente** para entrenar y predecir. Los
pesos están en `modelo_lecturas.json` ({tipo, nota, umbral, lexico, pesos}).
"""
import json
import math
import re
from bisect import bisect_right
from pathlib import Path

RUTA = Path(__file__).with_name("modelo_lecturas.json")
_KANA = "ぁ-ゟ゠-ヿー"
_BORDE_KANA = re.compile(rf"^[{_KANA}]*(.*?)[{_KANA}]*$", re.S)
_HIRA = re.compile(r"[ぁ-ゖ]+")
_DIGITOS = "0123456789０１２３４５６７８９"
_CIFRAS = re.compile(r"[0-9０-９]+")
_DIGITO = "一二三四五六七八九"
SIN_MODELO = ("接尾辞", "接頭辞")  # tipos de palabra en los que no actúa (RF-11, criterio 2)


# ---------------------------------------------------------------- forma canónica (ADR-14)


def _en_kanji(n: int) -> str:
    """1..9999 en kanji: 10 -> 十, 21 -> 二十一, 105 -> 百五, 2019 -> 二千十九."""
    out = ""
    for valor, signo in ((1000, "千"), (100, "百"), (10, "十")):
        d, n = divmod(n, valor)
        if d:
            out += ("" if d == 1 else _DIGITO[d - 1]) + signo
    return out + (_DIGITO[n - 1] if n else "")


def canonico(texto: str) -> str:
    """El texto con sus números en kanji (ADR-14): １日 -> 一日, 10分 -> 十分, 20歳 -> 二十歳.

    Solo de 1 a 9999 y sin ceros a la izquierda; lo demás se deja igual (007, 12345).
    """
    def cambiar(m):
        cifras = m.group().translate(str.maketrans("０１２３４５６７８９", "0123456789"))
        if cifras.startswith("0") or int(cifras) > 9999:
            return m.group()
        return _en_kanji(int(cifras))
    return _CIFRAS.sub(cambiar, texto)


# ---------------------------------------------------------------- contexto (igual en los datos y en la app)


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


def contexto(frase: str, i: int, j: int, pos1, pos2, ant1, ant2, sig1, sig2, particula, numero, suru) -> tuple:
    """Rasgos de contexto de un trozo: caracteres alrededor (sin la forma) y MeCab de las vecinas."""
    return tuple(caracteristicas(frase, i, j)[1:]) + (
        f"pos={pos1}|{pos2}", f"ant={ant1}|{ant2}", f"sig={sig1}|{sig2}", f"part={particula}", f"num={numero}",
        f"suru={suru}")


def _token_en(inicios, finales, pos):
    k = bisect_right(inicios, pos) - 1
    return k if k >= 0 and pos < finales[k] else None


def contexto_mecab(toks, frase: str, i: int, j: int, inicios=None, finales=None) -> tuple:
    """El contexto de frase[i:j] a partir de los tokens de MeCab de la frase (readings.tokens), como en los datos.

    inicios y finales (las posiciones de los tokens) se pueden dar ya calculados: la app los calcula una vez por texto.
    """
    if inicios is None:
        inicios = [tk.inicio for tk in toks]
        finales = [tk.inicio + len(tk.texto) for tk in toks]
    k0, k1 = _token_en(inicios, finales, i), _token_en(inicios, finales, j - 1)
    pal = toks[k0] if k0 is not None else None
    ant = toks[k0 - 1] if k0 else None
    sig = toks[k1 + 1] if k1 is not None and k1 + 1 < len(toks) else None
    kp = _token_en(inicios, finales, i - 1) if i > 0 else None
    numero = i > 0 and (frase[i - 1] in _DIGITOS or (kp is not None and kp != k0 and toks[kp].pos2 == "数詞"))
    return contexto(frase, i, j, pal.tipo if pal else "", pal.pos2 if pal else "", ant.tipo if ant else "BOS",
                    ant.pos2 if ant else "", sig.tipo if sig else "EOS", sig.pos2 if sig else "",
                    int(bool(ant) and ant.tipo == "助詞"), int(numero),
                    int(bool(sig) and sig.base in ("する", "為る")))


# ---------------------------------------------------------------- pares (una sola fuente para entrenar y predecir)


def frenado(tipo: str, parte: str, preferidas) -> bool:
    """Frenos (RF-11, criterio 2, y RF-09): no actúa en sufijos ni prefijos, ni en un trozo que contiene una palabra
    de LECTURAS_PREFERIDAS (la tabla manda sobre el modelo: 日本, 西日本 → にほん)."""
    return tipo in SIN_MODELO or any(p in parte for p in preferidas)


def candidatas_de(lec: dict | None, mecab: str) -> list[str]:
    """Lecturas candidatas: las del léxico más la de MeCab; [] si no hay nada que decidir."""
    if not lec or not _HIRA.fullmatch(mecab or ""):
        return []
    return list(lec) + ([mecab] if mecab not in lec else [])


def rasgos_par(trozo: str, c: str, mecab: str, lec: dict, ctx) -> list[str]:
    n, tope = lec.get(c, 0), max(lec.values())
    rel = max(-3.0, round(2 * (math.log10(n + 1) - math.log10(tope + 1))) / 2)
    out = [f"c={c}", f"tc={trozo}|{c}", f"rel={rel}"]
    if n == tope:
        out.append("top")
    if c == mecab:
        out.append("m")
        out += ["m|" + x for x in ctx]
    out += [x + "|" + c for x in ctx]
    return out


def puntuar(pesos: dict, trozo, cands, mecab, lec, ctx) -> tuple[str, float]:
    """(mejor candidata, su probabilidad entre las candidatas)."""
    puntos = [sum(pesos.get(r, 0.0) for r in set(rasgos_par(trozo, c, mecab, lec, ctx))) for c in cands]
    tope = max(puntos)
    exps = [math.exp(p - tope) for p in puntos]
    k = exps.index(1.0)
    return cands[k], 1.0 / sum(exps)


class Modelo:
    """El modelo exportado (Python puro)."""

    def __init__(self, datos: dict):
        self.lexico, self.pesos, self.umbral = datos["lexico"], datos["pesos"], datos["umbral"]

    @classmethod
    def leer(cls, ruta: Path = RUTA) -> "Modelo":
        return cls(json.loads(Path(ruta).read_text(encoding="utf-8")))

    def decidir(self, trozo: str, mecab: str, ctx) -> str:
        """La lectura final del trozo: la de MeCab salvo que el modelo esté seguro de otra."""
        lec = self.lexico.get(trozo)
        cands = candidatas_de(lec, mecab)
        if len(cands) < 2:
            return mecab
        mejor, p = puntuar(self.pesos, trozo, cands, mecab, lec, ctx)
        return mejor if mejor != mecab and p >= self.umbral else mecab

    def lecturas(self, texto: str) -> list[str]:
        """Lecturas del léxico para un trozo (開 -> あ, ひら; １日 -> いちにち, ついたち), de más a menos frecuente, para
        F2 (RF-12). Solo las que están en hiragana."""
        return [r for r in self.lexico.get(canonico(texto), {}) if _HIRA.fullmatch(r)]


_modelo: Modelo | None = None
_leido = False


def cargar(ruta: Path = RUTA) -> Modelo | None:
    """El modelo de la app (None si no hay archivo de modelo: la app funciona igual, sin él). Se lee una sola vez."""
    global _modelo, _leido
    if not _leido:
        _modelo = Modelo.leer(ruta) if ruta.exists() else None
        _leido = True
    return _modelo
