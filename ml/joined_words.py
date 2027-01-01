"""Train the words that MeCab splits: ``python -m ml.joined_words measure | export | add``."""

import json
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

from furiganar import joined_words, model, readings
from furiganar.joined_words import Piece, same_sound
from furiganar.readings import ReadingAnalyzer
from ml import candidates as cand
from ml import choose_variant, clean_dataset, clean_partition, knp
from ml import clean_corpora as corpora
from ml.clean import _OLD_KANA, LONGEST, PARTIAL
from ml.clean_corpora import Sentence

WORKERS = min(4, clean_dataset.WORKERS)
# Examples of each reading of a word, in a fixed order.
CAP = 12
C_SVM = 0.1
AOZORA_WEIGHT = 0.1
MODERN_WEIGHT = 3.0
PRUNE = 0.03
THRESHOLD = 0.4
# Modern words that the corpora do not have: written by Claude, and kept when Mistral gave the same reading.
WRITTEN = Path(__file__).with_name("written_words.tsv")
WRITTEN_EXAMPLES = 15

# {word: {reading: examples}}
Words = dict[str, dict[str, int]]
# {(corpus, part, word, reading): examples}
WordCounts = Counter[tuple[str, str, str, str]]


class Labelled(NamedTuple):
    """A word that covers several pieces of MeCab, and whether the corpus gives it that reading."""

    corpus: str
    features: tuple[str, ...]
    right: bool


class Text(NamedTuple):
    """A clean sentence of a corpus with its part."""

    corpus: str
    part: str
    text: str
    spans: list[tuple[int, int, str]]


class Change(NamedTuple):
    """A joined word in a measured text, with the readings before and after."""

    word: str
    before: str
    after: str
    was_right: bool
    is_right: bool


def usable(sentence: Sentence) -> bool:
    """Return whether the sentence is modern Japanese with a reading for each kanji (Tanaka gives only some)."""
    if "\n" in sentence.text or _OLD_KANA.search(sentence.text):
        return False
    read = {index for start, end, _ in sentence.spans for index in range(start, end)}
    return sentence.corpus in PARTIAL or not any(
        cand.ES_KANJI.match(char) and index not in read for index, char in enumerate(sentence.text))


def sentences(corpus: str, number: int = 0, total: int = 1) -> Iterator[tuple[str, Sentence]]:
    """Yield ``(part, sentence)`` of the small corpora or of a shard of Aozora."""
    if corpus == "aozora":
        parts = clean_partition.frozen_aozora()
        for sentence in corpora.read_aozora():
            if clean_partition.digest(sentence.text) % total == number:
                yield parts.get(sentence.unit, ""), sentence
        return
    parts = clean_partition.load()
    for sentence in clean_dataset.small_corpora(Counter()):
        yield "train" if sentence.corpus in clean_partition.ONLY_TRAIN else parts.get(sentence.unit, ""), sentence


def texts(corpus: str, number: int = 0, total: int = 1) -> list[Text]:
    """Return the sentences to train with. A repeated one counts once, and those that measure the model are left out."""
    watch, seen, out = clean_partition.watcher(), set(), []
    for part, sentence in sentences(corpus, number, total):
        if part not in clean_dataset.PARTS or sentence.text in seen or not usable(sentence):
            continue
        seen.add(sentence.text)
        if watch.search(sentence.text):
            continue
        spans = [(start, end, reading) for start, end, raw in sentence.spans
                 if (reading := cand.normalize(raw)) and len(reading) <= LONGEST * (end - start)]
        out.append(Text(sentence.corpus, part, sentence.text, spans))
    return out


def count(found: Iterable[Text]) -> WordCounts:
    return Counter((item.corpus, item.part, item.text[start:end], reading)
                   for item in found for start, end, reading in item.spans if end - start > 1)


def vocabulary(counts: WordCounts, parts: Sequence[str]) -> Words:
    """Return the words of two or more kanji without numbers, also those with one reading."""
    out: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for (_, part, word, reading), number in counts.items():
        if part in parts and not joined_words.NUMBER.search(word) and keeps_preferred(word, reading):
            out[word][reading] += number
    return {word: dict(found) for word, found in out.items() if max(found.values()) >= joined_words.MINIMUM}


def keeps_preferred(word: str, reading: str) -> bool:
    """Return whether the reading of the word has the preferred reading of its parts (日本人 -> にほんじん)."""
    return all(part not in word or readings.kata_to_hira(kana) in reading
               for part, kana in readings.PREFERRED_READINGS.items())


def valid_readings(reference: Mapping[int, tuple[int, Sequence[str]]], start: int, end: int) -> set[str] | None:
    """Return the readings that the corpus accepts for a stretch; None when its words do not fit in it."""
    out = {""}
    while start < end:
        if start not in reference or reference[start][0] > end:
            return None
        start, found = reference[start]
        out = {before + reading for before in out for reading in found}
    return {same_sound(reading) for reading in out}


def pieces_of(analyzer: ReadingAnalyzer, text: str) -> list[Piece]:
    return readings._pieces(analyzer.add_furigana(text, use_model=False))


def final_pieces(segments: Iterable[readings.Segment]) -> list[Piece]:
    """Return the places and the readings that the app shows."""
    return readings._pieces([readings.Segment(segment.text, segment.ruby) for segment in segments])


def labelled(found: Iterable[Text], words: Words, parts: Sequence[str]) -> dict[tuple[str, str], list[tuple[int, Labelled]]]:
    """Return the first examples of each reading, as ``(order, example)``."""
    analyzer, starts_with = ReadingAnalyzer(), {word[:2] for word in words}
    out: defaultdict[tuple[str, str], list[tuple[int, Labelled]]] = defaultdict(list)
    for item in found:
        text = item.text
        if item.part not in parts or not any(text[i:i + 2] in starts_with for i in range(len(text) - 1)):
            continue
        pieces = pieces_of(analyzer, text)
        stretches = list(joined_words.spans(text, pieces, words))
        if not stretches:
            continue
        reference = {start: (end, [reading]) for start, end, reading in item.spans}
        tokens = analyzer.tokens(text)
        starts = [token.start for token in tokens]
        for first, last in stretches:
            covered = pieces[first:last + 1]
            start, end = covered[0].start, covered[-1].end
            valid = valid_readings(reference, start, end)
            if valid is None:
                continue
            # The example itself does not count: in the app, the model has not seen the text.
            others = {reading: number - (same_sound(reading) in valid) for reading, number in words[text[start:end]].items()}
            for candidate in joined_words.readings_of(text, covered, others, tokens, starts) if sum(others.values()) else ():
                order = clean_partition.digest(f"{start}|{text}")
                example = Labelled(item.corpus, candidate.features, same_sound(candidate.reading) in valid)
                out[(candidate.word, candidate.reading)].append((order, example))
    return {key: sorted(examples, key=lambda pair: pair[0])[:CAP] for key, examples in out.items()}


def fit(examples: Sequence[Labelled]) -> tuple[dict[str, float], float]:
    """Return the weights of the linear SVM and its bias."""
    import numpy as np
    from scipy.sparse import csr_matrix
    from sklearn.svm import LinearSVC

    ids: dict[str, int] = {}
    indices, indptr = [], [0]
    for example in examples:
        indices += [ids.setdefault(feature, len(ids)) for feature in dict.fromkeys(example.features)]
        indptr.append(len(indices))
    matrix = csr_matrix((np.ones(len(indices)), indices, indptr), shape=(len(examples), len(ids)))
    svm = LinearSVC(C=C_SVM, dual=True, max_iter=5000, random_state=0).fit(
        matrix, [example.right for example in examples],
        sample_weight=[AOZORA_WEIGHT if example.corpus == "aozora" else MODERN_WEIGHT for example in examples])
    return dict(zip(ids, map(float, svm.coef_[0]))), float(svm.intercept_[0])


def is_split(word: str, analyzer: ReadingAnalyzer) -> bool:
    return len(pieces_of(analyzer, word)) > 1


def exported(words: Words, weights: Mapping[str, float], bias: float) -> dict[str, Any]:
    """Return the fields of the app's JSON: the words that MeCab splits and the weights that they can use."""
    analyzer = ReadingAnalyzer()
    kept = {word: found for word, found in sorted(words.items()) if is_split(word, analyzer)}
    word_of = re.compile(r"p=([^|]+)\|")
    used = {feature: round(weight, 2) for feature, weight in weights.items() if abs(weight) >= PRUNE
            and ((match := word_of.match(feature)) is None or match[1] in kept)}
    return {"palabras": kept, "pesos_palabras": used, "sesgo_palabras": round(bias, 4), "umbral_palabras": THRESHOLD}


def _shard(job: tuple[str, int, int]) -> list[Text]:
    return texts(*job)


def _labelled(job: tuple[list[Text], Words, Sequence[str]]) -> dict[tuple[str, str], list[tuple[int, Labelled]]]:
    return labelled(*job)


def train(parts: Sequence[str]) -> dict[str, Any]:
    """Train the model with some parts of the corpora."""
    jobs = [("small", 0, 1), *(("aozora", number, WORKERS) for number in range(WORKERS))]
    with ProcessPoolExecutor(WORKERS) as pool:
        shards = list(pool.map(_shard, jobs))
        counts: WordCounts = Counter()
        for shard in shards:
            counts.update(count(shard))
        words = vocabulary(counts, parts)
        merged: defaultdict[tuple[str, str], list[tuple[int, Labelled]]] = defaultdict(list)
        for found in pool.map(_labelled, [(shard, words, parts) for shard in shards]):
            for key, examples in found.items():
                merged[key] += examples
    chosen = [example for key in sorted(merged) for _, example in sorted(merged[key], key=lambda pair: pair[0])[:CAP]]
    data = exported(words, *fit(chosen))
    print(f"{len(words)} palabras, {len(data['palabras'])} partidas por MeCab; {len(chosen)} ejemplos; "
          f"{len(data['pesos_palabras'])} pesos", flush=True)
    return data


def written_words(path: Path = WRITTEN) -> dict[str, str]:
    """Return ``{word: reading}`` of the words that do not come from the corpora."""
    return dict(line.split("\t") for line in path.read_text(encoding="utf-8").splitlines())


def with_written(words: Words, written: Mapping[str, str]) -> Words:
    """Return the vocabulary with the written words, as if each one had a few examples."""
    out = {word: dict(found) for word, found in words.items()}
    for word, reading in written.items():
        found = out.setdefault(word, {})
        found[reading] = max(WRITTEN_EXAMPLES, found.get(reading, 0))
    return dict(sorted(out.items()))


def with_words(data: Mapping[str, Any], path: Path = model.MODEL_PATH) -> dict[str, Any]:
    """Return the content of the app's JSON with the joined words, also the written ones."""
    out = {**json.loads(path.read_text(encoding="utf-8")), **data}
    written = written_words()
    return {**out, "palabras": with_written(out["palabras"], written), "lecturas": written}


def changes(analyzer: ReadingAnalyzer, corpus_parts: Sequence[str]) -> Iterator[Change]:
    """Yield the words that the model joins in KWDLC and Wikipedia, next to what the app gave without it."""
    joiner = analyzer.model_provider.get().joiner  # type: ignore[union-attr]
    for corpus in knp.ZIPS:
        for _, _, _, text, chunks, _ in knp.read(corpus, splits=tuple(corpus_parts)):
            after = final_pieces(analyzer.add_furigana(text))
            joined = [piece for piece in after if text[piece.start:piece.end] in joiner.words]
            if not joined:
                continue
            before = final_pieces(analyzer._analyze(text, 0, len(text), use_model=True))
            starts = [piece.start for piece in before]
            reference = {start: (end, reading.split("/")) for start, end, _, reading, _ in chunks}
            for piece in joined:
                old = before[bisect_right(starts, piece.start) - 1:]
                old_reading = "".join(item.reading for item in old if item.end <= piece.end)
                valid = valid_readings(reference, piece.start, piece.end)
                if valid is not None and same_sound(old_reading) != same_sound(piece.reading):
                    yield Change(text[piece.start:piece.end], old_reading, piece.reading,
                                 same_sound(old_reading) in valid, same_sound(piece.reading) in valid)


def p_value(fixed: int, broken: int) -> float:
    """Return the exact two-tailed p of McNemar's test."""
    return choose_variant.mcnemar([True] * fixed + [False] * broken, [False] * fixed + [True] * broken)


def measure(data: Mapping[str, Any], corpus_parts: Sequence[str]) -> tuple[int, int]:
    """Print and return how many readings the joined words fix and break."""
    provider = model.ReadingModelProvider()
    provider._model, provider._loaded = model.ReadingModel(with_words(data)), True
    found = list(changes(ReadingAnalyzer(provider), corpus_parts))
    fixed = Counter(change[:3] for change in found if change.is_right and not change.was_right)
    broken = Counter(change[:3] for change in found if change.was_right and not change.is_right)
    totals = fixed.total(), broken.total()
    print(f"{'+'.join(corpus_parts)}: corrige {totals[0]}, estropea {totals[1]}, p = {p_value(*totals):.2g}")
    for name, rows in (("corrige", fixed), ("estropea", broken)):
        print(f"  {name}: " + ", ".join(f"{word} {old} -> {new} ({n})" for (word, old, new), n in rows.most_common(25)))
    return totals


def export(data: Mapping[str, Any], path: Path = model.MODEL_PATH) -> int:
    """Add the joined words to the app's JSON and return its size in bytes."""
    text = json.dumps(with_words(data, path), ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8", newline="\n")
    return len(text.encode("utf-8"))


if __name__ == "__main__":
    if sys.argv[1:] == ["measure"]:
        measure(train(("train",)), ("dev",))
    elif sys.argv[1:] == ["export"]:
        trained = train(clean_dataset.PARTS)
        print(f"{model.MODEL_PATH.name}: {export(trained)} bytes")
        measure(trained, ("train", "test"))
    elif sys.argv[1:] == ["add"]:
        print(f"{model.MODEL_PATH.name}: {export({})} bytes")
    else:
        sys.exit("Uso: python -m ml.joined_words measure | export | add")
