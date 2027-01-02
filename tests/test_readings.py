import pytest

from furiganar.readings import Segment, kata_to_hira, split_okurigana


def test_kata_to_hira():
    assert kata_to_hira("ベンキョウ") == "べんきょう"
    assert kata_to_hira("ヴァ・ー") == "ゔぁ・ー"


def test_okurigana_final():
    assert split_okurigana("食べる", "タベル") == [("食", "た"), ("べる", None)]


def test_only_kanji():
    assert split_okurigana("勉強", "ベンキョウ") == [("勉強", "べんきょう")]


def test_interleaved_kana():
    assert split_okurigana("取り扱う", "トリアツカウ") == [
        ("取", "と"), ("り", None), ("扱", "あつか"), ("う", None),
    ]


def test_kana_prefix():
    assert split_okurigana("お茶", "オチャ") == [("お", None), ("茶", "ちゃ")]


def test_kana_inside_katakana_word():
    assert split_okurigana("消しゴム", "ケシゴム") == [
        ("消", "け"), ("しゴム", None),
    ]


def test_no_kanji():
    assert split_okurigana("テスト", "テスト") == [("テスト", None)]


def test_reading_that_does_not_fit():
    assert split_okurigana("食べる", "クウ") == [("食べる", "くう")]


@pytest.mark.mecab
def test_add_furigana_sentence():
    pytest.importorskip("fugashi")
    from furiganar.readings import add_furigana

    segs = add_furigana("漢字を勉強する。")
    assert segs == [
        Segment("漢字", "かんじ"),
        Segment("を"),
        Segment("勉強", "べんきょう"),
        Segment("する。"),
    ]


@pytest.mark.mecab
def test_nihongo_no_nippongo():
    pytest.importorskip("fugashi")
    from furiganar.readings import add_furigana

    joined_readings = "".join(s.ruby or "" for s in add_furigana("日本語"))
    assert joined_readings == "にほんご"


@pytest.mark.mecab
def test_watashi_no_watakushi():
    pytest.importorskip("fugashi")
    from furiganar.readings import add_furigana

    assert add_furigana("私は学生です。")[0] == Segment("私", "わたし")


@pytest.mark.mecab
def test_add_furigana_preserves_text():
    pytest.importorskip("fugashi")
    from furiganar.readings import add_furigana

    text = "今日は 食べる  ABC 123　テスト\n二行目"
    assert "".join(s.text for s in add_furigana(text)) == text


from furiganar import model, readings
from furiganar.readings import Token, add_furigana, candidate_readings, counter_reading


def fake_tokens(text, items):
    """Collect the tokens of items ((text, reading, base, type[, pos2])) found in text, in order."""
    out, pos = [], 0
    for t, reading, base, kind, *pos2 in items:
        i = text.find(t, pos)
        if i >= 0:
            out.append(Token(i, t, reading, base, kind, *pos2))
            pos = i + len(t)
    return out


def with_tokens(monkeypatch, *items):
    """Replace MeCab with a fixed list of (text, reading, base, type[, pos2])."""
    monkeypatch.setattr(readings, "tokens", lambda text: fake_tokens(text, items))


def pairs(segments):
    return [(s.text, s.ruby) for s in segments]


def test_preference_nihon(monkeypatch):
    with_tokens(monkeypatch, ("日本", "ニッポン", "日本", "名詞"), ("語", "ゴ", "語", "名詞"))
    assert pairs(add_furigana("日本語")) == [("日本", "にほん"), ("語", "ご")]


def test_preference_not_applied_in_nippon_ginko(monkeypatch):
    with_tokens(monkeypatch, ("日本", "ニッポン", "日本", "名詞"), ("銀行", "ギンコウ", "銀行", "名詞"))
    assert pairs(add_furigana("日本銀行")) == [("日本", "にっぽん"), ("銀行", "ぎんこう")]


def test_model_corrects_to_mecab(monkeypatch):
    with_tokens(
        monkeypatch,
        ("ドア", "ドア", "ドア", "名詞"), ("が", "ガ", "が", "助詞"),
        ("開い", "ヒライ", "開く", "動詞"), ("た", "タ", "た", "助動詞"),
    )
    assert pairs(add_furigana("ドアが開いた")) == [("ドアが", None), ("開", "あ"), ("いた", None)]
    assert pairs(add_furigana("ドアが開いた", use_model=False))[1] == ("開", "ひら")


def test_model_does_not_touch_unknown_readings(monkeypatch):
    with_tokens(monkeypatch, ("方", "ホウホウ", "方", "名詞"))
    assert pairs(add_furigana("方")) == [("方", "ほうほう")]
    with_tokens(monkeypatch, ("犬", "イヌ", "犬", "名詞"))
    assert "犬" not in model.load().lexicon
    assert pairs(add_furigana("犬")) == [("犬", "いぬ")]


def test_predict_with_real_model():
    m = model.load()

    def decide(text, word, mecab, *items):
        i = text.index(word)
        context_features = model.mecab_context(fake_tokens(text, items), text, i, i + len(word))
        return m.decide(model.canonical(word), mecab, context_features)

    assert decide("あの方はどなたですか。", "方", "ほう", ("あの", "アノ", "あの", "連体詞"), ("方", "ホウ", "方", N),
                  ("は", "ハ", "は", "助詞"), ("どなた", "ドナタ", "どなた", "代名詞")) == "かた"
    assert decide("右の方へ曲がってください。", "方", "ほう", ("右", "ミギ", "右", N), ("の", "ノ", "の", "助詞"),
                  ("方", "ホウ", "方", N), ("へ", "ヘ", "へ", "助詞")) == "ほう"
    assert decide("何を食べる？", "何", "なん", ("何", "ナン", "何", "代名詞"), ("を", "ヲ", "を", "助詞"),
                  ("食べる", "タベル", "食べる", "動詞")) == "なに"
    assert model.is_blocked("接尾辞", "人", readings.PREFERRED_READINGS)


def test_core():
    assert model.core("ドアが開いた", 3, 6) == (3, 4)
    assert model.core("１日", 0, 2) == (0, 2)


def test_candidate_readings():
    assert candidate_readings("辛", "つら")[:2] == ["つら", "から"]
    assert candidate_readings("開", "ひら")[:2] == ["ひら", "あ"]
    assert candidate_readings("犬", "いぬ") == ["いぬ"]
    assert candidate_readings("１日") == ["いちにち", "ついたち"]


@pytest.mark.mecab
def test_mecab_adds_readings_only_when_the_chunk_is_one_word():
    assert candidate_readings("中田", "なかた")[:2] == ["なかた", "なかだ"]
    assert candidate_readings("工夫", "くふう") == ["くふう", "こうふ"]
    assert candidate_readings("今後", "こんご") == ["こんご"]
    assert candidate_readings("東京", "とうきょう") == ["とうきょう"]


@pytest.mark.mecab
def test_mecab_adds_no_readings_for_a_single_kanji():
    assert candidate_readings("犬", "いぬ") == ["いぬ"]
    assert readings.analyzer().dictionary_readings("食べる") == []


N = "名詞"
SUF = "接尾辞"


def test_counter_12nichi(monkeypatch):
    with_tokens(monkeypatch, ("12", "１２", "12", N), ("日", "カ", "日", SUF), ("、", "、", "、", "補助記号"))
    assert pairs(add_furigana("12日、")) == [("12", None), ("日", "にち"), ("、", None)]


def test_counter_digits_split_differently(monkeypatch):
    with_tokens(monkeypatch, ("１", "イチ", "１", N), ("２日", "フツカ", "２日", N))
    assert pairs(add_furigana("１２日")) == [("１２", None), ("日", "にち")]
    with_tokens(monkeypatch, ("12日", "ジュウニニチ", "12日", N))
    assert pairs(add_furigana("12日")) == [("12", None), ("日", "にち")]


def test_counter_with_own_reading_goes_over_number(monkeypatch):
    with_tokens(monkeypatch, ("2", "２", "2", N), ("日", "カ", "日", SUF), ("目", "メ", "目", SUF))
    assert pairs(add_furigana("2日目")) == [("2日", "ふつか"), ("目", "め")]
    with_tokens(monkeypatch, ("２日", "フツカ", "２日", N))
    assert pairs(add_furigana("２日")) == [("２日", "ふつか")]


def test_counter_full_date(monkeypatch):
    with_tokens(
        monkeypatch,
        ("2026", "", "2026", N), ("年", "ネン", "年", SUF), ("11", "", "11", N), ("月", "ゲツ", "月", SUF),
        ("1", "", "1", N), ("日", "カ", "日", SUF),
    )
    assert pairs(add_furigana("2026年11月1日")) == [
        ("2026", None), ("年", "ねん"), ("11", None), ("月", "がつ"), ("1日", "ついたち"),
    ]


def test_counter_does_not_touch_what_does_not_follow_digits(monkeypatch):
    with_tokens(monkeypatch, ("2", "", "2", N), ("日本", "ニッポン", "日本", N))
    assert pairs(add_furigana("2日本")) == [("2", None), ("日本", "にほん")]
    with_tokens(monkeypatch, ("３", "", "３", N), ("ヶ", "カ", "ヶ", SUF), ("月", "ゲツ", "月", SUF))
    assert pairs(add_furigana("３ヶ月"))[-1] == ("月", "げつ")
    with_tokens(monkeypatch, ("何", "ナン", "何", N), ("日", "ニチ", "日", SUF))
    assert pairs(add_furigana("何日"))[-1] == ("日", "にち")


def test_counter_digits_inside_another_word(monkeypatch):
    with_tokens(monkeypatch, ("第２", "ダイニ", "第２", "接頭辞"), ("日", "カ", "日", SUF))
    assert pairs(add_furigana("第２日"))[-1] == ("日", "にち")


def test_counter_reading():
    assert counter_reading("14", "日", "", "") == ("じゅうよっか", True)
    assert counter_reading("２４", "日", "", "") == ("にじゅうよっか", True)
    assert counter_reading("114", "日", "", "") == ("にち", False)
    assert counter_reading("5", "日", "3.", "") == ("にち", False)
    assert counter_reading("1", "日", "毎月", "") == ("ついたち", True)
    assert counter_reading("1", "日", "", "中") == ("いちにち", True)
    assert counter_reading("1", "人", "", "で") == ("ひとり", True)
    assert counter_reading("1", "人", "", "前") == ("にん", False)
    assert counter_reading("000", "人", "1,", "") == ("にん", False)
    assert counter_reading("20", "歳", "", "") == ("はたち", True)
    assert counter_reading("20", "歳", "", "代") == ("さい", False)
    assert counter_reading("4", "時", "", "") == ("じ", False)


@pytest.mark.mecab
def test_counter_real_sentence():
    pytest.importorskip("fugashi")
    text = "このため会社は、この問題について調べて、12日、フアンCEOがやめたと言いました。"
    segs = add_furigana(text)
    assert "".join(s.text for s in segs) == text
    assert ("日", "にち") in pairs(segs)
    assert ("問題", "もんだい") in pairs(segs)
    assert ("会社", "かいしゃ") in pairs(add_furigana(text, use_model=False))


def test_counter_attached_to_suffix(monkeypatch):
    with_tokens(monkeypatch, ("3", "", "3", N), ("日間", "カカン", "日間", SUF), ("の", "ノ", "の", "助詞"))
    assert pairs(add_furigana("3日間の")) == [("3日", "みっか"), ("間", "かん"), ("の", None)]
    with_tokens(monkeypatch, ("1", "", "1", N), ("人前", "ニンマエ", "人前", SUF))
    assert pairs(add_furigana("1人前")) == [("1", None), ("人", "にん"), ("前", "まえ")]
    with_tokens(monkeypatch, ("4", "", "4", N), ("月中", "ゲッチュウ", "月中", N))
    assert pairs(add_furigana("4月中")) == [("4", None), ("月中", "げっちゅう")]


def test_counter_with_suffix_reanalyzes_what_follows(monkeypatch):
    def fake(text):
        if text.startswith("雨"):
            return [Token(0, "雨", "アメ", "雨", N), Token(1, "で", "デ", "で", "助詞")]
        return [Token(0, "1", "", "1", N), Token(1, "日中", "ニッチュウ", "日中", N),
                Token(3, "雨", "ウ", "雨", SUF), Token(4, "で", "デ", "で", "助詞")]

    monkeypatch.setattr(readings, "tokens", fake)
    assert pairs(add_furigana("1日中雨で")) == [("1日", "いちにち"), ("中", "じゅう"), ("雨", "あめ"), ("で", None)]


def test_counter_minutes():
    assert counter_reading("6", "分", "", "待って") == ("ぷん", False)
    assert counter_reading("5", "分", "", "") == ("ふん", False)
    assert counter_reading("10", "分", "", "") == ("ぷん", False)
    assert counter_reading("5", "分", "3.", "") == ("ふん", False)
    assert counter_reading("2", "分", "", "の1") == ("ぶん", False)
    assert counter_reading("3", "分", "", "の一") == ("ぶん", False)


@pytest.mark.mecab
def test_counter_real_sentences_with_suffix():
    pytest.importorskip("fugashi")
    p = pairs(add_furigana("1日中雨で、2日目と3日間の予定を変えました。"))
    assert ("1日", "いちにち") in p and ("雨", "あめ") in p
    assert ("2日", "ふつか") in p and ("3日", "みっか") in p and ("間", "かん") in p
    assert ("分", "ぷん") in pairs(add_furigana("6分待って"))


def test_counter_with_detached_suffix(monkeypatch):
    with_tokens(monkeypatch, ("1", "", "1", N), ("年", "ネン", "年", SUF), ("中", "チュウ", "中", SUF))
    assert pairs(add_furigana("1年中")) == [("1", None), ("年", "ねん"), ("中", "じゅう")]
    with_tokens(monkeypatch, ("4", "", "4", N), ("月", "ガツ", "月", SUF), ("中", "チュウ", "中", SUF))
    assert pairs(add_furigana("4月中"))[-1] == ("中", "ちゅう")
    with_tokens(monkeypatch, ("3", "", "3", N), ("日", "カ", "日", SUF), ("後", "アト", "後", N))
    assert pairs(add_furigana("3日後")) == [("3日", "みっか"), ("後", "ご")]


NUM = "数詞"


def with_numbers(monkeypatch, *items):
    """Like with_tokens, with (text, reading, pos1, pos2) so that numbers carry 数詞."""
    with_tokens(monkeypatch, *[(t, reading, t, kind, pos2) for t, reading, kind, pos2 in items])


def test_number_reading_sound_changes_of_hundreds_and_thousands():
    assert readings.number_reading(300, "人") == "さんびゃく"
    assert readings.number_reading(600, "人") == "ろっぴゃく"
    assert readings.number_reading(800, "人") == "はっぴゃく"
    assert readings.number_reading(3000, "人") == "さんぜん"
    assert readings.number_reading(8000, "人") == "はっせん"
    assert readings.number_reading(2019, "回") == "にせんじゅうきゅう"


def test_number_reading_final_unit_depends_on_counter():
    for counter in ("時", "人", "年", "円"):
        assert readings.number_reading(4, counter) == "よ"
    assert readings.number_reading(4, "月") == "し"
    for counter in ("時", "月", "日"):
        assert readings.number_reading(7, counter) == "しち"
        assert readings.number_reading(9, counter) == "く"
    assert [readings.number_reading(n, "回") for n in (4, 7, 9)] == ["よん", "なな", "きゅう"]
    assert readings.number_reading(14, "時") == "じゅうよ"
    assert readings.number_reading(40, "時") == "よんじゅう"


def test_number_reading_gemination_by_counter():
    assert readings.number_reading(1, "回") == "いっ"
    assert readings.number_reading(6, "個") == "ろっ"
    assert readings.number_reading(8, "冊") == "はっ"
    assert readings.number_reading(10, "歳") == "じゅっ"
    assert readings.number_reading(100, "回") == "ひゃっ"
    assert readings.number_reading(6, "冊") == "ろく"
    assert readings.number_reading(100, "歳") == "ひゃく"
    assert readings.number_reading(21, "回") == "にじゅういっ"
    assert readings.number_reading(300, "回") == "さんびゃっ"
    assert readings.number_reading(600, "個") == "ろっぴゃっ"
    assert readings.number_reading(800, "分") == "はっぴゃっ"
    assert readings.number_reading(300, "冊") == "さんびゃく"


def test_kanji_counter_special_reading_covers_number_and_counter(monkeypatch):
    with_numbers(monkeypatch, ("三", "ミッ", N, NUM), ("日", "カ", SUF, "名詞的"))
    assert pairs(add_furigana("三日")) == [("三日", "みっか")]
    with_numbers(monkeypatch, ("二十", "ハツ", N, NUM), ("日", "カ", SUF, "名詞的"))
    assert pairs(add_furigana("二十日")) == [("二十日", "はつか")]
    with_numbers(monkeypatch, ("二十", "ニジュウ", N, NUM), ("四", "ヨン", N, NUM), ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("二十四日")) == [("二十四日", "にじゅうよっか")]
    with_numbers(monkeypatch, ("二十", "ニジュウ", N, NUM), ("歳", "サイ", SUF, "名詞的"))
    assert pairs(add_furigana("二十歳")) == [("二十歳", "はたち")]


def test_kanji_counter_days_without_special_reading(monkeypatch):
    with_numbers(monkeypatch, ("十", "ジュウ", N, NUM), ("七", "ナナ", N, NUM), ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("十七日")) == [("十七", "じゅうしち"), ("日", "にち")]
    with_numbers(monkeypatch, ("十", "ジュウ", N, NUM), ("九", "キュウ", N, NUM), ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("十九日")) == [("十九", "じゅうく"), ("日", "にち")]
    with_numbers(monkeypatch, ("七", "ナナ", N, NUM), ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("七日")) == [("七日", "なのか")]
    with_numbers(monkeypatch, ("九", "ココノ", N, NUM), ("日", "カ", SUF, "名詞的"))
    assert pairs(add_furigana("九日")) == [("九日", "ここのか")]


def test_kanji_counter_number_in_several_tokens_is_one_ruby(monkeypatch):
    with_numbers(monkeypatch, ("二十", "ニジュウ", N, NUM), ("一", "イチ", N, NUM), ("回", "カイ", N, "普通名詞"))
    assert pairs(add_furigana("二十一回")) == [("二十一", "にじゅういっ"), ("回", "かい")]


def test_kanji_counter_minutes(monkeypatch):
    with_numbers(monkeypatch, ("三", "サン", N, NUM), ("分", "フン", N, "普通名詞"))
    assert pairs(add_furigana("三分")) == [("三", "さん"), ("分", "ぷん")]
    with_numbers(monkeypatch, ("五", "ゴ", N, NUM), ("分", "フン", N, "普通名詞"))
    assert pairs(add_furigana("五分")) == [("五", "ご"), ("分", "ふん")]
    with_numbers(monkeypatch, ("十", "ジュウ", N, NUM), ("分", "フン", N, "普通名詞"), ("待っ", "マッ", "動詞", "一般"),
                 ("た", "タ", "助動詞", ""))
    assert pairs(add_furigana("十分待った"))[:2] == [("十", "じゅっ"), ("分", "ぷん")]
    with_numbers(monkeypatch, ("三", "サン", N, NUM), ("分", "ブン", SUF, "名詞的"), ("の", "ノ", "助詞", "格助詞"),
                 ("一", "イチ", N, NUM))
    assert pairs(add_furigana("三分の一"))[:2] == [("三", "さん"), ("分", "ぶん")]
    with_numbers(monkeypatch, ("十", "ジュウ", N, NUM), ("分", "ブン", SUF, "名詞的"), ("の", "ノ", "助詞", "格助詞"),
                 ("一", "イチ", N, NUM))
    assert pairs(add_furigana("十分の一"))[:2] == [("十", "じゅう"), ("分", "ぶん")]


def test_kanji_counter_after_ordinal_prefix_has_no_special_reading(monkeypatch):
    with_numbers(monkeypatch, ("第", "ダイ", "接頭辞", ""), ("一", "イチ", N, NUM), ("人", "ニン", SUF, "名詞的"),
                 ("者", "シャ", SUF, "名詞的"))
    assert pairs(add_furigana("第一人者")) == [("第", "だい"), ("一", "いち"), ("人", "にん"), ("者", "しゃ")]
    with_numbers(monkeypatch, ("第", "ダイ", "接頭辞", ""), ("二", "ニ", N, NUM), ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("第二日")) == [("第", "だい"), ("二", "に"), ("日", "にち")]
    with_numbers(monkeypatch, ("第", "ダイ", "接頭辞", ""), ("一", "イチ", N, NUM), ("回", "カイ", N, "普通名詞"))
    assert pairs(add_furigana("第一回")) == [("第", "だい"), ("一", "いっ"), ("回", "かい")]


def test_kanji_counter_with_suffix(monkeypatch):
    with_numbers(monkeypatch, ("三", "ミッ", N, NUM), ("日間", "カカン", N, "普通名詞"), ("の", "ノ", "助詞", "格助詞"))
    assert pairs(add_furigana("三日間の")) == [("三日", "みっか"), ("間", "かん"), ("の", None)]
    with_numbers(monkeypatch, ("三", "ミッ", N, NUM), ("日", "カ", SUF, "名詞的"), ("間", "カン", SUF, "名詞的"))
    assert pairs(add_furigana("三日間")) == [("三日", "みっか"), ("間", "かん")]
    with_numbers(monkeypatch, ("一", "イチ", N, NUM), ("日", "ニチ", N, "普通名詞"), ("中", "チュウ", SUF, "名詞的"))
    assert pairs(add_furigana("一日中")) == [("一日", "いちにち"), ("中", "じゅう")]
    with_numbers(monkeypatch, ("四", "ヨン", N, NUM), ("月", "ガツ", N, "普通名詞"), ("中", "チュウ", SUF, "名詞的"))
    assert pairs(add_furigana("四月中")) == [("四", "し"), ("月", "がつ"), ("中", "ちゅう")]


def test_kanji_counter_keeps_digit_exceptions(monkeypatch):
    with_numbers(monkeypatch, ("五", "ゴ", N, NUM), ("月", "ガツ", N, "普通名詞"), ("一", "イチ", N, NUM),
                 ("日", "ニチ", N, "普通名詞"))
    assert pairs(add_furigana("五月一日")) == [("五", "ご"), ("月", "がつ"), ("一日", "ついたち")]
    with_numbers(monkeypatch, ("二十", "ニジュウ", N, NUM), ("代", "ダイ", N, "普通名詞"))
    assert pairs(add_furigana("二十代")) == [("二十", "にじゅう"), ("代", "だい")]
    with_numbers(monkeypatch, ("二十", "ニジュウ", N, NUM), ("歳", "サイ", SUF, "名詞的"), ("代", "ダイ", SUF, "名詞的"))
    assert pairs(add_furigana("二十歳代")) == [("二十", "にじゅっ"), ("歳", "さい"), ("代", "だい")]
    with_numbers(monkeypatch, ("一人前", "イチニンマエ", N, "普通名詞"))
    assert pairs(add_furigana("一人前")) == [("一人前", "いちにんまえ")]


def test_kanji_number_without_counter_is_untouched(monkeypatch):
    with_numbers(monkeypatch, ("一緒", "イッショ", N, "普通名詞"))
    assert pairs(add_furigana("一緒")) == [("一緒", "いっしょ")]
    with_numbers(monkeypatch, ("一番", "イチバン", "副詞", ""))
    assert pairs(add_furigana("一番")) == [("一番", "いちばん")]
    with_numbers(monkeypatch, ("一人", "ヒトリ", N, "普通名詞"))
    assert pairs(add_furigana("一人")) == [("一人", "ひとり")]
    with_numbers(monkeypatch, ("三", "ミッ", N, NUM), ("つ", "ツ", SUF, "名詞的"))
    assert pairs(add_furigana("三つ")) == [("三", "みっ"), ("つ", None)]


def test_non_canonical_kanji_number_is_untouched(monkeypatch):
    with_numbers(monkeypatch, ("一千", "イッセン", N, NUM), ("回", "カイ", N, "普通名詞"))
    assert pairs(add_furigana("一千回")) == [("一千", "いっせん"), ("回", "かい")]
    with_numbers(monkeypatch, ("二", "ニ", N, NUM), ("〇", "レイ", N, NUM), ("回", "カイ", N, "普通名詞"))
    assert pairs(add_furigana("二〇回")) == [("二", "に"), ("〇", None), ("回", "かい")]
    with_numbers(monkeypatch, ("一", "イチ", N, NUM), ("万", "マン", N, NUM), ("二千", "ニセン", N, NUM),
                 ("円", "エン", N, "普通名詞"))
    assert pairs(add_furigana("一万二千円")) == [("一", "いち"), ("万", "まん"), ("二千", "にせん"), ("円", "えん")]


KANJI_COUNTER_CRITERIA = {
    "三日": [("三日", "みっか")],
    "二十日": [("二十日", "はつか")],
    "二十四日": [("二十四日", "にじゅうよっか")],
    "十七日": [("十七", "じゅうしち"), ("日", "にち")],
    "十九日": [("十九", "じゅうく"), ("日", "にち")],
    "一日中": [("一日", "いちにち"), ("中", "じゅう")],
    "三日間": [("三日", "みっか"), ("間", "かん")],
    "二十歳": [("二十歳", "はたち")],
    "三分": [("三", "さん"), ("分", "ぷん")],
    "五分": [("五", "ご"), ("分", "ふん")],
    "十分待った": [("十", "じゅっ"), ("分", "ぷん"), ("待", "ま"), ("った", None)],
    "一回": [("一", "いっ"), ("回", "かい")],
    "六個": [("六", "ろっ"), ("個", "こ")],
    "八冊": [("八", "はっ"), ("冊", "さつ")],
    "二十一回": [("二十一", "にじゅういっ"), ("回", "かい")],
    "百回": [("百", "ひゃっ"), ("回", "かい")],
    "四時": [("四", "よ"), ("時", "じ")],
    "九時": [("九", "く"), ("時", "じ")],
    "七時": [("七", "しち"), ("時", "じ")],
    "四人": [("四", "よ"), ("人", "にん")],
    "四年": [("四", "よ"), ("年", "ねん")],
    "四円": [("四", "よ"), ("円", "えん")],
    "四回": [("四", "よん"), ("回", "かい")],
    "四月": [("四", "し"), ("月", "がつ")],
    "九月": [("九", "く"), ("月", "がつ")],
    "七月": [("七", "しち"), ("月", "がつ")],
    "三百回": [("三百", "さんびゃっ"), ("回", "かい")],
    "八百人": [("八百", "はっぴゃく"), ("人", "にん")],
    "三千人": [("三千", "さんぜん"), ("人", "にん")],
    "五月一日": [("五", "ご"), ("月", "がつ"), ("一日", "ついたち")],
    "三人": [("三", "さん"), ("人", "にん")],
    "一人": [("一人", "ひとり")],
    "二人": [("二人", "ふたり")],
    "一人前": [("一人前", "いちにんまえ")],
    "二十代": [("二十", "にじゅう"), ("代", "だい")],
    "三分の一": [("三", "さん"), ("分", "ぶん"), ("の", None), ("一", "いち")],
    "十分の一": [("十", "じゅう"), ("分", "ぶん"), ("の", None), ("一", "いち")],
    "十時": [("十", "じゅう"), ("時", "じ")],
    "十分な時間": [("十分", "じゅうぶん"), ("な", None), ("時間", "じかん")],
    "一緒": [("一緒", "いっしょ")],
    "一番": [("一番", "いちばん")],
}


@pytest.mark.mecab
def test_kanji_counters_real_sentences():
    pytest.importorskip("fugashi")
    wrong = {text: pairs(add_furigana(text)) for text, expected in KANJI_COUNTER_CRITERIA.items()
             if pairs(add_furigana(text)) != expected}
    assert not wrong, wrong
    ordinal = pairs(add_furigana("琉球史研究の第一人者として"))
    assert ("一", "いち") in ordinal and ("人", "にん") in ordinal, ordinal


@pytest.mark.mecab
@pytest.mark.parametrize("text, expected", [
    ("これは丸いです。", "まる"),
    ("顔が四角い。", "しかく"),
    ("味が不味い。", "まず"),
    ("お茶が温い。", "ぬる"),
    ("体が怠い。", "だる"),
    ("興味深い。", "ぶか"),
])
def test_adjective_at_the_end_of_the_sentence_keeps_its_usual_reading(text, expected):
    pytest.importorskip("fugashi")
    assert expected in [segment.ruby for segment in add_furigana(text)]


@pytest.mark.mecab
@pytest.mark.parametrize("text", ["三日頃に届く", "1980年頃の話", "二年頃から"])
def test_koro_after_a_counter_is_goro(text):
    pytest.importorskip("fugashi")
    assert ("頃", "ごろ") in [(segment.text, segment.ruby) for segment in add_furigana(text)]
