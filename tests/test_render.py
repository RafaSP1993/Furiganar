from furiedit.readings import Segment
from furiedit.render import (
    align_kana,
    furiganize_html,
    ime_furigana,
    ruby_html,
    text_furigana,
    to_html,
)


def test_ruby_html():
    assert ruby_html("生", " なま ") == "<ruby>生<rt>なま</rt></ruby>"


def test_ruby_html_empty_reading_drops_furigana():
    assert ruby_html("生", "  ") == "生"


def test_ruby_html_escapes():
    assert ruby_html("<b>", "a&b") == "<ruby>&lt;b&gt;<rt>a&amp;b</rt></ruby>"


def fake_analyzer(text):
    """Assign a fixed reading to every kanji character."""
    return [Segment(c, "x") if "一" <= c <= "鿿" else Segment(c) for c in text]


def test_to_html():
    segs = [Segment("漢字", "かんじ"), Segment("を")]
    assert to_html(segs) == "<ruby>漢字<rt>かんじ</rt></ruby>を"


def test_to_html_escapes():
    assert to_html([Segment("a<b&c")]) == "a&lt;b&amp;c"


def test_preserves_tags():
    html = "日<div>本</div><br>"
    assert furiganize_html(html, fake_analyzer) == (
        "<ruby>日<rt>x</rt></ruby><div><ruby>本<rt>x</rt></ruby></div><br>"
    )


def test_does_not_duplicate_ruby():
    html = "<ruby>漢<rt>かん</rt></ruby>字"
    assert furiganize_html(html, fake_analyzer) == (
        "<ruby>漢<rt>かん</rt></ruby><ruby>字<rt>x</rt></ruby>"
    )


def test_text_without_kanji_unchanged():
    html = "あ&amp;い<div>テスト</div>"
    assert furiganize_html(html, fake_analyzer) == html


def test_entities():
    assert furiganize_html("日&lt;", fake_analyzer) == "<ruby>日<rt>x</rt></ruby>&lt;"


def test_text_furigana():
    assert text_furigana("日本", fake_analyzer) == "<ruby>日<rt>x</rt></ruby><ruby>本<rt>x</rt></ruby>"


def test_text_furigana_without_kanji():
    assert text_furigana("ひらがな", fake_analyzer) is None


def pairs(text, kana):
    segments = align_kana(text, kana)
    return segments and [(s.text, s.ruby) for s in segments]


def test_align_ambiguous_reading():
    assert pairs("辛い", "からい") == [("辛", "から"), ("い", None)]
    assert pairs("辛い", "つらい") == [("辛", "つら"), ("い", None)]


def test_align_kanji_only():
    assert pairs("日本語", "にほんご") == [("日本語", "にほんご")]


def test_align_okurigana():
    assert pairs("食べる", "たべる") == [("食", "た"), ("べる", None)]
    assert pairs("取り扱う", "とりあつかう") == [
        ("取", "と"), ("り", None), ("扱", "あつか"), ("う", None),
    ]


def test_align_phrase():
    assert pairs("今日は天気がいい", "きょうはてんきがいい") == [
        ("今日", "きょう"), ("は", None), ("天気", "てんき"), ("がいい", None),
    ]


def test_align_katakana_punctuation_and_numbers():
    assert pairs("コーヒーを飲む。", "こーひーをのむ。") == [
        ("コーヒーを", None), ("飲", "の"), ("む。", None),
    ]
    assert pairs("３人", "3にん") == [("３", None), ("人", "にん")]


def test_align_without_kanji():
    assert align_kana("ひらがな", "ひらがな") is None


def test_align_mismatch():
    assert align_kana("食べる", "のむ") is None
    assert align_kana("辛い", "") is None
    assert align_kana("東京", "toukyou") is None


def test_align_ambiguous_split():
    assert align_kana("母は歯が", "ははははが") is None


def fake_mecab(readings):
    """Build an analyzer with fixed splits and readings."""
    return lambda text: [Segment(t, r) for t, r in readings]


def test_ime_wins_over_dictionary():
    analyzer = fake_mecab([("辛", "から"), ("い", None)])
    assert ime_furigana("辛い", "つらい", analyzer) == "<ruby>辛<rt>つら</rt></ruby>い"


def test_ime_equal_to_dictionary_uses_its_splits():
    analyzer = fake_mecab([("天気", "てんき"), ("予報", "よほう")])
    assert ime_furigana("天気予報", "てんきよほう", analyzer) == (
        "<ruby>天気<rt>てんき</rt></ruby><ruby>予報<rt>よほう</rt></ruby>"
    )


def test_ime_prediction_uses_dictionary():
    analyzer = fake_mecab([("日本語", "にほんご")])
    assert ime_furigana("日本語", "にほ", analyzer) == "<ruby>日本語<rt>にほんご</rt></ruby>"


def test_ime_without_kana_or_match_uses_dictionary():
    analyzer = fake_mecab([("食", "た"), ("べる", None)])
    expected = "<ruby>食<rt>た</rt></ruby>べる"
    assert ime_furigana("食べる", "", analyzer) == expected
    assert ime_furigana("食べる", None, analyzer) == expected
    assert ime_furigana("食べる", "のむ", analyzer) == expected


def test_ime_without_kanji():
    assert ime_furigana("ひらがな", "ひらがな", fake_mecab([("ひらがな", None)])) is None
