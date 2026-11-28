"""El SVM lineal de candidatas en la app (RF-11, criterios 1 a 3; RF-09; RF-12; ADR-16; fase 6i.1, tarea 1).

Sin MeCab: las palabras vecinas salen de un analizador falso (tokens fijos con la categoría de UniDic). Los casos de 方
se eligieron con frases de `dev` de Tanaka y con las dos del plan (会員以外の方, 山の方から), no con las capas 3 y 4.
Los que necesitan `ml/datos/` (el modelo que midió la comparación de la 6i y las características de `dev`) se saltan
si faltan.

Uso:  pytest tests/test_modelo.py -v
"""
import gzip
import json
import time
from pathlib import Path

import pytest

from furiedit import modelo, readings
from furiedit.readings import Token, add_furigana

RAIZ = Path(__file__).resolve().parent.parent
DATOS_ML = RAIZ / "ml" / "datos"
COMPARACION = DATOS_ML / "modelo_candidatas_svm.json"  # el modelo que midió la comparación de la 6i
CARACTERISTICAS = DATOS_ML / "caracteristicas_mecab.tsv.gz"
MUESTRA = 20_000  # filas de dev de la muestra fija (las primeras del archivo)
CAMPOS = ("pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula", "numero_delante",
          "sigue_suru")

N, P, J, K = "名詞", "普通名詞", "助詞", "格助詞"
FIN = ("。", "", "。", "補助記号", "句点")


def toks(texto, lista):
    """Tokens falsos ((texto, lectura, base, tipo[, pos2])) en orden, con su posición en texto."""
    out, pos = [], 0
    for t, lectura, base, tipo, *pos2 in lista:
        i = texto.find(t, pos)
        if i >= 0:
            out.append(Token(i, t, lectura, base, tipo, *pos2))
            pos = i + len(t)
    return out


def con_tokens(monkeypatch, lista):
    monkeypatch.setattr(readings, "tokens", lambda texto: toks(texto, lista))
    dicc = readings.PersonalDictionaryService()
    monkeypatch.setattr(readings, "_default_dictionary", dicc)
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", dicc)


def lectura(segmentos, texto, palabra):
    """La lectura que la app pone sobre palabra (la primera vez que sale en texto)."""
    i, pos = texto.index(palabra), 0
    for s in segmentos:
        if pos == i and s.text == palabra:
            return s.ruby
        pos += len(s.text)
    raise AssertionError(f"{palabra} no es un segmento: {[(s.text, s.ruby) for s in segmentos]}")


def solo_modelo(texto, palabra, mecab, lista):
    """Lo que decidiría el modelo solo, sin frenos (contexto de los mismos tokens falsos)."""
    i = texto.index(palabra)
    ctx = modelo.contexto_mecab(toks(texto, lista), texto, i, i + len(palabra))
    return modelo.cargar().decidir(modelo.canonico(palabra), mecab, ctx)


# Frases con 方 (ほう / かた): MeCab lee ほう en las cuatro.
KAIIN = ("会員以外の方はこちらへ。", [("会員", "カイイン", "会員", N, P), ("以外", "イガイ", "以外", N, P),
                                    ("の", "ノ", "の", J, K), ("方", "ホウ", "方", N, P), ("は", "ハ", "は", J, "係助詞"),
                                    ("こちら", "コチラ", "こちら", "代名詞"), ("へ", "ヘ", "へ", J, K), FIN])
YAMA = ("山の方から風が吹く。", [("山", "ヤマ", "山", N, P), ("の", "ノ", "の", J, K), ("方", "ホウ", "方", N, P),
                               ("から", "カラ", "から", J, K), ("風", "カゼ", "風", N, P), ("が", "ガ", "が", J, K),
                               ("吹く", "フク", "吹く", "動詞", "一般"), FIN])
TANTO = ("担当の方はどなたですか。", [("担当", "タントウ", "担当", N, P), ("の", "ノ", "の", J, K), ("方", "ホウ", "方", N, P),
                                    ("は", "ハ", "は", J, "係助詞"), ("どなた", "ドナタ", "どなた", "代名詞"),
                                    ("です", "デス", "です", "助動詞"), ("か", "カ", "か", J, "終助詞"), FIN])
MURA = ("彼は村の方に足を向けた。", [("彼", "カレ", "彼", "代名詞"), ("は", "ハ", "は", J, "係助詞"), ("村", "ムラ", "村", N, P),
                                   ("の", "ノ", "の", J, K), ("方", "ホウ", "方", N, P), ("に", "ニ", "に", J, K),
                                   ("足", "アシ", "足", N, P), ("を", "ヲ", "を", J, K),
                                   ("向け", "ムケ", "向ける", "動詞", "一般"), ("た", "タ", "た", "助動詞"), FIN])


# ---------------------------------------------------------------- el archivo del modelo


def test_json_formato_y_tamano():
    """RF-11, criterio 3: JSON compacto ≤ 2 MB con {tipo, nota, umbral, lexico, pesos}: el SVM elegido."""
    assert modelo.RUTA.stat().st_size <= 2_000_000, f"{modelo.RUTA.stat().st_size} bytes"
    datos = json.loads(modelo.RUTA.read_text(encoding="utf-8"))
    assert set(datos) == {"tipo", "nota", "umbral", "lexico", "pesos"}
    assert datos["tipo"] == "svm-candidatas" and datos["umbral"] == 0.5
    assert len(datos["lexico"]) == 1014  # sin Aozora, mínimo 1, train + dev (ADR-16)
    assert all(len(lec) >= 2 for lec in datos["lexico"].values())
    assert all(abs(w) >= 0.05 for w in datos["pesos"].values())  # poda 0,05
    # compacto: el archivo es exactamente el JSON sin espacios (los «: » de la nota están dentro de una cadena)
    assert modelo.RUTA.read_text(encoding="utf-8") == json.dumps(datos, ensure_ascii=False, separators=(",", ":"))


def test_entrena_y_predice_con_las_mismas_funciones():
    """ml/candidatas_modelo.py entrena con las mismas funciones que usa la app para predecir."""
    from ml import candidatas as cand
    from ml import candidatas_modelo as cm

    assert cm.contexto is modelo.contexto and cm.rasgos_par is modelo.rasgos_par
    assert cm.candidatas_de is modelo.candidatas_de and cm.SALIDA == modelo.RUTA
    assert cand.canonico is modelo.canonico


@pytest.mark.datos
@pytest.mark.skipif(not COMPARACION.exists(), reason=f"falta ml/datos/{COMPARACION.name}")
def test_igual_que_el_modelo_de_la_comparacion():
    """El JSON de la app es el modelo que midió la comparación de la 6i: mismo léxico y mismo umbral; y, si están las
    características, decide lo mismo en una muestra fija de dev (las primeras MUESTRA filas de Tanaka, KWDLC y
    Wikipedia)."""
    app = modelo.cargar()
    medido = modelo.Modelo.leer(COMPARACION)
    assert app.lexico == medido.lexico and app.umbral == medido.umbral
    distintos_pesos = sum(app.pesos.get(r) != w for r, w in medido.pesos.items()) + len(set(app.pesos) - set(medido.pesos))
    if not CARACTERISTICAS.exists():
        assert distintos_pesos == 0, f"{distintos_pesos} pesos distintos y no hay características para comparar"
        return
    n, distintas, ejemplos = 0, 0, []
    with gzip.open(CARACTERISTICAS, "rt", encoding="utf-8") as f:
        cab = f.readline().rstrip("\n").split("\t")
        k = {c: x for x, c in enumerate(cab)}
        for linea in f:
            v = linea.rstrip("\n").split("\t")
            if v[k["parte"]] != "dev" or v[k["corpus"]] == "aozora" or v[k["trozo"]] not in app.lexico:
                continue
            ctx = modelo.contexto(v[k["frase"]], int(v[k["inicio"]]), int(v[k["fin"]]), *(v[k[c]] for c in CAMPOS))
            a = app.decidir(v[k["trozo"]], v[k["lectura_mecab"]], ctx)
            b = medido.decidir(v[k["trozo"]], v[k["lectura_mecab"]], ctx)
            n += 1
            if a != b:
                distintas += 1
                ejemplos.append((v[k["trozo"]], v[k["lectura_mecab"]], a, b))
            if n >= MUESTRA:
                break
    print(f"\nRF-11: {n} decisiones de dev; {distintas} distintas del modelo de la comparación "
          f"({distintos_pesos} pesos distintos). Ejemplos: {ejemplos[:10]}")
    assert n > 0 and distintas == 0, ejemplos[:10]


def test_tiempo_por_decision():
    """RF-11, criterio 3: ≤ 1 ms por decisión (contexto de las vecinas + puntuación), en todos los trozos del
    léxico."""
    m = modelo.cargar()
    texto, lista = KAIIN
    tk = toks(texto, lista)
    inicios = [t.inicio for t in tk]
    finales = [t.inicio + len(t.texto) for t in tk]
    trozos = list(m.lexico)
    t0 = time.perf_counter()
    for trozo in trozos:
        ctx = modelo.contexto_mecab(tk, texto, 5, 6, inicios, finales)
        m.decidir(modelo.canonico(trozo), next(iter(m.lexico[trozo])), ctx)
    ms = 1000 * (time.perf_counter() - t0) / len(trozos)
    print(f"\nRF-11: {ms:.3f} ms por decisión ({len(trozos)} trozos)")
    assert ms <= 1.0


# ---------------------------------------------------------------- en todo el texto, con las palabras vecinas


def test_decide_en_cualquier_trozo_del_lexico(monkeypatch):
    """RF-11, criterio 1: sin lista de palabras: decide en cada trozo de kanji del léxico, también dentro de una
    palabra con varios trozos (sin la condición de «un solo trozo» del modelo de 8 palabras)."""
    m = modelo.cargar()
    assert len(m.lexico) > 8 and {"方", "何", "開", "会社", "中", "後"} <= set(m.lexico)
    texto, lista = KAIIN
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "方") == "かた"
    assert lectura(add_furigana(texto, usar_modelo=False), texto, "方") == "ほう"
    # 立ち上がっ (un token con dos trozos de kanji, los dos en el léxico): decide en cada trozo.
    texto = "彼は立ち上がった。"
    lista = [("彼", "カレ", "彼", "代名詞"), ("は", "ハ", "は", J, "係助詞"),
             ("立ち上がっ", "タチアガッ", "立ち上がる", "動詞", "一般"), ("た", "タ", "た", "助動詞"), FIN]
    assert {"立", "上"} <= set(m.lexico)
    con_tokens(monkeypatch, lista)
    segs = add_furigana(texto)
    assert lectura(segs, texto, "立") == solo_modelo(texto, "立", "た", lista)
    assert lectura(segs, texto, "上") == solo_modelo(texto, "上", "あ", lista)


@pytest.mark.parametrize("frase, esperada", [(KAIIN, "かた"), (TANTO, "かた"), (YAMA, "ほう"), (MURA, "ほう")],
                         ids=["会員以外の方", "担当の方", "山の方から", "村の方に"])
def test_kata_y_hou_segun_las_vecinas(monkeypatch, frase, esperada):
    """方 con las palabras vecinas: pasa a かた cuando es «persona» y se queda en ほう cuando es «dirección»."""
    texto, lista = frase
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "方") == esperada


def test_igual_por_la_app_que_directo(monkeypatch):
    """El camino de la app (readings._con_modelo) da lo mismo que llamar al modelo con el contexto de MeCab, como lo
    midió la comparación (con_candidatas de la 6i)."""
    for texto, lista in (KAIIN, YAMA, TANTO, MURA):
        con_tokens(monkeypatch, lista)
        assert lectura(add_furigana(texto), texto, "方") == solo_modelo(texto, "方", "ほう", lista)


def test_vecinas_tras_reanalizar(monkeypatch):
    """Tras un contador con sufijo (2時間) se reanaliza lo que sigue; el contexto del modelo sigue saliendo de los
    tokens del primer análisis, como en la comparación (sin volver a llamar a MeCab para el contexto)."""
    texto = "2時間後に担当の方が来た。"
    primero = [("2", "", "2", N, "数詞"), ("時間", "ジカン", "時間", N, P), ("後", "ゴ", "後", "接尾辞", "名詞的"),
               ("に", "ニ", "に", J, K), ("担当", "タントウ", "担当", N, P), ("の", "ノ", "の", J, K),
               ("方", "ホウ", "方", N, P), ("が", "ガ", "が", J, K), ("来", "キ", "来る", "動詞", "非自立可能"),
               ("た", "タ", "た", "助動詞"), FIN]
    llamadas = []

    def falso(t):
        llamadas.append(t)
        return toks(t, primero)

    monkeypatch.setattr(readings, "tokens", falso)
    dicc = readings.PersonalDictionaryService()
    monkeypatch.setattr(readings, "_default_dictionary", dicc)
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", dicc)
    segs = add_furigana(texto)
    assert len(llamadas) == 2 and llamadas[1] == texto[3:]  # se reanaliza lo que sigue a 2時間
    assert lectura(segs, texto, "方") == solo_modelo(texto, "方", "ほう", primero)


# ---------------------------------------------------------------- frenos (RF-11, criterio 2; RF-09)


def test_no_decide_en_un_sufijo(monkeypatch):
    """Un sufijo no se decide: 歌い方 se queda en かた aunque el modelo solo diría ほう."""
    texto = "彼の歌い方が好きだ。"
    lista = [("彼", "カレ", "彼", "代名詞"), ("の", "ノ", "の", J, K), ("歌い", "ウタイ", "歌う", "動詞", "一般"),
             ("方", "カタ", "方", "接尾辞", "名詞的"), ("が", "ガ", "が", J, K), ("好き", "スキ", "好き", "形状詞", "一般"),
             ("だ", "ダ", "だ", "助動詞"), FIN]
    assert solo_modelo(texto, "方", "かた", lista) == "ほう"
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "方") == "かた"


def test_no_decide_en_un_prefijo(monkeypatch):
    """Un prefijo no se decide: 御待ちください se queda en お aunque el modelo solo diría ご."""
    texto = "彼が戻ってくるまで御待ちください。"
    lista = [("彼", "カレ", "彼", "代名詞"), ("が", "ガ", "が", J, K), ("戻っ", "モドッ", "戻る", "動詞", "一般"),
             ("て", "テ", "て", J, "接続助詞"), ("くる", "クル", "来る", "動詞", "非自立可能"), ("まで", "マデ", "まで", J, "副助詞"),
             ("御", "オ", "御", "接頭辞"), ("待ち", "マチ", "待つ", "動詞", "一般"),
             ("ください", "クダサイ", "くださる", "動詞", "非自立可能"), FIN]
    assert solo_modelo(texto, "御", "お", lista) == "ご"
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "御") == "お"


def test_las_preferencias_mandan_sobre_el_modelo(monkeypatch):
    """RF-09: la tabla de preferencias manda sobre el modelo. 日本 se queda en にほん aunque el modelo solo diría
    にっぽん (convención de JUMAN); 西日本, en un token o en dos, también lleva にほん."""
    texto = "最近、日本の田舎にいる。"
    lista = [("最近", "サイキン", "最近", N, "副詞可能"), ("、", "", "、", "補助記号", "読点"),
             ("日本", "ニッポン", "日本", N, "固有名詞"), ("の", "ノ", "の", J, K), ("田舎", "イナカ", "田舎", N, P),
             ("に", "ニ", "に", J, K), ("いる", "イル", "居る", "動詞", "非自立可能"), FIN]
    assert solo_modelo(texto, "日本", "にほん", lista) == "にっぽん"
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "日本") == "にほん"
    assert modelo.frenado(N, "西日本", readings.LECTURAS_PREFERIDAS)
    texto = "西日本の天気"
    con_tokens(monkeypatch, [("西日本", "ニシニホン", "西日本", N, "固有名詞"), ("の", "ノ", "の", J, K),
                             ("天気", "テンキ", "天気", N, P)])
    assert lectura(add_furigana(texto), texto, "西日本") == "にしにほん"
    con_tokens(monkeypatch, [("西", "ニシ", "西", N, P), ("日本", "ニッポン", "日本", N, "固有名詞"),
                             ("の", "ノ", "の", J, K), ("天気", "テンキ", "天気", N, P)])
    assert lectura(add_furigana(texto), texto, "日本") == "にほん"


def test_va_despues_del_diccionario_y_los_contadores(monkeypatch):
    """RF-09: el diccionario personal y la regla de contadores van antes que el modelo."""
    texto, lista = KAIIN
    con_tokens(monkeypatch, lista)
    dicc = readings.PersonalDictionaryService({"方": "ほう"})
    monkeypatch.setattr(readings, "_default_dictionary", dicc)
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", dicc)
    assert lectura(add_furigana(texto), texto, "方") == "ほう"
    con_tokens(monkeypatch, [("１日", "ツイタチ", "１日", N), ("３", "サン", "３", N), ("回", "カイ", "回", "接尾辞")])
    assert [(s.text, s.ruby) for s in add_furigana("１日３回")][0] == ("１日", "いちにち")


def test_sin_archivo_lee_como_mecab(monkeypatch, tmp_path):
    """Sin archivo de modelo la app funciona igual, con la lectura de MeCab (y F2 sin las del léxico)."""
    sin_modelo = modelo.ReadingModelProvider(tmp_path / "no_hay.json")
    assert sin_modelo.get() is None
    monkeypatch.setattr(modelo, "_default_provider", sin_modelo)
    monkeypatch.setattr(readings._default_analyzer, "_model_provider", sin_modelo)
    texto, lista = KAIIN
    con_tokens(monkeypatch, lista)
    assert lectura(add_furigana(texto), texto, "方") == "ほう"
    assert readings.lecturas_candidatas("開", "ひら") == ["ひら"]


# ---------------------------------------------------------------- F2 (RF-12)


def test_f2_ofrece_las_lecturas_del_lexico(monkeypatch):
    """F2 ofrece las lecturas del léxico del modelo (de más a menos frecuente, solo en hiragana), con el número en
    kanji (ADR-14)."""
    dicc = readings.PersonalDictionaryService()
    monkeypatch.setattr(readings, "_default_dictionary", dicc)
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", dicc)
    m = modelo.cargar()
    assert m.lecturas("方")[:2] == ["かた", "ほう"]
    assert m.lecturas("１日") == m.lecturas("一日") == ["いちにち", "ついたち"]
    assert m.lecturas("猫") == []
    assert all(modelo._HIRA.fullmatch(r) for t in m.lexico for r in m.lecturas(t))
    assert readings.lecturas_candidatas("方", "ほう")[:2] == ["ほう", "かた"]
