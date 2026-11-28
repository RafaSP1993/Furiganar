"""Banco de pruebas de cinco capas (fase 6i, tarea 6; RF-11; plan §5.1; ADR-15).

Parte 1 (antes de congelar el banco): conocer los corpus nuevos (KWDLC y Wikipedia, ml/knp.py) y
buscar fugas. Solo biblioteca estándar; no necesita MeCab; no toca la app.

- recuentos: por corpus y parte, documentos, frases, trozos de kanji, puntos de decisión (trozos con
  dos o más lecturas de ≥ 10 ejemplos cada una en el léxico de la tarea 12), lecturas dobles
  (にっぽん/にほん) y lecturas que el léxico no ha visto nunca para un trozo frecuente (la pista de
  errores o de convenciones distintas de JUMAN);
- muestra: trozos al azar de cada corpus (semilla fija) con su contexto, para revisarlos a mano;
- fugas: frases de los textos de las capas 4 y 5 (control, noticia, 28 frases, páginas web pegadas)
  que están en los corpus, igual (tras normalizar) o casi igual (≥ 80 % de trigramas compartidos, sobre
  la más larga de las dos), y las
  entradas de Wikipedia de las páginas pegadas.

Lo usa tests/test_banco_de_pruebas.py, que escribe los informes en tests/datos/banco/ (no se versionan: llevan
frases de los corpus).
"""
import gzip
import hashlib
import random
import re
import unicodedata
import zlib
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import date
from pathlib import Path
from typing import Any, TypeAlias

from furiedit.html_utils import HtmlElement, es_elemento, etiqueta, parsear_documento
from ml import candidatas as cand
from ml import knp

ML = Path(__file__).resolve().parent
RAIZ = ML.parent

TESTS = RAIZ / "tests" / "datos"
BANCO = TESTS / "banco"
SEMILLA = 0
MINIMO = 10  # ejemplos por lectura para contar un punto de decisión (el mismo que en el informe de la tarea 12)
POR_CORPUS = 300  # trozos de la muestra de cada corpus
PARECIDO = 0.8  # trigramas compartidos para una fuga «casi igual»
LARGO_IGUAL = 6  # caracteres (normalizados) para buscar una frase igual
LARGO_MINIMO = 10  # caracteres (normalizados) para buscar fugas casi iguales
TITULOS_WEB = ("インドネシア語", "ポルトガル", "同君連合")  # entradas de Wikipedia de pegado_web_2 a _4

# Una fuga: (texto vigilado, su frase, corpus, parte, origen, frase del corpus, tipo, parecido). Solo anotación (T7b).
Fuga: TypeAlias = tuple[str, str, str, str, str, str, str, float]

# ---------------------------------------------------------------- textos de las capas 4 y 5


class _Parrafos:
    """Párrafos del <div id="editor"> (sin las lecturas de <rt>): un párrafo por cada </div>, como el
    HTMLParser de antes de la Fase 2. Los <br> dan un salto de línea (también dentro de <rt>)."""

    def __init__(self) -> None:
        self.parrafos: list[str] = []
        self._actual: list[str] = []

    def cerrar(self) -> None:
        texto = "".join(self._actual).strip()
        if texto:
            self.parrafos.append(texto)
        self._actual = []

    def recorrer(self, el: HtmlElement, en_rt: bool = False) -> None:
        if not es_elemento(el):
            return
        tag = etiqueta(el)
        if tag == "br":
            self._actual.append("\n")
        en_rt = en_rt or tag == "rt"
        if el.text and not en_rt:
            self._actual.append(el.text)
        for hijo in el:
            self.recorrer(hijo, en_rt)
            if hijo.tail and not en_rt:
                self._actual.append(hijo.tail)
        if tag == "div":
            self.cerrar()


def parrafos_html(ruta: Path) -> list[str]:
    """Párrafos de texto de un documento guardado con FuriEdit (las páginas web pegadas)."""
    doc = parsear_documento(Path(ruta).read_text(encoding="utf-8"))
    editor = doc.get_element_by_id("editor", None)
    if editor is None:
        return []
    lector = _Parrafos()
    lector.recorrer(editor)  # el </div> del propio editor cierra el último párrafo
    return lector.parrafos


def partir_frases(texto: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[。！？!?])|\n", texto) if x.strip()]


def textos_vigilados(datos: Path = TESTS) -> dict[str, list[str]]:
    """{fuente: [frases]} de los textos que nunca pueden entrar en el entrenamiento (capas 4 y 5).

    Los que no se versionan (prensa, noticia, páginas web) se saltan si faltan.
    """
    out = {}
    for nombre in ("textos_control_propios.md", "textos_control_prensa.md", "texto_auditoria_noticia.md"):
        ruta = datos / nombre
        if ruta.exists():
            textos = cand.leer_textos(ruta)
            out[nombre] = [f for ps in textos.values() for p in ps for f in partir_frases(p.texto)]
    ruta = datos / "lecturas_contexto.tsv"
    if ruta.exists():
        out[ruta.name] = [ln.split("\t")[0] for ln in ruta.read_text(encoding="utf-8").splitlines()
                          if ln and not ln.startswith("#")]
    for ruta in sorted(datos.glob("pegado_web_*.html")):
        out[ruta.name] = [f for p in parrafos_html(ruta) for f in partir_frases(p)]
    return out


# ---------------------------------------------------------------- fugas

_SIGNOS = re.compile(r"[\s、。，．・「」『』（）()［］\[\]【】〈〉《》！？!?…‥：:；;,.\"'“”‘’〜~ー－-]")


def normal(frase: str) -> str:
    """Frase normalizada para comparar: NFKC, sin espacios ni signos."""
    return _SIGNOS.sub("", unicodedata.normalize("NFKC", frase))


def trigramas(s: str) -> set[str]:
    return {s[k:k + 3] for k in range(len(s) - 2)}


class Vigilancia:
    """Busca las frases vigiladas en las frases de un corpus: iguales tras normalizar o casi iguales."""

    def __init__(self, vigilados: dict[str, list[str]]):
        self.frases: list[tuple[str, str, str, set[str]]] = []  # (fuente, frase, normalizada, trigramas)
        self.exactas = defaultdict(list)
        self.indice = defaultdict(list)
        for fuente, frases in vigilados.items():
            for f in frases:
                n = normal(f)
                if len(n) < LARGO_IGUAL:  # オランダ, 短い。: una palabra suelta no es una fuga
                    continue
                k = len(self.frases)
                tri = trigramas(n)
                self.frases.append((fuente, f, n, tri))
                self.exactas[n].append(k)
                if len(n) >= LARGO_MINIMO:
                    for t in tri:
                        self.indice[t].append(k)

    def buscar(self, frase: str) -> list[tuple[int, str, float]]:
        """[(índice de la frase vigilada, «igual» o «casi igual», parecido)]."""
        n = normal(frase)
        out = [(k, "igual", 1.0) for k in self.exactas.get(n, ())]
        if len(n) < LARGO_MINIMO:
            return out
        tri = trigramas(n)
        cuenta: Counter[int] = Counter()
        for t in tri:
            for k in self.indice.get(t, ()):
                cuenta[k] += 1
        iguales = {k for k, _, _ in out}
        for k, c in cuenta.items():
            # Simétrico: una frase corta dentro de otra larga (風邪をひいてしまった) no es la misma frase.
            parecido = c / max(len(self.frases[k][3]), len(tri))
            if k not in iguales and parecido >= PARECIDO:
                out.append((k, "casi igual", parecido))
        return out


def frases_corpus(tanaka: Path = cand.TANAKA, aozora: Path = cand.AOZORA,
                  zips: dict[str, Path] | None = None) -> Iterator[tuple[str, str, str, str]]:
    """(corpus, parte, origen, frase) de los cuatro corpus (se salta el que falta).

    En KWDLC y Wikipedia se usa el texto original (org/), que en Wikipedia conserva los paréntesis.
    """
    for corpus, origen, frase, _ in cand.fuentes(tanaka, aozora):
        yield corpus, "", origen, frase
    for corpus, ruta in (zips if zips is not None else knp.ZIPS).items():
        if Path(ruta).exists():
            for parte, doc, frase in knp.leer_org(corpus, ruta):
                yield corpus, parte or "", doc, frase


def fugas(vigilados: dict[str, list[str]], frases: Iterable[tuple[str, str, str, str]]) -> list[Fuga]:
    """[(fuente, frase vigilada, corpus, parte, origen, frase del corpus, tipo, parecido)]."""
    v = Vigilancia(vigilados)
    out = []
    for corpus, parte, origen, frase in frases:
        for k, tipo, parecido in v.buscar(frase):
            fuente, f, _, _ = v.frases[k]
            out.append((fuente, f, corpus, parte, origen, frase, tipo, parecido))
    return out


def entradas_wikipedia(ruta: Path | None = None,
                       titulos: tuple[str, ...] = TITULOS_WEB) -> list[tuple[str, str, str]]:
    """(título, documento, primera frase) de las entradas de Wikipedia que empiezan por uno de los títulos."""
    ruta = ruta or knp.ZIPS["wikipedia"]
    primeras: dict[str, tuple[str | None, str]] = {}
    for parte, doc, frase in knp.leer_org("wikipedia", ruta):
        primeras.setdefault(doc, (parte, frase))
    return [(t, doc, f"{p}: {f}") for doc, (p, f) in primeras.items() for t in titulos
            if normal(f).startswith(normal(t))]


# ---------------------------------------------------------------- recuentos y muestra


def recuentos(corpus: str, lexico: cand.Lexico, ruta: Path | None = None
              ) -> tuple[dict[str, Counter[str]], Counter[tuple[str, str]]]:
    """{parte: Counter} y Counter((trozo, lectura)) de las lecturas no vistas en el léxico.

    Puntos de decisión: trozos con dos o más lecturas de ≥ MINIMO ejemplos en el léxico de la tarea 12.
    Lectura no vista: el trozo tiene ≥ 50 ejemplos en el léxico y ninguna de sus lecturas aquí está en él.
    """
    ambiguos = cand.ambiguos(lexico, MINIMO)
    por_parte: defaultdict[str, Counter[str]]
    no_vistas: Counter[tuple[str, str]]
    por_parte, no_vistas, docs = defaultdict(Counter), Counter(), defaultdict(set)
    for parte, doc, sid, frase, ts, mal in knp.leer(corpus, ruta):
        c = por_parte[parte]
        docs[parte].add(doc)
        c["frases"] += 1
        c["morfemas con kanji sin alinear"] += mal
        for i, j, t, r, num in ts:
            c["trozos de kanji"] += 1
            lecturas = [cand.normalizar(x) or x for x in r.split("/")]
            if len(lecturas) > 1:
                c["con dos lecturas válidas"] += 1
            if num:
                c["con un número delante"] += 1
            if t in ambiguos:
                c[f"puntos de decisión (≥ {MINIMO})"] += 1
            lec = lexico.get(t)
            if lec and sum(map(sum, lec.values())) >= 50:
                c["trozos frecuentes (≥ 50 en el léxico)"] += 1
                if not any(x in lec for x in lecturas):
                    c["  …con una lectura no vista en el léxico"] += 1
                    no_vistas[(t, r)] += 1
    for parte, ds in docs.items():
        por_parte[parte]["documentos"] = len(ds)
    return dict(por_parte), no_vistas


def muestra(corpus: str, n: int = POR_CORPUS, ruta: Path | None = None,
            semilla: int = SEMILLA) -> list[tuple[str, str, str, str, str, str]]:
    """n trozos al azar (muestreo de reserva, semilla fija): (parte, sid, trozo, lectura, número, contexto)."""
    reserva: list[tuple[str, str, str, str, str, str]]
    azar, reserva, vistos = random.Random(semilla), [], 0
    for parte, doc, sid, frase, ts, _ in knp.leer(corpus, ruta):
        for i, j, t, r, num in ts:
            caso = (parte, sid, t, r, num, cand.contexto(frase, i, j, r, 20))
            vistos += 1
            if len(reserva) < n:
                reserva.append(caso)
            else:
                k = azar.randrange(vistos)
                if k < n:
                    reserva[k] = caso
    return sorted(reserva)


# ---------------------------------------------------------------- informes (parte 1)

ORDEN = ("documentos", "frases", "trozos de kanji", f"puntos de decisión (≥ {MINIMO})", "con dos lecturas válidas",
         "con un número delante", "trozos frecuentes (≥ 50 en el léxico)", "  …con una lectura no vista en el léxico",
         "morfemas con kanji sin alinear")


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def tabla_recuentos(corpus: str, por_parte: dict[str, Counter[str]]) -> str:
    partes = [p for p in ("train", "dev", "test") if p in por_parte]
    filas = [f"| {corpus} | " + " | ".join(partes) + " | total |", "|---|" + "---|" * (len(partes) + 1)]
    for clave in ORDEN:
        valores = [por_parte[p][clave] for p in partes]
        filas.append(f"| {clave.strip()} | " + " | ".join(_n(v) for v in valores) + f" | {_n(sum(valores))} |")
    return "\n".join(filas)


def informe_corpus(lexico: cand.Lexico,
                   resultados: dict[str, tuple[dict[str, Counter[str]], Counter[tuple[str, str]]]],
                   fugas_halladas: list[Fuga], entradas: list[tuple[str, str, str]],
                   vigilados: dict[str, list[str]]) -> str:
    """Informe de la parte 1 en Markdown.

    resultados: {corpus: (por_parte, no_vistas)}.
    """
    out = ["# Banco de pruebas, parte 1: corpus nuevos y fugas (6i, tarea 6)", "",
           "Generado por `tests/test_banco_de_pruebas.py` con `ml/banco.py` y `ml/knp.py`. No se versiona (lleva frases "
           "de los corpus). Léxico: `ml/datos/candidatas_lexico.json.gz` (tarea 12, Tanaka + Aozora). "
           f"Semilla {SEMILLA}.", "", "## Recuentos por parte (partición oficial, ADR-15)", ""]
    for corpus, (por_parte, _) in resultados.items():
        out += [tabla_recuentos(corpus, por_parte), ""]
    test = sum(r[0].get("test", Counter())[f"puntos de decisión (≥ {MINIMO})"] for r in resultados.values())
    dev = sum(r[0].get("dev", Counter())[f"puntos de decisión (≥ {MINIMO})"] for r in resultados.values())
    out += [f"Puntos de decisión en texto moderno con los corpus nuevos: **{_n(test)}** en `test` y {_n(dev)} en "
            "`dev` (antes, 567 en los textos de control y la noticia).", "",
            "## Lecturas no vistas en el léxico (las 40 más frecuentes por corpus)", "",
            "Trozo con ≥ 50 ejemplos en el léxico cuya lectura aquí no aparece allí: errores de anotación, "
            "convenciones de JUMAN distintas o lecturas raras de verdad.", ""]
    for corpus, (_, no_vistas) in resultados.items():
        out += [f"**{corpus}:** " + " · ".join(f"{t} {r} ({n})" for (t, r), n in no_vistas.most_common(40)), ""]
    out += ["## Fugas", "", "Frases de los textos de las capas 4 y 5 que están en los corpus (igual tras normalizar, "
            f"o ≥ {int(PARECIDO * 100)} % de trigramas compartidos, sobre la más larga de las dos, si tienen ≥ "
            f"{LARGO_MINIMO} caracteres; las de menos de {LARGO_IGUAL} no se buscan).", ""]
    total = {f: len(fs) for f, fs in vigilados.items()}
    out += ["| Texto | Frases | Con fuga |", "|---|---|---|"]
    con_fuga = Counter(fuente for fuente, _ in {(x[0], x[1]) for x in fugas_halladas})
    for fuente, n in total.items():
        out.append(f"| {fuente} | {n} | {con_fuga[fuente]} |")
    out.append("")
    if fugas_halladas:
        out += ["| Texto | Frase | Corpus | Parte | Origen | Frase del corpus | Tipo |", "|---|---|---|---|---|---|---|"]
        for fuente, f, corpus, parte, origen, frase, tipo, parecido in fugas_halladas[:200]:
            out.append(f"| {fuente} | {f} | {corpus} | {parte} | {origen} | {frase} | {tipo} ({parecido:.2f}) |")
        out.append("")
    out += ["### Entradas de Wikipedia de las páginas pegadas", ""]
    out += [f"- {t}: `{doc}` ({f})" for t, doc, f in entradas] or ["- Ninguna está en el corpus."]
    out.append("")
    return "\n".join(out)


def muestra_md(muestras: dict[str, list[tuple[str, str, str, str, str, str]]]) -> str:
    out = ["# Banco de pruebas, parte 1: muestra de los corpus nuevos", "",
           f"{POR_CORPUS} trozos al azar de cada corpus (semilla {SEMILLA}), para comprobar las convenciones de JUMAN "
           "y si las lecturas son manuales. No se versiona.", ""]
    for corpus, filas in muestras.items():
        out += [f"## {corpus}", "", "| Parte | Frase | Trozo | Lectura | Número delante | Contexto |",
                "|---|---|---|---|---|---|"]
        out += [f"| {p} | {sid} | {t} | {r} | {num} | {ctx} |" for p, sid, t, r, num, ctx in filas]
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- parte 2: partición (se congela)
#
# particion.tsv.gz (tests/datos/banco/, se versiona: solo identificadores) tiene una fila por unidad:
#   corpus  unidad              grupo                parte   pliegue
#   tanaka  tanaka:n            tanaka:n del grupo   train   0..4
#   aozora  autor/obra          autor/obra           dev
#   kwdlc   w201106-…           (el documento)       test
# parte: train, dev, test o excluido (fuga). pliegue: 0..4 en train y dev (validación cruzada por grupos
# de la capa 1), vacío en test y excluido. fugas.tsv (se versiona): las frases de Tanaka y Aozora que
# salen del entrenamiento por fuga (Aozora: solo esa frase; la obra sigue en su parte).

PARTICION = BANCO / "particion.tsv.gz"
FUGAS = BANCO / "fugas.tsv"
LEEME = BANCO / "LEEME.md"
PROPORCION = (("train", 0.6), ("dev", 0.2), ("test", 0.2))
PLIEGUES = 5
CASI_IGUAL = 0.7  # Jaccard de trigramas para juntar dos frases de Tanaka en un grupo
_BANDAS, _FILAS = 8, 4  # MinHash: 32 funciones en 8 bandas de 4 (Jaccard ≥ 0,7 se encuentra casi siempre)
_PRIMO = (1 << 61) - 1
_DIGITOS = re.compile(r"[0-9０-９]+")


def _normal_tanaka(frase: str) -> str:
    return _DIGITOS.sub("#", normal(frase))


def grupos_casi_iguales(frases: dict[str, str]) -> dict[str, str]:
    """{unidad: grupo}: frases iguales tras normalizar (cifras -> #) o con Jaccard de trigramas ≥ CASI_IGUAL.

    Candidatas con MinHash (crc32 de cada trigrama, funciones fijas: el resultado no depende del azar de
    Python) y comprobación exacta del Jaccard; las uniones, con union-find. El grupo es la primera unidad.
    """
    claves = list(frases)
    padre = list(range(len(claves)))

    def raiz(k: int) -> int:
        while padre[k] != k:
            padre[k] = padre[padre[k]]
            k = padre[k]
        return k

    def unir(a: int, b: int) -> None:
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            padre[max(ra, rb)] = min(ra, rb)

    azar = random.Random(SEMILLA)
    coef = [(azar.randrange(1, _PRIMO), azar.randrange(_PRIMO)) for _ in range(_BANDAS * _FILAS)]
    normales: dict[str, int]
    normales, tris, cubos = {}, [], defaultdict(list)
    for k, u in enumerate(claves):
        n = _normal_tanaka(frases[u])
        if n in normales:
            unir(normales[n], k)
        else:
            normales[n] = k
        t = trigramas(n) or {n}
        tris.append(t)
        hs = [zlib.crc32(x.encode("utf-8")) for x in t]
        firma = [min((a * h + b) % _PRIMO for h in hs) for a, b in coef]
        for banda in range(_BANDAS):
            cubos[(banda, *firma[banda * _FILAS:(banda + 1) * _FILAS])].append(k)
    for miembros in cubos.values():
        for x, a in enumerate(miembros):
            for b in miembros[x + 1:x + 51]:  # un cubo enorme (frases muy cortas): basta con los 50 siguientes
                if raiz(a) != raiz(b):
                    ta, tb = tris[a], tris[b]
                    if len(ta & tb) >= CASI_IGUAL * len(ta | tb):
                        unir(a, b)
    return {u: claves[raiz(k)] for k, u in enumerate(claves)}


def repartir(tamanos: dict[str, int], semilla: int = SEMILLA) -> dict[str, tuple[str, str]]:
    """{grupo: (parte, pliegue)}: grupos barajados con semilla y repartidos 60/20/20 por número de frases.

    El pliegue (0..4) reparte los grupos de train y dev para la validación cruzada.
    """
    grupos = sorted(tamanos)
    random.Random(semilla).shuffle(grupos)
    total, acumulado, out = sum(tamanos.values()), 0, {}
    limites, suma = [], 0.0
    for parte, p in PROPORCION:
        suma += p
        limites.append((parte, suma * total))
    k = 0
    for g in grupos:
        parte = next(p for p, lim in limites if acumulado < lim)
        acumulado += tamanos[g]
        pliegue = "" if parte == "test" else str(k % PLIEGUES)
        if parte != "test":
            k += 1
        out[g] = (parte, pliegue)
    return out


def _sha(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()[:16]


def construir_particion(vigilados: dict[str, list[str]], lexico: cand.Lexico, tanaka: Path = cand.TANAKA,
                        aozora: Path = cand.AOZORA, zips: dict[str, Path] | None = None
                        ) -> tuple[list[tuple[str, str, str, str, str]], list[tuple[str, str, str]], dict[str, Any]]:
    """(filas de la partición, fugas de Tanaka y Aozora, informe).

    filas: [(corpus, unidad, grupo, parte, pliegue)], ordenadas.
    """
    zips = zips if zips is not None else knp.ZIPS
    v = Vigilancia(vigilados)
    frases_aozora: Counter[str]
    frases_tanaka, frases_aozora, fugas_frase, docs_fuga = {}, Counter(), [], defaultdict(set)
    ambiguos = cand.ambiguos(lexico, MINIMO)
    puntos: defaultdict[tuple[str, str], Counter[str]]
    puntos = defaultdict(Counter)  # (corpus, unidad) -> puntos de decisión; se suman por parte al final
    lecturas = defaultdict(set)  # (corpus, unidad) -> {(trozo, lectura)} de los trozos ambiguos
    for corpus, origen, frase, trozos in cand.fuentes(tanaka, aozora):
        if v.buscar(frase):
            fugas_frase.append((corpus, origen, frase))
        if corpus == "tanaka":
            frases_tanaka[origen] = frase
        else:
            frases_aozora[origen] += 1
        for _, _, t, r, _ in trozos:
            if t in ambiguos:
                puntos[(corpus, origen)]["p"] += 1
                lecturas[(corpus, origen)].add((t, cand.normalizar(r) or r))
    for corpus, ruta in zips.items():
        if not Path(ruta).exists():
            continue
        for parte, doc, frase in knp.leer_org(corpus, ruta):
            if v.buscar(frase):
                docs_fuga[corpus].add(doc)
        for parte, doc, sid, frase, ts, _ in knp.leer(corpus, ruta):
            for _, _, t, r, _ in ts:
                if t in ambiguos and "/" not in r:
                    puntos[(corpus, doc)]["p"] += 1
                    lecturas[(corpus, doc)].add((t, cand.normalizar(r) or r))
    if "wikipedia" in zips and Path(zips["wikipedia"]).exists():
        docs_fuga["wikipedia"].update(doc for _, doc, _ in entradas_wikipedia(zips["wikipedia"]))
    # Una fuga solo importa en lo que se usa para entrenar o validar: un documento de test se queda.
    for corpus, ruta in zips.items():
        if Path(ruta).exists():
            docs = knp.particion(corpus, ruta)
            docs_fuga[corpus] = {d for d in docs_fuga[corpus] if docs.get(d) != "test"}

    filas = []
    grupo = grupos_casi_iguales(frases_tanaka)
    tamanos = Counter(grupo.values())
    reparto = repartir(tamanos)
    fuga_tanaka = {grupo[o] for c, o, _ in fugas_frase if c == "tanaka"}
    for u in frases_tanaka:
        g = grupo[u]
        parte, pliegue = ("excluido", "") if g in fuga_tanaka else reparto[g]
        filas.append(("tanaka", u, g, parte, pliegue))
    reparto = repartir(dict(frases_aozora))
    filas += [("aozora", o, o, *reparto[o]) for o in frases_aozora]
    for corpus, ruta in zips.items():
        if not Path(ruta).exists():
            continue
        docs = knp.particion(corpus, ruta)
        de_train = sorted(d for d, p in docs.items() if p != "test")
        random.Random(SEMILLA).shuffle(de_train)
        pliegue = {d: str(k % PLIEGUES) for k, d in enumerate(de_train)}  # type: ignore[assignment]  # reusa el nombre
        for d, p in docs.items():
            if d in docs_fuga[corpus]:
                filas.append((corpus, d, d, "excluido", ""))
            else:
                filas.append((corpus, d, d, p, pliegue.get(d, "")))  # type: ignore[attr-defined]  # ídem
    filas.sort()
    fugas_aozora = sorted((c, o, f) for c, o, f in fugas_frase if c == "aozora")
    fugas_tanaka = sorted((c, o, f) for c, o, f in fugas_frase if c == "tanaka")
    return filas, fugas_tanaka + fugas_aozora, _resumen(filas, puntos, lecturas, frases_aozora, tamanos, docs_fuga)


def _resumen(filas: list[tuple[str, str, str, str, str]], puntos: defaultdict[tuple[str, str], Counter[str]],
             lecturas: defaultdict[tuple[str, str], set[tuple[str, str]]], frases_aozora: Counter[str],
             tamanos: Counter[str], docs_fuga: defaultdict[str, set[str]]) -> dict[str, Any]:
    """Recuentos para el LEEME: unidades, frases y puntos de decisión por corpus y parte."""
    r: dict[str, Any] = {"unidades": Counter(), "frases": Counter(), "puntos": Counter(), "cobertura": {}}
    por_parte: defaultdict[str, defaultdict[str, set[str]]]
    por_parte = defaultdict(lambda: defaultdict(set))  # parte -> trozo -> lecturas
    todas = defaultdict(set)
    for corpus, u, g, parte, _ in filas:
        r["unidades"][(corpus, parte)] += 1
        r["frases"][(corpus, parte)] += frases_aozora[u] if corpus == "aozora" else (1 if corpus == "tanaka" else 0)
        r["puntos"][(corpus, parte)] += puntos[(corpus, u)]["p"]
        for t, lec in lecturas[(corpus, u)]:
            por_parte[parte][t].add(lec)
            todas[t].add(lec)
    # Trozos ambiguos con dos o más de sus lecturas en cada parte (lo que se puede medir allí).
    for parte, trozos in por_parte.items():
        r["cobertura"][parte] = sum(len(ls) >= 2 for ls in trozos.values())
    r["cobertura"]["total"] = sum(len(ls) >= 2 for ls in todas.values())
    r["grupos tanaka"] = len(tamanos)
    r["grupos tanaka con más de una frase"] = sum(n > 1 for n in tamanos.values())
    r["frases tanaka en grupos de más de una"] = sum(n for n in tamanos.values() if n > 1)
    r["documentos con fuga"] = {c: sorted(d) for c, d in docs_fuga.items()}
    return r


def guardar_particion(filas: list[tuple[str, str, str, str, str]], fugas_: list[tuple[str, str, str]],
                      ruta: Path = PARTICION, ruta_fugas: Path = FUGAS) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(ruta, "wt", encoding="utf-8", newline="\n") as f:
        f.write("corpus\tunidad\tgrupo\tparte\tpliegue\n")
        f.writelines("\t".join(x) + "\n" for x in filas)
    with open(ruta_fugas, "w", encoding="utf-8", newline="\n") as f:
        f.write("corpus\torigen\tfrase\n")
        f.writelines("\t".join(x) + "\n" for x in fugas_)


def cargar_particion(ruta: Path = PARTICION) -> list[tuple[str, ...]]:
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        f.readline()
        return [tuple(ln.rstrip("\n").split("\t")) for ln in f]


def cargar_fugas(ruta: Path = FUGAS) -> list[tuple[str, ...]]:
    lineas = Path(ruta).read_text(encoding="utf-8").splitlines()[1:]
    return [tuple(ln.split("\t")) for ln in lineas]


def leeme(resumen: dict[str, Any], fugas_: list[tuple[str, str, str]], fuentes: dict[str, Path],
          vigilados: dict[str, list[str]]) -> str:
    corpus_ = ("tanaka", "aozora", "kwdlc", "wikipedia")
    partes = ("train", "dev", "test", "excluido")
    out = ["# Banco de pruebas de la 6i (tarea 6): partición congelada", "",
           f"Congelado el {date.today().isoformat()} con `python -m ml.banco` (semilla {SEMILLA}). **No se rehace**: "
           "`tests/test_banco_de_pruebas.py` comprueba que, con los mismos datos, sale exactamente lo mismo. Plan de la 6i, "
           "§5.1; ADR-15.", "", "## Archivos", "",
           "| Archivo | Qué es | ¿Git? |", "|---|---|---|",
           "| `particion.tsv.gz` | Una fila por unidad (frase de Tanaka, obra de Aozora, documento de KWDLC y "
           "Wikipedia): `corpus, unidad, grupo, parte, pliegue`. Solo identificadores, sin texto | sí |",
           "| `fugas.tsv` | Frases de Tanaka y Aozora iguales o casi iguales a una de los textos de las capas 4 y 5 | sí |",
           "| `LEEME.md` | Este archivo | sí |",
           "| `informe_*.md`, `resultados_*` | Informes y resultados de las pruebas (llevan frases de los corpus) | no |",
           "", "## De dónde sale", ""]
    out += [f"- `{r.name}`: sha256 {_sha(r)}…" for r in fuentes.values() if Path(r).exists()]
    out += [f"- Textos vigilados (no pueden entrar en el entrenamiento): {', '.join(vigilados)}.", "",
            "## Reglas", "",
            "- **Partes:** `train` (entrenar), `dev` (validar: elegir modelo, mínimo de ejemplos, hiperparámetros y "
            "umbral; capa 1), `test` (capa 2; en KWDLC y Wikipedia, también la medida aparte de la capa 3) y "
            "`excluido` (fuga: no se usa).",
            f"- **Tanaka:** 60/20/20 por grupos. Un grupo junta las frases iguales tras quitar signos y cambiar las "
            f"cifras por # y las que comparten ≥ {CASI_IGUAL:.0%} de sus trigramas (Jaccard; MinHash con "
            f"{_BANDAS * _FILAS} funciones y comprobación exacta). Si una frase del grupo tiene fuga, todo el grupo "
            "queda excluido.",
            "- **Aozora:** 60/20/20 por obras enteras (barajadas con la semilla y repartidas por número de frases). Una "
            "frase con fuga se salta al entrenar (`fugas.tsv`); su obra sigue en su parte.",
            "- **KWDLC y Wikipedia:** su partición oficial por documento (KWDLC: `id/split_for_pas/train.id`, "
            "`dev.id` e `id/test.id`; Wikipedia: `id/train.id`, `dev.id` y `test.id`). Un documento con fuga, o la "
            "entrada de Wikipedia de una página pegada, queda excluido.",
            f"- **Pliegues:** 0..{PLIEGUES - 1}, por grupo, obra o documento, solo en `train` y `dev`: la validación "
            "cruzada de la capa 1 para las palabras con pocos ejemplos.",
            f"- **Fuga:** frase igual tras normalizar (≥ {LARGO_IGUAL} caracteres) o ≥ {PARECIDO:.0%} de trigramas "
            f"compartidos sobre la más larga (≥ {LARGO_MINIMO} caracteres).", "",
            "## Recuentos", "",
            "| Corpus | " + " | ".join(f"{p}: unidades" for p in partes) + " | frases (train/dev/test) | "
            f"puntos de decisión ≥ {MINIMO} (train/dev/test) |",
            "|---|" + "---|" * (len(partes) + 2)]
    for c in corpus_:
        u = [_n(resumen["unidades"][(c, p)]) for p in partes]
        fr = "/".join(_n(resumen["frases"][(c, p)]) for p in partes[:3]) if c in ("tanaka", "aozora") else "—"
        pt = "/".join(_n(resumen["puntos"][(c, p)]) for p in partes[:3])
        out.append(f"| {c} | " + " | ".join(u) + f" | {fr} | {pt} |")
    cob = resumen["cobertura"]
    out += ["", f"- Grupos de Tanaka: {_n(resumen['grupos tanaka'])}; con más de una frase: "
            f"{_n(resumen['grupos tanaka con más de una frase'])} ({_n(resumen['frases tanaka en grupos de más de una'])}"
            " frases).",
            f"- Trozos ambiguos (≥ {MINIMO} por lectura en el léxico) con dos o más lecturas vistas: total "
            f"{_n(cob.get('total', 0))}; en train {_n(cob.get('train', 0))}, dev {_n(cob.get('dev', 0))} y test "
            f"{_n(cob.get('test', 0))}.",
            f"- Fugas en Tanaka y Aozora: {len(fugas_)} frases (`fugas.tsv`). Documentos excluidos: "
            + "; ".join(f"{c}: {', '.join(d) or 'ninguno'}" for c, d in resumen["documentos con fuga"].items()) + ".", ""]
    return "\n".join(out)


def main() -> None:
    """Congela la partición: escribe particion.tsv.gz, fugas.tsv y LEEME.md en tests/datos/banco/."""
    lexico = cand.cargar_lexico(cand.LEXICO)
    vigilados = textos_vigilados()
    filas, fugas_, resumen = construir_particion(vigilados, lexico)
    guardar_particion(filas, fugas_)
    fuentes = {"tanaka": cand.TANAKA, "aozora": cand.AOZORA, **knp.ZIPS, "lexico": cand.LEXICO}
    LEEME.write_text(leeme(resumen, fugas_, fuentes, vigilados), encoding="utf-8")
    print(f"Escritos {PARTICION}, {FUGAS} y {LEEME}")


if __name__ == "__main__":
    main()
