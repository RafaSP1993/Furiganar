import pytest

from furiedit.readings import Segment, kata_to_hira, split_okurigana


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
    from furiedit.readings import add_furigana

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
    from furiedit.readings import add_furigana

    joined_readings = "".join(s.ruby or "" for s in add_furigana("日本語"))
    assert joined_readings == "にほんご"


@pytest.mark.mecab
def test_watashi_no_watakushi():
    pytest.importorskip("fugashi")
    from furiedit.readings import add_furigana

    assert add_furigana("私は学生です。")[0] == Segment("私", "わたし")


@pytest.mark.mecab
def test_add_furigana_preserves_text():
    pytest.importorskip("fugashi")
    from furiedit.readings import add_furigana

    text = "今日は 食べる  ABC 123　テスト\n二行目"
    assert "".join(s.text for s in add_furigana(text)) == text


from furiedit import model, readings
from furiedit.readings import Token, add_furigana, candidate_readings, counter_reading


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
    with_tokens(monkeypatch, ("猫", "ネコ", "猫", "名詞"))
    assert "猫" not in model.load().lexicon
    assert pairs(add_furigana("猫")) == [("猫", "ねこ")]


def test_personal_dictionary_wins(monkeypatch):
    with_tokens(monkeypatch, ("美", "ビ", "美", "名詞"), ("咲", "サキ", "咲", "名詞"), ("さん", "サン", "さん", "接尾辞"))
    monkeypatch.setattr(readings, "_default_dictionary", readings.PersonalDictionaryService({"美咲": "みさき"}))
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings._default_dictionary)
    assert pairs(add_furigana("美咲さん")) == [("美咲", "みさき"), ("さん", None)]


def test_personal_dictionary_with_okurigana(monkeypatch):
    with_tokens(monkeypatch, ("と", "ト", "と", "助詞"))
    monkeypatch.setattr(readings, "_default_dictionary", readings.PersonalDictionaryService({"辛い": "つらい"}))
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings._default_dictionary)
    assert pairs(add_furigana("辛いと")) == [("辛", "つら"), ("いと", None)]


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


def test_candidate_readings(monkeypatch):
    monkeypatch.setattr(readings, "_default_dictionary", readings.PersonalDictionaryService({"辛": "からい"}))
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings._default_dictionary)
    assert candidate_readings("辛", "つら") == ["つら", "からい", "から"]
    assert candidate_readings("開", "ひら") == ["ひら", "あ"]
    assert candidate_readings("猫", "ねこ") == ["ねこ"]
    assert candidate_readings("１日") == ["いちにち", "ついたち"]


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
