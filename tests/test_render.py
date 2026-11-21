from furiedit.readings import Segment
from furiedit.render import (
    alinear_kana,
    furigana_ime,
    furigana_texto,
    furiganize_html,
    ruby_html,
    to_html,
)


def test_ruby_html():
    assert ruby_html("生", " なま ") == "<ruby>生<rt>なま</rt></ruby>"


def test_ruby_html_lectura_vacia_quita_furigana():
    assert ruby_html("生", "  ") == "生"


def test_ruby_html_escapa():
    assert ruby_html("<b>", "a&b") == "<ruby>&lt;b&gt;<rt>a&amp;b</rt></ruby>"


def falso(texto):
    """Analizador de prueba: pone 'x' sobre cada kanji suelto."""
    return [Segment(c, "x") if "一" <= c <= "鿿" else Segment(c) for c in texto]


def test_to_html():
    segs = [Segment("漢字", "かんじ"), Segment("を")]
    assert to_html(segs) == "<ruby>漢字<rt>かんじ</rt></ruby>を"


def test_to_html_escapa():
    assert to_html([Segment("a<b&c")]) == "a&lt;b&amp;c"


def test_conserva_etiquetas():
    html = "日<div>本</div><br>"
    assert furiganize_html(html, falso) == (
        "<ruby>日<rt>x</rt></ruby><div><ruby>本<rt>x</rt></ruby></div><br>"
    )


def test_no_duplica_ruby():
    html = "<ruby>漢<rt>かん</rt></ruby>字"
    assert furiganize_html(html, falso) == (
        "<ruby>漢<rt>かん</rt></ruby><ruby>字<rt>x</rt></ruby>"
    )


def test_texto_sin_kanji_intacto():
    html = "あ&amp;い<div>テスト</div>"
    assert furiganize_html(html, falso) == html


def test_entidades():
    assert furiganize_html("日&lt;", falso) == "<ruby>日<rt>x</rt></ruby>&lt;"


def test_furigana_texto():
    assert furigana_texto("日本", falso) == "<ruby>日<rt>x</rt></ruby><ruby>本<rt>x</rt></ruby>"


def test_furigana_texto_sin_kanji():
    assert furigana_texto("ひらがな", falso) is None


# --- Lectura desde el IME: el kana tecleado antes de convertir es la lectura ---


def pares(texto, kana):
    segmentos = alinear_kana(texto, kana)
    return segmentos and [(s.text, s.ruby) for s in segmentos]


def test_alinear_lectura_ambigua():
    assert pares("辛い", "からい") == [("辛", "から"), ("い", None)]
    assert pares("辛い", "つらい") == [("辛", "つら"), ("い", None)]


def test_alinear_solo_kanji():
    assert pares("日本語", "にほんご") == [("日本語", "にほんご")]


def test_alinear_okurigana():
    assert pares("食べる", "たべる") == [("食", "た"), ("べる", None)]
    assert pares("取り扱う", "とりあつかう") == [
        ("取", "と"), ("り", None), ("扱", "あつか"), ("う", None),
    ]


def test_alinear_frase():
    assert pares("今日は天気がいい", "きょうはてんきがいい") == [
        ("今日", "きょう"), ("は", None), ("天気", "てんき"), ("がいい", None),
    ]


def test_alinear_katakana_signos_y_numeros():
    # El texto confirmado puede llevar katakana, puntuación o números de otra anchura.
    assert pares("コーヒーを飲む。", "こーひーをのむ。") == [
        ("コーヒーを", None), ("飲", "の"), ("む。", None),
    ]
    assert pares("３人", "3にん") == [("３", None), ("人", "にん")]


def test_alinear_sin_kanji():
    assert alinear_kana("ひらがな", "ひらがな") is None


def test_alinear_no_encaja():
    assert alinear_kana("食べる", "のむ") is None  # el okurigana no aparece
    assert alinear_kana("辛い", "") is None
    assert alinear_kana("東京", "toukyou") is None  # la lectura debe ser kana


def test_alinear_reparto_ambiguo():
    # 母(はは)は歯(は)が o 母(は)は歯(はは)が: no se puede saber -> decide MeCab.
    assert alinear_kana("母は歯が", "ははははが") is None


def mecab_falso(lecturas):
    """Analizador de prueba con cortes y lecturas fijos: [(texto, lectura o None), ...]."""
    return lambda texto: [Segment(t, r) for t, r in lecturas]


def test_ime_gana_al_diccionario():
    analizador = mecab_falso([("辛", "から"), ("い", None)])
    assert furigana_ime("辛い", "つらい", analizador) == "<ruby>辛<rt>つら</rt></ruby>い"


def test_ime_igual_que_diccionario_usa_sus_cortes():
    analizador = mecab_falso([("天気", "てんき"), ("予報", "よほう")])
    assert furigana_ime("天気予報", "てんきよほう", analizador) == (
        "<ruby>天気<rt>てんき</rt></ruby><ruby>予報<rt>よほう</rt></ruby>"
    )


def test_ime_prediccion_usa_diccionario():
    # El usuario teclea «にほ» y elige 日本語 de las predicciones del IME.
    analizador = mecab_falso([("日本語", "にほんご")])
    assert furigana_ime("日本語", "にほ", analizador) == "<ruby>日本語<rt>にほんご</rt></ruby>"


def test_ime_sin_kana_o_sin_encaje_usa_diccionario():
    analizador = mecab_falso([("食", "た"), ("べる", None)])
    esperado = "<ruby>食<rt>た</rt></ruby>べる"
    assert furigana_ime("食べる", "", analizador) == esperado
    assert furigana_ime("食べる", None, analizador) == esperado
    assert furigana_ime("食べる", "のむ", analizador) == esperado


def test_ime_sin_kanji():
    assert furigana_ime("ひらがな", "ひらがな", mecab_falso([("ひらがな", None)])) is None
