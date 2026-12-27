"""Sentences written by Mistral, without calling the API."""
import json

import pytest

from ml import benchmark, clean_partition, own_sentences
from ml.clean import Example
from ml.decisions import DecisionRecorder

KNOWN = {"方": ["ほう", "かた"], "犬": ["いぬ"]}


def example(sentence, reading):
    return Example("propias", "u", sentence, 0, 1, "方", reading, "ほう", ())


def test_worst_words_need_two_known_readings():
    assert own_sentences.worst_words(["方", "犬", "犬", "方"], [False, False, False, True], KNOWN) == ["方"]


def test_only_sentences_read_as_asked_are_kept(tmp_path):
    class Reader:
        def ask(self, system, user, temperature):
            assert "かた" in user and "corpus" not in user
            rows = [json.loads(line) for line in user.splitlines()]
            return "\n".join(json.dumps({"id": row["id"], "reading": "かた"}) for row in rows)

    examples = [example(f"方{n}", "かた") for n in range(12)] + [example("方だ", "ほう")]
    kept = own_sentences.confirmed(Reader(), examples, KNOWN, tmp_path / "a.jsonl", lambda text: None)
    assert len(kept) == own_sentences.KEPT and {item.reading for item in kept} == {"かた"}


@pytest.mark.mecab
def test_long_repeated_or_leaked_sentences_are_dropped():
    pytest.importorskip("fugashi")
    from collections import Counter

    leaked = "昨日この方と一緒に駅前の新しい店で晩ご飯を食べました。"
    texts = ["この方が先生です。", "この方が先生です。", "この方は" + "とても" * 20 + "親切だ。", "犬がいる。", leaked]
    discards = Counter()
    kept = own_sentences.usable("方", "かた", texts, DecisionRecorder(), benchmark.Watch({"dev": [leaked]}),
                                own_sentences.Evidence([]), set(), discards)
    assert [item.sentence for item in kept] == ["この方が先生です。"] and sum(discards.values()) == 4


def test_sentences_that_the_corpora_contradict_are_detected():
    rows = [["tatoeba", "train", "0", "他の人", "0", "1", "他", reading, "ほか", ""] for reading in ["ほか"] * 40 + ["た"] * 3]
    evidence = own_sentences.Evidence([*rows, ["aozora", "train", "0", "他の", "0", "1", "他", "ひと", "ほか", ""]])
    item = Example("propias", "u", "他の本", 0, 1, "他", "た", "ほか", ())
    assert evidence.contradicts(item) and not evidence.contradicts(item._replace(reading="ほか"))
    assert not evidence.contradicts(item._replace(sentence="他、本"))
    assert evidence.readings("他") == ["ほか"]


@pytest.mark.skipif(not own_sentences.SENTENCES.exists(), reason="falta propias.tsv")
def test_own_sentences_are_leak_free():
    watch = clean_partition.watcher()
    rows = [line.split("\t") for line in own_sentences.SENTENCES.read_text(encoding="utf-8").splitlines()[1:]]
    assert rows and all(text[int(start):int(end)] == chunk for _, text, start, end, chunk, _ in rows)
    assert not [row[1] for row in rows if watch.search(row[1])]
