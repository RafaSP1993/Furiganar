"""Rules of the common cleaning."""
import pytest

from ml.clean import Cleaner, Spelling, cut, rare_readings
from ml.clean_corpora import Sentence

SPELLING = Spelling({"続": {"つづ": 20}, "尋": {"たず": 20, "たづ": 1}, "橋": {"はし": 30}, "埋": {"うづ": 1}})


def test_di_and_du_follow_the_usual_spelling():
    assert SPELLING.usual("続", "つず", "つず") == "つづ"
    assert SPELLING.usual("尋", "たず", "たず") == "たず"
    assert SPELLING.usual("尋", "たづ", "たず") == "たず"


def test_few_examples_of_a_spelling_leave_it_to_mecab():
    assert SPELLING.usual("埋", "うづ", "うず") == "うず"
    assert SPELLING.usual("埋", "うづ", "う") == "うづ"


def test_long_chunks_are_cut_like_the_app():
    spans = {(0, 2): "とうきょう", (2, 4): "だいがく"}
    assert cut(0, 4, "とうきょうだいがく", spans) == [(0, 2, "とうきょう"), (2, 4, "だいがく")]
    assert cut(0, 4, "とうけいだいがく", spans) == [(0, 2, "とうけい"), (2, 4, "だいがく")]
    assert cut(0, 4, "ひがしおおまなび", spans) is None
    assert cut(1, 4, "きょうだいがく", spans) is None


def test_readings_under_the_limit_are_rare_only_if_no_other_corpus_has_them():
    counts = {"a": {"人": {"ひと": 1000, "とり": 1, "たり": 1}}, "b": {"人": {"たり": 1}}}
    assert rare_readings(counts) == {("a", "人", "とり")}


@pytest.mark.mecab
def test_tanaka_counters_after_a_number_are_dropped():
    pytest.importorskip("fugashi")
    cleaner = Cleaner(SPELLING)
    assert cleaner.clean(Sentence("tanaka", "u", "鉛筆が3本ある。", [(4, 5, "ほん")])) == []


@pytest.mark.mecab
def test_ndl_drops_readings_that_only_differ_in_voicing():
    pytest.importorskip("fugashi")
    cleaner = Cleaner(SPELLING)
    assert cleaner.clean(Sentence("ndl", "u", "橋を渡る", [(0, 1, "ばし"), (2, 3, "わた")]))[0].chunk == "渡"
    assert cleaner.discards["ndl: solo difiere en sonoras"] == 1


@pytest.mark.mecab
@pytest.mark.parametrize("corpus", ["tatoeba", "ita", "rohan", "ndl", "aozora"])
def test_every_corpus_goes_through_the_same_cleaning(corpus):
    pytest.importorskip("fugashi")
    cleaner = Cleaner(SPELLING)
    [example] = cleaner.clean(Sentence(corpus, "u", "話が続く", [(0, 1, "はなし"), (2, 3, "つず")]))[1:]
    assert example.reading == "つづ" and example.chunk == "続"
    assert cleaner.clean(Sentence(corpus, "u", "花をうゑる", [(0, 1, "はな")])) == []
    assert cleaner.clean(Sentence(corpus, "u", "猫と犬", [(0, 1, "ねこ")])) == []
    assert cleaner.discards[f"{corpus}: frase con kanji sin lectura"] == 1
