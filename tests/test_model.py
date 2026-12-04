"""Linear candidate SVM used by the app."""
import gzip
import json
import time
from pathlib import Path

import pytest

from furiganar import model, readings
from furiganar.readings import Token, add_furigana

ROOT = Path(__file__).resolve().parent.parent
DATA_ML = ROOT / "ml" / "datos"
COMPARISON_PATH = DATA_ML / "modelo_candidatas_svm.json"
FEATURES_PATH = DATA_ML / "caracteristicas_mecab.tsv.gz"
SAMPLE_PATH = 20_000
COLUMNS = ("pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula", "numero_delante",
           "sigue_suru")

N, P, J, K = "名詞", "普通名詞", "助詞", "格助詞"
FIN = ("。", "", "。", "補助記号", "句点")


def fake_tokens(text, specs):
    """Fake tokens ((text, reading, base, pos1[, pos2])) in order, with their position in text."""
    out, pos = [], 0
    for t, reading, base, pos1, *pos2 in specs:
        i = text.find(t, pos)
        if i >= 0:
            out.append(Token(i, t, reading, base, pos1, *pos2))
            pos = i + len(t)
    return out


def patch_tokens(monkeypatch, specs):
    monkeypatch.setattr(readings, "tokens", lambda text: fake_tokens(text, specs))


def reading_of(segments, text, word):
    """Reading the app assigns to word (first occurrence in text)."""
    i, pos = text.index(word), 0
    for s in segments:
        if pos == i and s.text == word:
            return s.ruby
        pos += len(s.text)
    raise AssertionError(f"{word} no es un segmento: {[(s.text, s.ruby) for s in segments]}")


def model_only(text, word, mecab, specs):
    """What the model alone would decide, with no guards (context from the same fake tokens)."""
    i = text.index(word)
    context_features = model.mecab_context(fake_tokens(text, specs), text, i, i + len(word))
    return model.load().decide(model.canonical(word), mecab, context_features)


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


def test_json_format_and_size():
    """Compact JSON ≤ 2 MB with {tipo, nota, umbral, lexico, pesos}: the chosen SVM."""
    assert model.MODEL_PATH.stat().st_size <= 2_000_000, f"{model.MODEL_PATH.stat().st_size} bytes"
    data = json.loads(model.MODEL_PATH.read_text(encoding="utf-8"))
    assert set(data) == {"tipo", "nota", "umbral", "lexico", "pesos"}
    assert data["tipo"] == "svm-candidatas" and data["umbral"] == 0.5
    assert len(data["lexico"]) == 1014
    assert all(len(reading) >= 2 for reading in data["lexico"].values())
    assert all(abs(w) >= 0.05 for w in data["pesos"].values())
    assert model.MODEL_PATH.read_text(encoding="utf-8") == json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def test_trains_and_predicts_with_same_functions():
    """ml/candidate_model.py trains with the same functions the app uses to predict."""
    from ml import candidate_model as cm
    from ml import candidates as cand

    assert cm.context is model.context and cm.pair_features is model.pair_features
    assert cm.candidates_for is model.candidates_for and cm.OUTPUT == model.MODEL_PATH
    assert cand.canonico is model.canonical


@pytest.mark.data
@pytest.mark.skipif(not COMPARISON_PATH.exists(), reason=f"falta ml/datos/{COMPARISON_PATH.name}")
def test_matches_comparison_model():
    """Same model as the reference figures: same lexicon and threshold; with the features present, same decisions on a fixed dev sample (the first SAMPLE_PATH rows of Tanaka, KWDLC and Wikipedia)."""
    app = model.load()
    measured = model.ReadingModel.load(COMPARISON_PATH)
    assert app.lexicon == measured.lexicon and app.threshold == measured.threshold
    differing_weights = (sum(app.weights.get(r) != w for r, w in measured.weights.items())
                         + len(set(app.weights) - set(measured.weights)))
    if not FEATURES_PATH.exists():
        assert differing_weights == 0, f"{differing_weights} pesos distintos y no hay características para comparar"
        return
    n, mismatches, examples = 0, 0, []
    with gzip.open(FEATURES_PATH, "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        idx = {c: x for x, c in enumerate(header)}
        for line in f:
            row = line.rstrip("\n").split("\t")
            if row[idx["parte"]] != "dev" or row[idx["corpus"]] == "aozora" or row[idx["trozo"]] not in app.lexicon:
                continue
            context_features = model.context(
                row[idx["frase"]], int(row[idx["inicio"]]), int(row[idx["fin"]]), *(row[idx[c]] for c in COLUMNS))
            a = app.decide(row[idx["trozo"]], row[idx["lectura_mecab"]], context_features)
            b = measured.decide(row[idx["trozo"]], row[idx["lectura_mecab"]], context_features)
            n += 1
            if a != b:
                mismatches += 1
                examples.append((row[idx["trozo"]], row[idx["lectura_mecab"]], a, b))
            if n >= SAMPLE_PATH:
                break
    print(f"\n{n} decisiones de dev; {mismatches} distintas del modelo de la comparación "
          f"({differing_weights} pesos distintos). Ejemplos: {examples[:10]}")
    assert n > 0 and mismatches == 0, examples[:10]


def test_time_per_decision():
    """≤ 1 ms per decision (neighbour context + scoring) across all lexicon chunks."""
    m = model.load()
    text, specs = KAIIN
    tokens = fake_tokens(text, specs)
    starts = [t.start for t in tokens]
    ends = [t.start + len(t.text) for t in tokens]
    chunks = list(m.lexicon)
    t0 = time.perf_counter()
    for chunk in chunks:
        context_features = model.mecab_context(tokens, text, 5, 6, starts, ends)
        m.decide(model.canonical(chunk), next(iter(m.lexicon[chunk])), context_features)
    ms = 1000 * (time.perf_counter() - t0) / len(chunks)
    print(f"\n{ms:.3f} ms por decisión ({len(chunks)} trozos)")
    assert ms <= 1.0


def test_decides_on_every_lexicon_chunk(monkeypatch):
    """No word list: it decides on every kanji chunk of the lexicon, including inside a word made of several chunks."""
    m = model.load()
    assert len(m.lexicon) > 8 and {"方", "何", "開", "会社", "中", "後"} <= set(m.lexicon)
    text, specs = KAIIN
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "方") == "かた"
    assert reading_of(add_furigana(text, use_model=False), text, "方") == "ほう"
    text = "彼は立ち上がった。"
    specs = [("彼", "カレ", "彼", "代名詞"), ("は", "ハ", "は", J, "係助詞"),
             ("立ち上がっ", "タチアガッ", "立ち上がる", "動詞", "一般"), ("た", "タ", "た", "助動詞"), FIN]
    assert {"立", "上"} <= set(m.lexicon)
    patch_tokens(monkeypatch, specs)
    segments = add_furigana(text)
    assert reading_of(segments, text, "立") == model_only(text, "立", "た", specs)
    assert reading_of(segments, text, "上") == model_only(text, "上", "あ", specs)


@pytest.mark.parametrize("phrase, esperada", [(KAIIN, "かた"), (TANTO, "かた"), (YAMA, "ほう"), (MURA, "ほう")],
                         ids=["会員以外の方", "担当の方", "山の方から", "村の方に"])
def test_kata_and_hou_based_on_neighbours(monkeypatch, phrase, esperada):
    """方 with its neighbouring words: becomes かた when it means "person", stays ほう when it means "direction"."""
    text, specs = phrase
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "方") == esperada


def test_app_path_matches_direct_call(monkeypatch):
    """The app path (readings._con_modelo) yields the same as calling the model with the MeCab context, as the reference figures measured it (con_candidatas)."""
    for text, specs in (KAIIN, YAMA, TANTO, MURA):
        patch_tokens(monkeypatch, specs)
        assert reading_of(add_furigana(text), text, "方") == model_only(text, "方", "ほう", specs)


def test_neighbours_after_reanalysis(monkeypatch):
    """After a counter with a suffix (2時間) what follows is re-analysed; the model context still comes from the tokens of the first analysis, as in the comparison (no second MeCab call for the context)."""
    text = "2時間後に担当の方が来た。"
    first = [("2", "", "2", N, "数詞"), ("時間", "ジカン", "時間", N, P), ("後", "ゴ", "後", "接尾辞", "名詞的"),
             ("に", "ニ", "に", J, K), ("担当", "タントウ", "担当", N, P), ("の", "ノ", "の", J, K),
             ("方", "ホウ", "方", N, P), ("が", "ガ", "が", J, K), ("来", "キ", "来る", "動詞", "非自立可能"),
             ("た", "タ", "た", "助動詞"), FIN]
    calls = []

    def fake(t):
        calls.append(t)
        return fake_tokens(t, first)

    monkeypatch.setattr(readings, "tokens", fake)
    segments = add_furigana(text)
    assert len(calls) == 2 and calls[1] == text[3:]
    assert reading_of(segments, text, "方") == model_only(text, "方", "ほう", first)


def test_does_not_decide_on_a_suffix(monkeypatch):
    """A suffix is not decided: 歌い方 stays かた even though the model alone would say ほう."""
    text = "彼の歌い方が好きだ。"
    specs = [("彼", "カレ", "彼", "代名詞"), ("の", "ノ", "の", J, K), ("歌い", "ウタイ", "歌う", "動詞", "一般"),
             ("方", "カタ", "方", "接尾辞", "名詞的"), ("が", "ガ", "が", J, K), ("好き", "スキ", "好き", "形状詞", "一般"),
             ("だ", "ダ", "だ", "助動詞"), FIN]
    assert model_only(text, "方", "かた", specs) == "ほう"
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "方") == "かた"


def test_does_not_decide_on_a_prefix(monkeypatch):
    """A prefix is not decided: 御待ちください stays お even though the model alone would say ご."""
    text = "彼が戻ってくるまで御待ちください。"
    specs = [("彼", "カレ", "彼", "代名詞"), ("が", "ガ", "が", J, K), ("戻っ", "モドッ", "戻る", "動詞", "一般"),
             ("て", "テ", "て", J, "接続助詞"), ("くる", "クル", "来る", "動詞", "非自立可能"), ("まで", "マデ", "まで", J, "副助詞"),
             ("御", "オ", "御", "接頭辞"), ("待ち", "マチ", "待つ", "動詞", "一般"),
             ("ください", "クダサイ", "くださる", "動詞", "非自立可能"), FIN]
    assert model_only(text, "御", "お", specs) == "ご"
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "御") == "お"


def test_preferences_override_the_model(monkeypatch):
    """The preference table overrides the model. 日本 stays にほん even though the model alone would say にっぽん (JUMAN convention); 西日本, as one token or as two, also reads にほん."""
    text = "最近、日本の田舎にいる。"
    specs = [("最近", "サイキン", "最近", N, "副詞可能"), ("、", "", "、", "補助記号", "読点"),
             ("日本", "ニッポン", "日本", N, "固有名詞"), ("の", "ノ", "の", J, K), ("田舎", "イナカ", "田舎", N, P),
             ("に", "ニ", "に", J, K), ("いる", "イル", "居る", "動詞", "非自立可能"), FIN]
    assert model_only(text, "日本", "にほん", specs) == "にっぽん"
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "日本") == "にほん"
    assert model.is_blocked(N, "西日本", readings.PREFERRED_READINGS)
    text = "西日本の天気"
    patch_tokens(monkeypatch, [("西日本", "ニシニホン", "西日本", N, "固有名詞"), ("の", "ノ", "の", J, K),
                               ("天気", "テンキ", "天気", N, P)])
    assert reading_of(add_furigana(text), text, "西日本") == "にしにほん"
    patch_tokens(monkeypatch, [("西", "ニシ", "西", N, P), ("日本", "ニッポン", "日本", N, "固有名詞"),
                               ("の", "ノ", "の", J, K), ("天気", "テンキ", "天気", N, P)])
    assert reading_of(add_furigana(text), text, "日本") == "にほん"


def test_runs_after_counters(monkeypatch):
    """The counter rule runs before the model."""
    patch_tokens(monkeypatch, [("１日", "ツイタチ", "１日", N), ("３", "サン", "３", N), ("回", "カイ", "回", "接尾辞")])
    assert [(s.text, s.ruby) for s in add_furigana("１日３回")][0] == ("１日", "いちにち")


def test_full_reading_order(monkeypatch):
    """Reading order: IME > counters > preferences > model > unidic, on one sentence with all five sources."""

    class FakeModel:
        lexicon = {"方": {"かた": 10, "ほう": 10}}

        def decide(self, chunk, mecab, _features):
            return "かた" if chunk == "方" else mecab

        def readings(self, text):
            return list(self.lexicon.get(model.canonical(text), {}))

    class FakeProvider:
        def get(self):
            return FakeModel()

    text = "私は3日、日本の方と猫を見た。"
    specs = [("私", "ワタクシ", "私", N, "代名詞"), ("は", "ハ", "は", J, "係助詞"),
             ("3", "", "3", N, "数詞"), ("日", "ニチ", "日", "接尾辞"),
             ("、", "", "、", "補助記号", "読点"), ("日本", "ニッポン", "日本", N, "固有名詞"),
             ("の", "ノ", "の", J, K), ("方", "ホウ", "方", N, P), ("と", "ト", "と", J, K),
             ("猫", "ネコ", "猫", N, P), ("を", "ヲ", "を", J, K), ("見", "ミ", "見る", "動詞", "一般"),
             ("た", "タ", "た", "助動詞"), FIN]
    patch_tokens(monkeypatch, specs)
    monkeypatch.setattr(readings._default_analyzer, "_model_provider", FakeProvider())
    segments = add_furigana(text)
    assert reading_of(segments, text, "私") == "わたし"
    assert reading_of(segments, text, "3日") == "みっか"
    assert reading_of(segments, text, "日本") == "にほん"
    assert reading_of(segments, text, "方") == "かた"
    assert reading_of(segments, text, "猫") == "ねこ"


def test_without_file_reads_like_mecab(monkeypatch, tmp_path):
    """Without a model file the app still works, using the MeCab reading (and F2 without the lexicon ones)."""
    no_model = model.ReadingModelProvider(tmp_path / "no_hay.json")
    assert no_model.get() is None
    monkeypatch.setattr(model, "_default_provider", no_model)
    monkeypatch.setattr(readings._default_analyzer, "_model_provider", no_model)
    text, specs = KAIIN
    patch_tokens(monkeypatch, specs)
    assert reading_of(add_furigana(text), text, "方") == "ほう"
    assert readings.candidate_readings("開", "ひら") == ["ひら"]


def test_corrupt_model_file_degrades_to_mecab(tmp_path):
    """A truncated JSON or an invalid schema is the same as no model: the app keeps reading with MeCab."""
    truncated = tmp_path / "truncado.json"
    truncated.write_text('{"tipo": "svm-candidatas", "lexico": {', encoding="utf-8")
    assert model.ReadingModelProvider(truncated).get() is None
    invalid = tmp_path / "invalido.json"
    invalid.write_text('{"tipo": 1, "umbral": "x", "lexico": [], "pesos": {}}', encoding="utf-8")
    assert model.ReadingModelProvider(invalid).get() is None


def test_f2_offers_the_lexicon_readings(monkeypatch):
    """F2 offers the model lexicon readings (most to least frequent, hiragana only), including the kanji numeral."""
    m = model.load()
    assert m.readings("方")[:2] == ["かた", "ほう"]
    assert m.readings("１日") == m.readings("一日") == ["いちにち", "ついたち"]
    assert m.readings("猫") == []
    assert all(model._HIRAGANA.fullmatch(r) for t in m.lexicon for r in m.readings(t))
    assert readings.candidate_readings("方", "ほう")[:2] == ["ほう", "かた"]
