"""Training of the words that MeCab splits (needs ml/)."""
from collections import Counter

from ml import joined_words as jw


def test_vocabulary_keeps_words_with_one_reading_and_drops_numbers():
    counts = Counter({("t", "train", "魚市場", "うおいちば"): 3, ("t", "train", "二日間", "ふつかかん"): 9,
                      ("t", "train", "社会人", "しゃかいじん"): 2, ("t", "dev", "世界中", "せかいじゅう"): 9})
    assert jw.vocabulary(counts, ("train",)) == {"魚市場": {"うおいちば": 3}}


def test_vocabulary_drops_readings_against_the_preferred_ones():
    counts = Counter({("t", "train", "日本人", "にほんじん"): 5, ("t", "train", "日本人", "にっぽんじん"): 5})
    assert jw.vocabulary(counts, ("train",)) == {"日本人": {"にほんじん": 5}}


def test_valid_readings_join_the_words_of_the_reference():
    reference = {0: (1, ["うお", "さかな"]), 1: (3, ["いちば"])}
    assert jw.valid_readings(reference, 0, 3) == {jw.same_sound("うおいちば"), jw.same_sound("さかないちば")}
    assert jw.valid_readings(reference, 0, 2) is None


def test_export_keeps_the_fields_of_the_other_model(tmp_path):
    path = tmp_path / "m.json"
    path.write_text('{"tipo":"svm-candidatas","palabras":{"古":{"ふる":1}}}', encoding="utf-8")
    size = jw.export({"palabras": {"魚市場": {"うおいちば": 3}}}, path)
    assert path.read_text(encoding="utf-8") == '{"tipo":"svm-candidatas","palabras":{"魚市場":{"うおいちば":3}}}'
    assert size == path.stat().st_size
