"""Partition of the openly licensed corpora and build of the training examples."""
import gzip
import json
from collections import Counter

import pytest

from ml import benchmark, choose_variant, clean_dataset, clean_partition
from ml import clean_corpora as corpora
from ml.clean import Cleaner, Example, Spelling
from ml.clean_corpora import Sentence

NO_WATCH = benchmark.Watch({"nada": []})
LONG = "昨日の夜は友達と一緒に駅前の新しい店で晩ご飯を食べました。"


def example(number, corpus="ndl", reading="かた"):
    return Example(corpus, "u", f"{number}の方", 2, 3, "方", reading, "ほう", ("pos=名詞|普通名詞",))


def test_tanaka_and_tatoeba_copies_share_group_and_count_once():
    sentences = [Sentence("tanaka", "tanaka:1", LONG, []), Sentence("tatoeba", "tatoeba:9", LONG, []),
                 Sentence("tatoeba", "tatoeba:8", "犬が庭で走っている。", [])]
    rows, leaks = clean_partition.build_groups(sentences, {"tanaka:1": "dev"}, NO_WATCH)
    by_unit = {unit: (group, part) for _, unit, group, part in rows}
    assert by_unit["tanaka:1"] == by_unit["tatoeba:9"] and by_unit["tatoeba:9"][1] == "dev" and leaks == []
    discards = Counter()
    kept = list(clean_dataset.unique([sentences[1], sentences[0]], set(), discards))
    assert [s.corpus for s in kept] == ["tatoeba"] and discards["tanaka: frase repetida"] == 1


def test_groups_close_to_a_measured_text_are_excluded():
    watch = benchmark.Watch({"dev": [LONG]})
    rows, leaks = clean_partition.build_groups([Sentence("tatoeba", "tatoeba:9", LONG, [])], {}, watch)
    assert rows[0][3] == clean_partition.EXCLUDED and [leak[1] for leak in leaks] == ["tatoeba:9"]


def test_ndl_part_depends_only_on_the_normalized_title():
    assert clean_partition.title_part("研究報告 第6回") == clean_partition.title_part("研究報告 第7回")


def test_smaller_cap_is_a_prefix_of_the_larger_one():
    examples = [example(number) for number in range(300)]
    reserves = {cap: [] for cap in (20, 50)}
    for cap, reserve in reserves.items():
        for item in examples:
            clean_dataset.keep_first(reserve, clean_dataset.order(item), clean_dataset.tail(item), cap)
    small, large = ([text for _, text in sorted(reserves[cap], reverse=True)] for cap in (20, 50))
    assert len(small) == 20 and large[:20] == small
    assert small == [clean_dataset.tail(item) for item in sorted(examples, key=clean_dataset.order)[:20]]


def test_skipped_examples_are_never_among_the_first():
    orders = sorted(clean_dataset.order(example(number)) for number in range(5000))
    limit = clean_dataset.last_useful_order(5000)
    assert orders[clean_dataset.MAXIMUM_CAP] < limit < orders[3 * clean_dataset.MAXIMUM_CAP]
    assert clean_dataset.last_useful_order(150) >= orders[-1]


def test_capped_corpora_need_the_minimum_to_add_a_reading():
    def words(number):
        counts = {"tanaka": {"train": {"方": Counter(ほう=5)}}, "ndl": {"train": {"方": Counter(かた=number)}}}
        return choose_variant.lexicon(counts, ("tanaka", "ndl"), ("train",))
    assert words(99) == {} and words(100) == {"方": {"かた": 100, "ほう": 5}}


def test_a_tie_goes_to_the_simplest_variant():
    base = [True] * 100
    assert choose_variant.choose({"V1": base[:97] + [False] * 3, "V2": base}) == "V1"
    assert choose_variant.choose({"V1": base[:90] + [False] * 10, "V2": base}) == "V2"


def test_training_reads_only_licensed_corpora():
    known = {*clean_dataset.CAPPED, *clean_partition.GROUPED, *clean_partition.ONLY_TRAIN}
    used = {corpus for sources in choose_variant.VARIANTS.values() for corpus in sources}
    assert used <= known and not used & {"kwdlc", "wikipedia"}


@pytest.mark.data
@pytest.mark.skipif(not clean_dataset.EXAMPLES.exists(), reason=f"falta ml/datos/{clean_dataset.EXAMPLES.name}")
def test_training_has_no_sentence_close_to_dev():
    watch = clean_partition.watcher()
    rows = [row for row in clean_dataset.read_rows() if row[0] != "tanaka_pd"]
    assert {row[0] for row in rows}.isdisjoint({"kwdlc", "wikipedia"})
    assert not [sentence for sentence in {row[3] for row in rows} if watch.search(sentence)]


@pytest.mark.slow
@pytest.mark.data
@pytest.mark.skipif(not (corpora.TATOEBA.exists() and corpora.TANAKA_PD.exists()), reason="faltan los corpus")
def test_clean_partition_matches(tmp_path):
    sentences = [*corpora.read_tanaka(), *corpora.read_tatoeba(), *corpora.read_public_domain_tanaka()]
    rows, leaks = clean_partition.build_groups(sentences, clean_partition.frozen_tanaka(), clean_partition.watcher())
    clean_partition.save(rows, leaks, tmp_path / "p.gz", tmp_path / "f.tsv")
    assert (tmp_path / "p.gz").read_bytes() == clean_partition.PARTITION.read_bytes()
    assert (tmp_path / "f.tsv").read_text(encoding="utf-8") == clean_partition.LEAKS.read_text(encoding="utf-8")


def test_dropped_examples_do_not_train(tmp_path, monkeypatch):
    path = tmp_path / "e.tsv.gz"
    with gzip.open(path, "wt", encoding="utf-8") as file:
        file.write(clean_dataset.COLUMNS)
        file.writelines(clean_dataset.row("train", 0, example(n, "tatoeba")) for n in range(2))
    doubts = tmp_path / "d.jsonl"
    doubts.write_text(json.dumps({"name": clean_dataset.name_of("tatoeba", "0の方", 2), "reading": "ほう"}) + "\n")
    monkeypatch.setattr(clean_dataset, "read_rows", lambda path=path, read=clean_dataset.read_rows: read(path))
    monkeypatch.setattr(clean_dataset, "DOUBTS", doubts)
    monkeypatch.setattr(clean_dataset, "EXTRA", {})
    assert [row[3] for row in clean_dataset.training_rows(clean_dataset.REVIEWS[1])] == ["1の方"]


@pytest.mark.mecab
def test_measured_corpora_keep_numbers_without_reading():
    pytest.importorskip("fugashi")
    found = Cleaner(Spelling({})).clean(Sentence("kwdlc", "u", "三人の話が続く", [(3, 4, "はなし")]))
    assert [(item.chunk, item.reading) for item in found] == [("話", "はなし")]


def test_model_is_pruned_until_it_fits(monkeypatch):
    weights = {f"rasgo{n}": n / 1000 for n in range(1000)}
    assert choose_variant.cm.cutoff_that_fits({}, weights) == 0.05
    monkeypatch.setattr(choose_variant.cm, "MAX_BYTES", choose_variant.cm.size_of({}, {}) + 9000)
    cutoff = choose_variant.cm.cutoff_that_fits({}, weights)
    size = [choose_variant.cm.size_of({}, choose_variant.cm.prune(weights, c)) for c in (cutoff, cutoff - 0.01)]
    assert size[0] <= choose_variant.cm.MAX_BYTES < size[1]


def test_tuning_ties_are_decided_by_tatoeba():
    good, worse = [True] * 100, [True] * 80 + [False] * 20
    answers = {"a": (good, choose_variant.Score(10, 5)), "b": (good[:99] + [False], choose_variant.Score(12, 5)),
               "c": (worse, choose_variant.Score(90, 0))}
    assert choose_variant.best_tuning(answers) == "b"
