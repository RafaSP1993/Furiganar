import pytest

from furiedit.readings import Segment, kata_to_hira, split_okurigana


def test_kata_to_hira():
    assert kata_to_hira("ベンキョウ") == "べんきょう"
    assert kata_to_hira("ヴァ・ー") == "ゔぁ・ー"  # ・ y ー no cambian


def test_okurigana_final():
    assert split_okurigana("食べる", "タベル") == [("食", "た"), ("べる", None)]


def test_solo_kanji():
    assert split_okurigana("勉強", "ベンキョウ") == [("勉強", "べんきょう")]


def test_kana_intercalado():
    assert split_okurigana("取り扱う", "トリアツカウ") == [
        ("取", "と"), ("り", None), ("扱", "あつか"), ("う", None),
    ]


def test_prefijo_kana():
    assert split_okurigana("お茶", "オチャ") == [("お", None), ("茶", "ちゃ")]


def test_kana_en_katakana_en_la_palabra():
    assert split_okurigana("消しゴム", "ケシゴム") == [
        ("消", "け"), ("しゴム", None),
    ]


def test_sin_kanji():
    assert split_okurigana("テスト", "テスト") == [("テスト", None)]


def test_lectura_que_no_encaja():
    # Si la lectura no cuadra con el kana de la palabra, va entera encima.
    assert split_okurigana("食べる", "クウ") == [("食べる", "くう")]


# --- Con el diccionario real (necesita fugashi + unidic-lite) ---

@pytest.mark.mecab
def test_add_furigana_frase():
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

    lecturas = "".join(s.ruby or "" for s in add_furigana("日本語"))
    assert lecturas == "にほんご"


@pytest.mark.mecab
def test_watashi_no_watakushi():
    pytest.importorskip("fugashi")
    from furiedit.readings import add_furigana

    assert add_furigana("私は学生です。")[0] == Segment("私", "わたし")


@pytest.mark.mecab
def test_add_furigana_conserva_el_texto():
    pytest.importorskip("fugashi")
    from furiedit.readings import add_furigana

    texto = "今日は 食べる  ABC 123　テスト\n二行目"
    assert "".join(s.text for s in add_furigana(texto)) == texto


# --- Lecturas: preferencias, modelo y diccionario personal (sin MeCab: tokens falsos) ---

from furiedit import modelo, readings
from furiedit.readings import Token, add_furigana, lectura_contador, lecturas_candidatas


def tokens_falsos(texto, lista):
    """Los tokens de lista ((texto, lectura, base, tipo[, pos2])) que están en texto, en orden."""
    out, pos = [], 0
    for t, lectura, base, tipo, *pos2 in lista:
        i = texto.find(t, pos)
        if i >= 0:
            out.append(Token(i, t, lectura, base, tipo, *pos2))
            pos = i + len(t)
    return out


def con_tokens(monkeypatch, *lista):
    """Sustituye MeCab por una lista fija de (texto, lectura, base, tipo[, pos2])."""
    # cada trozo del texto recibe los tokens que contiene
    monkeypatch.setattr(readings, "tokens", lambda texto: tokens_falsos(texto, lista))


def pares(segmentos):
    return [(s.text, s.ruby) for s in segmentos]


def test_preferencia_nihon(monkeypatch):
    con_tokens(monkeypatch, ("日本", "ニッポン", "日本", "名詞"), ("語", "ゴ", "語", "名詞"))
    assert pares(add_furigana("日本語")) == [("日本", "にほん"), ("語", "ご")]


def test_preferencia_no_se_aplica_en_nippon_ginko(monkeypatch):
    con_tokens(monkeypatch, ("日本", "ニッポン", "日本", "名詞"), ("銀行", "ギンコウ", "銀行", "名詞"))
    assert pares(add_furigana("日本銀行")) == [("日本", "にっぽん"), ("銀行", "ぎんこう")]


def test_modelo_corrige_a_mecab(monkeypatch):
    # El SVM de candidatas (ADR-16) con el contexto de las palabras vecinas: 開 = あ tras «ドアが».
    con_tokens(
        monkeypatch,
        ("ドア", "ドア", "ドア", "名詞"), ("が", "ガ", "が", "助詞"),
        ("開い", "ヒライ", "開く", "動詞"), ("た", "タ", "た", "助動詞"),
    )
    assert pares(add_furigana("ドアが開いた")) == [("ドアが", None), ("開", "あ"), ("いた", None)]
    assert pares(add_furigana("ドアが開いた", usar_modelo=False))[1] == ("開", "ひら")


def test_modelo_no_toca_sufijos(monkeypatch):
    # 読み方: el 方 es sufijo; MeCab ya lo lee bien (かた) y el modelo no interviene.
    con_tokens(monkeypatch, ("読み", "ヨミ", "読み", "名詞"), ("方", "カタ", "方", "接尾辞"))
    assert pares(add_furigana("読み方"))[-1] == ("方", "かた")


def test_modelo_no_toca_lecturas_que_no_conoce(monkeypatch):
    # Con el SVM (ADR-16), la lectura de MeCab es siempre una candidata más: aunque no esté en el léxico (ほうほう),
    # solo cambia si el modelo está seguro de otra; aquí la respeta. Un trozo que no está en el léxico no se toca.
    con_tokens(monkeypatch, ("方", "ホウホウ", "方", "名詞"))
    assert pares(add_furigana("方")) == [("方", "ほうほう")]
    con_tokens(monkeypatch, ("猫", "ネコ", "猫", "名詞"))
    assert "猫" not in modelo.cargar().lexico
    assert pares(add_furigana("猫")) == [("猫", "ねこ")]


def test_1nichi_sin_mes_es_duracion(monkeypatch):
    # La regla de contadores va antes que el modelo (RF-09), aunque 一日 esté en su léxico (いちにち, ついたち).
    assert "一日" in modelo.cargar().lexico
    con_tokens(
        monkeypatch, ("１日", "ツイタチ", "１日", "名詞"), ("３", "サン", "３", "名詞"),
        ("回", "カイ", "回", "接尾辞"),
    )
    assert pares(add_furigana("１日３回"))[0] == ("１日", "いちにち")


def test_diccionario_personal_manda(monkeypatch):
    con_tokens(monkeypatch, ("美", "ビ", "美", "名詞"), ("咲", "サキ", "咲", "名詞"), ("さん", "サン", "さん", "接尾辞"))
    monkeypatch.setattr(readings, "personal", {"美咲": "みさき"})
    assert pares(add_furigana("美咲さん")) == [("美咲", "みさき"), ("さん", None)]


def test_diccionario_personal_con_okurigana(monkeypatch):
    con_tokens(monkeypatch, ("と", "ト", "と", "助詞"))
    monkeypatch.setattr(readings, "personal", {"辛い": "つらい"})
    assert pares(add_furigana("辛いと")) == [("辛", "つら"), ("いと", None)]


def test_predecir_con_el_modelo_real():
    # El modelo de verdad (modelo_lecturas.json) con el contexto de MeCab de unas palabras vecinas falsas.
    m = modelo.cargar()

    def decide(texto, palabra, mecab, *lista):
        i = texto.index(palabra)
        ctx = modelo.contexto_mecab(tokens_falsos(texto, lista), texto, i, i + len(palabra))
        return m.decidir(modelo.canonico(palabra), mecab, ctx)

    assert decide("あの方はどなたですか。", "方", "ほう", ("あの", "アノ", "あの", "連体詞"), ("方", "ホウ", "方", N),
                  ("は", "ハ", "は", "助詞"), ("どなた", "ドナタ", "どなた", "代名詞")) == "かた"
    assert decide("右の方へ曲がってください。", "方", "ほう", ("右", "ミギ", "右", N), ("の", "ノ", "の", "助詞"),
                  ("方", "ホウ", "方", N), ("へ", "ヘ", "へ", "助詞")) == "ほう"
    assert decide("何を食べる？", "何", "なん", ("何", "ナン", "何", "代名詞"), ("を", "ヲ", "を", "助詞"),
                  ("食べる", "タベル", "食べる", "動詞")) == "なに"
    assert modelo.frenado("接尾辞", "人", readings.LECTURAS_PREFERIDAS)  # el 人 de 日本人 (じん) no se decide


def test_nucleo():
    assert modelo.nucleo("ドアが開いた", 3, 6) == (3, 4)
    assert modelo.nucleo("１日", 0, 2) == (0, 2)


def test_lecturas_candidatas(monkeypatch):
    # F2 (RF-12): la actual, la personal, LECTURAS_ALTERNATIVAS y las del léxico del modelo, sin repetir.
    monkeypatch.setattr(readings, "personal", {"辛": "からい"})
    assert lecturas_candidatas("辛", "つら") == ["つら", "からい", "から"]
    assert lecturas_candidatas("開", "ひら") == ["ひら", "あ"]
    assert lecturas_candidatas("猫", "ねこ") == ["ねこ"]
    assert lecturas_candidatas("１日") == ["いちにち", "ついたち"]  # el número en kanji (ADR-14)


# --- Contadores detrás de cifras (12日 -> にち, no か) ---

N = "名詞"
SUF = "接尾辞"


def test_contador_12nichi(monkeypatch):
    # MeCab corta 12 + 日 y, sin contexto, lee 日 como カ.
    con_tokens(monkeypatch, ("12", "１２", "12", N), ("日", "カ", "日", SUF), ("、", "、", "、", "補助記号"))
    assert pares(add_furigana("12日、")) == [("12", None), ("日", "にち"), ("、", None)]


def test_contador_cifras_cortadas_de_otra_forma(monkeypatch):
    # Mismo resultado aunque MeCab corte 1 + 2日 (y lea ふつか) o deje 12日 junto.
    con_tokens(monkeypatch, ("１", "イチ", "１", N), ("２日", "フツカ", "２日", N))
    assert pares(add_furigana("１２日")) == [("１２", None), ("日", "にち")]
    con_tokens(monkeypatch, ("12日", "ジュウニニチ", "12日", N))
    assert pares(add_furigana("12日")) == [("12", None), ("日", "にち")]


def test_contador_con_lectura_propia_va_sobre_el_numero(monkeypatch):
    con_tokens(monkeypatch, ("2", "２", "2", N), ("日", "カ", "日", SUF), ("目", "メ", "目", SUF))
    assert pares(add_furigana("2日目")) == [("2日", "ふつか"), ("目", "め")]
    con_tokens(monkeypatch, ("２日", "フツカ", "２日", N))
    assert pares(add_furigana("２日")) == [("２日", "ふつか")]


def test_contador_fecha_completa(monkeypatch):
    con_tokens(
        monkeypatch,
        ("2026", "", "2026", N), ("年", "ネン", "年", SUF), ("11", "", "11", N), ("月", "ゲツ", "月", SUF),
        ("1", "", "1", N), ("日", "カ", "日", SUF),
    )
    assert pares(add_furigana("2026年11月1日")) == [
        ("2026", None), ("年", "ねん"), ("11", None), ("月", "がつ"), ("1日", "ついたち"),
    ]


def test_contador_no_toca_lo_que_no_va_detras_de_cifras(monkeypatch):
    # 日本 tras una cifra es otra palabra; ヶ月 lleva la ヶ en medio; 何日 no son cifras.
    con_tokens(monkeypatch, ("2", "", "2", N), ("日本", "ニッポン", "日本", N))
    assert pares(add_furigana("2日本")) == [("2", None), ("日本", "にほん")]
    con_tokens(monkeypatch, ("３", "", "３", N), ("ヶ", "カ", "ヶ", SUF), ("月", "ゲツ", "月", SUF))
    assert pares(add_furigana("３ヶ月"))[-1] == ("月", "げつ")
    con_tokens(monkeypatch, ("何", "ナン", "何", N), ("日", "ニチ", "日", SUF))
    assert pares(add_furigana("何日"))[-1] == ("日", "にち")


def test_contador_cifras_dentro_de_otra_palabra(monkeypatch):
    # Si MeCab mete la cifra en otra palabra con furigana, no se rompe: solo el contador.
    con_tokens(monkeypatch, ("第２", "ダイニ", "第２", "接頭辞"), ("日", "カ", "日", SUF))
    assert pares(add_furigana("第２日"))[-1] == ("日", "にち")


def test_lectura_contador():
    assert lectura_contador("14", "日", "", "") == ("じゅうよっか", True)
    assert lectura_contador("２４", "日", "", "") == ("にじゅうよっか", True)
    assert lectura_contador("114", "日", "", "") == ("にち", False)
    assert lectura_contador("5", "日", "3.", "") == ("にち", False)  # 3.5日
    assert lectura_contador("1", "日", "毎月", "") == ("ついたち", True)
    assert lectura_contador("1", "日", "", "中") == ("いちにち", True)
    assert lectura_contador("1", "人", "", "で") == ("ひとり", True)
    assert lectura_contador("1", "人", "", "前") == ("にん", False)  # 1人前: いちにんまえ
    assert lectura_contador("000", "人", "1,", "") == ("にん", False)  # 1,000人
    assert lectura_contador("20", "歳", "", "") == ("はたち", True)
    assert lectura_contador("20", "歳", "", "代") == ("さい", False)
    assert lectura_contador("4", "時", "", "") == ("じ", False)  # よじ: la cifra se lee sola


@pytest.mark.mecab
def test_contador_frase_real():
    pytest.importorskip("fugashi")
    texto = "このため会社は、この問題について調べて、12日、フアンCEOがやめたと言いました。"
    segs = add_furigana(texto)
    assert "".join(s.text for s in segs) == texto
    assert ("日", "にち") in pares(segs)
    assert ("問題", "もんだい") in pares(segs)
    # 会社 se mira con MeCab solo: el SVM (ADR-16) lee がいしゃ tras un sustantivo (aquí, ため), porque aprendió el
    # rendaku de 株式|会社 y 子|会社 en KWDLC y Wikipedia. Es un fallo conocido del modelo elegido, el mismo que en la
    # comparación de la 6i (6i.1, tarea 3); este test es de la regla de contadores (RF-10).
    assert ("会社", "かいしゃ") in pares(add_furigana(texto, usar_modelo=False))


def test_contador_pegado_a_un_sufijo(monkeypatch):
    # En tu PC MeCab da 3 + 日間 (カカン): el furigana salía «かかん».
    con_tokens(monkeypatch, ("3", "", "3", N), ("日間", "カカン", "日間", SUF), ("の", "ノ", "の", "助詞"))
    assert pares(add_furigana("3日間の")) == [("3日", "みっか"), ("間", "かん"), ("の", None)]
    con_tokens(monkeypatch, ("1", "", "1", N), ("人前", "ニンマエ", "人前", SUF))
    assert pares(add_furigana("1人前")) == [("1", None), ("人", "にん"), ("前", "まえ")]
    # 中 solo se separa tras 日 y 年: 4月中 lo decide MeCab.
    con_tokens(monkeypatch, ("4", "", "4", N), ("月中", "ゲッチュウ", "月中", N))
    assert pares(add_furigana("4月中")) == [("4", None), ("月中", "げっちゅう")]


def test_contador_con_sufijo_reanaliza_lo_que_sigue(monkeypatch):
    # En tu PC: 1 + 日中 (にっちゅう) + 雨 (う). Separado el contador, lo que
    # sigue se vuelve a analizar y 雨 se lee あめ.
    def falso(texto):
        if texto.startswith("雨"):
            return [Token(0, "雨", "アメ", "雨", N), Token(1, "で", "デ", "で", "助詞")]
        return [Token(0, "1", "", "1", N), Token(1, "日中", "ニッチュウ", "日中", N),
                Token(3, "雨", "ウ", "雨", SUF), Token(4, "で", "デ", "で", "助詞")]

    monkeypatch.setattr(readings, "tokens", falso)
    assert pares(add_furigana("1日中雨で")) == [("1日", "いちにち"), ("中", "じゅう"), ("雨", "あめ"), ("で", None)]


def test_contador_minutos():
    assert lectura_contador("6", "分", "", "待って") == ("ぷん", False)  # ろっぷん
    assert lectura_contador("5", "分", "", "") == ("ふん", False)  # ごふん
    assert lectura_contador("10", "分", "", "") == ("ぷん", False)  # じゅっぷん
    assert lectura_contador("5", "分", "3.", "") == ("ふん", False)  # 3.5分
    assert lectura_contador("2", "分", "", "の1") == ("ぶん", False)  # 2分の1
    assert lectura_contador("3", "分", "", "の一") == ("ぶん", False)


@pytest.mark.mecab
def test_contador_frases_reales_con_sufijo():
    pytest.importorskip("fugashi")
    p = pares(add_furigana("1日中雨で、2日目と3日間の予定を変えました。"))
    assert ("1日", "いちにち") in p and ("雨", "あめ") in p
    assert ("2日", "ふつか") in p and ("3日", "みっか") in p and ("間", "かん") in p
    assert ("分", "ぷん") in pares(add_furigana("6分待って"))


def test_contador_con_sufijo_suelto(monkeypatch):
    # En tu PC: 1 + 年 + 中 (チュウ) por separado. 1年中 = いちねんじゅう.
    con_tokens(monkeypatch, ("1", "", "1", N), ("年", "ネン", "年", SUF), ("中", "チュウ", "中", SUF))
    assert pares(add_furigana("1年中")) == [("1", None), ("年", "ねん"), ("中", "じゅう")]
    # 4月中 (しがつちゅう): 中 solo cambia tras 日 y 年.
    con_tokens(monkeypatch, ("4", "", "4", N), ("月", "ガツ", "月", SUF), ("中", "チュウ", "中", SUF))
    assert pares(add_furigana("4月中"))[-1] == ("中", "ちゅう")
    # 3日 + 後 (MeCab: あと) -> みっかご
    con_tokens(monkeypatch, ("3", "", "3", N), ("日", "カ", "日", SUF), ("後", "アト", "後", N))
    assert pares(add_furigana("3日後")) == [("3日", "みっか"), ("後", "ご")]
