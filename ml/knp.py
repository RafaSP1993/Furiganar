"""Lector del formato KNP de KWDLC y del corpus anotado de Wikipedia (fase 6i, tarea 6; RF-11, ADR-15).

Solo biblioteca estándar (sin rhoknp ni otra dependencia); la app no cambia. Lee los corpus
directamente de los zips que prepara el usuario en ml/datos/ (no se versionan):

    kwdlc.zip       id/, knp/ y org/ de ku-nlp/KWDLC
    wikipedia.zip   id/, knp/ y org/ de ku-nlp/WikipediaAnnotatedCorpus

(Compress-Archive de Windows escribe los nombres con «\\»: se aceptan las dos barras.)

Formato KNP: una frase por bloque, que empieza con «# S-ID:…» y acaba en «EOS». Las líneas que
empiezan por «*» (bunsetsu) y «+» (etiquetas) se saltan; cada línea de morfema es

    forma lectura lema categoría id subcategoría id conjugación id forma id rasgos…

con la lectura de JUMAN en hiragana (en Wikipedia, a veces dos lecturas válidas: にっぽん/にほん). La
frase es la unión de las formas.

Trozos de kanji: los mismos que en ml/candidatas.py (trozos_tanaka sobre cada morfema: núcleo sin kana
al principio ni al final y tramos de kanji alineados con la lectura) y con los números en kanji
(ADR-14). Un morfema de tipo 数詞 (３, 二十) no es un trozo: su lectura en kana no sigue la convención
del léxico (en Aozora, la cifra); si va justo delante de otro morfema con kanji (un contador: ３ + 回),
se apunta como «número» para que candidatas.construir lo una o no, como en Aozora.

Partición oficial por documento (ADR-15):
- KWDLC: id/split_for_pas/train.id → train, id/split_for_pas/dev.id → dev (los dos juntos son
  id/train.id) e id/test.id → test.
- Wikipedia: id/train.id, id/dev.id e id/test.id (id/inappropriate.id no está en el corpus).
"""
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import TypeAlias

from ml.candidatas import ES_KANJI, Tramo, Trozo, a_hiragana, canonico, trozos_tanaka

ML = Path(__file__).resolve().parent

DATOS = ML / "datos"
ZIPS = {"kwdlc": DATOS / "kwdlc.zip", "wikipedia": DATOS / "wikipedia.zip"}
PARTES = {
    "kwdlc": {"train": "id/split_for_pas/train.id", "dev": "id/split_for_pas/dev.id", "test": "id/test.id"},
    "wikipedia": {"train": "id/train.id", "dev": "id/dev.id", "test": "id/test.id"},
}
_NUMERICOS = set("0123456789０１２３４５６７８９〇一二三四五六七八九十百千万億兆.．,，")
Morfema: TypeAlias = tuple[str, str, str, str]  # (forma, lectura, categoría, subcategoría); solo anotación (T7b)


def morfemas(linea: str) -> Morfema | None:
    """(forma, lectura, categoría, subcategoría) de una línea de morfema; None si no lo es."""
    if not linea or linea[0] in "#*+" or linea.startswith("EOS"):
        return None
    # Un espacio de medio ancho se escribe «\ » (en la forma, la lectura y el lema).
    partes = [x.replace("\0", " ") for x in linea.replace("\\ ", "\0").split(" ")]
    if len(partes) < 6:
        return None
    return partes[0], partes[1], partes[3], partes[5]


def frases(texto: str) -> Iterator[tuple[str, list[Morfema]]]:
    """(sid, [morfemas]) de cada frase de un archivo .knp."""
    ms: list[Morfema]
    sid, ms = None, []
    for linea in texto.splitlines():
        if linea.startswith("# S-ID:"):
            sid, ms = linea[7:].split(" ")[0], []
        elif linea.startswith("EOS"):
            if sid is not None:
                yield sid, ms
            sid, ms = None, []
        else:
            m = morfemas(linea)
            if m:
                ms.append(m)


def es_numero(forma: str, sub: str) -> bool:
    """Un número (cifras o kanji numéricos) que JUMAN marca como 数詞; 何, 数, 幾 no lo son aquí."""
    return sub == "数詞" and all(c in _NUMERICOS for c in forma)


def alinear(forma: str, lectura: str, frase: str, i: int, j: int) -> list[Tramo] | None:
    """Trozos de kanji de un morfema con su lectura (trozos_tanaka); None si no se pueden alinear.

    Los anotadores de Wikipedia dejan a veces dos lecturas válidas (日本 にっぽん/にほん, 他 た/ほか): se
    alinea cada una y el trozo lleva las dos, separadas por «/» (como 《a|b》 en los textos de control).
    """
    lecturas = [a_hiragana(x) for x in lectura.split("/") if x]
    alineadas = [trozos_tanaka(forma, x, frase, i, j) for x in lecturas]
    if not alineadas or any(a is None for a in alineadas):
        return None
    if any([t[:3] for t in a] != [t[:3] for t in alineadas[0]]  # type: ignore[union-attr]  # ninguna es None (arriba)
           for a in alineadas):
        return None
    out = []
    for k, (x, y, c, _) in enumerate(alineadas[0]):  # type: ignore[arg-type]  # ídem
        lecs = list(dict.fromkeys(a[k][3] for a in alineadas))  # type: ignore[index]  # ídem
        out.append((x, y, c, "/".join(lecs)))
    return out


def trozos(ms: list[Morfema]) -> tuple[str, list[Trozo], int]:
    """(frase, [(inicio, fin, trozo canónico, lectura, número)]) como los lectores de candidatas.py.

    Devuelve también cuántos morfemas con kanji no se pudieron alinear (forma y lectura no encajan).
    """
    frase = "".join(f for f, _, _, _ in ms)
    out, pos, numero, sin_alinear = [], 0, None, 0  # numero: (inicio, fin, forma) del 数詞 de justo antes
    for forma, lectura, cat, sub in ms:
        i, j = pos, pos + len(forma)
        pos = j
        if es_numero(forma, sub):
            numero = (i, j, forma)
            continue
        if ES_KANJI.search(forma):
            t = alinear(forma, lectura, frase, i, j)
            if t is None:
                sin_alinear += 1
            else:
                for x, y, c, lec in t:
                    num = canonico(numero[2]) if numero and numero[1] == i and x == i else ""
                    out.append((x, y, canonico(c), lec, num))
        numero = None
    return frase, out, sin_alinear


def _nombre(n: str) -> str:
    return n.replace("\\", "/")


def particion(corpus: str, ruta: Path | None = None) -> dict[str, str]:
    """{documento: parte} con la partición oficial del corpus."""
    ruta = ruta or ZIPS[corpus]
    out = {}
    with zipfile.ZipFile(ruta) as z:
        nombres = {_nombre(n): n for n in z.namelist()}
        for parte, archivo in PARTES[corpus].items():
            for doc in z.read(nombres[archivo]).decode("utf-8").split():
                out[doc] = parte
    return out


def leer(corpus: str, ruta: Path | None = None, partes: tuple[str, ...] = ("train", "dev", "test")
         ) -> Iterator[tuple[str, str, str, str, list[Trozo], int]]:
    """(parte, documento, sid, frase, trozos, morfemas sin alinear) de cada frase del corpus."""
    ruta = ruta or ZIPS[corpus]
    docs = particion(corpus, ruta)
    with zipfile.ZipFile(ruta) as z:
        for n in sorted(z.namelist(), key=_nombre):
            nombre = _nombre(n)
            if not (nombre.startswith("knp/") and nombre.endswith(".knp")):
                continue
            doc = Path(nombre).stem
            parte = docs.get(doc)
            if parte not in partes:
                continue
            for sid, ms in frases(z.read(n).decode("utf-8")):
                frase, ts, mal = trozos(ms)
                yield parte, doc, sid, frase, ts, mal


def leer_org(corpus: str, ruta: Path | None = None) -> Iterator[tuple[str | None, str, str]]:
    """(parte, documento, frase) del texto original (org/: en Wikipedia, con lo que había entre paréntesis)."""
    ruta = ruta or ZIPS[corpus]
    docs = particion(corpus, ruta)
    with zipfile.ZipFile(ruta) as z:
        for n in sorted(z.namelist(), key=_nombre):
            nombre = _nombre(n)
            if not (nombre.startswith("org/") and nombre.endswith(".org")):
                continue
            doc = Path(nombre).stem
            for linea in z.read(n).decode("utf-8").splitlines():
                if linea and not linea.startswith("#"):
                    yield docs.get(doc), doc, linea
