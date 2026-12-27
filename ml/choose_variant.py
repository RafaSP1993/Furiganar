"""Train the variants of the reading model and measure them on the dev part of KWDLC and Wikipedia."""

import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import NamedTuple

from furiganar.model import ReadingModel
from ml import benchmark, clean_dataset, knp
from ml import candidate_model as cm
from ml import clean_corpora as corpora
from ml.clean import Cleaner, Counts, Spelling, raw_counts
from ml.clean_corpora import Sentence

REPORT = benchmark.BANCO / "informe_limpio.md"
SMALL = ("tanaka", "tatoeba", "ita", "rohan", "propias")
# From the simplest one to the most complex: a tie goes to the first.
VARIANTS = {
    "V1": SMALL,
    "V2": (*SMALL, "aozora"),
    "V3": (*SMALL, "ndl"),
    "V4": (*SMALL, "aozora", "ndl"),
    "B": ("tanaka_pd", "aozora", "ita", "rohan", "propias"),
}
AOZORA_CAP = 50
NDL_CAPS = (20, 50, 100)
MINIMUMS = (10, 20, 50, 100, 200)
TIE = 0.05


class Case(NamedTuple):
    """A point of the dev sentences where the app asks the model, with its valid readings."""

    corpus: str
    sentence: str
    start: int
    chunk: str
    expected: frozenset[str]
    mecab: str
    context: tuple[str, ...]


class Score(NamedTuple):
    """The points where the model fixes MeCab and where it breaks a good reading."""

    fixed: int
    broken: int

    @property
    def net(self) -> int:
        return self.fixed - self.broken


def usual_spelling() -> Spelling:
    return Spelling(raw_counts(sentence for read in (corpora.read_tanaka, corpora.read_tatoeba) for sentence in read()))


def dev_cases(spelling: Spelling) -> list[Case]:
    """Return the points of the dev sentences of KWDLC and Wikipedia, cleaned like the training corpora."""
    cleaner = Cleaner(spelling)
    out = []
    for corpus in knp.ZIPS:
        for _, document, _, text, chunks, _ in knp.read(corpus, splits=("dev",)):
            expected: defaultdict[int, set[str]] = defaultdict(set)
            points = {}
            for start, end, _, readings, _ in chunks:
                for reading in readings.split("/"):
                    for example in cleaner.clean(Sentence(corpus, document, text, [(start, end, reading)])):
                        expected[example.start].add(example.reading)
                        points[example.start] = example
            out += [Case(corpus, text, start, point.chunk, frozenset(expected[start]), point.mecab, point.context)
                    for start, point in sorted(points.items())]
    return out


def examples(sources: Iterable[str], parts: Iterable[str], caps: dict[str, int]) -> Iterator[cm.Labelled]:
    """Yield the training examples of some corpora. A cap of N takes the first N of each reading."""
    sources, parts = set(sources), set(parts)
    for corpus, part, place, _, _, _, chunk, reading, mecab, context in clean_dataset.training_rows():
        if corpus in sources and part in parts and int(place) < caps.get(corpus, clean_dataset.MAXIMUM_CAP):
            yield chunk, reading, mecab, tuple(context.split("\x1f"))


def lexicon(counts: clean_dataset.PartCounts, sources: Iterable[str], parts: Sequence[str],
            minimum: int = clean_dataset.MINIMUM_CAPPED) -> dict[str, dict[str, int]]:
    """Return ``{chunk: {reading: examples}}`` for the chunks with two or more readings.

    A reading seen only in the capped corpora needs ``minimum`` examples in train.
    """
    total: defaultdict[str, Counter[str]] = defaultdict(Counter)
    enough: defaultdict[str, set[str]] = defaultdict(set)
    in_train: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for corpus in sources:
        capped = corpus in clean_dataset.CAPPED
        by_part: dict[str, Counts] = counts.get(corpus, {})
        for part in parts:
            for chunk, readings in by_part.get(part, {}).items():
                total[chunk].update(readings)
                if not capped:
                    enough[chunk].update(readings)
                elif part == "train":
                    in_train[chunk].update(readings)
    out = {}
    for chunk, readings in total.items():
        kept = {reading: number for reading, number in readings.most_common()
                if reading in enough[chunk] or in_train[chunk][reading] >= minimum}
        if len(kept) >= 2:
            out[chunk] = kept
    return out


def right(model: ReadingModel, cases: Iterable[Case]) -> list[bool]:
    return [model.decide(case.chunk, case.mecab, case.context) in case.expected for case in cases]


def measure(cases: Sequence[Case], answers: Sequence[bool]) -> Score:
    fixed = sum(ok and case.mecab not in case.expected for case, ok in zip(cases, answers))
    broken = sum(not ok and case.mecab in case.expected for case, ok in zip(cases, answers))
    return Score(fixed, broken)


def mcnemar(first: Sequence[bool], second: Sequence[bool]) -> float:
    """Return the exact two-tailed p of McNemar's test between two systems on the same cases."""
    wins = sum(a and not b for a, b in zip(first, second))
    losses = sum(b and not a for a, b in zip(first, second))
    total = wins + losses
    if not total:
        return 1.0
    return min(1.0, 2 * sum(math.comb(total, k) for k in range(min(wins, losses) + 1)) / 2 ** total)


def choose(answers: dict[str, list[bool]]) -> str:
    """Return the simplest system that the best one does not beat significantly. The order is from the simplest."""
    best = max(answers, key=lambda name: sum(answers[name]))
    return next(name for name in answers if name == best or mcnemar(answers[best], answers[name]) >= TIE)


def build(sources: Sequence[str], parts: Sequence[str], caps: dict[str, int], counts: clean_dataset.PartCounts,
          c: float = cm.C_SVM, threshold: float = cm.THRESHOLD) -> tuple[ReadingModel, dict[str, int]]:
    """Train a model that fits in the app's size limit: the minimum of the capped corpora goes up until it does."""
    for minimum in MINIMUMS:
        words = lexicon(counts, sources, parts, minimum)
        weights, summary = cm.fit(examples(sources, parts, caps), words, c)
        data = {"tipo": cm.MODEL_TYPE, "nota": "", "umbral": threshold, "lexico": words, "pesos": cm.prune(weights)}
        size = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if size <= cm.MAX_BYTES:
            return ReadingModel(data), {**summary, "bytes": size, "minimo": minimum, "palabras": len(words)}
    raise ValueError(f"{'+'.join(sources)}: el modelo no cabe en {cm.MAX_BYTES} bytes ni con el mínimo más alto")


def systems() -> dict[str, tuple[tuple[str, ...], dict[str, int]]]:
    """Return ``{name: (corpora, caps)}`` for each variant and cap, from the simplest."""
    out: dict[str, tuple[tuple[str, ...], dict[str, int]]] = {}
    for name, sources in VARIANTS.items():
        for cap in NDL_CAPS if "ndl" in sources else (0,):
            caps = {"aozora": AOZORA_CAP, "ndl": cap}
            out[f"{name}, tope {cap}" if cap else name] = (sources, caps)
    return out


def compare(names: Iterable[str] | None = None, log: Callable[[str], None] = print) -> dict[str, list[bool]]:
    """Train and measure each system. Print a row of the report for each one."""
    cases, counts, answers = dev_cases(usual_spelling()), clean_dataset.training_counts(), {}
    log(f"{len(cases)} puntos de decisión; MeCab falla en {sum(c.mecab not in c.expected for c in cases)}")
    log("| Sistema | Corrige | Estropea | Netas | Palabras | Mínimo | KB |\n|---|---|---|---|---|---|---|")
    for name, (sources, caps) in systems().items():
        if names and name not in names:
            continue
        model, summary = build(sources, ("train",), caps, counts)
        answers[name] = right(model, cases)
        score = measure(cases, answers[name])
        log(f"| {name} | {score.fixed} | {score.broken} | {score.net} | {summary['palabras']} | {summary['minimo']} | "
            f"{summary['bytes'] // 1024} |")
    return answers


if __name__ == "__main__":
    results = compare()
    print("Elegida:", choose({name: found for name, found in results.items() if name != "B"}))
