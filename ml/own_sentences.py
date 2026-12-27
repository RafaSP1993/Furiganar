"""Sentences written by Mistral for the words that the model fails the most.

``python -m ml.own_sentences`` writes them, checks them without revealing the reading and saves the good ones.
"""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import NamedTuple

from ml import benchmark, clean_dataset, clean_partition, mistral, review
from ml.clean import Example
from ml.clean_corpora import DATA
from ml.decisions import DecisionRecorder

WORDS = DATA / "propias" / "palabras.json"
WRITTEN, CHECKED = DATA / "propias" / "escritas.jsonl", DATA / "propias" / "leidas.jsonl"
SENTENCES = Path(__file__).resolve().parent / "tests" / "datos" / "propias.tsv"
COLUMNS = ("id", "frase", "inicio", "fin", "trozo", "lectura")
MOST_WORDS, MOST_READINGS = 25, 4
ASKED, KEPT = 12, 8
LONGEST = 60

WRITE = """You write Japanese sentences to train a program that adds furigana. They must read as if a Japanese person had written them on the web: blogs, news, shops, instructions, forums.

RULES
- Every sentence has the word that you are asked for, written in the same kanji, and in that sentence it is read as you are told.
- The context makes that reading the only natural one.
- Every sentence is different in structure, vocabulary, topic and place of the word.
- 60 characters at most. Ordinary spelling with kanji and kana, without furigana, romaji, lists or notes about the reading.
- Do not copy any real text.

OUTPUT: only JSON lines: {"ja": "sentence"}"""


class Failure(NamedTuple):
    """A word that the model reads wrong, with the times that it does and that the word appears."""

    chunk: str
    wrong: int
    seen: int


def worst_words(chunks: Sequence[str], answers: Sequence[bool], known: dict[str, list[str]]) -> list[str]:
    """Return the words with more failures in dev that have two or more known readings. A tie goes to the most usual."""
    seen, wrong = Counter(chunks), Counter(chunk for chunk, ok in zip(chunks, answers) if not ok)
    failures = [Failure(chunk, number, seen[chunk]) for chunk, number in wrong.items() if len(known.get(chunk, ())) >= 2]
    return [f.chunk for f in sorted(failures, key=lambda f: (-f.wrong, -f.seen, f.chunk))[:MOST_WORDS]]


def write_sentences(client: mistral.Client, words: dict[str, list[str]], path: Path = WRITTEN) -> dict[str, list[str]]:
    """Return ``{"chunk|reading": sentences}``. The answers are saved."""
    done: dict[str, list[str]] = {}
    if path.exists():
        done = {row["name"]: row["sentences"] for row in mistral.json_lines(path.read_text(encoding="utf-8"))}
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        for chunk, readings in words.items():
            for reading in readings:
                name = f"{chunk}|{reading}"
                if name in done:
                    continue
                text = f"Write {ASKED} sentences where 「{chunk}」 is read 「{reading}」."
                rows = mistral.json_lines(client.ask(WRITE, text, 0.7))
                done[name] = [str(row["ja"]).strip() for row in rows if row.get("ja")]
                stream.write(json.dumps({"name": name, "sentences": done[name]}, ensure_ascii=False) + "\n")
                stream.flush()
    return done


def usable(chunk: str, reading: str, sentences: Iterable[str], recorder: DecisionRecorder, watch: benchmark.Watch,
           seen: set[str], discards: Counter[str]) -> list[Example]:
    """Return the sentences that the app cuts at the word, are short enough and are not close to a measured text."""
    out = []
    for text in sentences:
        points = [point for point in recorder.analyze(text)[0] if point.chunk == chunk]
        if text in seen:
            discards["repetida"] += 1
        elif len(text) > LONGEST or "\t" in text or "\n" in text:
            discards["larga"] += 1
        elif len(points) != 1:
            discards["la app no corta ahí la palabra, o sale varias veces"] += 1
        elif watch.search(text):
            discards["parecida a un texto de medir"] += 1
        else:
            point = points[0]
            out.append(Example("propias", f"propias:{chunk}:{reading}", text, point.start, point.end, chunk, reading,
                               point.mecab, point.context))
        seen.add(text)
    return out


def confirmed(client: mistral.Client, examples: Sequence[Example], known: dict[str, list[str]], path: Path = CHECKED,
              log: Callable[[str], None] = print) -> list[Example]:
    """Keep the sentences that Mistral reads as they were asked for, without knowing it: at most ``KEPT`` a reading."""
    names = {clean_dataset.name_of("propias", item.sentence, item.start): item for item in examples}
    questions = [mistral.question(name, item.sentence, item.start, item.end, (item.reading, item.mecab),
                                  known.get(item.chunk, ())) for name, item in names.items()]
    answers = mistral.choose_readings(client, questions, path, log)
    kept: defaultdict[tuple[str, str], list[Example]] = defaultdict(list)
    for name, item in names.items():
        if answers.get(name) == item.reading and len(kept[(item.chunk, item.reading)]) < KEPT:
            kept[(item.chunk, item.reading)].append(item)
    return [item for items in kept.values() for item in items]


def save(examples: Sequence[Example], path: Path = SENTENCES) -> None:
    """Write the public list of sentences and the training rows."""
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        writer.writerow(COLUMNS)
        for number, item in enumerate(examples, 1):
            writer.writerow((number, item.sentence, item.start, item.end, item.chunk, item.reading))
    with gzip.open(clean_dataset.EXTRA["propias"], "wt", encoding="utf-8", newline="\n") as rows:
        rows.write(clean_dataset.COLUMNS)
        rows.writelines(clean_dataset.row("train", 0, item) for item in examples)


def main() -> None:
    if not review.passed():
        sys.exit("Mistral no ha pasado el examen previo: no escribe frases")
    client = mistral.Mistral.from_environment(review.SPENDING)
    known = review.known_readings(clean_dataset.load_counts())
    words = {chunk: known[chunk][:MOST_READINGS] for chunk in json.loads(WORDS.read_text(encoding="utf-8"))}
    recorder, watch, discards = DecisionRecorder(), clean_partition.watcher(), Counter[str]()
    seen: set[str] = set()
    examples: list[Example] = []
    try:
        for name, sentences in write_sentences(client, words).items():
            chunk, reading = name.split("|")
            examples += usable(chunk, reading, sentences, recorder, watch, seen, discards)
        kept = confirmed(client, examples, known)
    finally:
        print(f"Gasto acumulado: {client.dollars:.2f} $")
    save(kept)
    per_word = Counter(item.chunk for item in kept)
    print(f"{len(kept)} frases de {len(examples)} usables; descartes: {dict(discards)}; por palabra: {dict(per_word)}")


if __name__ == "__main__":
    main()
