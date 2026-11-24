"""Léxico de candidatas del modelo de lecturas (RF-11; fase 6i, tarea 12). No necesita MeCab.

Los textos con furigana de referencia (textos de control y noticia, en la notación de
tests/test_rf11_conjunto_de_control.py) se convierten aquí a los dos formatos de los corpus
(un zip pequeño como el de Aozora, con lecturas habladas con ー como las del braille, y líneas
como las de Tanaka, con okurigana) y se pasan por ml/candidatas.py. Tienen que salir exactamente
las lecturas de referencia: cada palabra con todas sus lecturas y el número exacto de ejemplos, y
solo las de dos o más lecturas como candidatas. Estos textos solo se usan en los tests: nunca entran
en el léxico ni en los ejemplos de entrenamiento (capas 4 y 5 del banco de pruebas).

Los textos de prensa y la noticia no se versionan (derechos de autor): si faltan, sus tests se
saltan. El test con los datos reales lee ml/datos/candidatas_lexico.json.gz (lo escribe
`python ml/candidatas.py`) y se salta si no existe.

Uso:  pytest tests/test_rf11_candidatas.py -v
"""
import gzip
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.append(str(RAIZ / "ml"))
import candidatas as cand  # noqa: E402

DATOS = Path(__file__).parent / "datos"
PROPIOS = DATOS / "textos_control_propios.md"
PRENSA = DATOS / "textos_control_prensa.md"  # no se versiona
NOTICIA = DATOS / "texto_auditoria_noticia.md"  # no se versiona
# Palabras de los textos propios que se vigilan: las ambiguas tienen dos o más lecturas en su referencia;
# 生物 (なまもの) y 今後 (こんご) solo una, así que en estos textos no son candidatas.
AMBIGUAS_PROPIOS = ["方", "何", "開", "今日", "人気", "辛", "一日", "分", "側", "何時", "種"]
UNA_LECTURA_PROPIOS = ["生物", "今後"]

_HIRA = re.compile(r"[ぁ-ゖ]+")


# ---------------------------------------------------------------- conversión a los formatos de los corpus

def hablada(lectura: str) -> str:
    """Lectura como la escribe el braille de Aozora: vocal larga -> ー (とうきょう -> とーきょー)."""
    out, anterior = [], None
    for c in lectura:
        v = cand.vocal(c)
        larga = anterior and ((v == anterior and c in "あいうえお") or (anterior, c) in (("e", "い"), ("o", "う")))
        out.append("ー" if larga else c)
        anterior = None if larga else v
    return "".join(out)


def _fichas(p):
    """Trozos del párrafo en orden: (texto, lectura o None, es palabra anotada)."""
    out, pos = [], 0
    for w in p.palabras:
        if w.ini > pos:
            out += [(m.group(), None, False) for m in re.finditer(r"[ぁ-ゖ]+|.", p.texto[pos:w.ini])]
        out.append((p.texto[w.ini:w.fin], w.lecturas[0] if w.lecturas else None, True))
        pos = w.fin
    out += [(m.group(), None, False) for m in re.finditer(r"[ぁ-ゖ]+|.", p.texto[pos:])]
    return out


def a_aozora(textos: dict, ruta: Path) -> Path:
    """Zip con el formato del corpus de furigana de Aozora (CRLF, lecturas habladas, 分かち書き)."""
    lineas, n = [], 0
    for ps in textos.values():
        for p in ps:
            n += 1
            lineas += [f"行番号: {n}\t\t", f"{p.texto}\t\t[入力文]", f"\t(lectura entera)\t[入力 読み]"]
            for texto, lectura, anotada in _fichas(p):
                if anotada and lectura:
                    lineas.append(f"{texto}\t{hablada(lectura)}\t漢字")
                    lineas.append("\t \t分かち書き")
                elif anotada:  # 《?》: sin lectura comprobada; no entra en el léxico
                    lineas.append(f"{texto}\t{texto}\t記号")
                else:
                    lineas.append(f"{texto}\t{texto}\t{'ひらがな' if _HIRA.fullmatch(texto) else '記号'}")
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("aozora_dataset/autor/obra/obra.txt", "\r\n".join(lineas) + "\r\n")
    return ruta


def a_tanaka(textos: dict, ruta: Path) -> Path:
    """examples.utf.gz con el formato de Tanaka: la palabra con su okurigana, `palabra(lectura){forma}`."""
    lineas = []
    for ps in textos.values():
        for p in ps:
            entradas = []
            for w in p.palabras:
                if not w.lecturas:
                    continue
                oku = re.match(r"[ぁ-ゖ]*", p.texto[w.fin:]).group()
                forma = p.texto[w.ini:w.fin] + oku
                entradas.append(f"{forma}({w.lecturas[0] + oku}){{{forma}}}")
            lineas += [f"A: {p.texto}\tEnglish.#ID=1_2", "B: " + " ".join(entradas)]
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    return ruta


def construir(textos, tmp_path, tanaka=True, aozora=True):
    """(léxico, mapa, ruta de los ejemplos) de los textos convertidos a uno o a los dos formatos."""
    rt = a_tanaka(textos, tmp_path / "examples.utf.gz") if tanaka else None
    ra = a_aozora(textos, tmp_path / "aozora.zip") if aozora else None
    crudas, frases, descartes = cand.contar(rt, ra)
    assert not descartes, descartes
    lexico, mapa = cand.construir(crudas)
    ejemplos = tmp_path / "ejemplos.tsv.gz"
    cand.escribir_ejemplos(mapa, cand.ambiguos(lexico), ejemplos, rt, ra)
    return lexico, mapa, ejemplos


def esperado(textos) -> dict:
    """{trozo: Counter(lectura)} de la referencia."""
    out = {}
    for (t, r), n in cand.referencia(textos).items():
        out.setdefault(t, Counter())[r] += n
    return out


def comprobar(textos, tmp_path):
    """El léxico y los ejemplos dan exactamente las lecturas de referencia, en los dos formatos."""
    lexico, _, ruta = construir(textos, tmp_path)
    ref = esperado(textos)
    assert set(lexico) == set(ref)
    for t, c in ref.items():
        assert lexico[t] == {r: [n, n] for r, n in c.items()}, t
    amb = {t for t, c in ref.items() if len(c) >= 2}
    assert cand.ambiguos(lexico) == amb
    vistos = Counter()
    for f in cand.leer_ejemplos(ruta):
        assert cand.canonico(f["frase"][f["inicio"]:f["fin"]]) == f["trozo"]
        vistos[(f["trozo"], f["lectura"], f["corpus"])] += 1
    assert vistos == Counter({(t, r, c): n for t in amb for r, n in ref[t].items() for c in cand.CORPUS})
    return lexico, ref


# ---------------------------------------------------------------- normalización y lectores

def test_rf11_normalizar_lecturas_habladas():
    assert cand.normalizar("トーキョー") == "とうきょう"
    assert cand.normalizar("せんせー") == "せんせい"
    assert cand.normalizar("おーきい", Counter({"おおきい": 3})) == "おおきい"  # gana la forma de los datos
    assert cand.normalizar("ねーさん", Counter({"ねえさん": 1, "ねいさん": 0})) == "ねえさん"
    assert cand.normalizar("すざく おおじ") == "すざくおおじ"
    assert cand.normalizar("かー") == "かあ" and cand.normalizar("にー") == "にい" and cand.normalizar("くー") == "くう"
    assert cand.normalizar("ゔぇーる") == "ゔぇえる" or cand.normalizar("ゔぇーる") == "ゔぇいる"
    assert cand.normalizar("ーあ") is None and cand.normalizar("んー") is None  # sin vocal delante
    assert cand.normalizar("23") is None


def test_rf11_hablada_y_vuelta():
    """La conversión de los tests hace lo que hace el braille, y la normalización lo deshace."""
    assert hablada("とうきょう") == "とーきょー" and hablada("せんせい") == "せんせー"
    assert hablada("おおぜい") == "おーぜー" and hablada("おかあさん") == "おかーさん"
    assert cand.normalizar(hablada("おおぜい"), Counter({"おおぜい": 1})) == "おおぜい"


def test_rf11_trozos_tanaka_okurigana():
    assert cand.trozos_tanaka("開く", "あく", "窓が開いた。", 2, 5) == [(2, 3, "開", "あ")]
    assert cand.trozos_tanaka("取り扱い", "とりあつかい", "取り扱いに注意", 0, 4) == [
        (0, 1, "取", "と"), (2, 3, "扱", "あつか")]
    assert cand.trozos_tanaka("一日", "ついたち", "四月一日", 2, 4) == [(2, 4, "一日", "ついたち")]
    assert cand.trozos_tanaka("開く", "ひらく", "窓が開いた。", 2, 5) == [(2, 3, "開", "ひら")]
    assert cand.trozos_tanaka("3ヶ月", "さんかげつ", "3ヶ月前", 0, 3) == [(0, 3, "3ヶ月", "さんかげつ")]
    assert cand.trozos_tanaka("足", "あし", "脚が痛い", 0, 1) is None  # otra grafía: la resuelve leer_tanaka
    assert cand.trozos_tanaka("開く", "あける", "窓を開ける", 2, 5) is None  # la lectura no casa con el okurigana


def test_rf11_tanaka_otra_grafia(tmp_path):
    """Si la frase escribe la palabra de otra forma (脚 por 足, １日 por 一日), se usa esa forma, canónica."""
    ruta = tmp_path / "examples.utf.gz"
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("A: 脚が痛い。\tMy leg hurts.#ID=1_2\nB: 足(あし){脚} が 痛い(いたい)\n"
                "A: １日に出発する。\tWe leave on the 1st.#ID=3_4\nB: 一日(ついたち){１日} に 出発\n")
    descartes = Counter()
    frases = list(cand.leer_tanaka(ruta, descartes))
    assert frases == [("tanaka:1", "脚が痛い。", [(0, 1, "脚", "あし", ""), (2, 3, "痛", "いた", "")]),
                      ("tanaka:2", "１日に出発する。", [(0, 2, "一日", "ついたち", "")])]  # ADR-14: １日 = 一日
    assert not descartes


def test_rf11_numeros_en_kanji():
    """ADR-14: la clave de un trozo lleva el número en kanji, como se escribe en japonés."""
    casos = {"１日": "一日", "1日": "一日", "10分": "十分", "20歳": "二十歳", "21日": "二十一日",
             "105": "百五", "2019年": "二千十九年", "3ヶ月": "三ヶ月", "二十日": "二十日", "007": "007", "12345": "12345"}
    assert {x: cand.canonico(x) for x in casos} == casos


def _zip_aozora(ruta, frases):
    """Zip con frases del corpus: [(texto, [(superficie, lectura, tipo)])]."""
    lineas = []
    for n, (texto, fichas) in enumerate(frases, 1):
        lineas += [f"行番号: {n}\t\t", f"{texto}\t\t[入力文]", "\t-\t[入力 読み]"]
        lineas += ["\t".join(f) for f in fichas]
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("aozora_dataset/a/o/o.txt", "\r\n".join(lineas) + "\r\n")
    return ruta


def test_rf11_numero_y_contador_aozora(tmp_path):
    """ADR-14: 漢数字 + contador se unen solo si los datos tienen una sola lectura entera que encaja."""
    ruta = _zip_aozora(tmp_path / "a.zip", [
        ("四月一日だ。", [("四月", "しがつ", "漢字"), ("一日", "ついたち", "漢字"), ("だ", "だ", "ひらがな")]),
        ("一日中。", [("一日", "いちにち", "漢字"), ("中", "じゅう", "漢字")]),
        ("十分だ。", [("十分", "じゅうぶん", "漢字"), ("だ", "だ", "ひらがな")]),
        ("十分後。", [("十分", "じっぷん", "漢字"), ("後", "ご", "漢字")]),
        ("十分前。", [("十分", "じゅっぷん", "漢字"), ("前", "まえ", "漢字")]),
        ("一日休む。", [("一", "1", "漢数字"), ("日", "にち", "漢字"), ("休", "やす", "漢字"), ("む", "む", "ひらがな")]),
        ("十分待つ。", [("十", "10", "漢数字"), ("分", "ぷん", "漢字"), ("待", "ま", "漢字"), ("つ", "つ", "ひらがな")]),
        ("三人だ。", [("三", "3", "漢数字"), ("人", "にん", "漢字"), ("だ", "だ", "ひらがな")]),
    ])
    crudas, _, descartes = cand.contar(None, ruta)
    lexico, mapa = cand.construir(crudas)
    assert lexico["一日"] == {"ついたち": [0, 1], "いちにち": [0, 2]}  # 一 + 日 (にち) -> いちにち
    assert lexico["分"] == {"ぷん": [0, 1]}  # 十分: じっぷん y じゅっぷん acaban en ぷん: no se elige
    assert lexico["人"] == {"にん": [0, 1]}  # 三人 no está entero en los datos
    ejemplos = tmp_path / "e.tsv.gz"
    cand.escribir_ejemplos(mapa, cand.ambiguos(lexico), ejemplos, None, ruta)
    filas = [(f["frase"][f["inicio"]:f["fin"]], f["trozo"], f["lectura"]) for f in cand.leer_ejemplos(ejemplos)]
    assert ("一日", "一日", "いちにち") in filas and filas.count(("一日", "一日", "いちにち")) == 2


def test_rf11_aozora_formato_real(tmp_path):
    """Frase como las del corpus: CRLF, `|` de ruby, 漢数字 (cifra en la lectura) y lectura con espacio."""
    texto = "\r\n".join([
        "行番号: 1\t\t", "所々|丹塗の朱雀大路に二三人。\t\t[入力文]", "\tところどころ ...\t[入力 読み]",
        "所々\tところどころ\t漢字", "\t \t分かち書き", "丹塗\tにぬり\t漢字", "の\tの\tひらがな",
        "朱雀大路\tすざく おーじ\t漢字", "に\tに\tひらがな", "二三\t23\t漢数字", "人\tにん\t漢字",
        "\t…\t記号", "。\t。\t記号", ""])  # trozo vacío (puntuación): se salta
    ruta = tmp_path / "a.zip"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("aozora_dataset/芥川/羅生門/r.txt", texto)
    descartes = Counter()
    (origen, frase, trozos), = list(cand.leer_aozora(ruta, descartes))
    assert origen == "芥川/羅生門" and frase == "所々丹塗の朱雀大路に二三人。"
    assert [(frase[i:j], t, r, num) for i, j, t, r, num in trozos] == [
        ("所々", "所々", "ところどころ", ""), ("丹塗", "丹塗", "にぬり", ""),
        ("朱雀大路", "朱雀大路", "すざくおーじ", ""), ("人", "人", "にん", "二三")]  # el 漢数字 de delante
    assert not descartes


# ---------------------------------------------------------------- textos con referencia

def test_rf11_candidatas_textos_propios(tmp_path):
    """Los textos propios dan exactamente su referencia; las palabras ambiguas, con todas sus lecturas."""
    textos = cand.leer_textos(PROPIOS)
    lexico, ref = comprobar(textos, tmp_path)
    for t in AMBIGUAS_PROPIOS + UNA_LECTURA_PROPIOS:
        assert lexico[t] == {r: [n, n] for r, n in ref[t].items()}, t
        assert (t in cand.ambiguos(lexico)) == (t in AMBIGUAS_PROPIOS), t
    assert lexico["分"] == {"ぶん": [3, 3], "ふん": [2, 2], "ぷん": [1, 1]}
    unicas = {t for t, c in ref.items() if len(c) == 1}
    assert unicas and not unicas & cand.ambiguos(lexico)


def test_rf11_candidatas_un_solo_corpus(tmp_path):
    """Con un solo corpus, las cuentas van a su columna; la ー sin datos sale con la forma de por defecto."""
    textos = cand.leer_textos(PROPIOS)
    ref = esperado(textos)
    solo_tanaka, _, _ = construir(textos, tmp_path, aozora=False)
    assert solo_tanaka == {t: {r: [n, 0] for r, n in c.items()} for t, c in ref.items()}
    solo_aozora, mapa, _ = construir(textos, tmp_path, tanaka=False)
    for t, c in ref.items():
        for r, n in c.items():
            forma = cand.normalizar(hablada(r))  # sin datos: え -> い, お -> う
            assert solo_aozora[t][forma][1] >= n, (t, r)


@pytest.mark.datos
@pytest.mark.parametrize("ruta", [PRENSA, NOTICIA], ids=["prensa", "noticia"])
def test_rf11_candidatas_textos_sin_versionar(ruta, tmp_path):
    if not ruta.exists():
        pytest.skip(f"falta {ruta.name} (no se versiona)")
    comprobar(cand.leer_textos(ruta), tmp_path)


def test_rf11_candidatas_todos_los_textos_juntos(tmp_path):
    """Los textos juntos suman sus cuentas (palabras que se repiten de un texto a otro)."""
    textos = {}
    for ruta in (PROPIOS, PRENSA, NOTICIA):
        if ruta.exists():
            textos.update(cand.leer_textos(ruta))
    comprobar(textos, tmp_path)


def test_rf11_cobertura():
    lexico = {"方": {"ほう": [3, 9], "かた": [1, 4]}, "山": {"やま": [5, 5]}, "日": {"ひ": [0, 30], "にち": [0, 2]}}
    cob = cand.cobertura(lexico, [("方", ["かた"]), ("山", ["さん"]), ("日", ["にち"]), ("空", ["そら"])])
    assert cob["palabras"] == 4 and cob["en el léxico"] == 3 and cob["referencia entre las candidatas"] == 2
    assert cob["≥ 2 lecturas con ≥ 1"] == 2 and cob["≥ 2 lecturas con ≥ 5"] == 1 and cob["≥ 2 lecturas con ≥ 20"] == 0


# ---------------------------------------------------------------- datos reales

@pytest.mark.datos
def test_rf11_candidatas_datos_reales():
    """Con los corpus de verdad, las palabras del modelo actual salen con sus dos lecturas."""
    if not cand.LEXICO.exists():
        pytest.skip("falta ml/datos/candidatas_lexico.json.gz (python ml/candidatas.py)")
    lexico = cand.cargar_lexico()
    esperadas = {"方": {"ほう", "かた"}, "何": {"なに", "なん"}, "開": {"あ", "ひら"},
                 "分": {"ふん", "ぶん"}, "一日": {"いちにち", "ついたち"}, "側": {"がわ", "そば"}}
    for t, lecturas in esperadas.items():
        assert lecturas <= set(cand.lecturas_con(lexico[t], 10)), (t, lexico[t])
    amb = cand.ambiguos(lexico, 10)
    assert set(esperadas) <= amb
    assert "今後" in lexico and "こんご" in lexico["今後"]
    assert lexico["一日"]["いちにち"][1] >= 100  # ADR-14: 一 + 日 de Aozora unidos
