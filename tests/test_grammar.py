import pytest

from furiganar import grammar
from furiganar.grammar import (
    CATEGORIES,
    THEMES,
    analysis_css,
    analyze,
    analyze_document,
    background,
    blend,
    contrast,
    count,
    stroke,
)
from furiganar.readings import Token


def fake_tokens(*words):
    """Build a fake analyzer from word tuples."""

    def analyzer(text):
        out, pos = [], 0
        for p in words:
            t, pos1, pos2, pos3, base = (list(p) + ["", "", ""])[:5]
            out.append(Token(pos, t, None, base or t, pos1, pos2, pos3))
            pos += len(t)
        assert "".join(p[0] for p in words) == text
        return out

    return analyzer


def cats(text, *words, endings=True):
    return [(text[a:b], c) for a, b, c in analyze(text, endings, fake_tokens(*words))]


TABEMASHITA = [("食べ", "動詞", "一般"), ("まし", "助動詞"), ("た", "助動詞")]


def test_verb_with_endings():
    assert cats("食べました", *TABEMASHITA) == [("食べました", "verbo")]


def test_without_endings_each_piece_stands_alone():
    assert cats("食べました", *TABEMASHITA, endings=False) == [
        ("食べ", "verbo"), ("まし", "auxiliar"), ("た", "auxiliar"),
    ]


def test_conjugated_i_adjective():
    assert cats("高かった", ("高かっ", "形容詞", "一般"), ("た", "助動詞")) == [("高かった", "adjetivo-i")]
    assert cats("高くない", ("高く", "形容詞", "一般"), ("ない", "形容詞", "非自立可能", "", "ない")) == [
        ("高くない", "adjetivo-i"),
    ]


def test_te_form_and_support_verb():
    assert cats(
        "食べています",
        ("食べ", "動詞", "一般"), ("て", "助詞", "接続助詞"),
        ("い", "動詞", "非自立可能", "", "いる"), ("ます", "助動詞"),
    ) == [("食べています", "verbo")]


def test_ba_joins_but_kara_does_not():
    assert cats("読めば", ("読め", "動詞", "一般"), ("ば", "助詞", "接続助詞")) == [("読めば", "verbo")]
    assert cats("行くから", ("行く", "動詞", "一般"), ("から", "助詞", "接続助詞")) == [
        ("行く", "verbo"), ("から", "particula"),
    ]


def test_standalone_aru_does_not_join_a_noun():
    assert cats("本がある", ("本", "名詞", "普通名詞"), ("が", "助詞", "格助詞"),
                ("ある", "動詞", "非自立可能")) == [
        ("本", "sustantivo"), ("が", "particula"), ("ある", "verbo"),
    ]


def test_desu_after_noun_stays_separate():
    assert cats("学生です", ("学生", "名詞", "普通名詞"), ("です", "助動詞")) == [
        ("学生", "sustantivo"), ("です", "auxiliar"),
    ]


def test_verb_with_suru():
    benkyo = ("勉強", "名詞", "普通名詞", "サ変可能")
    assert cats("勉強する", benkyo, ("する", "動詞", "非自立可能", "", "する")) == [("勉強する", "verbo")]
    shimasu = [benkyo, ("し", "動詞", "非自立可能", "", "する"), ("ます", "助動詞")]
    assert cats("勉強します", *shimasu) == [("勉強します", "verbo")]
    assert cats("勉強します", *shimasu, endings=False) == [("勉強し", "verbo"), ("ます", "auxiliar")]


def test_suru_with_particle_in_between():
    assert cats("勉強をする", ("勉強", "名詞", "普通名詞", "サ変可能"), ("を", "助詞", "格助詞"),
                ("する", "動詞", "非自立可能", "", "する")) == [
        ("勉強", "sustantivo"), ("を", "particula"), ("する", "verbo"),
    ]


def test_suru_after_noun_that_does_not_accept_it():
    assert cats("本する", ("本", "名詞", "普通名詞"), ("する", "動詞", "非自立可能", "", "する")) == [
        ("本", "sustantivo"), ("する", "verbo"),
    ]


def test_na_adjective():
    assert cats("静かな町", ("静か", "形状詞", "一般"), ("な", "助動詞"), ("町", "名詞", "普通名詞")) == [
        ("静かな", "adjetivo-na"), ("町", "sustantivo"),
    ]


def test_noun_acting_as_na_adjective():
    genki = ("元気", "名詞", "普通名詞", "形状詞可能")
    assert cats("元気な人", genki, ("な", "助動詞"), ("人", "名詞", "普通名詞")) == [
        ("元気な", "adjetivo-na"), ("人", "sustantivo"),
    ]
    assert cats("元気な", genki, ("な", "助動詞"), endings=False) == [
        ("元気", "adjetivo-na"), ("な", "auxiliar"),
    ]
    assert cats("元気です", genki, ("です", "助動詞")) == [("元気", "sustantivo"), ("です", "auxiliar")]


def test_appearance_sou_is_ending():
    assert cats("降りそうだ", ("降り", "動詞", "一般"), ("そう", "形状詞", "助動詞語幹"), ("だ", "助動詞")) == [
        ("降りそうだ", "verbo"),
    ]


def test_personal_pronoun_and_demonstrative():
    assert cats("私", ("私", "代名詞")) == [("私", "pronombre")]
    assert cats("これ", ("これ", "代名詞")) == [("これ", "demostrativo")]
    assert cats("彼女", ("彼女", "代名詞")) == [("彼女", "pronombre")]


def test_suffix_joins_its_word():
    assert cats("私たちは", ("私", "代名詞"), ("たち", "接尾辞", "名詞的"), ("は", "助詞", "係助詞")) == [
        ("私たち", "pronombre"), ("は", "particula"),
    ]
    assert cats("田中さん", ("田中", "名詞", "固有名詞"), ("さん", "接尾辞", "名詞的")) == [
        ("田中さん", "nombre-propio"),
    ]
    assert cats("12日", ("12", "名詞", "数詞"), ("日", "接尾辞", "名詞的")) == [("12日", "numero")]


def test_suffix_that_changes_the_word():
    assert cats("日本的な", ("日本", "名詞", "固有名詞"), ("的", "接尾辞", "形状詞的"), ("な", "助動詞")) == [
        ("日本的な", "adjetivo-na"),
    ]
    assert cats("子供っぽい", ("子供", "名詞", "普通名詞"), ("っぽい", "接尾辞", "形容詞的")) == [
        ("子供っぽい", "adjetivo-i"),
    ]


def test_suffix_after_verb_stays_separate():
    assert cats("食べ方", ("食べ", "動詞", "一般"), ("方", "接尾辞", "名詞的")) == [
        ("食べ", "verbo"), ("方", "sustantivo"),
    ]


def test_prefix_joins_the_following_word():
    assert cats("お茶", ("お", "接頭辞"), ("茶", "名詞", "普通名詞")) == [("お茶", "sustantivo")]
    assert cats("お。", ("お", "接頭辞"), ("。", "補助記号", "句点")) == []


def test_punctuation_and_spaces_are_not_highlighted():
    assert cats("はい、　ああ。", ("はい", "感動詞"), ("、", "補助記号"), ("　", "空白"),
                ("ああ", "感動詞"), ("。", "補助記号")) == [("はい", "interjeccion"), ("ああ", "interjeccion")]


def test_a_space_splits_the_word():
    assert cats("食べ ます", ("食べ", "動詞", "一般"), (" ", "空白"), ("ます", "助動詞")) == [
        ("食べ", "verbo"), ("ます", "auxiliar"),
    ]


def test_each_line_is_analyzed_separately():
    seen = []

    def analyzer(text):
        seen.append(text)
        return [Token(0, text, None, text, "名詞", "普通名詞")]

    spans = analyze_document("本猫犬", [1, 2], analyzer=analyzer)
    assert seen == ["本", "猫", "犬"]
    assert spans == [[0, 1, "sustantivo"], [1, 2, "sustantivo"], [2, 3, "sustantivo"]]


def test_utf16_positions():
    def analyzer(text):
        if text == "𠮟る":
            return [Token(0, "𠮟る", None, "𠮟る", "動詞", "一般")]
        return [Token(0, text, None, text, "名詞", "普通名詞")]

    assert analyze_document("𠮟る本", [3], analyzer=analyzer) == [
        [0, 3, "verbo"], [3, 4, "sustantivo"],
    ]


def test_empty_document():
    assert analyze_document("", [], analyzer=lambda t: []) == []


def test_count():
    r = count([[0, 1, "verbo"], [1, 2, "verbo"], [3, 4, "particula"]])
    assert r["verbo"] == 2 and r["particula"] == 1 and r["sustantivo"] == 0
    assert list(r) == [c[0] for c in CATEGORIES]


@pytest.mark.parametrize("tema", list(THEMES))
def test_text_is_readable_on_colored_background(tema):
    paper, ink = THEMES[tema]
    for key, *_ in CATEGORIES:
        color = background(key, tema)
        blended = blend(color[:7], paper, int(color[7:], 16) / 255)
        assert contrast(ink, blended) >= 4.5, (key, tema, contrast(ink, blended))


@pytest.mark.parametrize("tema", list(THEMES))
def test_underline_stands_out_from_paper(tema):
    for key, *_ in CATEGORIES:
        assert contrast(stroke(key, tema), THEMES[tema][0]) >= grammar.STROKE_CONTRAST, (key, tema)


def test_css_screen_only():
    css = analysis_css()
    assert css.startswith("@media screen {")
    assert css.count("::highlight(g-") == len(CATEGORIES) * 6
    assert "print" not in css


@pytest.mark.mecab
def test_with_real_mecab():
    pytest.importorskip("fugashi")
    pytest.importorskip("unidic_lite")

    def check(text):
        return [(text[a:b], c) for a, b, c in analyze(text)]

    assert check("食べました") == [("食べました", "verbo")]
    assert check("高かった") == [("高かった", "adjetivo-i")]
    assert check("勉強します") == [("勉強します", "verbo")]
    assert check("静かな町")[0] == ("静かな", "adjetivo-na")
    assert check("私たちは")[0] == ("私たち", "pronombre")
    assert check("これは本です。") == [
        ("これ", "demostrativo"), ("は", "particula"), ("本", "sustantivo"), ("です", "auxiliar"),
    ]
