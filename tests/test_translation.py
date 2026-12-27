"""Translation without Qt: sentences, normalization, repetitions and missing models."""

import pytest

from furiganar.translation import (
    MAX_SENTENCE,
    MODEL_FILES,
    MODEL_PATH,
    RETRY,
    MissingModelError,
    Translator,
    TranslatorProvider,
    normalize_japanese,
    split_sentences,
)


class FakeDecoder:
    """Translates a sentence to ``<sentence>``, or to what the test sets for the first try."""

    def __init__(self, first_try=None):
        self.first_try = first_try or {}
        self.calls = []

    def decode(self, sentences, **options):
        self.calls.append((list(sentences), options))
        if options:
            return [f"<{s}>" for s in sentences]
        return [self.first_try.get(s, f"<{s}>") for s in sentences]

    def pieces(self, translation):
        return list(translation)


def translate(paragraph, decoder=None):
    return Translator(decoder or FakeDecoder()).translate(paragraph)


@pytest.mark.parametrize(
    "text, sentences",
    [
        ("今日は雨だ。明日は晴れる！本当？", ["今日は雨だ。", "明日は晴れる！", "本当？"]),
        ("本当！？すごい", ["本当！？", "すごい"]),
        ("「行くよ。待ってて。」と言った。帰る。", ["「行くよ。待ってて。」と言った。", "帰る。"]),
        ("（雨。）『本。』だ。", ["（雨。）『本。』だ。"]),
        ("句読点のない文", ["句読点のない文"]),
        ("閉じない「かぎ。次の文。", ["閉じない「かぎ。次の文。"]),
        ("", []),
    ],
)
def test_splits_sentences_without_losing_text(text, sentences):
    assert split_sentences(text) == sentences
    assert "".join(sentences) == text


@pytest.mark.parametrize(
    "text",
    [
        "「" + "長い文だ。" * 60 + "」と言った。",
        "と言ったので、" * 60,
        "漢" * (2 * MAX_SENTENCE + 5),
    ],
)
def test_a_very_long_sentence_is_cut_without_losing_text(text):
    sentences = split_sentences(text)
    assert "".join(sentences) == text
    assert max(map(len, sentences)) <= MAX_SENTENCE


def test_only_a_translation_that_repeats_itself_is_translated_again():
    long_sentence = "とても長い訳になる文です。"
    decoder = FakeDecoder({"犬。": "no no no no", "猫。": "a cat", long_sentence: "abcdefghij" * 20})
    assert translate("犬。猫。" + long_sentence, decoder) == f"<犬。> a cat <{long_sentence}>"
    assert decoder.calls == [(["犬。", "猫。", long_sentence], {}), (["犬。", long_sentence], RETRY)]


def test_normalizes_japanese_for_the_model_without_changing_the_document():
    paragraph = "２０歳の\u200bＡさん は ｶﾞｷﾞ｡本当?"
    decoder = FakeDecoder()
    translate(paragraph, decoder)
    assert decoder.calls[0][0] == ["20歳のAさんはガギ。", "本当？"]
    assert paragraph == "２０歳の\u200bＡさん は ｶﾞｷﾞ｡本当?"


@pytest.mark.parametrize("text", ["２０ ｶﾞ!", "「本」 （か\u3099） 、。", "漢字かなカナ々〇ー"])
def test_normalizing_twice_changes_nothing_more(text):
    once = normalize_japanese(text)
    assert normalize_japanese(once) == once


def test_copies_paragraphs_without_japanese():
    decoder = FakeDecoder()
    for paragraph in ("Hello,  world!", "１２３　…", "※ ※ ※", "https://example.com/?a=1"):
        assert translate(paragraph, decoder) == paragraph
    assert decoder.calls == []


def test_a_sentence_without_japanese_is_not_sent_to_the_model():
    decoder = FakeDecoder()
    assert translate("Hello！犬。", decoder) == "Hello！ <犬。>"
    assert decoder.calls == [(["犬。"], {})]


def test_keeps_line_breaks_inside_a_paragraph():
    assert translate("犬。猫。\n\n鳥") == "<犬。> <猫。>\n\n<鳥>"


@pytest.fixture
def model_folder(tmp_path):
    for name in MODEL_FILES:
        (tmp_path / name).write_bytes(b"x")
    return tmp_path


@pytest.mark.parametrize("name", MODEL_FILES)
def test_a_missing_model_file_is_reported(model_folder, name):
    provider = TranslatorProvider(model_folder, load=lambda folder: FakeDecoder())
    (model_folder / name).rename(model_folder / "moved")
    with pytest.raises(MissingModelError):
        provider.translate("犬。")
    (model_folder / "moved").rename(model_folder / name)
    assert provider.translate("犬。") == "<犬。>"


def test_a_damaged_model_is_reported_as_missing(model_folder):
    pytest.importorskip("ctranslate2")
    pytest.importorskip("sentencepiece")
    with pytest.raises(MissingModelError):
        TranslatorProvider(model_folder).translate("犬。")


def test_the_model_is_loaded_once_with_the_first_translation(model_folder):
    loaded = []

    def load(folder):
        loaded.append(folder)
        return FakeDecoder()

    provider = TranslatorProvider(model_folder, load)
    assert loaded == []
    provider.translate("犬。")
    provider.translate("猫。")
    assert loaded == [model_folder]


@pytest.mark.slow
def test_translation_works_with_real_model():
    if not (MODEL_PATH / "model.bin").is_file():
        pytest.skip("the model is not in src/furiganar/translation_models/en")
    translation = TranslatorProvider().translate("黒い猫がいます。\n" + "東京へ行って寿司を食べたのでとても楽しかったし" * 30)
    first, second = translation.split("\n")
    assert "black" in first.lower() and "cat" in first.lower()
    assert second
