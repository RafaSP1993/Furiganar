"""Character type (文字種変換) and search normalization."""

import pytest

from furiganar.conversion import (
    CHARACTER_TYPES,
    convert,
    normalize_for_search,
    search_tables,
    to_fullwidth,
    to_halfwidth,
    to_hiragana,
    to_katakana,
)


def test_hiragana_to_katakana():
    assert to_katakana("ひらがなとカタカナ") == "ヒラガナトカタカナ"
    assert to_katakana("ぁゃっゔゝゞ") == "ァャッヴヽヾ"


def test_katakana_to_hiragana():
    assert to_hiragana("カタカナ、ヴァイオリン。") == "かたかな、ゔぁいおりん。"
    assert to_hiragana("ヽヾ") == "ゝゞ"


def test_halfwidth_katakana_to_hiragana():
    assert to_hiragana("ｶﾞｯｺｳ") == "がっこう"


def test_non_kana_is_unchanged():
    text = "漢字ABC１２３、。ー"
    assert to_katakana(text) == text
    assert to_hiragana(text) == text


def test_small_ke_and_ka_are_not_converted_to_hiragana():
    assert to_hiragana("一ヶ月と三ヵ所") == "一ヶ月と三ヵ所"


def test_kana_round_trip():
    text = "あいうえおがぎぐげごぱぴぷぺぽゃゅょっ"
    assert to_hiragana(to_katakana(text)) == text


def test_ascii_to_fullwidth():
    assert to_fullwidth("ABC xyz 0123!?") == "ＡＢＣ　ｘｙｚ　０１２３！？"


def test_halfwidth_katakana_to_fullwidth_joins_voiced_marks():
    assert to_fullwidth("ｶﾞｲｺｸｺﾞ ﾊﾟﾝ ｳﾞ") == "ガイコクゴ　パン　ヴ"


def test_halfwidth_punctuation_to_fullwidth():
    assert to_fullwidth("｢ｺｰﾋｰ｣､｡･") == "「コーヒー」、。・"


def test_standalone_voiced_mark():
    assert to_fullwidth("ﾞあ") == "゛あ"


def test_to_halfwidth():
    assert to_halfwidth("ＡＢＣ　１２３！") == "ABC 123!"
    assert to_halfwidth("ガイコクゴ") == "ｶﾞｲｺｸｺﾞ"
    assert to_halfwidth("パン") == "ﾊﾟﾝ"
    assert to_halfwidth("ヴァ") == "ｳﾞｧ"


def test_halfwidth_leaves_hiragana_kanji_and_japanese_punctuation():
    text = "漢字とひらがな、「かぎ」。・"
    assert to_halfwidth(text) == text


def test_long_dash_only_after_katakana():
    assert to_halfwidth("コーヒー") == "ｺｰﾋｰ"
    assert to_halfwidth("すごーい") == "すごーい"


def test_katakana_without_halfwidth_form_is_unchanged():
    assert to_halfwidth("ヮヰヱヵヶ") == "ヮヰヱヵヶ"


@pytest.mark.parametrize("text", ["ABC 123", "ガイコクゴ", "パン　コーヒー", "ヴァイオリン"])
def test_width_round_trip(text):
    assert to_fullwidth(to_halfwidth(text)) == to_fullwidth(text)


def test_convert():
    assert [convert("かナA", character_type) for character_type in CHARACTER_TYPES] == [
        "かなA",
        "カナA",
        "かナＡ",
        "かﾅA",
    ]
    with pytest.raises(ValueError):
        convert("a", "cursiva")


def test_empty_text():
    assert all(convert("", character_type) == "" for character_type in CHARACTER_TYPES)


def test_no_options_change_nothing():
    text = "ＡＢＣガｶﾞカナかな"
    assert normalize_for_search(text, False, False) == text


def test_ignore_width():
    normalize = lambda text: normalize_for_search(text, True, False)  # noqa: E731
    assert normalize("ＡＢＣ１２") == normalize("ABC12")
    assert normalize("ガイコクゴ") == normalize("ｶﾞｲｺｸｺﾞ")
    assert normalize("　") == normalize(" ")
    assert normalize("カナ") != normalize("かな")


def test_ignore_kana():
    normalize = lambda text: normalize_for_search(text, False, True)  # noqa: E731
    assert normalize("カタカナ") == normalize("かたかな")
    assert normalize("ガ") == normalize("が")
    assert normalize("ＡＢ") != normalize("AB")


def test_ignore_both():
    normalize = lambda text: normalize_for_search(text, True, True)  # noqa: E731
    assert normalize("ｶﾞｯｺｳ") == normalize("がっこう") == normalize("ガッコウ")


def test_tables_are_letter_by_letter():
    tables = search_tables()
    assert all(len(char) == 1 for char in tables["ancho"]) and all(len(char) == 1 for char in tables["kana"])
    assert all(len(value) == 1 for value in tables["kana"].values())
    assert all(1 <= len(value) <= 2 for value in tables["ancho"].values())


def test_tables_can_be_sent_to_the_editor():
    import json

    tables = search_tables()
    assert json.loads(json.dumps(tables)) == tables
    assert len(json.dumps(tables)) < 20000
