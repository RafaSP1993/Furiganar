"""Tipo de carácter (文字種変換) y normalización de la búsqueda (Fase 6f)."""
import pytest

from furiedit.conversion import (
    TIPOS,
    a_ancho_completo,
    a_hiragana,
    a_katakana,
    a_medio_ancho,
    convertir,
    normalizar_busqueda,
    tablas_busqueda,
)


# ---------- ひらがな ⇄ カタカナ ----------

def test_hiragana_a_katakana():
    assert a_katakana("ひらがなとカタカナ") == "ヒラガナトカタカナ"
    assert a_katakana("ぁゃっゔゝゞ") == "ァャッヴヽヾ"


def test_katakana_a_hiragana():
    assert a_hiragana("カタカナ、ヴァイオリン。") == "かたかな、ゔぁいおりん。"
    assert a_hiragana("ヽヾ") == "ゝゞ"


def test_katakana_de_medio_ancho_a_hiragana():
    assert a_hiragana("ｶﾞｯｺｳ") == "がっこう"


def test_lo_que_no_es_kana_no_cambia():
    texto = "漢字ABC１２３、。ー"
    assert a_katakana(texto) == texto
    assert a_hiragana(texto) == texto


def test_ke_y_ka_pequenas_no_pasan_a_hiragana():
    # 一ヶ月, 三ヵ所: son contadores, no katakana de verdad.
    assert a_hiragana("一ヶ月と三ヵ所") == "一ヶ月と三ヵ所"


def test_ida_y_vuelta_de_kana():
    texto = "あいうえおがぎぐげごぱぴぷぺぽゃゅょっ"
    assert a_hiragana(a_katakana(texto)) == texto


# ---------- 半角 ⇄ 全角 ----------

def test_ascii_a_ancho_completo():
    assert a_ancho_completo("ABC xyz 0123!?") == "ＡＢＣ　ｘｙｚ　０１２３！？"


def test_katakana_de_medio_ancho_a_completo_junta_las_sonoras():
    assert a_ancho_completo("ｶﾞｲｺｸｺﾞ ﾊﾟﾝ ｳﾞ") == "ガイコクゴ　パン　ヴ"


def test_puntuacion_de_medio_ancho_a_completo():
    assert a_ancho_completo("｢ｺｰﾋｰ｣､｡･") == "「コーヒー」、。・"


def test_marca_de_sonoro_suelta():
    assert a_ancho_completo("ﾞあ") == "゛あ"


def test_a_medio_ancho():
    assert a_medio_ancho("ＡＢＣ　１２３！") == "ABC 123!"
    assert a_medio_ancho("ガイコクゴ") == "ｶﾞｲｺｸｺﾞ"
    assert a_medio_ancho("パン") == "ﾊﾟﾝ"
    assert a_medio_ancho("ヴァ") == "ｳﾞｧ"


def test_medio_ancho_no_toca_hiragana_kanji_ni_puntuacion_japonesa():
    texto = "漢字とひらがな、「かぎ」。・"
    assert a_medio_ancho(texto) == texto


def test_la_raya_larga_solo_tras_katakana():
    assert a_medio_ancho("コーヒー") == "ｺｰﾋｰ"
    assert a_medio_ancho("すごーい") == "すごーい"


def test_katakana_sin_medio_ancho_no_cambia():
    assert a_medio_ancho("ヮヰヱヵヶ") == "ヮヰヱヵヶ"


@pytest.mark.parametrize("texto", ["ABC 123", "ガイコクゴ", "パン　コーヒー", "ヴァイオリン"])
def test_ida_y_vuelta_de_ancho(texto):
    assert a_ancho_completo(a_medio_ancho(texto)) == a_ancho_completo(texto)


def test_convertir():
    assert [convertir("かナA", t) for t in TIPOS] == ["かなA", "カナA", "かナＡ", "かﾅA"]
    with pytest.raises(ValueError):
        convertir("a", "cursiva")


def test_texto_vacio():
    assert all(convertir("", t) == "" for t in TIPOS)


# ---------- búsqueda ----------

def test_sin_opciones_no_cambia_nada():
    texto = "ＡＢＣガｶﾞカナかな"
    assert normalizar_busqueda(texto, False, False) == texto


def test_ignorar_ancho():
    n = lambda t: normalizar_busqueda(t, True, False)  # noqa: E731
    assert n("ＡＢＣ１２") == n("ABC12")
    assert n("ガイコクゴ") == n("ｶﾞｲｺｸｺﾞ")
    assert n("　") == n(" ")
    assert n("カナ") != n("かな")  # el kana no se ignora


def test_ignorar_kana():
    n = lambda t: normalizar_busqueda(t, False, True)  # noqa: E731
    assert n("カタカナ") == n("かたかな")
    assert n("ガ") == n("が")
    assert n("ＡＢ") != n("AB")  # el ancho no se ignora


def test_ignorar_las_dos_cosas():
    n = lambda t: normalizar_busqueda(t, True, True)  # noqa: E731
    assert n("ｶﾞｯｺｳ") == n("がっこう") == n("ガッコウ")


def test_las_tablas_son_letra_a_letra():
    tablas = tablas_busqueda()
    assert all(len(c) == 1 for c in tablas["ancho"]) and all(len(c) == 1 for c in tablas["kana"])
    # La de kana da siempre una letra: así no mueve las posiciones.
    assert all(len(v) == 1 for v in tablas["kana"].values())
    # La de ancho, una o dos (la sonora partida en letra + marca).
    assert all(1 <= len(v) <= 2 for v in tablas["ancho"].values())


def test_las_tablas_se_pueden_pasar_al_editor():
    import json

    tablas = tablas_busqueda()
    assert json.loads(json.dumps(tablas)) == tablas
    assert len(json.dumps(tablas)) < 20000  # se mandan una vez al cargar
