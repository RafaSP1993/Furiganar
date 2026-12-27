"""Five-layer benchmark."""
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

from furiganar.html_utils import HtmlElement, is_element, parse_document, tag_name
from ml import candidates as cand
from ml import knp

ML = Path(__file__).resolve().parent
ROOT = ML.parent

TESTS = ML / "tests" / "datos"
BANCO = TESTS / "banco"
SEED = 0
MINIMUM = 10
PER_CORPUS = 300
SIMILARITY = 0.8
EQUAL_LENGTH = 6
MIN_LEAK_LENGTH = 10
WEB_TITLES = ("インドネシア語", "ポルトガル", "同君連合")

Leak: TypeAlias = tuple[str, str, str, str, str, str, str, float]


class _Paragraphs:
    """Paragraphs of the <div id="editor"> (without the <rt> readings): one paragraph per </div>, like the app's editor parser. <br> yields a line break (also inside <rt>)."""

    def __init__(self) -> None:
        self.paragraphs: list[str] = []
        self._current: list[str] = []

    def close(self) -> None:
        text = "".join(self._current).strip()
        if text:
            self.paragraphs.append(text)
        self._current = []

    def walk(self, el: HtmlElement, in_rt: bool = False) -> None:
        if not is_element(el):
            return
        tag = tag_name(el)
        if tag == "br":
            self._current.append("\n")
        in_rt = in_rt or tag == "rt"
        if el.text and not in_rt:
            self._current.append(el.text)
        for child in el:
            self.walk(child, in_rt)
            if child.tail and not in_rt:
                self._current.append(child.tail)
        if tag == "div":
            self.close()


def paragraphs_from_html(path: Path) -> list[str]:
    """Return the text paragraphs of a document saved with Furiganar (the pasted web pages)."""
    doc = parse_document(Path(path).read_text(encoding="utf-8"))
    editor = doc.get_element_by_id("editor", None)
    if editor is None:
        return []
    reader = _Paragraphs()
    reader.walk(editor)
    return reader.paragraphs


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[。！？!?])|\n", text) if part.strip()]


def watched_texts(data: Path = TESTS) -> dict[str, list[str]]:
    """Return {source: [sentences]} for the texts that must never enter training (layers 4 and 5)."""
    out = {}
    for name in ("textos_control_propios.md", "textos_control_prensa.md", "texto_auditoria_noticia.md"):
        path = data / name
        if path.exists():
            texts = cand.read_texts(path)
            out[name] = [sentence for paragraphs in texts.values() for paragraph in paragraphs
                         for sentence in split_sentences(paragraph.text)]
    path = data / "lecturas_contexto.tsv"
    if path.exists():
        out[path.name] = [line.split("\t")[0] for line in path.read_text(encoding="utf-8").splitlines()
                          if line and not line.startswith("#")]
    for path in sorted(data.glob("pegado_web_*.html")):
        out[path.name] = [sentence for paragraph in paragraphs_from_html(path)
                          for sentence in split_sentences(paragraph)]
    return out


_PUNCTUATION = re.compile(r"[\s、。，．・「」『』（）()［］\[\]【】〈〉《》！？!?…‥：:；;,.\"'“”‘’〜~ー－-]")


def normal(sentence: str) -> str:
    """Return the sentence normalized for comparison: NFKC, without spaces or punctuation."""
    return _PUNCTUATION.sub("", unicodedata.normalize("NFKC", sentence))


def trigrams(s: str) -> set[str]:
    return {s[k:k + 3] for k in range(len(s) - 2)}


class Watch:
    """Find the watched sentences in a corpus's sentences: identical after normalization or nearly identical."""

    def __init__(self, watched: dict[str, list[str]]):
        self.sentences: list[tuple[str, str, str, set[str]]] = []
        self.exact_matches = defaultdict(list)
        self.trigram_index = defaultdict(list)
        for source, sentences in watched.items():
            for sentence in sentences:
                normalized = normal(sentence)
                if len(normalized) < EQUAL_LENGTH:
                    continue
                index = len(self.sentences)
                sentence_trigrams = trigrams(normalized)
                self.sentences.append((source, sentence, normalized, sentence_trigrams))
                self.exact_matches[normalized].append(index)
                if len(normalized) >= MIN_LEAK_LENGTH:
                    for trigram in sentence_trigrams:
                        self.trigram_index[trigram].append(index)

    def search(self, sentence: str) -> list[tuple[int, str, float]]:
        """Return [(watched sentence index, "igual" or "casi igual", similarity)]."""
        normalized = normal(sentence)
        out = [(index, "igual", 1.0) for index in self.exact_matches.get(normalized, ())]
        if len(normalized) < MIN_LEAK_LENGTH:
            return out
        sentence_trigrams = trigrams(normalized)
        shared_counts: Counter[int] = Counter()
        for trigram in sentence_trigrams:
            for index in self.trigram_index.get(trigram, ()):
                shared_counts[index] += 1
        exact = {index for index, _, _ in out}
        for index, shared in shared_counts.items():
            similarity = shared / max(len(self.sentences[index][3]), len(sentence_trigrams))
            if index not in exact and similarity >= SIMILARITY:
                out.append((index, "casi igual", similarity))
        return out


def corpus_sentences(tanaka: Path = cand.TANAKA, aozora: Path = cand.AOZORA,
                     zips: dict[str, Path] | None = None) -> Iterator[tuple[str, str, str, str]]:
    """Yield (corpus, part, origin, sentence) for the four corpora (missing ones are skipped)."""
    for corpus, origin, sentence, _ in cand.sources(tanaka, aozora):
        yield corpus, "", origin, sentence
    for corpus, path in (zips if zips is not None else knp.ZIPS).items():
        if Path(path).exists():
            for part, doc, sentence in knp.read_org(corpus, path):
                yield corpus, part or "", doc, sentence


def leaks(watched: dict[str, list[str]], sentences: Iterable[tuple[str, str, str, str]]) -> list[Leak]:
    """Return [(source, watched sentence, corpus, part, origin, corpus sentence, kind, similarity)]."""
    watcher = Watch(watched)
    out = []
    for corpus, part, origin, sentence in sentences:
        for index, kind, similarity in watcher.search(sentence):
            source, watched_sentence, _, _ = watcher.sentences[index]
            out.append((source, watched_sentence, corpus, part, origin, sentence, kind, similarity))
    return out


def wikipedia_entries(path: Path | None = None,
                      titles: tuple[str, ...] = WEB_TITLES) -> list[tuple[str, str, str]]:
    """Return (title, document, first sentence) for Wikipedia entries starting with one of the titles."""
    path = path or knp.ZIPS["wikipedia"]
    firsts: dict[str, tuple[str | None, str]] = {}
    for part, doc, sentence in knp.read_org("wikipedia", path):
        firsts.setdefault(doc, (part, sentence))
    return [(title, doc, f"{part}: {sentence}") for doc, (part, sentence) in firsts.items()
            for title in titles if normal(sentence).startswith(normal(title))]


def counts(corpus: str, lexicon: cand.Lexicon, path: Path | None = None
           ) -> tuple[dict[str, Counter[str]], Counter[tuple[str, str]]]:
    """Return {part: Counter} and Counter of (chunk, reading) pairs unseen in the lexicon."""
    ambiguous = cand.ambiguous(lexicon, MINIMUM)
    by_part: defaultdict[str, Counter[str]]
    unseen: Counter[tuple[str, str]]
    by_part, unseen, docs = defaultdict(Counter), Counter(), defaultdict(set)
    for part, doc, sid, sentence, chunks, bad in knp.read(corpus, path):
        counter = by_part[part]
        docs[part].add(doc)
        counter["frases"] += 1
        counter["morfemas con kanji sin alinear"] += bad
        for start, end, chunk, reading, number in chunks:
            counter["trozos de kanji"] += 1
            readings = [cand.normalize(x) or x for x in reading.split("/")]
            if len(readings) > 1:
                counter["con dos lecturas válidas"] += 1
            if number:
                counter["con un número delante"] += 1
            if chunk in ambiguous:
                counter[f"puntos de decisión (≥ {MINIMUM})"] += 1
            entry = lexicon.get(chunk)
            if entry and sum(map(sum, entry.values())) >= 50:
                counter["trozos frecuentes (≥ 50 en el léxico)"] += 1
                if not any(x in entry for x in readings):
                    counter["  …con una lectura no vista en el léxico"] += 1
                    unseen[(chunk, reading)] += 1
    for part, part_docs in docs.items():
        by_part[part]["documentos"] = len(part_docs)
    return dict(by_part), unseen


def sample(corpus: str, n: int = PER_CORPUS, path: Path | None = None,
           seed: int = SEED) -> list[tuple[str, str, str, str, str, str]]:
    """Return n random chunks (reservoir sampling, fixed seed): (part, sid, chunk, reading, number, context)."""
    reservoir: list[tuple[str, str, str, str, str, str]]
    rng, reservoir, seen = random.Random(seed), [], 0
    for part, doc, sid, sentence, chunks, _ in knp.read(corpus, path):
        for start, end, chunk, reading, number in chunks:
            case = (part, sid, chunk, reading, number, cand.context(sentence, start, end, reading, 20))
            seen += 1
            if len(reservoir) < n:
                reservoir.append(case)
            else:
                index = rng.randrange(seen)
                if index < n:
                    reservoir[index] = case
    return sorted(reservoir)


ORDER = ("documentos", "frases", "trozos de kanji", f"puntos de decisión (≥ {MINIMUM})", "con dos lecturas válidas",
         "con un número delante", "trozos frecuentes (≥ 50 en el léxico)", "  …con una lectura no vista en el léxico",
         "morfemas con kanji sin alinear")


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def counts_table(corpus: str, by_part: dict[str, Counter[str]]) -> str:
    parts = [part for part in ("train", "dev", "test") if part in by_part]
    rows = [f"| {corpus} | " + " | ".join(parts) + " | total |", "|---|" + "---|" * (len(parts) + 1)]
    for key in ORDER:
        values = [by_part[part][key] for part in parts]
        rows.append(f"| {key.strip()} | " + " | ".join(_n(value) for value in values) + f" | {_n(sum(values))} |")
    return "\n".join(rows)


def corpus_report(lexicon: cand.Lexicon,
                  results: dict[str, tuple[dict[str, Counter[str]], Counter[tuple[str, str]]]],
                  found_leaks: list[Leak], entries: list[tuple[str, str, str]],
                  watched: dict[str, list[str]]) -> str:
    """Return the corpus report in Markdown."""
    out = ["# Banco de pruebas: corpus nuevos y leaks", "",
           "Generado por `ml/tests/test_benchmark.py` con `ml/benchmark.py` y `ml/knp.py`. No se versiona (lleva frases "
           "de los corpus). Léxico: `ml/datos/candidatas_lexico.json.gz` (Tanaka + Aozora). "
           f"Semilla {SEED}.", "", "## Recuentos por parte", ""]
    for corpus, (by_part, _) in results.items():
        out += [counts_table(corpus, by_part), ""]
    test = sum(result[0].get("test", Counter())[f"puntos de decisión (≥ {MINIMUM})"] for result in results.values())
    dev = sum(result[0].get("dev", Counter())[f"puntos de decisión (≥ {MINIMUM})"] for result in results.values())
    out += [f"Puntos de decisión en texto moderno con los corpus nuevos: **{_n(test)}** en `test` y {_n(dev)} en "
            "`dev` (frente a 567 en los textos de control y la noticia).", "",
            "## Lecturas no vistas en el léxico (las 40 más frecuentes por corpus)", "",
            "Chunk con ≥ 50 ejemplos en el léxico cuya lectura aquí no aparece allí: errores de anotación, "
            "convenciones de JUMAN distintas o lecturas raras de verdad.", ""]
    for corpus, (_, unseen) in results.items():
        out += [f"**{corpus}:** " + " · ".join(f"{t} {r} ({n})" for (t, r), n in unseen.most_common(40)), ""]
    out += ["## Fugas", "", "Frases de los textos de las capas 4 y 5 que están en los corpus (igual tras normalizar, "
            f"o ≥ {int(SIMILARITY * 100)} % de trigrams compartidos, sobre la más larga de las dos, si tienen ≥ "
            f"{MIN_LEAK_LENGTH} caracteres; las de menos de {EQUAL_LENGTH} no se buscan).", ""]
    total = {source: len(sentences) for source, sentences in watched.items()}
    out += ["| Texto | Frases | Con fuga |", "|---|---|---|"]
    with_leak = Counter(source for source, _ in {(leak[0], leak[1]) for leak in found_leaks})
    for source, count in total.items():
        out.append(f"| {source} | {count} | {with_leak[source]} |")
    out.append("")
    if found_leaks:
        out += ["| Texto | Frase | Corpus | Parte | Origen | Frase del corpus | Tipo |", "|---|---|---|---|---|---|---|"]
        for source, sentence, corpus, part, origin, corpus_sentence, kind, similarity in found_leaks[:200]:
            out.append(f"| {source} | {sentence} | {corpus} | {part} | {origin} | {corpus_sentence} | "
                       f"{kind} ({similarity:.2f}) |")
        out.append("")
    out += ["### Entradas de Wikipedia de las páginas pegadas", ""]
    out += [f"- {title}: `{doc}` ({first})" for title, doc, first in entries] or ["- Ninguna está en el corpus."]
    out.append("")
    return "\n".join(out)


def sample_md(samples: dict[str, list[tuple[str, str, str, str, str, str]]]) -> str:
    out = ["# Banco de pruebas: muestra de los corpus nuevos", "",
           f"{PER_CORPUS} trozos al azar de cada corpus (semilla {SEED}), para comprobar las convenciones de JUMAN "
           "y si las lecturas son manuales. No se versiona.", ""]
    for corpus, rows in samples.items():
        out += [f"## {corpus}", "", "| Parte | Frase | Chunk | Lectura | Número delante | Contexto |",
                "|---|---|---|---|---|---|"]
        out += [f"| {part} | {sid} | {chunk} | {reading} | {number} | {context_features} |"
                for part, sid, chunk, reading, number, context_features in rows]
        out.append("")
    return "\n".join(out)


PARTICION = BANCO / "particion.tsv.gz"
FUGAS = BANCO / "leaks.tsv"
README_FILE = BANCO / "LEEME.md"
PROPORTIONS = (("train", 0.6), ("dev", 0.2), ("test", 0.2))
FOLDS = 5
NEAR_DUPLICATE_THRESHOLD = 0.7
_BANDS, _ROWS = 8, 4
_PRIME = (1 << 61) - 1
_DIGITS = re.compile(r"[0-9０-９]+")


def _normalized_tanaka(sentence: str) -> str:
    return _DIGITS.sub("#", normal(sentence))


def near_duplicate_groups(sentences: dict[str, str]) -> dict[str, str]:
    """Return {unit: group} for equal-after-normalization or near-duplicate sentences."""
    keys = list(sentences)
    parent = list(range(len(keys)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        root_a, root_b = root(a), root(b)
        if root_a != root_b:
            parent[max(root_a, root_b)] = min(root_a, root_b)

    rng = random.Random(SEED)
    coefficients = [(rng.randrange(1, _PRIME), rng.randrange(_PRIME)) for _ in range(_BANDS * _ROWS)]
    normalized_index: dict[str, int]
    normalized_index, trigram_sets, buckets = {}, [], defaultdict(list)
    for index, unit in enumerate(keys):
        normalized = _normalized_tanaka(sentences[unit])
        if normalized in normalized_index:
            union(normalized_index[normalized], index)
        else:
            normalized_index[normalized] = index
        unit_trigrams = trigrams(normalized) or {normalized}
        trigram_sets.append(unit_trigrams)
        hashes = [zlib.crc32(x.encode("utf-8")) for x in unit_trigrams]
        signature = [min((a * h + b) % _PRIME for h in hashes) for a, b in coefficients]
        for band in range(_BANDS):
            buckets[(band, *signature[band * _ROWS:(band + 1) * _ROWS])].append(index)
    for members in buckets.values():
        for position, first in enumerate(members):
            for second in members[position + 1:position + 51]:
                if root(first) != root(second):
                    first_trigrams, second_trigrams = trigram_sets[first], trigram_sets[second]
                    if len(first_trigrams & second_trigrams) >= (
                            NEAR_DUPLICATE_THRESHOLD * len(first_trigrams | second_trigrams)):
                        union(first, second)
    return {unit: keys[root(index)] for index, unit in enumerate(keys)}


def split_groups(sizes: dict[str, int], seed: int = SEED) -> dict[str, tuple[str, str]]:
    """Return {group: (part, fold)}: groups shuffled with the seed and split 60/20/20 by sentence count."""
    groups = sorted(sizes)
    random.Random(seed).shuffle(groups)
    total, cumulative, out = sum(sizes.values()), 0, {}
    limits, share = [], 0.0
    for part, proportion in PROPORTIONS:
        share += proportion
        limits.append((part, share * total))
    index = 0
    for group in groups:
        part = next(part for part, limit in limits if cumulative < limit)
        cumulative += sizes[group]
        fold = "" if part == "test" else str(index % FOLDS)
        if part != "test":
            index += 1
        out[group] = (part, fold)
    return out


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()[:16]


def build_partition(watched: dict[str, list[str]], lexicon: cand.Lexicon, tanaka: Path = cand.TANAKA,
                    aozora: Path = cand.AOZORA, zips: dict[str, Path] | None = None
                    ) -> tuple[list[tuple[str, str, str, str, str]], list[tuple[str, str, str]], dict[str, Any]]:
    """Return (partition rows, Tanaka and Aozora leaks, report)."""
    zips = zips if zips is not None else knp.ZIPS
    watcher = Watch(watched)
    aozora_sentences: Counter[str]
    tanaka_sentences, aozora_sentences, leak_sentences, leak_docs = {}, Counter(), [], defaultdict(set)
    ambiguous = cand.ambiguous(lexicon, MINIMUM)
    decision_points: defaultdict[tuple[str, str], Counter[str]]
    decision_points = defaultdict(Counter)
    readings = defaultdict(set)
    for corpus, origin, sentence, chunks in cand.sources(tanaka, aozora):
        if watcher.search(sentence):
            leak_sentences.append((corpus, origin, sentence))
        if corpus == "tanaka":
            tanaka_sentences[origin] = sentence
        else:
            aozora_sentences[origin] += 1
        for _, _, chunk, reading, _ in chunks:
            if chunk in ambiguous:
                decision_points[(corpus, origin)]["p"] += 1
                readings[(corpus, origin)].add((chunk, cand.normalize(reading) or reading))
    for corpus, path in zips.items():
        if not Path(path).exists():
            continue
        for part, doc, sentence in knp.read_org(corpus, path):
            if watcher.search(sentence):
                leak_docs[corpus].add(doc)
        for part, doc, sid, sentence, chunks, _ in knp.read(corpus, path):
            for _, _, chunk, reading, _ in chunks:
                if chunk in ambiguous and "/" not in reading:
                    decision_points[(corpus, doc)]["p"] += 1
                    readings[(corpus, doc)].add((chunk, cand.normalize(reading) or reading))
    if "wikipedia" in zips and Path(zips["wikipedia"]).exists():
        leak_docs["wikipedia"].update(doc for _, doc, _ in wikipedia_entries(zips["wikipedia"]))
    for corpus, path in zips.items():
        if Path(path).exists():
            docs = knp.partition(corpus, path)
            leak_docs[corpus] = {doc for doc in leak_docs[corpus] if docs.get(doc) != "test"}

    rows = []
    group = near_duplicate_groups(tanaka_sentences)
    sizes = Counter(group.values())
    assignment = split_groups(sizes)
    tanaka_leaks = {group[unit] for corpus, unit, _ in leak_sentences if corpus == "tanaka"}
    for unit in tanaka_sentences:
        unit_group = group[unit]
        part, fold = ("excluido", "") if unit_group in tanaka_leaks else assignment[unit_group]
        rows.append(("tanaka", unit, unit_group, part, fold))
    assignment = split_groups(dict(aozora_sentences))
    rows += [("aozora", unit, unit, *assignment[unit]) for unit in aozora_sentences]
    for corpus, path in zips.items():
        if not Path(path).exists():
            continue
        docs = knp.partition(corpus, path)
        train_docs = sorted(doc for doc, part in docs.items() if part != "test")
        random.Random(SEED).shuffle(train_docs)
        fold = {doc: str(index % FOLDS) for index, doc in enumerate(train_docs)}  # type: ignore[assignment]
        for doc, part in docs.items():
            if doc in leak_docs[corpus]:
                rows.append((corpus, doc, doc, "excluido", ""))
            else:
                rows.append((corpus, doc, doc, part, fold.get(doc, "")))  # type: ignore[attr-defined]
    rows.sort()
    aozora_leaks = sorted((corpus, origin, sentence) for corpus, origin, sentence in leak_sentences
                          if corpus == "aozora")
    tanaka_leak_rows = sorted((corpus, origin, sentence) for corpus, origin, sentence in leak_sentences
                              if corpus == "tanaka")
    return rows, tanaka_leak_rows + aozora_leaks, _summary(
        rows, decision_points, readings, aozora_sentences, sizes, leak_docs)


def _summary(rows: list[tuple[str, str, str, str, str]], decision_points: defaultdict[tuple[str, str], Counter[str]],
             readings: defaultdict[tuple[str, str], set[tuple[str, str]]], aozora_sentences: Counter[str],
             sizes: Counter[str], leak_docs: defaultdict[str, set[str]]) -> dict[str, Any]:
    """Return counts for the README: units, sentences and decision points per corpus and part."""
    summary: dict[str, Any] = {"unidades": Counter(), "frases": Counter(), "puntos": Counter(), "cobertura": {}}
    by_part: defaultdict[str, defaultdict[str, set[str]]]
    by_part = defaultdict(lambda: defaultdict(set))
    all_readings = defaultdict(set)
    for corpus, unit, _, part, _ in rows:
        summary["unidades"][(corpus, part)] += 1
        summary["frases"][(corpus, part)] += (aozora_sentences[unit] if corpus == "aozora"
                                              else (1 if corpus == "tanaka" else 0))
        summary["puntos"][(corpus, part)] += decision_points[(corpus, unit)]["p"]
        for chunk, reading in readings[(corpus, unit)]:
            by_part[part][chunk].add(reading)
            all_readings[chunk].add(reading)
    for part, chunks in by_part.items():
        summary["cobertura"][part] = sum(len(chunk_readings) >= 2 for chunk_readings in chunks.values())
    summary["cobertura"]["total"] = sum(len(chunk_readings) >= 2 for chunk_readings in all_readings.values())
    summary["grupos tanaka"] = len(sizes)
    summary["grupos tanaka con más de una frase"] = sum(count > 1 for count in sizes.values())
    summary["frases tanaka en grupos de más de una"] = sum(count for count in sizes.values() if count > 1)
    summary["documentos con fuga"] = {corpus: sorted(docs) for corpus, docs in leak_docs.items()}
    return summary


def save_partition(rows: list[tuple[str, str, str, str, str]], leaks: list[tuple[str, str, str]],
                   path: Path = PARTICION, leaks_path: Path = FUGAS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as file:
        file.write("corpus\tunidad\tgrupo\tparte\tpliegue\n")
        file.writelines("\t".join(row) + "\n" for row in rows)
    with open(leaks_path, "w", encoding="utf-8", newline="\n") as file:
        file.write("corpus\torigen\tfrase\n")
        file.writelines("\t".join(leak) + "\n" for leak in leaks)


def load_partition(path: Path = PARTICION) -> list[tuple[str, ...]]:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        file.readline()
        return [tuple(line.rstrip("\n").split("\t")) for line in file]


def load_leaks(path: Path = FUGAS) -> list[tuple[str, ...]]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()[1:]
    return [tuple(line.split("\t")) for line in lines]


def readme(summary: dict[str, Any], leaks: list[tuple[str, str, str]], sources: dict[str, Path],
           watched: dict[str, list[str]]) -> str:
    corpora = ("tanaka", "aozora", "kwdlc", "wikipedia")
    parts = ("train", "dev", "test", "excluido")
    out = ["# Banco de pruebas: partición congelada", "",
           f"Congelado el {date.today().isoformat()} con `python -m ml.benchmark` (semilla {SEED}). **No se rehace**: "
           "`ml/tests/test_benchmark.py` comprueba que, con los mismos datos, sale exactamente lo mismo.", "",
           "## Archivos", "",
           "| Archivo | Qué es | ¿Git? |", "|---|---|---|",
           "| `particion.tsv.gz` | Una fila por unidad (frase de Tanaka, obra de Aozora, documento de KWDLC y "
           "Wikipedia): `corpus, unidad, grupo, parte, pliegue`. Solo identificadores, sin texto | sí |",
           "| `leaks.tsv` | Frases de Tanaka y Aozora iguales o casi iguales a una de los textos de las capas 4 y 5 | sí |",
           "| `LEEME.md` | Este archivo | sí |",
           "| `informe_*.md`, `resultados_*` | Informes y resultados de las pruebas (llevan frases de los corpus) | no |",
           "", "## De dónde sale", ""]
    out += [f"- `{path.name}`: sha256 {_sha(path)}…" for path in sources.values() if Path(path).exists()]
    out += [f"- Textos vigilados (no pueden entrar en el entrenamiento): {', '.join(watched)}.", "",
            "## Reglas", "",
            "- **Partes:** `train` (train), `dev` (validar: elegir modelo, mínimo de ejemplos, hiperparámetros y "
            "umbral; capa 1), `test` (capa 2; en KWDLC y Wikipedia, también la medida aparte de la capa 3) y "
            "`excluido` (fuga: no se usa).",
            f"- **Tanaka:** 60/20/20 por grupos. Un grupo junta las frases iguales tras quitar signos y cambiar las "
            f"cifras por # y las que comparten ≥ {NEAR_DUPLICATE_THRESHOLD:.0%} de sus trigrams (Jaccard; MinHash con "
            f"{_BANDS * _ROWS} funciones y comprobación exacta). Si una frase del grupo tiene fuga, todo el grupo "
            "queda excluido.",
            "- **Aozora:** 60/20/20 por obras enteras (barajadas con la semilla y repartidas por número de frases). Una "
            "frase con fuga se salta al train (`leaks.tsv`); su obra sigue en su parte.",
            "- **KWDLC y Wikipedia:** su partición oficial por documento (KWDLC: `id/split_for_pas/train.id`, "
            "`dev.id` e `id/test.id`; Wikipedia: `id/train.id`, `dev.id` y `test.id`). Un documento con fuga, o la "
            "entrada de Wikipedia de una página pegada, queda excluido.",
            f"- **Pliegues:** 0..{FOLDS - 1}, por grupo, obra o documento, solo en `train` y `dev`: la validación "
            "cruzada de la capa 1 para las palabras con pocos ejemplos.",
            f"- **Fuga:** frase igual tras normalizar (≥ {EQUAL_LENGTH} caracteres) o ≥ {SIMILARITY:.0%} de trigrams "
            f"compartidos sobre la más larga (≥ {MIN_LEAK_LENGTH} caracteres).", "",
            "## Recuentos", "",
            "| Corpus | " + " | ".join(f"{p}: unidades" for p in parts) + " | frases (train/dev/test) | "
            f"puntos de decisión ≥ {MINIMUM} (train/dev/test) |",
            "|---|" + "---|" * (len(parts) + 2)]
    for corpus in corpora:
        units = [_n(summary["unidades"][(corpus, part)]) for part in parts]
        sentences = ("/".join(_n(summary["frases"][(corpus, part)]) for part in parts[:3])
                     if corpus in ("tanaka", "aozora") else "—")
        points = "/".join(_n(summary["puntos"][(corpus, part)]) for part in parts[:3])
        out.append(f"| {corpus} | " + " | ".join(units) + f" | {sentences} | {points} |")
    coverage = summary["cobertura"]
    out += ["", f"- Grupos de Tanaka: {_n(summary['grupos tanaka'])}; con más de una frase: "
            f"{_n(summary['grupos tanaka con más de una frase'])} ({_n(summary['frases tanaka en grupos de más de una'])}"
            " frases).",
            f"- Chunks ambiguos (≥ {MINIMUM} por lectura en el léxico) con dos o más lecturas vistas: total "
            f"{_n(coverage.get('total', 0))}; en train {_n(coverage.get('train', 0))}, dev {_n(coverage.get('dev', 0))} y test "
            f"{_n(coverage.get('test', 0))}.",
            f"- Fugas en Tanaka y Aozora: {len(leaks)} frases (`leaks.tsv`). Documentos excluidos: "
            + "; ".join(f"{corpus}: {', '.join(docs) or 'ninguno'}"
                        for corpus, docs in summary["documentos con fuga"].items()) + ".", ""]
    return "\n".join(out)


def main() -> None:
    """Freeze the partition: write particion.tsv.gz, leaks.tsv and LEEME.md under ml/tests/datos/banco/."""
    lexicon = cand.load_lexicon(cand.LEXICON_PATH)
    watched = watched_texts()
    rows, found_leaks, summary = build_partition(watched, lexicon)
    save_partition(rows, found_leaks)
    sources = {"tanaka": cand.TANAKA, "aozora": cand.AOZORA, **knp.ZIPS, "lexico": cand.LEXICON_PATH}
    README_FILE.write_text(readme(summary, found_leaks, sources, watched), encoding="utf-8")
    print(f"Escritos {PARTICION}, {FUGAS} y {README_FILE}")


if __name__ == "__main__":
    main()
