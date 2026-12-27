"""Rules before translating: names, places, numbers and years that the model does not know how to translate."""

import pytest

from furiganar.readings import tokens
from furiganar.translation import Translator, normalize_japanese
from furiganar.translation_rules import protect, restore, rewrite

pytestmark = pytest.mark.mecab
pytest.importorskip("fugashi")


def protected(sentence):
    sentence = rewrite(normalize_japanese(sentence))
    return protect(sentence, tokens(sentence))


def names(sentence):
    return list(protected(sentence).stand_ins.values())


class ScriptedDecoder:
    """Translates each sentence to what the test sets."""

    def __init__(self, translations):
        self.translations = translations
        self.calls = []

    def decode(self, sentences, **options):
        self.calls.append(list(sentences))
        return [self.translations[sentence] for sentence in sentences]

    def pieces(self, translation):
        return translation.split()


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("全日空と日本航空の便です。", ["ANA", "Japan Airlines"]),
        ("関越自動車道は渋滞している。", ["the Kan-etsu Expressway"]),
        ("東名高速道路は渋滞している。", ["the Tomei Expressway"]),
        ("国連の会議に出た。", ["the United Nations"]),
        ("埼玉県で雨が降った。", ["Saitama Prefecture"]),
        ("毎日新聞によると、雨だ。", ["the Mainichi Shimbun"]),
    ],
)
def test_known_names_keep_their_english_name(sentence, english):
    assert names(sentence) == english


@pytest.mark.parametrize(
    "sentence",
    ["首長国連邦へ行く。", "ロンドン警視庁が発表した。", "今日産まれた子。", "今日航空券を買った。", "父は毎日新聞を読みます。",
     "工場では日産100台を作る。"],
)
def test_a_name_inside_other_words_is_not_replaced(sentence):
    assert names(sentence) == []


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("福田康夫が会見した。", ["Yasuo Fukuda"]),
        ("田中さんは元気です。", ["Tanaka"]),
        ("佐藤容疑者を逮捕した。", ["Sato"]),
        ("陽子は原子核にある。", []),
        ("田中は元気です。", []),
        ("福田康夫（ふくだやすお）が会見した。", []),
    ],
)
def test_people_are_replaced_only_with_full_name_or_title(sentence, english):
    assert names(sentence) == english


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("射水市で火事があった。", ["Imizu"]),
        ("世田谷区に住んでいる。", ["Setagaya Ward"]),
        ("射水で火事があった。", []),
        ("太平洋を渡る。", []),
        ("大阪市に住んでいる。", []),
        ("北京市に住んでいる。", []),
    ],
)
def test_places_are_replaced_only_with_their_suffix(sentence, english):
    assert names(sentence) == english


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("品川駅で降りる。", ["Shinagawa Station"]),
        ("那覇空港に着いた。", ["Naha Airport"]),
        ("高坂サービスエリアは混んでいる。", ["Takasaka Service Area"]),
        ("綾瀬スマートインターチェンジの近く。", ["Ayase Smart Interchange"]),
        ("乗客は西国分寺駅へ避難した。", ["Nishi-Kokubunji Station"]),
        ("羽田空港に着いた。", ["Haneda Airport"]),
        ("駅前で会う。", []),
        ("東京駅で会う。", []),
    ],
)
def test_stations_airports_and_service_areas_keep_their_name(sentence, english):
    assert names(sentence) == english


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("1億2,400万人が見た。", ["124 million"]),
        ("3兆円を使う。", ["3 trillion"]),
        ("25億ドルだ。", ["2.5 billion"]),
        ("1.5万人が来た。", ["15,000"]),
        ("3万5千人が来た。", ["35,000"]),
        ("5千万円を払う。", ["50 million"]),
        ("三千五百万人が見た。", ["35 million"]),
        ("1億2345万6789人だ。", ["123,456,789"]),
        ("1万分の1の地図。", []),
        ("数十万人が来た。", []),
        ("第3万号。", []),
    ],
)
def test_large_numbers_become_million_billion_or_trillion(sentence, english):
    assert names(sentence) == english


@pytest.mark.parametrize(
    "sentence, western",
    [
        ("昭和39年に生まれた。", "1964年に生まれた。"),
        ("平成二十年の夏。", "2008年の夏。"),
        ("令和元年です。", "2019年です。"),
        ("平成20年(2008年)に始まった。", "2008年に始まった。"),
        ("昭和70年です。", "昭和70年です。"),
        ("昭和50年代です。", "昭和50年代です。"),
        ("昭和の家。", "昭和の家。"),
    ],
)
def test_era_years_become_western_years_for_the_model(sentence, western):
    assert rewrite(normalize_japanese(sentence)) == western


@pytest.mark.parametrize(
    "sentence, percentage",
    [
        ("七割が賛成した。", "70%が賛成した。"),
        ("3割5分引きです。", "35%引きです。"),
        ("割合が高い。", "割合が高い。"),
        ("皿を2つに割る。", "皿を2つに割る。"),
    ],
)
def test_tenths_become_percentages_for_the_model(sentence, percentage):
    assert rewrite(sentence) == percentage


@pytest.mark.parametrize(
    "sentence, digits",
    [
        ("四十分かかる。", "40分かかる。"),
        ("百二十人が来た。", "120人が来た。"),
        ("一九六四年のことだ。", "1964年のことだ。"),
        ("二〇一五年のことだ。", "2015年のことだ。"),
        ("十分です。", "十分です。"),
        ("二三日休む。", "二三日休む。"),
        ("十二三人いた。", "十二三人いた。"),
        ("十人十色だ。", "十人十色だ。"),
        ("百人一首で遊ぶ。", "百人一首で遊ぶ。"),
        ("数十人がいた。", "数十人がいた。"),
        ("二億三千万円だ。", "二億三千万円だ。"),
        ("百分の一だ。", "百分の一だ。"),
        ("一人で行く。", "一人で行く。"),
    ],
)
def test_kanji_numbers_before_a_counter_become_digits(sentence, digits):
    assert rewrite(sentence) == digits
    assert rewrite(digits) == digits


@pytest.mark.parametrize(
    "sentence, english",
    [
        ("年末年始は家にいる。", ["the New Year holidays"]),
        ("お盆に帰省する。", ["the Obon holidays"]),
        ("大型連休が始まる。", ["the long holidays"]),
        ("お盆にお茶をのせて運ぶ。", []),
    ],
)
def test_holidays_keep_their_name(sentence, english):
    assert names(sentence) == english


def test_a_stand_in_already_in_the_sentence_is_not_used():
    result = protected("全日空でパリへ行く。")
    assert result.text == "ロンドンでパリへ行く。"
    assert result.stand_ins == {"London": "ANA"}


def test_the_same_name_has_only_one_stand_in():
    result = protected("全日空は全日空だ。")
    assert result.text == "パリはパリだ。"
    assert result.stand_ins == {"Paris": "ANA"}


def test_a_name_stays_when_there_are_no_stand_ins_left():
    result = protected("田中さん、佐藤さん、鈴木さん、高橋さん、伊藤さん、渡辺さん。")
    assert len(result.stand_ins) == 5
    assert "渡辺さん" in result.text


@pytest.mark.parametrize(
    "translation, stand_ins, english",
    [
        ("Paris is busy.", {"Paris": "the Tomei Expressway"}, "The Tomei Expressway is busy."),
        ("I took the Paris.", {"Paris": "the Chuo Line"}, "I took the Chuo Line."),
        ("Paris Prefecture", {"Paris": "Saitama Prefecture"}, "Saitama Prefecture"),
        ("The Christmas holidays begin.", {"Christmas": "the Obon holidays"}, "The Obon holidays begin."),
        ("Paris and London", {"Paris": "London", "London": "Paris"}, "London and Paris"),
        ("37 people", {"37": "124 million"}, "124 million people"),
        ("37,000 people", {"37": "124 million"}, None),
        ("The Parisian went.", {"Paris": "ANA"}, None),
        ("The highway is busy.", {"Paris": "the Tomei Expressway"}, None),
    ],
)
def test_restores_the_names_or_reports_that_one_is_lost(translation, stand_ins, english):
    assert restore(translation, stand_ins) == english


def test_a_lost_stand_in_translates_the_original_sentence():
    decoder = ScriptedDecoder({
        "パリは四角い。": "It is square.", "パリは丸い。": "Paris is round.",
        "全日空は四角い。": "All-day is square.",
    })
    paragraph = "全日空は四角い。全日空は丸い。"
    assert Translator(decoder).translate(paragraph) == "All-day is square. ANA is round."
    assert decoder.calls == [["パリは四角い。", "パリは丸い。"], ["全日空は四角い。"]]


def test_a_lost_stand_in_is_tried_again_with_the_dictionary_names_only():
    decoder = ScriptedDecoder({
        "パリでロンドンへ行く。": "I go by Paris.", "パリで那覇空港へ行く。": "I go to the airport by Paris.",
    })
    assert Translator(decoder).translate("全日空で那覇空港へ行く。") == "I go to the airport by ANA."
    assert decoder.calls == [["パリでロンドンへ行く。"], ["パリで那覇空港へ行く。"]]


def test_a_sentence_without_names_or_numbers_does_not_change():
    result = protected("黒い猫が窓の外を見ている。")
    assert result.text == "黒い猫が窓の外を見ている。"
    assert result.stand_ins == {}
