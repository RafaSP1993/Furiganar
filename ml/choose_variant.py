"""Train the variants of the reading model and measure them on the dev part of KWDLC and Wikipedia."""

import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import NamedTuple, TypeVar

from furiganar.model import ReadingModel
from ml import benchmark, clean_dataset, knp
from ml import candidate_model as cm
from ml import clean_corpora as corpora
from ml.clean import Cleaner, Counts, Spelling, raw_counts
from ml.clean_corpora import Sentence

REPORT = benchmark.BANCO / "informe_limpio.md"
SMALL = ("tanaka", "tatoeba", "ita", "rohan")
# From the simplest one to the most complex: a tie goes to the first.
VARIANTS = {
    "V1": SMALL,
    "V2": (*SMALL, "aozora"),
    "V3": (*SMALL, "ndl"),
    "V4": (*SMALL, "aozora", "ndl"),
    "B": ("tanaka_pd", "aozora", "ita", "rohan"),
}
AOZORA_CAP = 50
NDL_CAPS = (20, 50, 100)
# Examples in train that a reading seen only in a capped corpus needs to enter the lexicon.
MINIMUMS = (clean_dataset.MINIMUM_CAPPED, 1000, 10_000)
TIE = 0.05
CHOICE = corpora.DATA / "limpio_eleccion.json"
PENALTIES = (cm.C_SVM, 0.03, 0.3)
# Aozora is literary: with less weight, its examples do not outvote the modern ones.
WEIGHTS = (1.0, 0.2, 0.1)
THRESHOLDS = (cm.THRESHOLD, 0.4, 0.6)
CREDITS = {
    "tanaka": "Tanaka (CC BY 2.0 FR)",
    "tatoeba": "transcripciones de Tatoeba (CC BY 2.0 FR)",
    "tanaka_pd": "Tanaka de 2008 (dominio público)",
    "ita": "ITA corpus (dominio público)",
    "rohan": "ROHAN (CC0)",
    "aozora": "Aozora del NDL (dominio público)",
    "ndl": "corpus bibliográfico del NDL (CC BY 4.0)",
    "wikinews": "Wikinews en japonés (CC BY 2.5)",
}

Name = TypeVar("Name")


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


def examples(sources: Iterable[str], parts: Iterable[str], caps: dict[str, int], review: str,
             weight: float = 1.0) -> Iterator[cm.Labelled]:
    """Yield the training examples of some corpora. A cap of N takes the first N of each reading."""
    sources, parts = set(sources), set(parts)
    for corpus, part, place, _, _, _, chunk, reading, mecab, context in clean_dataset.training_rows(review):
        if corpus in sources and part in parts and int(place) < caps.get(corpus, clean_dataset.MAXIMUM_CAP):
            yield chunk, reading, mecab, tuple(context.split("\x1f")), weight if corpus == "aozora" else 1.0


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


def choose(answers: dict[Name, list[bool]]) -> Name:
    """Return the simplest system that the best one does not beat significantly. The order is from the simplest."""
    best = max(answers, key=lambda name: sum(answers[name]))
    return next(name for name in answers if name == best or mcnemar(answers[best], answers[name]) >= TIE)


class System(NamedTuple):
    """What a model is trained with."""

    variant: str
    cap: int = 0
    minimum: int = clean_dataset.MINIMUM_CAPPED
    c: float = cm.C_SVM
    extra: tuple[str, ...] = ()
    review: str = clean_dataset.REVIEWS[-1]
    weight: float = 1.0

    @property
    def sources(self) -> tuple[str, ...]:
        return VARIANTS[self.variant] + self.extra

    @property
    def caps(self) -> dict[str, int]:
        return {"aozora": AOZORA_CAP, "ndl": self.cap}


def build(system: System, parts: Sequence[str] = ("train",), threshold: float = cm.THRESHOLD
          ) -> tuple[ReadingModel, dict[str, float]]:
    """Train a system and prune it until it fits in the app's size limit."""
    words = lexicon(clean_dataset.training_counts(system.review), system.sources, parts, system.minimum)
    weights, summary = cm.fit(examples(system.sources, parts, system.caps, system.review, system.weight), words, system.c)
    cutoff = cm.cutoff_that_fits(words, weights)
    pruned = cm.prune(weights, cutoff)
    model = ReadingModel({"tipo": cm.MODEL_TYPE, "nota": "", "umbral": threshold, "lexico": words, "pesos": pruned})
    return model, {**summary, "poda": cutoff, "palabras": len(words), "bytes": cm.size_of(words, pruned)}


def systems() -> list[System]:
    """Return every variant with its caps and minimums, from the simplest variant."""
    out = []
    for variant, sources in VARIANTS.items():
        for cap in NDL_CAPS if "ndl" in sources else (0,):
            for minimum in MINIMUMS if set(sources) & set(clean_dataset.CAPPED) else MINIMUMS[:1]:
                out.append(System(variant, cap, minimum))
    return out


def _answers(system: System, cases: Sequence[Case]) -> tuple[System, list[bool], dict[str, float]]:
    model, summary = build(system)
    return system, right(model, cases), summary


def compare(chosen: Sequence[System], cases: Sequence[Case], workers: int = 1, log: Callable[[str], None] = print
            ) -> dict[System, list[bool]]:
    """Train and measure each system. Print a row of the report for each one."""
    log(f"{len(cases)} puntos de decisión; MeCab falla en {sum(c.mecab not in c.expected for c in cases)}")
    log("| Variante | Tope NDL | Mínimo | C | Además | Mistral quita | Corrige | Estropea | Netas | Palabras | Poda | KB |")
    log("|---|---|---|---|---|---|---|---|---|---|---|---|")
    answers = {}
    with ProcessPoolExecutor(workers) as pool:
        for system, found, summary in pool.map(_answers, chosen, [cases] * len(chosen)):
            answers[system] = found
            score = measure(cases, found)
            log(f"| {system.variant} | {system.cap or '—'} | {system.minimum} | {system.c} | "
                f"{'+'.join(system.extra) or '—'} | {system.review} | {score.fixed} | {score.broken} | {score.net} | "
                f"{summary['palabras']} | {summary['poda']} | {int(summary['bytes']) // 1024} |")
    return answers


def best_of_each_variant(answers: dict[System, list[bool]]) -> dict[System, list[bool]]:
    """Keep the best system of each variant. The order of the variants does not change."""
    out: dict[str, System] = {}
    for system, found in answers.items():
        if system.variant not in out or sum(found) > sum(answers[out[system.variant]]):
            out[system.variant] = system
    return {system: answers[system] for system in out.values()}


def save_choice(system: System, threshold: float = cm.THRESHOLD) -> None:
    CHOICE.write_text(json.dumps({**system._asdict(), "threshold": threshold}, ensure_ascii=False), encoding="utf-8")


def load_choice() -> tuple[System, float]:
    data = json.loads(CHOICE.read_text(encoding="utf-8"))
    threshold = float(data.pop("threshold"))
    return System(**{**data, "extra": tuple(data["extra"])}), threshold


def choose_variant(cases: Sequence[Case], workers: int, log: Callable[[str], None]) -> None:
    best = best_of_each_variant(compare(systems(), cases, workers, log))
    for system, found in best.items():
        log(f"- Mejor de {system.variant}: {measure(cases, found).net} netas; {system}")
    winner = choose({system: found for system, found in best.items() if system.variant != "B"})
    log(f"\nElegida: {winner}")
    save_choice(winner)


def choose_wikinews(cases: Sequence[Case], workers: int, log: Callable[[str], None]) -> None:
    """Choose what Mistral drops, and keep Wikinews only if the model does not get worse with it."""
    base = load_choice()[0]
    options = [base._replace(extra=extra, review=review) for review in reversed(clean_dataset.REVIEWS)
               for extra in (("wikinews",), ())]
    answers = compare(options, cases, workers, log)
    winner = max(options, key=lambda system: sum(answers[system]))
    log(f"\nElegida: {winner}")
    save_choice(winner)


def tatoeba_cases(chunks: Iterable[str]) -> list[Case]:
    """Return the points of the dev part of Tatoeba, which a person has read: many more than those of KWDLC."""
    known = set(chunks)
    return [Case("tatoeba", sentence, int(start), chunk, frozenset([reading]), mecab, tuple(context.split("\x1f")))
            for corpus, part, _, sentence, start, _, chunk, reading, mecab, context in clean_dataset.read_rows()
            if corpus == "tatoeba" and part == "dev" and chunk in known]


def _tuned(system: System, cases: Sequence[Case]) -> dict[tuple[System, float], tuple[list[bool], Score]]:
    model, _ = build(system)
    modern, out = tatoeba_cases(model.lexicon), {}
    for threshold in THRESHOLDS:
        model.threshold = threshold
        out[(system, threshold)] = right(model, cases), measure(modern, right(model, modern))
    return out


def best_tuning(answers: dict[Name, tuple[list[bool], Score]]) -> Name:
    """Return the option with the best result in Tatoeba, among those that tie with the best one in KWDLC and Wikipedia."""
    best = max((found for found, _ in answers.values()), key=sum)
    ties = [name for name, (found, _) in answers.items() if found == best or mcnemar(best, found) >= TIE]
    return max(ties, key=lambda name: answers[name][1].net)


def tune(cases: Sequence[Case], workers: int, log: Callable[[str], None]) -> None:
    """Choose C, the weight of Aozora and the threshold."""
    base = load_choice()[0]
    options = [base._replace(c=c, weight=weight) for weight in WEIGHTS for c in PENALTIES]
    log("| Peso Aozora | C | Umbral | Corrige | Estropea | Netas | Corrige (Tatoeba) | Estropea (Tatoeba) | Netas (Tatoeba) |")
    log("|---|---|---|---|---|---|---|---|---|")
    answers: dict[tuple[System, float], tuple[list[bool], Score]] = {}
    with ProcessPoolExecutor(workers) as pool:
        for found in pool.map(_tuned, options, [cases] * len(options)):
            answers.update(found)
    for (system, threshold), (ok, modern) in answers.items():
        score = measure(cases, ok)
        log(f"| {system.weight} | {system.c} | {threshold} | {score.fixed} | {score.broken} | {score.net} | "
            f"{modern.fixed} | {modern.broken} | {modern.net} |")
    winner = best_tuning(answers)
    log(f"\nElegidos: peso {winner[0].weight}, C={winner[0].c}, umbral {winner[1]}")
    save_choice(*winner)


def note_of(system: System, threshold: float, cutoff: float) -> str:
    """Describe the training data in the app's JSON."""
    names = [CREDITS[corpus] for corpus in system.sources]
    limits = f"; tope NDL {system.cap}" * ("ndl" in system.sources) + (
        f"; tope Aozora {AOZORA_CAP}, con peso {system.weight}" * ("aozora" in system.sources))
    return (f"SVM lineal de candidatas: LinearSVC(C={system.c}), train + dev de {', '.join(names)}{limits}; "
            f"mínimo {system.minimum}, umbral {threshold}, poda {cutoff}. Ver ml/README.md")


def export(log: Callable[[str], None]) -> None:
    """Train the chosen system with train and dev, and write the app's model."""
    system, threshold = load_choice()
    model, summary = build(system, ("train", "dev"), threshold)
    size = cm.write(model.lexicon, model.weights, note_of(system, threshold, summary["poda"]), threshold)
    log(f"{cm.OUTPUT.name}: {size} bytes · {summary}")


def main(command: str, workers: int) -> None:
    def log(text: str) -> None:
        print(text, flush=True)
        with REPORT.open("a", encoding="utf-8", newline="\n") as file:
            file.write(text + "\n")

    log(f"\n## {command}\n")
    if command == "export":
        export(log)
    else:
        steps = {"variants": choose_variant, "wikinews": choose_wikinews, "tune": tune}
        steps[command](dev_cases(usual_spelling()), workers, log)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("variants", "wikinews", "tune", "export"):
        sys.exit("Uso: python -m ml.choose_variant variants | wikinews | tune | export [procesos]")
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
