"""Build the training examples from the openly licensed corpora: ``python -m ml.clean_dataset``."""

import gzip
import heapq
import json
import os
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ml import benchmark, clean_partition
from ml import clean_corpora as corpora
from ml.clean import Cleaner, Counts, Example, Spelling, rare_readings, raw_counts
from ml.clean_corpora import Sentence

EXAMPLES = corpora.DATA / "limpio_ejemplos.tsv.gz"
COUNTS = corpora.DATA / "limpio_recuentos.json.gz"
# How Mistral reads the examples whose reading is not MeCab's.
DOUBTS = corpora.DATA / "mistral_dudas.jsonl"
DOUBT = "?"
# What is dropped: nothing, only the examples with another reading, or also those that Mistral doubts about.
REVIEWS = ("nada", "distintas", "distintas y dudas")
# The corpora whose readings come from Mistral have their own files.
EXTRA = {"wikinews": corpora.DATA / "limpio_wikinews.tsv.gz", "propias": corpora.DATA / "limpio_propias.tsv.gz"}
DISCARDS = corpora.DATA / "limpio_descartes.json"
CAPPED = ("aozora", "ndl")
MAXIMUM_CAP = 100
MINIMUM_CAPPED = 100
WORKERS = max(1, min(8, (os.cpu_count() or 2) - 1))
PARTS = ("train", "dev")
COLUMNS = "corpus\tparte\torden\tfrase\tinicio\tfin\ttrozo\tlectura\tlectura_mecab\tcontexto\n"

# {corpus: {part: {chunk: {reading: number}}}}
PartCounts = dict[str, dict[str, Counts]]
Key = tuple[str, str, str]


def small_corpora(discards: Counter[str]) -> Iterator[Sentence]:
    """Yield the corpora without a cap. The first corpus with a sentence keeps it, so Tatoeba goes before Tanaka."""
    yield from corpora.read_tatoeba(discards=discards)
    yield from corpora.read_tanaka()
    yield from corpora.read_ruby_list("rohan", corpora.ROHAN)
    yield from corpora.read_ruby_list("ita", corpora.ITA)


def unique(sentences: Iterable[Sentence], seen: set[int], discards: Counter[str]) -> Iterator[Sentence]:
    for sentence in sentences:
        key = clean_partition.digest(sentence.text)
        if key in seen:
            discards[f"{sentence.corpus}: frase repetida"] += 1
        else:
            seen.add(key)
            yield sentence


class Shard:
    """The part of a big corpus that one process cleans: the same sentence always falls in the same shard."""

    def __init__(self, corpus: str, number: int, total: int, spelling: Spelling, seen: set[int],
                 watch: benchmark.Watch) -> None:
        self.corpus, self._number, self._total = corpus, number, total
        self._seen, self._watch = seen, watch
        self._parts = clean_partition.frozen_aozora() if corpus == "aozora" else {}
        self.cleaner = Cleaner(spelling)

    def examples(self) -> Iterator[tuple[str, Example]]:
        """Yield ``(part, example)`` for train and dev."""
        # Every shard reads the whole corpus: only the first one counts what the reader drops.
        discards = self.cleaner.discards if self._number == 0 else Counter()
        read = corpora.read_ndl(discards=discards) if self.corpus == "ndl" else corpora.read_aozora(discards=discards)
        seen: set[int] = set()
        for sentence in read:
            key = clean_partition.digest(sentence.text)
            if key % self._total != self._number:
                continue
            if key in seen or key in self._seen:
                self.cleaner.discards[f"{self.corpus}: frase repetida"] += 1
                continue
            seen.add(key)
            part = self._parts.get(sentence.unit, "") if self._parts else clean_partition.title_part(sentence.text)
            if part not in PARTS:
                continue
            if self._watch.search(sentence.text):
                self.cleaner.discards[f"{self.corpus}: parecida a un texto de medir"] += 1
                continue
            for example in self.cleaner.clean(sentence):
                yield part, example


def shard_counts(corpus: str, number: int, total: int, spelling: Spelling, seen: set[int]
                 ) -> tuple[Counter[Key], Counter[str]]:
    shard = Shard(corpus, number, total, spelling, seen, clean_partition.watcher())
    counts = Counter((part, example.chunk, example.reading) for part, example in shard.examples())
    return counts, shard.cleaner.discards


def order(example: Example) -> int:
    """Return the fixed random order of an example: a cap of N takes the first N."""
    return clean_partition.digest(f"{benchmark.SEED}|{example.start}|{example.sentence}")


def last_useful_order(number: int, cap: int = MAXIMUM_CAP) -> int:
    """Return an order that leaves about twice the cap below it, among ``number`` examples: the rest can be skipped."""
    return (1 << 64) if number <= 2 * cap else (1 << 64) * 2 * cap // number


def keep_first(reserve: list[tuple[int, str]], place: int, text: str, cap: int = MAXIMUM_CAP) -> None:
    """Keep the ``cap`` first texts in order. The reserve is a heap with the last one on top."""
    entry = (-place, text)
    if len(reserve) < cap:
        heapq.heappush(reserve, entry)
    elif entry > reserve[0]:
        heapq.heapreplace(reserve, entry)


def shard_examples(corpus: str, number: int, total: int, spelling: Spelling, seen: set[int], wanted: dict[Key, int]
                   ) -> dict[Key, list[tuple[int, str]]]:
    """Return the first rows of each wanted reading, as text: they take much less memory than the examples."""
    shard = Shard(corpus, number, total, spelling, seen, clean_partition.watcher())
    limits = {key: last_useful_order(found) for key, found in wanted.items()}
    reserves: defaultdict[Key, list[tuple[int, str]]] = defaultdict(list)
    for part, example in shard.examples():
        key = (part, example.chunk, example.reading)
        place = order(example)
        if place <= limits.get(key, -1):
            keep_first(reserves[key], place, tail(example))
    return dict(reserves)


def nested(counts: Counter[Key]) -> dict[str, Counts]:
    out: defaultdict[str, defaultdict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    for (part, chunk, reading), number in counts.items():
        out[part][chunk][reading] = number
    return {part: dict(chunks) for part, chunks in out.items()}


def merged(parts: dict[str, Counts]) -> Counts:
    """Add up the parts of a corpus."""
    out: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for chunks in parts.values():
        for chunk, readings in chunks.items():
            out[chunk].update(readings)
    return dict(out)


def ambiguous(counts: dict[str, Counts]) -> set[str]:
    """Return the chunks with two or more readings in all the corpora together, with the minimum of the capped ones."""
    readings: defaultdict[str, set[str]] = defaultdict(set)
    for corpus, chunks in counts.items():
        minimum = MINIMUM_CAPPED if corpus in CAPPED else 1
        for chunk, numbers in chunks.items():
            readings[chunk].update(reading for reading, number in numbers.items() if number >= minimum)
    return {chunk for chunk, found in readings.items() if len(found) >= 2}


def name_of(corpus: str, sentence: str, start: int) -> str:
    """Return the name of an example, equal in every run."""
    return f"{corpus}:{clean_partition.digest(sentence):016x}:{start}"


def tail(example: Example) -> str:
    """Return the columns of a row after the corpus, the part and the order."""
    return "\t".join((example.sentence, str(example.start), str(example.end), example.chunk, example.reading,
                      example.mecab, "\x1f".join(example.context))) + "\n"


def row(part: str, place: int, example: Example) -> str:
    return f"{example.corpus}\t{part}\t{place}\t{tail(example)}"


def small_examples(parts: dict[str, str], spelling: Spelling, seen: set[int], watch: benchmark.Watch,
                   discards: Counter[str]) -> list[tuple[str, Example]]:
    """Clean the corpora without a cap. ``seen`` ends with their sentences."""
    cleaner = Cleaner(spelling, discards)
    out: list[tuple[str, Example]] = []

    def add(sentences: Iterable[Sentence]) -> None:
        for sentence in sentences:
            part = "train" if sentence.corpus in clean_partition.ONLY_TRAIN else parts.get(sentence.unit, "")
            if part in PARTS and (sentence.corpus in clean_partition.GROUPED or not watch.search(sentence.text)):
                out.extend((part, example) for example in cleaner.clean(sentence))

    add(unique(small_corpora(discards), seen, discards))
    # The public domain Tanaka is only for the variant without attribution, which has no Tatoeba.
    add(unique(corpora.read_public_domain_tanaka(), set(), discards))
    return out


def build(log=print, capped: tuple[str, ...] = CAPPED, workers: int = WORKERS) -> None:
    """Write the partition, the examples, the counts and the discards."""
    start = time.time()
    discards: Counter[str] = Counter()

    def step(text: str) -> None:
        log(f"[{time.time() - start:5.0f} s] {text}", flush=True)

    grouped = [*corpora.read_tanaka(), *corpora.read_tatoeba(), *corpora.read_public_domain_tanaka()]
    spelling = Spelling(raw_counts(s for s in grouped if s.corpus != "tanaka_pd"))
    watch = clean_partition.watcher()
    step(f"{len(grouped)} frases de Tanaka y Tatoeba; agrupando las parecidas")
    rows, leaks = clean_partition.build_groups(grouped, clean_partition.frozen_tanaka(), watch)
    clean_partition.save(rows, leaks)
    step(f"partición escrita; {len(leaks)} frases parecidas a un texto de medir")
    seen: set[int] = set()
    small = small_examples(clean_partition.load(), spelling, seen, watch, discards)
    flat: defaultdict[str, Counter[Key]] = defaultdict(Counter)
    for part, example in small:
        flat[example.corpus][(part, example.chunk, example.reading)] += 1
    step(f"{len(small)} ejemplos de los corpus sin tope")
    with ProcessPoolExecutor(workers) as pool:
        for corpus in capped:
            jobs = [pool.submit(shard_counts, corpus, n, workers, spelling, seen) for n in range(workers)]
            for job in jobs:
                counts, dropped = job.result()
                flat[corpus].update(counts)
                discards.update(dropped)
            step(f"{corpus}: {sum(flat[corpus].values())} lecturas contadas")
        by_part = {corpus: nested(counts) for corpus, counts in flat.items()}
        rare = rare_readings({corpus: merged(parts) for corpus, parts in by_part.items()})
        for corpus, chunk, reading in rare:
            for part in PARTS:
                discards[f"{corpus}: lectura rara"] += flat[corpus].pop((part, chunk, reading), 0)
        by_part = {corpus: nested(counts) for corpus, counts in flat.items()}
        chunks = ambiguous({corpus: merged(parts) for corpus, parts in by_part.items()})
        step(f"{len(chunks)} trozos ambiguos; {len(rare)} lecturas raras fuera")
        kept: PartCounts = {corpus: {part: {chunk: readings for chunk, readings in found.items() if chunk in chunks}
                                     for part, found in parts.items()} for corpus, parts in by_part.items()}
        with gzip.open(COUNTS, "wt", encoding="utf-8") as counts_file:
            json.dump(kept, counts_file, ensure_ascii=False)
        DISCARDS.write_text(json.dumps(dict(sorted(discards.items())), ensure_ascii=False, indent=1), encoding="utf-8")
        step(f"escritos {COUNTS.name} y {DISCARDS.name}")
        with gzip.open(EXAMPLES, "wt", encoding="utf-8", newline="\n") as file:
            file.write(COLUMNS)
            for part, example in small:
                if example.chunk in chunks and (example.corpus, example.chunk, example.reading) not in rare:
                    file.write(row(part, 0, example))
            for corpus in capped:
                # A reading under the minimum never enters the lexicon.
                wanted = {(part, chunk, reading): number for part, found in kept[corpus].items()
                          for chunk, readings in found.items() for reading, number in readings.items()
                          if by_part[corpus].get("train", {}).get(chunk, Counter())[reading] >= MINIMUM_CAPPED}
                step(f"{corpus}: {len(wanted)} lecturas que recoger")
                jobs2 = [pool.submit(shard_examples, corpus, n, workers, spelling, seen, wanted)
                         for n in range(workers)]
                reserves: defaultdict[Key, list[tuple[int, str]]] = defaultdict(list)
                while jobs2:
                    for key, reserve in jobs2.pop(0).result().items():
                        for place, text in reserve:
                            keep_first(reserves[key], -place, text)
                for key in sorted(reserves):
                    for number, (_, text) in enumerate(sorted(reserves[key], reverse=True)):
                        file.write(f"{corpus}\t{key[0]}\t{number}\t{text}")
                step(f"{corpus}: ejemplos escritos")
    step(f"escrito {EXAMPLES.name}")


def load_counts(path: Path = COUNTS) -> PartCounts:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        data = json.load(file)
    return {corpus: {part: {chunk: Counter(readings) for chunk, readings in chunks.items()}
                     for part, chunks in parts.items()} for corpus, parts in data.items()}


def read_rows(path: Path = EXAMPLES) -> Iterator[list[str]]:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        next(file)
        for line in file:
            yield line.rstrip("\n").split("\t")


def is_dropped(reading: str, answer: str | None, review: str) -> bool:
    """Return whether an example is left out. Mistral can only drop it: its reading never changes."""
    if answer is None or answer == reading or review == REVIEWS[0]:
        return False
    return answer != DOUBT or review == REVIEWS[2]


def training_rows(review: str = REVIEWS[0]) -> Iterator[list[str]]:
    """Yield the rows that can be used for training: without those that Mistral drops and with its own ones."""
    answers = {}
    if review != REVIEWS[0]:
        with open(DOUBTS, encoding="utf-8") as file:
            answers = {row["name"]: row["reading"] for row in map(json.loads, file)}
    for fields in read_rows():
        if not answers or not is_dropped(fields[7], answers.get(name_of(fields[0], fields[3], int(fields[4]))), review):
            yield fields
    for path in EXTRA.values():
        if path.exists():
            yield from read_rows(path)


def training_counts(review: str = REVIEWS[0]) -> PartCounts:
    """Return the readings of each corpus. The capped ones are counted before the cap."""
    out = {corpus: parts for corpus, parts in load_counts().items() if corpus in CAPPED}
    flat: defaultdict[str, Counter[Key]] = defaultdict(Counter)
    for corpus, part, _, _, _, _, chunk, reading, _, _ in training_rows(review):
        if corpus not in CAPPED:
            flat[corpus][(part, chunk, reading)] += 1
    return out | {corpus: nested(counts) for corpus, counts in flat.items()}


if __name__ == "__main__":
    build(capped=tuple(sys.argv[1:]) or CAPPED)
