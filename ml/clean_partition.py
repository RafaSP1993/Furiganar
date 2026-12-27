"""Split the openly licensed corpora into train, dev and test, and keep the measured texts out of training."""

import gzip
import hashlib
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from ml import benchmark, knp
from ml.clean_corpora import Sentence

PARTITION = benchmark.BANCO / "particion_limpia.tsv.gz"
LEAKS = benchmark.BANCO / "fugas_limpio.tsv"
EXCLUDED = "excluido"
GROUPED = ("tanaka", "tatoeba", "tanaka_pd")
ONLY_TRAIN = {"ita", "rohan", "wikinews", "propias"}

Row = tuple[str, str, str, str]


def digest(text: str) -> int:
    """Return a number that depends only on the text, equal in every run."""
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest())


def title_part(title: str) -> str:
    """Return the part of an NDL title. Titles that only differ in digits (第6回, 第7回) share it."""
    place = digest(benchmark._normalized_tanaka(title)) % 100
    return "train" if place < 60 else "dev" if place < 80 else "test"


def watcher(measured: Iterable[str] | None = None) -> benchmark.Watch:
    """Watch the test texts and the dev sentences of KWDLC and Wikipedia, which only measure the model."""
    watched = benchmark.watched_texts()
    if measured is None:
        measured = [sentence for corpus, path in knp.ZIPS.items() if path.exists()
                    for part, _, sentence in knp.read_org(corpus, path) if part == "dev"]
    watched["dev"] = list(measured)
    return benchmark.Watch(watched)


def build_groups(sentences: Iterable[Sentence], frozen: dict[str, str], watch: benchmark.Watch
                 ) -> tuple[list[Row], list[tuple[str, str, str]]]:
    """Return ``(corpus, unit, group, part)`` rows and the leaks, for Tanaka and Tatoeba together.

    ``frozen`` has the parts of the current Tanaka partition: a group with one of its sentences inherits the part.
    """
    corpus_of, texts, leaks = {}, {}, []
    for corpus, unit, text, _ in sentences:
        corpus_of[unit], texts[unit] = corpus, text
        if watch.search(text):
            leaks.append((corpus, unit, text))
    group = benchmark.near_duplicate_groups(texts)
    parts: dict[str, str] = {}
    for unit in texts:
        inherited = frozen.get(unit)
        if inherited and parts.get(group[unit]) != EXCLUDED and (inherited == EXCLUDED or group[unit] not in parts):
            parts[group[unit]] = inherited
    parts.update({group[unit]: EXCLUDED for _, unit, _ in leaks})
    sizes = Counter(group[unit] for unit in texts if group[unit] not in parts)
    parts.update({name: part for name, (part, _) in benchmark.split_groups(dict(sizes)).items()})
    return sorted((corpus_of[unit], unit, group[unit], parts[group[unit]]) for unit in texts), sorted(leaks)


def save(rows: list[Row], leaks: list[tuple[str, str, str]], path: Path = PARTITION, leaks_path: Path = LEAKS) -> None:
    # Without date or name in the header, the same data give the same file.
    with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as file:
        file.write(b"corpus\tunidad\tgrupo\tparte\n")
        file.write("".join("\t".join(row) + "\n" for row in rows).encode("utf-8"))
    leaks_path.write_text("corpus\tunidad\n" + "".join(f"{corpus}\t{unit}\n" for corpus, unit, _ in leaks),
                          encoding="utf-8", newline="\n")


def load(path: Path = PARTITION) -> dict[str, str]:
    """Return ``{unit: part}``."""
    with gzip.open(path, "rt", encoding="utf-8") as file:
        next(file)
        return {unit: part for _, unit, _, part in (line.rstrip("\n").split("\t") for line in file)}


def frozen_tanaka() -> dict[str, str]:
    return {unit: part for corpus, unit, _, part, _ in benchmark.load_partition() if corpus == "tanaka"}


def frozen_aozora() -> dict[str, str]:
    return {unit: part for corpus, unit, _, part, _ in benchmark.load_partition() if corpus == "aozora"}
