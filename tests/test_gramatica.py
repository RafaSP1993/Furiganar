import pytest

from furiedit import gramatica
from furiedit.gramatica import (
    CATEGORIAS,
    TEMAS,
    analizar,
    analizar_documento,
    contraste,
    css_analisis,
    fondo,
    mezcla,
    recuento,
    trazo,
)
from furiedit.readings import Token


def fichas(*palabras):
    """Analizador falso: cada palabra es (texto, pos1, pos2, pos3, base); pos2,
    pos3 y base son opcionales. Las posiciones se calculan seguidas."""

    def analizador(texto):
        out, pos = [], 0
        for p in palabras:
            t, pos1, pos2, pos3, base = (list(p) + ["", "", ""])[:5]
            out.append(Token(pos, t, None, base or t, pos1, pos2, pos3))
            pos += len(t)
        assert "".join(p[0] for p in palabras) == texto
        return out

    return analizador


def cats(texto, *palabras, terminaciones=True):
    return [(texto[a:b], c) for a, b, c in analizar(texto, terminaciones, fichas(*palabras))]


# --- Terminaciones con su palabra ---

TABEMASHITA = [("食べ", "動詞", "一般"), ("まし", "助動詞"), ("た", "助動詞")]


def test_verbo_con_terminaciones():
    assert cats("食べました", *TABEMASHITA) == [("食べました", "verbo")]


def test_sin_terminaciones_cada_trozo_lo_suyo():
    assert cats("食べました", *TABEMASHITA, terminaciones=False) == [
        ("食べ", "verbo"), ("まし", "auxiliar"), ("た", "auxiliar"),
    ]


def test_adjetivo_i_conjugado():
    assert cats("高かった", ("高かっ", "形容詞", "一般"), ("た", "助動詞")) == [("高かった", "adjetivo-i")]
    assert cats("高くない", ("高く", "形容詞", "一般"), ("ない", "形容詞", "非自立可能", "", "ない")) == [
        ("高くない", "adjetivo-i"),
    ]


def test_forma_te_y_verbo_de_apoyo():
    assert cats(
        "食べています",
        ("食べ", "動詞", "一般"), ("て", "助詞", "接続助詞"),
        ("い", "動詞", "非自立可能", "", "いる"), ("ます", "助動詞"),
    ) == [("食べています", "verbo")]


def test_ba_se_une_pero_kara_no():
    assert cats("読めば", ("読め", "動詞", "一般"), ("ば", "助詞", "接続助詞")) == [("読めば", "verbo")]
    assert cats("行くから", ("行く", "動詞", "一般"), ("から", "助詞", "接続助詞")) == [
        ("行く", "verbo"), ("から", "particula"),
    ]


def test_aru_suelto_no_se_une_a_un_sustantivo():
    assert cats("本がある", ("本", "名詞", "普通名詞"), ("が", "助詞", "格助詞"),
                ("ある", "動詞", "非自立可能")) == [
        ("本", "sustantivo"), ("が", "particula"), ("ある", "verbo"),
    ]


def test_desu_tras_sustantivo_va_aparte():
    assert cats("学生です", ("学生", "名詞", "普通名詞"), ("です", "助動詞")) == [
        ("学生", "sustantivo"), ("です", "auxiliar"),
    ]


# --- する, adjetivos -na ---

def test_verbo_con_suru():
    benkyo = ("勉強", "名詞", "普通名詞", "サ変可能")
    assert cats("勉強する", benkyo, ("する", "動詞", "非自立可能", "", "する")) == [("勉強する", "verbo")]
    shimasu = [benkyo, ("し", "動詞", "非自立可能", "", "する"), ("ます", "助動詞")]
    assert cats("勉強します", *shimasu) == [("勉強します", "verbo")]
    assert cats("勉強します", *shimasu, terminaciones=False) == [("勉強し", "verbo"), ("ます", "auxiliar")]


def test_suru_con_particula_por_medio():
    assert cats("勉強をする", ("勉強", "名詞", "普通名詞", "サ変可能"), ("を", "助詞", "格助詞"),
                ("する", "動詞", "非自立可能", "", "する")) == [
        ("勉強", "sustantivo"), ("を", "particula"), ("する", "verbo"),
    ]


def test_suru_tras_sustantivo_que_no_lo_admite():
    # 本 no es サ変可能: «本する» no existe, pero si MeCab lo da, no se convierte en verbo.
    assert cats("本する", ("本", "名詞", "普通名詞"), ("する", "動詞", "非自立可能", "", "する")) == [
        ("本", "sustantivo"), ("する", "verbo"),
    ]


def test_adjetivo_na():
    assert cats("静かな町", ("静か", "形状詞", "一般"), ("な", "助動詞"), ("町", "名詞", "普通名詞")) == [
        ("静かな", "adjetivo-na"), ("町", "sustantivo"),
    ]


def test_sustantivo_que_hace_de_adjetivo_na():
    genki = ("元気", "名詞", "普通名詞", "形状詞可能")
    assert cats("元気な人", genki, ("な", "助動詞"), ("人", "名詞", "普通名詞")) == [
        ("元気な", "adjetivo-na"), ("人", "sustantivo"),
    ]
    assert cats("元気な", genki, ("な", "助動詞"), terminaciones=False) == [
        ("元気", "adjetivo-na"), ("な", "auxiliar"),
    ]
    assert cats("元気です", genki, ("です", "助動詞")) == [("元気", "sustantivo"), ("です", "auxiliar")]


def test_sou_de_apariencia_es_terminacion():
    assert cats("降りそうだ", ("降り", "動詞", "一般"), ("そう", "形状詞", "助動詞語幹"), ("だ", "助動詞")) == [
        ("降りそうだ", "verbo"),
    ]


# --- Pronombres, sufijos y prefijos ---

def test_pronombre_personal_y_demostrativo():
    assert cats("私", ("私", "代名詞")) == [("私", "pronombre")]
    assert cats("これ", ("これ", "代名詞")) == [("これ", "demostrativo")]
    assert cats("彼女", ("彼女", "代名詞")) == [("彼女", "pronombre")]


def test_sufijo_va_con_su_palabra():
    assert cats("私たちは", ("私", "代名詞"), ("たち", "接尾辞", "名詞的"), ("は", "助詞", "係助詞")) == [
        ("私たち", "pronombre"), ("は", "particula"),
    ]
    assert cats("田中さん", ("田中", "名詞", "固有名詞"), ("さん", "接尾辞", "名詞的")) == [
        ("田中さん", "nombre-propio"),
    ]
    assert cats("12日", ("12", "名詞", "数詞"), ("日", "接尾辞", "名詞的")) == [("12日", "numero")]


def test_sufijo_que_cambia_la_palabra():
    assert cats("日本的な", ("日本", "名詞", "固有名詞"), ("的", "接尾辞", "形状詞的"), ("な", "助動詞")) == [
        ("日本的な", "adjetivo-na"),
    ]
    assert cats("子供っぽい", ("子供", "名詞", "普通名詞"), ("っぽい", "接尾辞", "形容詞的")) == [
        ("子供っぽい", "adjetivo-i"),
    ]


def test_sufijo_tras_verbo_va_aparte():
    assert cats("食べ方", ("食べ", "動詞", "一般"), ("方", "接尾辞", "名詞的")) == [
        ("食べ", "verbo"), ("方", "sustantivo"),
    ]


def test_prefijo_va_con_la_palabra_siguiente():
    assert cats("お茶", ("お", "接頭辞"), ("茶", "名詞", "普通名詞")) == [("お茶", "sustantivo")]
    assert cats("お。", ("お", "接頭辞"), ("。", "補助記号", "句点")) == []


# --- Lo que no se colorea ---

def test_signos_y_espacios_no_se_colorean():
    assert cats("はい、　ああ。", ("はい", "感動詞"), ("、", "補助記号"), ("　", "空白"),
                ("ああ", "感動詞"), ("。", "補助記号")) == [("はい", "interjeccion"), ("ああ", "interjeccion")]


def test_un_espacio_corta_la_palabra():
    # 食べ + (espacio) + ます: el espacio separa, no se pinta todo junto.
    assert cats("食べ ます", ("食べ", "動詞", "一般"), (" ", "空白"), ("ます", "助動詞")) == [
        ("食べ", "verbo"), ("ます", "auxiliar"),
    ]


# --- Documento: líneas y posiciones de JavaScript ---

def test_cada_linea_se_analiza_aparte():
    vistas = []

    def analizador(texto):
        vistas.append(texto)
        return [Token(0, texto, None, texto, "名詞", "普通名詞")]

    tramos = analizar_documento("本猫犬", [1, 2], analizador=analizador)
    assert vistas == ["本", "猫", "犬"]
    assert tramos == [[0, 1, "sustantivo"], [1, 2, "sustantivo"], [2, 3, "sustantivo"]]


def test_posiciones_en_utf16():
    # 𠮟 está fuera del plano básico: en JavaScript ocupa dos unidades.
    def analizador(texto):
        if texto == "𠮟る":
            return [Token(0, "𠮟る", None, "𠮟る", "動詞", "一般")]
        return [Token(0, texto, None, texto, "名詞", "普通名詞")]

    assert analizar_documento("𠮟る本", [3], analizador=analizador) == [
        [0, 3, "verbo"], [3, 4, "sustantivo"],
    ]


def test_documento_vacio():
    assert analizar_documento("", [], analizador=lambda t: []) == []


def test_recuento():
    r = recuento([[0, 1, "verbo"], [1, 2, "verbo"], [3, 4, "particula"]])
    assert r["verbo"] == 2 and r["particula"] == 1 and r["sustantivo"] == 0
    assert list(r) == [c[0] for c in CATEGORIAS]


# --- Colores ---

@pytest.mark.parametrize("tema", list(TEMAS))
def test_el_texto_se_lee_sobre_el_fondo_de_color(tema):
    papel, tinta = TEMAS[tema]
    for clave, *_ in CATEGORIAS:
        color = fondo(clave, tema)
        visto = mezcla(color[:7], papel, int(color[7:], 16) / 255)
        assert contraste(tinta, visto) >= 4.5, (clave, tema, contraste(tinta, visto))


@pytest.mark.parametrize("tema", list(TEMAS))
def test_el_subrayado_se_distingue_del_papel(tema):
    for clave, *_ in CATEGORIAS:
        assert contraste(trazo(clave, tema), TEMAS[tema][0]) >= gramatica.CONTRASTE_TRAZO, (clave, tema)


def test_css_solo_en_pantalla():
    css = css_analisis()
    assert css.startswith("@media screen {")
    assert css.count("::highlight(g-") == len(CATEGORIAS) * 6
    assert "print" not in css


# --- Con MeCab de verdad (solo donde está instalado: en el PC, no en las pruebas sin diccionario) ---

@pytest.mark.mecab
def test_con_mecab_real():
    pytest.importorskip("fugashi")
    pytest.importorskip("unidic_lite")

    def ver(texto):
        return [(texto[a:b], c) for a, b, c in analizar(texto)]

    assert ver("食べました") == [("食べました", "verbo")]
    assert ver("高かった") == [("高かった", "adjetivo-i")]
    assert ver("勉強します") == [("勉強します", "verbo")]
    assert ver("静かな町")[0] == ("静かな", "adjetivo-na")
    assert ver("私たちは")[0] == ("私たち", "pronombre")
    assert ver("これは本です。") == [
        ("これ", "demostrativo"), ("は", "particula"), ("本", "sustantivo"), ("です", "auxiliar"),
    ]
