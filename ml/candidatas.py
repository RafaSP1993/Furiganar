"""Léxico de lecturas candidatas por trozo de kanji (fase 6i, tarea 12; RF-11, ADR-13).

Lee el corpus Tanaka (ml/datos/examples.utf.gz, con ml/dataset.py) y el corpus de furigana de
Aozora Bunko de NDL Lab (ml/datos/aozora_dataset.zip, directamente del zip, sin descomprimirlo),
normaliza las lecturas y agrupa cada trozo de kanji con su lectura. No necesita MeCab ni
scikit-learn: solo la biblioteca estándar. No toca la app.

Trozo de kanji:
- Aozora: cada trozo de tipo 漢字 del corpus, tal cual (膝近く -> 膝 + 近; 暮方 -> 暮方). Un 漢数字 (el
  corpus pone la cifra en la lectura: 二三 -> 23) no es un trozo; si va justo delante de un trozo 漢字
  (un contador: 一 + 日), se une con él cuando los datos tienen una sola lectura del trozo entero que
  termina en la del contador (一日: いちにち); si no, el contador va solo (ADR-14).
- Tanaka: el núcleo de la palabra (sin kana al principio ni al final, como furiedit.modelo.nucleo, pero
  con ヵ y ヶ como parte de los kanji, igual que Aozora: 3ヶ月 -> ヶ月) con su lectura (開く/あく -> 開/あ).
  Si la palabra está escrita de otra forma en la frase (脚 por 足, １日 por 一日), se usa esa forma.
- Los números en cifras y en kanji son la misma palabra (ADR-14): la clave de cada trozo lleva el número
  en kanji (canonico, en src/furiedit/modelo.py desde la 6i.1: １日 -> 一日, 10分 -> 十分). Si el núcleo tiene kana en medio (取り扱い), se parte en tramos de
  kanji alineados con la lectura (取/と, 扱/あつか).

Normalización de las lecturas: katakana -> hiragana, sin espacios, y la ー del braille de Aozora
(とーきょー) -> la vocal que corresponde: あ, い, う; tras え, い o え; tras お, う u お. Gana la forma que
ese mismo trozo ya tiene sin ー en los datos; si no hay ninguna, え -> い y お -> う.

Escribe en ml/datos/ (no se versiona):
  candidatas_lexico.json.gz    {trozo: {lectura: [ejemplos en Tanaka, ejemplos en Aozora]}}, todos
                               los trozos (también los de una sola lectura)
  candidatas_ejemplos.tsv.gz   corpus, origen, frase, inicio, fin, trozo, lectura: solo los trozos
                               con dos o más lecturas (con al menos un ejemplo cada una)
  candidatas_informe.md        trozos ambiguos por mínimo de ejemplos, nuevos frente a Tanaka, los
                               más frecuentes y la cobertura en textos reales
  candidatas_muestra.md        20 ejemplos por lectura de los trozos más frecuentes, para revisarlos

Los textos de control y la noticia (tests/datos/) solo se usan para medir la cobertura: nunca entran
en el léxico ni en los ejemplos (son las capas 4 y 5 del banco de pruebas).

Uso (desde la raíz del repositorio):  python -m ml.candidatas
"""
import gzip
import importlib.util
import io
import itertools
import json
import random
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator, Set
from pathlib import Path
from typing import Any, TypeAlias

from furiedit.modelo import canonico  # noqa: F401  (ADR-14; una sola fuente con la app, 6i.1)
from ml.dataset import ejemplos as ejemplos_tanaka

ML = Path(__file__).resolve().parent
RAIZ = ML.parent

DATOS = ML / "datos"
AOZORA = DATOS / "aozora_dataset.zip"
TANAKA = DATOS / "examples.utf.gz"
LEXICO = DATOS / "candidatas_lexico.json.gz"
EJEMPLOS = DATOS / "candidatas_ejemplos.tsv.gz"
INFORME = DATOS / "candidatas_informe.md"
MUESTRA = DATOS / "candidatas_muestra.md"
TEXTOS = RAIZ / "tests" / "datos"

CORPUS = ("tanaka", "aozora")  # orden de las cuentas en el léxico
MINIMOS = (1, 5, 10, 20)  # ejemplos por lectura que se cuentan en el informe (no se elige aquí)
POR_LECTURA = 20  # ejemplos por lectura en la muestra
SEMILLA = 0

# Tipos de los datos (solo anotaciones: no cambian el comportamiento; T7b).
Tramo: TypeAlias = tuple[int, int, str, str]  # (inicio, fin, trozo de kanji, lectura)
Trozo: TypeAlias = tuple[int, int, str, str, str]  # (inicio, fin, trozo canónico, lectura, número delante)
Cuenta: TypeAlias = tuple[str, str, str]  # (trozo, lectura sin normalizar, número delante)
Crudas: TypeAlias = dict[str, Counter[Cuenta]]  # {corpus: cuentas en crudo}
Mapa: TypeAlias = dict[Cuenta, tuple[str, str, int] | None]  # ver construir()
Lexico: TypeAlias = dict[str, dict[str, list[int]]]  # {trozo: {lectura: [n_tanaka, n_aozora]}}

_KANJI = "㐀-䶿一-鿿々〆ヶ"  # el mismo que tests/banco_comun.py
ES_KANJI = re.compile(f"[{_KANJI}]")
TRAMO_KANJI = re.compile(f"[{_KANJI}]+")
_KANA_DENTRO = re.compile(r"[ぁ-ゖァ-ヴー]+")  # kana dentro de un núcleo (ヵ y ヶ van con los kanji)
_NUCLEO = re.compile(r"[ぁ-ゖァ-ヴー]*(.*?)[ぁ-ゖァ-ヴー]*", re.S)
_HIRAGANA = re.compile(r"[ぁ-ゖ]+")

# Vocal de cada kana (las pequeñas ゃゅょ dan la del sonido entero: きょ -> o).
_FILAS = {
    "a": "あかさたなはまやらわがざだばぱぁゃゎゕ",
    "i": "いきしちにひみりぎじぢびぴぃ",
    "u": "うくすつぬふむゆるぐずづぶぷぅゅゔ",
    "e": "えけせてねへめれげぜでべぺぇゖ",
    "o": "おこそとのほもよろをごぞどぼぽぉょ",
}
_VOCAL = {c: v for v, fila in _FILAS.items() for c in fila}
_ALARGAR = {"a": "あ", "i": "い", "u": "う", "e": "いえ", "o": "うお"}  # la primera, si no hay datos


def vocal(c: str) -> str | None:
    """Vocal de un kana en hiragana (None para ん, っ y lo que no es kana)."""
    return _VOCAL.get(c)


def a_hiragana(s: str) -> str:
    """Katakana -> hiragana, sin espacios (ー se queda).

    Una de tres funciones parecidas, a propósito distintas (H-29; no se unifican): hace lo mismo que
    `furiedit.readings.kata_to_hira` (solo la katakana de ancho completo ァ..ヶ) y además quita los espacios, de
    ancho normal y completo, para comparar lecturas de los corpus. `furiedit.conversion.a_hiragana` es la del menú
    Tipo de carácter: pasa también la katakana de medio ancho y no toca ヵ ヶ.
    """
    s = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)
    return s.replace(" ", "").replace("　", "")


def variantes(lectura: str) -> list[str]:
    """Formas posibles de una lectura con ー (la primera es la de por defecto); [] si no se puede.

    とーきょー -> [とうきょう, とうきょお, ...] · せんせー -> [せんせい, せんせえ]
    """
    opciones, anterior = [], None
    for c in lectura:
        if c == "ー":
            if anterior is None:
                return []
            opciones.append(_ALARGAR[anterior])
        else:
            anterior = vocal(c)
            opciones.append(c)
    return ["".join(p) for p in itertools.product(*opciones)]


def normalizar(lectura: str, atestiguadas: Counter[str] | None = None) -> str | None:
    """Lectura en hiragana sin ー; None si no es una lectura en kana.

    atestiguadas: lecturas del mismo trozo sin ー en los datos ({lectura: ejemplos}).
    """
    lectura = a_hiragana(lectura)
    if "ー" in lectura:
        formas = variantes(lectura)
        if not formas:
            return None
        vistas = [f for f in formas if atestiguadas and atestiguadas.get(f)]
        lectura = max(vistas, key=lambda f: atestiguadas[f]) if vistas else formas[0]  # type: ignore[index]  # atestiguadas no es None si vistas tiene algo
    return lectura if _HIRAGANA.fullmatch(lectura) else None


# ---------------------------------------------------------------- lectores
# Los dos dan lo mismo: (origen, frase, [(inicio, fin, trozo, lectura, número)]), con el trozo en su
# forma canónica, la lectura ya en hiragana y sin espacios pero aún con ー (se normaliza al construir el
# léxico) y, en Aozora, el 漢数字 que va justo delante del trozo ("" si no hay).

def leer_aozora(ruta: Path = AOZORA, descartes: Counter[str] | None = None) -> Iterator[tuple[str, str, list[Trozo]]]:
    """Frases del corpus de furigana de Aozora, leídas directamente del zip."""
    descartes = descartes if descartes is not None else Counter()
    with zipfile.ZipFile(ruta) as z:
        for nombre in z.namelist():
            if not nombre.endswith(".txt"):
                continue
            origen = "/".join(nombre.split("/")[1:3])  # autor/obra
            with io.TextIOWrapper(z.open(nombre), encoding="utf-8") as f:
                fichas: list[list[str]]
                frase, fichas = None, []
                for linea in itertools.chain(f, ["行番号: fin"]):
                    linea = linea.rstrip("\r\n")
                    if linea.startswith("行番号:"):
                        if frase is not None:
                            r = _trozos_aozora(frase, fichas, descartes)
                            if r is not None:
                                yield origen, r[0], r[1]
                        frase, fichas = None, []
                        continue
                    partes = linea.split("\t")
                    if len(partes) != 3:
                        continue
                    if partes[2] == "[入力文]":
                        frase = partes[0]
                    elif partes[2] not in ("[入力 読み]", "分かち書き"):
                        fichas.append(partes)


def _trozos_aozora(frase: str, fichas: list[list[str]], descartes: Counter[str]) -> tuple[str, list[Trozo]] | None:
    """Sitúa cada trozo en la frase; None si alguno no está (la frase se descarta)."""
    frase = frase.replace("|", "").replace("｜", "").replace("\t", " ")
    trozos: list[Trozo]
    trozos, pos, numero = [], 0, None  # numero: (inicio, fin) del 漢数字 de justo antes
    for sup, lectura, tipo in fichas:
        if not sup:  # el corpus deja vacíos algunos trozos de puntuación (…, !)
            continue
        i = frase.find(sup, pos)
        if i == -1:
            descartes["aozora: frase con un trozo que no se encuentra"] += 1
            return None
        pos = i + len(sup)
        if tipo == "漢字" and ES_KANJI.search(sup):
            num = frase[numero[0]:numero[1]] if numero and numero[1] == i else ""
            trozos.append((i, pos, canonico(sup), a_hiragana(lectura), num))
        numero = (i, pos) if tipo == "漢数字" else None
    return frase, trozos


def trozos_tanaka(hw: str, r: str, frase: str, i: int, fin: int) -> list[Tramo] | None:
    """Trozos de kanji de una entrada de Tanaka con su lectura; None si no se pueden alinear."""
    m = _NUCLEO.fullmatch(hw)
    if not m.group(1):  # type: ignore[union-attr]  # el patrón encaja con cualquier texto
        return None
    a, b = m.span(1)  # type: ignore[union-attr]  # ídem
    pre, suf = a_hiragana(hw[:a]), a_hiragana(hw[b:])
    lectura = a_hiragana(r)
    if not (lectura.startswith(pre) and lectura.endswith(suf)) or len(lectura) <= len(pre) + len(suf):
        return None
    lectura = lectura[len(pre):len(lectura) - len(suf)]
    centro = hw[a:b]
    k = frase.find(centro, i, fin)
    if k == -1:
        return None
    # Tramos sin kana (con su lectura por alinear) y kana literal entre ellos.
    tramos, patron, pos = [], "", 0
    for m in _KANA_DENTRO.finditer(centro):
        if m.start() > pos:
            tramos.append((pos, m.start()))
            patron += "(.+?)"
        patron += re.escape(a_hiragana(m.group()))
        pos = m.end()
    if pos < len(centro):
        tramos.append((pos, len(centro)))
        patron += "(.+?)"
    m = re.fullmatch(patron, lectura)
    if not m:
        return None
    return [(k + x, k + y, centro[x:y], m.group(n + 1))
            for n, (x, y) in enumerate(tramos) if ES_KANJI.search(centro[x:y])]


def leer_tanaka(ruta: Path = TANAKA, descartes: Counter[str] | None = None) -> Iterator[tuple[str, str, list[Trozo]]]:
    """Frases del corpus Tanaka con las palabras que llevan lectura (ml/dataset.py)."""
    descartes = descartes if descartes is not None else Counter()
    trozos: list[Trozo]
    actual, trozos, n = None, [], 0
    for hw, r, frase, i, j in ejemplos_tanaka(ruta):
        if frase is not actual:  # cada línea A: es un objeto nuevo
            if actual is not None and trozos:
                yield f"tanaka:{n}", actual, trozos
            actual, trozos, n = frase, [], n + 1
        t = trozos_tanaka(hw, r, frase, i, j)
        if t is None:
            t = trozos_tanaka(frase[i:j], r, frase, i, j)  # otra grafía: 脚 por 足, １日 por 一日
        if t is None:
            descartes["tanaka: entrada sin alinear (forma conjugada u otra grafía)"] += 1
        else:
            trozos += [(x, y, canonico(c), lec, "") for x, y, c, lec in t]
    if actual is not None and trozos:
        yield f"tanaka:{n}", actual, trozos


def fuentes(tanaka: Path = TANAKA, aozora: Path = AOZORA,
            descartes: Counter[str] | None = None) -> Iterator[tuple[str, str, str, list[Trozo]]]:
    """(corpus, origen, frase, trozos) de los dos corpus (se salta el que no existe)."""
    if tanaka and Path(tanaka).exists():
        for origen, frase, trozos in leer_tanaka(tanaka, descartes):
            yield "tanaka", origen, frase, trozos
    if aozora and Path(aozora).exists():
        for origen, frase, trozos in leer_aozora(aozora, descartes):
            yield "aozora", origen, frase, trozos


# ---------------------------------------------------------------- léxico

def contar(tanaka: Path = TANAKA, aozora: Path = AOZORA) -> tuple[Crudas, Counter[str], Counter[str]]:
    """Primera pasada: {corpus: Counter((trozo, lectura sin normalizar, número))}, frases y descartes."""
    crudas: Crudas = {c: Counter() for c in CORPUS}
    frases: Counter[str]
    descartes: Counter[str]
    frases, descartes = Counter(), Counter()
    for corpus, _, _, trozos in fuentes(tanaka, aozora, descartes):
        frases[corpus] += 1
        crudas[corpus].update((t, r, num) for _, _, t, r, num in trozos)
    return crudas, frases, descartes


def construir(crudas: Crudas) -> tuple[Lexico, Mapa]:
    """(léxico, mapa) desde las cuentas en crudo.

    léxico: {trozo: {lectura: [n_tanaka, n_aozora]}}.
    mapa: {(trozo, cruda, número): (trozo final, lectura, caracteres que se le añaden delante) o None}; con
    número, (一日, いちにち, 1) si 一 + 日 se unen y (日, にち, 0) si no (ADR-14).
    """
    atestiguadas: defaultdict[str, Counter[str]]  # lecturas sin ー de cada trozo entero (sin número delante)
    atestiguadas = defaultdict(Counter)
    for c in CORPUS:
        for (t, r, num), n in crudas[c].items():
            if "ー" not in r and not num:
                atestiguadas[t][r] += n
    mapa: Mapa
    lexico: Lexico
    mapa, lexico = {}, defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for k, c in enumerate(CORPUS):
        for clave, n in crudas[c].items():
            if clave not in mapa:
                t, r, num = clave
                lectura = normalizar(r, atestiguadas[t])
                mapa[clave] = (t, lectura, 0) if lectura else None
                if lectura and num:
                    entero = num + t
                    vistas = [x for x in atestiguadas[entero] if x.endswith(lectura) and len(x) > len(lectura)]
                    if len(vistas) == 1:  # una sola lectura del trozo entero que acaba en la del contador
                        mapa[clave] = (entero, vistas[0], len(num))
            if mapa[clave]:
                t, lectura, _ = mapa[clave]  # type: ignore[misc]  # no es None: se comprueba en el if de arriba
                lexico[t][lectura][k] += n
    lexico = {t: {r: v for r, v in sorted(lec.items(), key=lambda x: -sum(x[1]))}
              for t, lec in sorted(lexico.items())}
    return lexico, mapa


def lecturas_con(lec: dict[str, list[int]], minimo: int = 1, corpus: str | None = None) -> list[str]:
    """Lecturas de un trozo con al menos `minimo` ejemplos (de los dos corpus o de uno)."""
    k = CORPUS.index(corpus) if corpus else None
    return [r for r, v in lec.items() if (v[k] if k is not None else sum(v)) >= minimo]


def ambiguos(lexico: Lexico, minimo: int = 1, corpus: str | None = None) -> set[str]:
    """Trozos con dos o más lecturas con al menos `minimo` ejemplos cada una."""
    return {t for t, lec in lexico.items() if len(lecturas_con(lec, minimo, corpus)) >= 2}


def guardar_lexico(lexico: Lexico, ruta: Path = LEXICO) -> None:
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        json.dump(lexico, f, ensure_ascii=False, separators=(",", ":"))


def cargar_lexico(ruta: Path = LEXICO) -> Lexico:
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        return json.load(f)


def escribir_ejemplos(mapa: Mapa, elegidos: set[str], ruta: Path = EJEMPLOS, tanaka: Path = TANAKA,
                      aozora: Path = AOZORA, muestra: Set[str] = frozenset(), vigilar: Set[str] = frozenset()
                      ) -> tuple[int, dict[tuple[str, str], list[tuple[str, str, str, int, int]]], Counter[str]]:
    """Segunda pasada: los ejemplos de los trozos elegidos (los ambiguos), en TSV comprimido.

    Devuelve (filas escritas, muestra {(trozo, lectura): [(corpus, origen, frase, ini, fin)]},
    frases de `vigilar` que aparecen tal cual en los corpus).
    """
    azar = random.Random(SEMILLA)
    vistos: Counter[tuple[str, str]]
    reservas: defaultdict[tuple[str, str], list[tuple[str, str, str, int, int]]]
    fugas: Counter[str]
    vistos, reservas, filas, fugas = Counter(), defaultdict(list), 0, Counter()
    with gzip.open(ruta, "wt", encoding="utf-8", newline="\n") as f:
        f.write("corpus\torigen\tfrase\tinicio\tfin\ttrozo\tlectura\n")
        for corpus, origen, frase, trozos in fuentes(tanaka, aozora):
            if vigilar and frase in vigilar:
                fugas[frase] += 1
            for i, j, t, r, num in trozos:
                final = mapa.get((t, r, num))
                if not final or final[0] not in elegidos:
                    continue
                t, lectura, antes = final
                i -= antes
                f.write(f"{corpus}\t{origen}\t{frase}\t{i}\t{j}\t{t}\t{lectura}\n")
                filas += 1
                if t in muestra:  # muestreo de reserva: 20 al azar por lectura, con semilla fija
                    clave = (t, lectura)
                    vistos[clave] += 1
                    caso = (corpus, origen, frase, i, j)
                    if len(reservas[clave]) < POR_LECTURA:
                        reservas[clave].append(caso)
                    else:
                        k = azar.randrange(vistos[clave])
                        if k < POR_LECTURA:
                            reservas[clave][k] = caso
    return filas, reservas, fugas


def leer_ejemplos(ruta: Path = EJEMPLOS) -> Iterator[dict[str, Any]]:
    """Filas del archivo de ejemplos como diccionarios (inicio y fin, enteros)."""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        cabecera = f.readline().rstrip("\n").split("\t")
        for linea in f:
            fila: dict[str, Any] = dict(zip(cabecera, linea.rstrip("\n").split("\t")))
            fila["inicio"], fila["fin"] = int(fila["inicio"]), int(fila["fin"])
            yield fila


# ---------------------------------------------------------------- textos reales (cobertura)

# -> Any a propósito: el módulo se carga por su ruta en tiempo de ejecución (sin tocar sys.path), así que mypy no
# puede saber qué contiene; quien lo usa sabe qué pide (tests/banco_comun.py: Parrafo, leer_parrafo...).
def _modulo_de_tests(nombre: str) -> Any:
    """Un módulo de tests/ (que no es un paquete) cargado por su ruta, sin tocar sys.path (H-26)."""
    spec = importlib.util.spec_from_file_location(f"_tests_{nombre}", RAIZ / "tests" / f"{nombre}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"No se encuentra tests/{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def leer_textos(ruta: Path) -> dict[str, list[Any]]:
    """{clave: [Parrafo]} de un archivo con la notación de los textos de control (tests/)."""
    leer_parrafo = _modulo_de_tests("banco_comun").leer_parrafo

    out: dict[str, list[Any]]
    out, clave = {}, None
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            clave = linea[3:].split(" · ")[0].strip()
            out[clave] = []
        elif clave and linea.strip():
            out[clave].append(leer_parrafo(linea))
    return out


def referencia(textos: dict[str, list[Any]]) -> Counter[tuple[str, str]]:
    """Counter((trozo canónico, lectura)) de un texto anotado: la primera lectura de 《a|b》; sin 《?》."""
    return Counter((canonico(p.texto[w.ini:w.fin]), w.lecturas[0]) for ps in textos.values() for p in ps
                   for w in p.palabras if w.lecturas)


def frases_de(textos: dict[str, list[Any]]) -> set[str]:
    """Frases de los textos (para ver si alguna está en los corpus: fuga)."""
    out: set[str] = set()
    for ps in textos.values():
        for p in ps:
            out.update(x for x in re.split(r"(?<=[。！？])", p.texto) if len(x) >= 8)
    return out


def cobertura(lexico: Lexico, palabras: list[tuple[str, list[str]]]) -> dict[str, int]:
    """Cuántas palabras con kanji podría decidir el modelo, por mínimo de ejemplos por lectura.

    palabras: [(trozo, lecturas de referencia)] ([] si el texto no está anotado).
    """
    out = {"palabras": len(palabras), "en el léxico": 0, "referencia entre las candidatas": 0}
    for m in MINIMOS:
        out[f"≥ 2 lecturas con ≥ {m}"] = 0
    for t, ref in palabras:
        lec = lexico.get(canonico(t))
        if not lec:
            continue
        out["en el léxico"] += 1
        if ref and any(r in lec for r in ref):
            out["referencia entre las candidatas"] += 1
        for m in MINIMOS:
            if len(lecturas_con(lec, m)) >= 2:
                out[f"≥ 2 lecturas con ≥ {m}"] += 1
    return out


def palabras_anotadas(textos: dict[str, list[Any]]) -> list[tuple[str, list[str]]]:
    return [(p.texto[w.ini:w.fin], w.lecturas) for ps in textos.values() for p in ps
            for w in p.palabras if w.lecturas]


def palabras_sin_anotar(texto: str) -> list[tuple[str, list[str]]]:
    """Tramos de kanji seguidos de un texto sin anotar (más largos que las palabras de MeCab)."""
    return [(m.group(), []) for m in TRAMO_KANJI.finditer(texto)]


# ---------------------------------------------------------------- informe y muestra

def palabras_tanaka_40(minimo: int = 10, tanaka: Path = TANAKA) -> tuple[list[str], set[str]]:
    """Las palabras ambiguas de Tanaka tal como las elegía ml/modelo.py (el modelo de 8 palabras, quitado en la 6i.1;
    por palabra de diccionario, con la lectura de sus kanjis y ≥ `minimo` ejemplos en dos o más lecturas): las «40
    palabras».

    Devuelve (palabras, sus trozos de kanji)."""
    por_palabra: defaultdict[str, Counter[str]]
    trozos: defaultdict[str, set[str]]
    por_palabra, trozos = defaultdict(Counter), defaultdict(set)
    for hw, r, frase, i, j in ejemplos_tanaka(tanaka):
        t = trozos_tanaka(hw, r, frase, i, j)  # aquí sin la otra grafía: como ml/modelo.py, por palabra
        if t:
            por_palabra[hw]["".join(x[3] for x in t)] += 1
            trozos[hw].update(x[2] for x in t)
    palabras = sorted(hw for hw, c in por_palabra.items() if sum(v >= minimo for v in c.values()) >= 2)
    return palabras, set().union(*(trozos[hw] for hw in palabras))


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _barras(crudas: Crudas, mapa: Mapa) -> Counter[str]:
    """Cómo se resolvió cada ー: por la forma vista en los datos, por defecto o sin resolver (ejemplos)."""
    out: Counter[str] = Counter()
    for c in CORPUS:
        for (t, r, num), n in crudas[c].items():
            if "ー" not in r:
                continue
            final, formas = mapa.get((t, r, num)), variantes(r)
            if not final:
                out["sin resolver"] += n
            elif len(formas) == 1:
                out["una sola forma posible (tras あ, い, う)"] += n
            elif any(crudas[k].get((t, f, "")) for k in CORPUS for f in formas):
                out["elegida por la forma vista en los datos"] += n
            else:
                out["por defecto, sin datos (え → い, お → う)"] += n
    return out


def informe(lexico: Lexico, frases: Counter[str], descartes: Counter[str], crudas: Crudas, mapa: Mapa, filas: int,
            fugas: Counter[str], tanaka40: tuple[list[str], set[str]],
            textos_cobertura: dict[str, dict[str, int]]) -> str:
    total_t = sum(sum(sum(v) for v in lec.values()) for lec in lexico.values())
    con_barra = _barras(crudas, mapa)
    palabras40, trozos40 = tanaka40
    numeros: Counter[str]
    unidos: Counter[str]
    numeros, unidos = Counter(), Counter()
    for (t, r, num), n in crudas["aozora"].items():
        if num:
            final = mapa.get((t, r, num))
            numeros["unidos" if final and final[2] else "separados"] += n
            if final and final[2]:
                unidos[final[0]] += n
    L = [
        "# Léxico de candidatas (6i, tarea 12)",
        "",
        "Generado por `ml/candidatas.py`. Trozo = trozo 漢字 de Aozora o núcleo de la palabra de Tanaka. "
        "Las cifras cuentan ejemplos (apariciones), no obras.",
        "",
        "## Datos leídos",
        "",
        f"- Frases: Tanaka {_fmt(frases['tanaka'])} (solo las que tienen alguna palabra con lectura), "
        f"Aozora {_fmt(frases['aozora'])}.",
        f"- Trozos con lectura: {_fmt(total_t)}; trozos distintos: {_fmt(len(lexico))}.",
        "- Ejemplos con ー: " + ", ".join(f"{k}: {_fmt(v)}" for k, v in con_barra.most_common()) + ".",
        *(f"- Descartes: {k}: {_fmt(v)}." for k, v in sorted(descartes.items())),
        f"- Aozora, número en kanji (漢数字) + contador (ADR-14): {_fmt(numeros['unidos'])} unidos en un trozo, "
        f"{_fmt(numeros['separados'])} con el contador solo. Los más frecuentes: "
        + ", ".join(f"{t} {_fmt(n)}" for t, n in unidos.most_common(10)) + ".",
        f"- Ejemplos escritos (trozos con ≥ 2 lecturas, ≥ 1 ejemplo cada una): {_fmt(filas)}.",
        f"- Frases de los textos de control o de la noticia que aparecen tal cual en los corpus: "
        f"{sum(fugas.values())}" + (f" ({', '.join(list(fugas)[:5])})" if fugas else "") + ".",
        "",
        "## Trozos con dos o más lecturas",
        "",
        "Por mínimo de ejemplos **por lectura** (al menos dos lecturas lo cumplen). «Nuevos» = no es un "
        f"trozo de ninguna de las {len(palabras40)} palabras ambiguas de Tanaka (≥ 10 ejemplos por lectura, "
        "contadas por palabra como en `ml/modelo.py`; allí salen 40 porque cuenta también los ejemplos escritos "
        "con cifra, como １日, y alinea el okurigana con `readings.split_okurigana`).",
        "",
        "| Mínimo por lectura | Tanaka + Aozora | Nuevos | Solo Tanaka | Solo Aozora | Léxico para la app (KB, sin pesos) |",
        "|---|---|---|---|---|---|",
    ]
    for m in MINIMOS:
        amb = ambiguos(lexico, m)
        app = {t: lecturas_con(lexico[t], m) for t in sorted(amb)}
        kb = len(json.dumps(app, ensure_ascii=False, separators=(",", ":")).encode()) / 1024
        L.append(f"| ≥ {m} | {_fmt(len(amb))} | {_fmt(len(amb - trozos40))} | "
                 f"{_fmt(len(ambiguos(lexico, m, 'tanaka')))} | {_fmt(len(ambiguos(lexico, m, 'aozora')))} | "
                 f"{kb:,.0f} |".replace(",", "."))
    L += ["", f"Palabras de Tanaka (≥ 10 por lectura): {len(palabras40)}: {' '.join(palabras40)}", ""]
    amb10 = ambiguos(lexico, 10)
    top = sorted(amb10, key=lambda t: -sum(sum(v) for v in lexico[t].values()))[:30]
    L += ["## Los 30 trozos ambiguos más frecuentes (≥ 10 ejemplos en al menos dos lecturas)", "",
          "Lecturas con ≥ 10 ejemplos, como `lectura tanaka/aozora`; «resto» = ejemplos de las demás lecturas.", "",
          "| # | Trozo | Ejemplos | Lecturas | Resto |", "|---|---|---|---|---|"]
    for k, t in enumerate(top, 1):
        lec = lexico[t]
        buenas = lecturas_con(lec, 10)
        resto = sum(sum(v) for r, v in lec.items() if r not in buenas)
        L.append(f"| {k} | {t} | {_fmt(sum(sum(v) for v in lec.values()))} | "
                 + " · ".join(f"{r} {_fmt(lec[r][0])}/{_fmt(lec[r][1])}" for r in buenas) + f" | {_fmt(resto)} |")
    L += ["", "## Cobertura en textos reales", "",
          "En cuántas palabras con kanji podría decidir el modelo: las que tienen dos o más lecturas en el léxico "
          "con ese mínimo de ejemplos por lectura. Textos anotados: cada palabra anotada; «referencia entre las "
          "candidatas» = su lectura correcta está en el léxico. `texto_largo.txt` no está anotado: se cuentan los "
          "tramos de kanji seguidos, que pueden ser más largos que una palabra (cobertura por lo bajo); además, "
          "salvo el primer párrafo, es texto de relleno con kanji sueltos (月, 人, 木…), que casi siempre tienen "
          "varias lecturas: su cobertura no es la de un texto real.", ""]
    columnas = ["palabras", "en el léxico", "referencia entre las candidatas"] + [f"≥ 2 lecturas con ≥ {m}" for m in MINIMOS]
    L += ["| Texto | " + " | ".join(columnas) + " |", "|---" * (len(columnas) + 1) + "|"]
    for nombre, cob in textos_cobertura.items():
        n = cob["palabras"] or 1
        celdas = [_fmt(cob["palabras"])] + [
            f"{_fmt(cob[c])} ({cob[c] / n:.0%})" if c != "referencia entre las candidatas" or nombre != "texto_largo.txt"
            else "—" for c in columnas[1:]]
        L.append(f"| {nombre} | " + " | ".join(celdas) + " |")
    return "\n".join(L) + "\n"


def contexto(frase: str, i: int, j: int, lectura: str, margen: int = 25) -> str:
    return f"{frase[max(0, i - margen):i]}【{frase[i:j]}（{lectura}）】{frase[j:j + margen]}"


def muestra_md(lexico: Lexico, reservas: dict[tuple[str, str], list[tuple[str, str, str, int, int]]],
               elegidos: list[str]) -> str:
    L = ["# Muestra para revisar (6i, tarea 12)", "",
         f"{POR_LECTURA} ejemplos al azar (semilla {SEMILLA}) de cada lectura con ≥ 10 ejemplos de los trozos "
         "ambiguos más frecuentes. Para cada uno: ¿la lectura entre paréntesis es la correcta en esa frase? "
         "Marca los que no lo sean (por ejemplo, con ✗ al principio de la línea).", ""]
    for t in elegidos:
        lec = lexico[t]
        L += [f"## {t}", "", "Lecturas (Tanaka/Aozora): " + " · ".join(
            f"{r} {_fmt(v[0])}/{_fmt(v[1])}" for r, v in lec.items() if sum(v) >= 10), ""]
        for r in lecturas_con(lec, 10):
            L += [f"### {t} = {r}", ""]
            for k, (corpus, origen, frase, i, j) in enumerate(reservas.get((t, r), []), 1):
                L.append(f"{k}. [{corpus} · {origen}] {contexto(frase, i, j, r)}")
            L.append("")
    return "\n".join(L)


def main() -> None:
    print("1/3 contando trozos y lecturas…", flush=True)
    crudas, frases, descartes = contar()
    lexico, mapa = construir(crudas)
    guardar_lexico(lexico)
    print(f"   {LEXICO.name}: {len(lexico)} trozos, {LEXICO.stat().st_size / 1e6:.1f} MB", flush=True)

    textos = {}
    for nombre in ("textos_control_propios.md", "textos_control_prensa.md", "texto_auditoria_noticia.md"):
        if (TEXTOS / nombre).exists():
            textos[nombre] = leer_textos(TEXTOS / nombre)
    vigilar = set().union(*(frases_de(t) for t in textos.values())) if textos else set()
    amb10 = ambiguos(lexico, 10)
    top = sorted(amb10, key=lambda t: -sum(sum(v) for v in lexico[t].values()))
    elegidos = top[:10] + [t for t in ("方", "何", "開", "分", "一日", "側", "今日", "人気", "生物", "辛")
                           if t in amb10 and t not in top[:10]]

    print("2/3 escribiendo los ejemplos de los trozos ambiguos…", flush=True)
    filas, reservas, fugas = escribir_ejemplos(mapa, ambiguos(lexico, 1), muestra=set(elegidos), vigilar=vigilar)
    print(f"   {EJEMPLOS.name}: {filas} ejemplos, {EJEMPLOS.stat().st_size / 1e6:.1f} MB", flush=True)

    print("3/3 informe y muestra…", flush=True)
    cob = {n: cobertura(lexico, palabras_anotadas(t)) for n, t in textos.items()}
    largo = TEXTOS / "texto_largo.txt"
    if largo.exists():
        cob["texto_largo.txt"] = cobertura(lexico, palabras_sin_anotar(largo.read_text(encoding="utf-8")))
    INFORME.write_text(informe(lexico, frases, descartes, crudas, mapa, filas, fugas, palabras_tanaka_40(), cob),
                       encoding="utf-8")
    MUESTRA.write_text(muestra_md(lexico, reservas, elegidos), encoding="utf-8")
    print(f"   {INFORME.name} y {MUESTRA.name}")


if __name__ == "__main__":
    main()
