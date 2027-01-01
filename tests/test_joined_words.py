"""Words that MeCab splits, joined by the model."""
import time

import pytest

from furiganar import joined_words, model, readings
from furiganar.joined_words import Piece, WordJoiner
from furiganar.readings import ReadingAnalyzer, Token, add_furigana

N, P = "名詞", "普通名詞"


def rubies(text):
    return [(s.text, s.ruby) for s in add_furigana(text) if s.ruby]


def joiner(words, weights, threshold=0.5):
    return WordJoiner(words, weights, 0.0, threshold)


def tokens_of(*words):
    out, pos = [], 0
    for word, reading in words:
        out.append(Token(pos, word, reading, word, N, P))
        pos += len(word)
    return out


FISH = [Piece(0, 1, "さかな"), Piece(1, 3, "しじょう")]
FISH_TOKENS = tokens_of(("魚", "サカナ"), ("市場", "シジョウ"))


@pytest.mark.mecab
@pytest.mark.parametrize("text, expected", [
    ("魚市場の近く", ("魚市場", "うおいちば")),
    ("世界中の人", ("世界中", "せかいじゅう")),
    ("仕事を今年中に終える", ("今年中", "ことしじゅう")),
    ("今日中に送る", ("今日中", "きょうじゅう")),
    ("児相への取材", ("児相", "じそう")),
    ("物価高の影響", ("物価高", "ぶっかだか")),
    ("旅行会社に電話した", ("旅行会社", "りょこうがいしゃ")),
    ("断捨離をした", ("断捨離", "だんしゃり")),
    ("最近の担々麺", ("担々麺", "たんたんめん")),
    ("腐女子の友達", ("腐女子", "ふじょし")),
    ("妊活を始める", ("妊活", "にんかつ")),
    ("掛け軸と羽毛布団", ("羽毛布団", "うもうぶとん")),
])
def test_word_that_mecab_splits_gets_one_reading(text, expected):
    pytest.importorskip("fugashi")
    assert expected in rubies(text)


@pytest.mark.mecab
@pytest.mark.parametrize("text, expected", [
    ("鶏肉を買う", ("鶏肉", "とりにく")),
    ("昼飯を食べた", ("昼飯", "ひるめし")),
    ("餃子の店", ("餃子", "ぎょうざ")),
    ("後払いにする", ("後払", "あとばら")),
])
def test_known_word_that_mecab_reads_wrong_gets_its_reading(text, expected):
    pytest.importorskip("fugashi")
    assert expected in rubies(text)


@pytest.mark.mecab
def test_model_leaves_unknown_words_to_mecab():
    pytest.importorskip("fugashi")
    assert rubies("禰豆子") == [("子", "こ")]
    assert rubies("市場へ行って") == [("市場", "いちば"), ("行", "い")]


def test_join_needs_the_threshold():
    words, weights = {"魚市場": {"うおいちば": 18}}, {"p=魚市場|うおいちば": 1.0}
    assert joiner(words, weights).join("魚市場", FISH, FISH_TOKENS) == [Piece(0, 3, "うおいちば")]
    assert joiner(words, weights, 1.5).join("魚市場", FISH, FISH_TOKENS) == []


def test_word_with_the_reading_of_its_pieces_is_not_a_candidate():
    words = {"魚市場": {"さかなしじょう": 18}}
    assert list(joined_words.candidates("魚市場", FISH, FISH_TOKENS, words)) == []


def test_rare_reading_is_not_a_candidate():
    words = {"魚市場": {"さかなしじょう": 100, "うおいちば": 5}}
    assert list(joined_words.candidates("魚市場", FISH, FISH_TOKENS, words)) == []


def test_overlapping_words_keep_the_most_likely_one():
    pieces = [Piece(0, 1, "あ"), Piece(1, 2, "い"), Piece(2, 3, "う")]
    tokens = tokens_of(("甲", "ア"), ("乙", "イ"), ("丙", "ウ"))
    words = {"甲乙": {"こうおつ": 9}, "乙丙": {"おつへい": 9}}
    weights = {"p=甲乙|こうおつ": 1.0, "p=乙丙|おつへい": 2.0}
    assert joiner(words, weights).join("甲乙丙", pieces, tokens) == [Piece(1, 3, "おつへい")]


def test_words_are_joined_only_when_their_pieces_touch():
    pieces = [Piece(0, 1, "さかな"), Piece(2, 4, "しじょう")]
    assert list(joined_words.spans("魚の市場", pieces, {"魚の市場": {}, "魚市場": {}})) == []


@pytest.mark.mecab
def test_counters_and_preferred_readings_go_before_the_model_words():
    pytest.importorskip("fugashi")
    assert ("本当", "ほんとう") not in rubies("1本当たり")
    assert ("三日", "みっか") in rubies("三日間の旅行")
    assert ("日本人", "にほんじん") in rubies("日本人です")
    assert readings._after_number("3日本", 1) and not readings._after_number("は日本", 1)


@pytest.mark.mecab
def test_joined_words_keep_the_text():
    pytest.importorskip("fugashi")
    for text in ("世界中の魚市場へ、今年中に行く。", "　今日中に 世界中へ\n送る", "世界中世界中"):
        assert "".join(s.text for s in add_furigana(text)) == text


@pytest.mark.mecab
def test_without_model_nothing_is_joined(tmp_path):
    pytest.importorskip("fugashi")
    analyzer = ReadingAnalyzer(model.ReadingModelProvider(tmp_path / "nada.json"))
    assert ("世界中", "せかいじゅう") not in [(s.text, s.ruby) for s in analyzer.add_furigana("世界中の人")]


def test_model_file_without_joined_words_still_loads():
    old = model.ReadingModel({"umbral": 0.5, "lexico": {}, "pesos": {}})
    assert old.joiner.join("魚市場", FISH, FISH_TOKENS) == []


@pytest.mark.mecab
def test_long_text_with_joined_words_is_fast():
    pytest.importorskip("fugashi")
    add_furigana("世界中")
    text = "世界中の人が魚市場の近くで野菜を買いました。" * 200
    start = time.perf_counter()
    add_furigana(text)
    assert time.perf_counter() - start < 5
