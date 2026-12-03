"""Candidate lexicon for the reading model. No MeCab needed."""
import gzip
import re
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from ml import candidates as cand

ROOT = Path(__file__).resolve().parent.parent

DATA = Path(__file__).parent / "datos"
PROPIOS = DATA / "textos_control_propios.md"
PRENSA = DATA / "textos_control_prensa.md"
NOTICIA = DATA / "texto_auditoria_noticia.md"
AMBIGUAS_PROPIOS = ["方", "何", "開", "今日", "人気", "辛", "一日", "分", "側", "何時", "種"]
SINGLE_READING_OWN = ["生物", "今後"]

_HIRAGANA = re.compile(r"[ぁ-ゖ]+")


def spoken(reading: str) -> str:
    """Spell a reading as Aozora braille does: long vowel -> ー (とうきょう -> とーきょー)."""
    out, previous = [], None
    for c in reading:
        v = cand.vowel(c)
        is_long = previous and ((v == previous and c in "あいうえお") or (previous, c) in (("e", "い"), ("o", "う")))
        out.append("ー" if is_long else c)
        previous = None if is_long else v
    return "".join(out)


def _chunks(p):
    """Paragraph chunks in order: (text, reading or None, is annotated word)."""
    out, pos = [], 0
    for w in p.words:
        if w.start > pos:
            out += [(m.group(), None, False) for m in re.finditer(r"[ぁ-ゖ]+|.", p.text[pos:w.start])]
        out.append((p.text[w.start:w.end], w.readings[0] if w.readings else None, True))
        pos = w.end
    out += [(m.group(), None, False) for m in re.finditer(r"[ぁ-ゖ]+|.", p.text[pos:])]
    return out


def to_aozora(texts: dict, path: Path) -> Path:
    """Write the Aozora furigana corpus zip (CRLF, spoken readings, 分かち書き)."""
    lines, n = [], 0
    for paragraphs in texts.values():
        for p in paragraphs:
            n += 1
            lines += [f"行番号: {n}\t\t", f"{p.text}\t\t[入力文]", "\t(lectura entera)\t[入力 読み]"]
            for text, reading, annotated in _chunks(p):
                if annotated and reading:
                    lines.append(f"{text}\t{spoken(reading)}\t漢字")
                    lines.append("\t \t分かち書き")
                elif annotated:
                    lines.append(f"{text}\t{text}\t記号")
                else:
                    lines.append(f"{text}\t{text}\t{'ひらがな' if _HIRAGANA.fullmatch(text) else '記号'}")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aozora_dataset/autor/obra/obra.txt", "\r\n".join(lines) + "\r\n")
    return path


def to_tanaka(texts: dict, path: Path) -> Path:
    """Write examples.utf.gz in Tanaka format: word with okurigana as `word(reading){form}`."""
    lines = []
    for paragraphs in texts.values():
        for p in paragraphs:
            entries = []
            for w in p.words:
                if not w.readings:
                    continue
                oku = re.match(r"[ぁ-ゖ]*", p.text[w.end:]).group()
                form = p.text[w.start:w.end] + oku
                entries.append(f"{form}({w.readings[0] + oku}){{{form}}}")
            lines += [f"A: {p.text}\tEnglish.#ID=1_2", "B: " + " ".join(entries)]
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def build(texts, tmp_path, tanaka=True, aozora=True):
    """Return (lexicon, mapping, examples path) for texts converted to one or both formats."""
    rt = to_tanaka(texts, tmp_path / "examples.utf.gz") if tanaka else None
    ra = to_aozora(texts, tmp_path / "aozora.zip") if aozora else None
    raw, sentences, discards = cand.count(rt, ra)
    assert not discards, discards
    lexicon, mapping = cand.build(raw)
    examples = tmp_path / "ejemplos.tsv.gz"
    cand.write_examples(mapping, cand.ambiguous(lexicon), examples, rt, ra)
    return lexicon, mapping, examples


def expected(texts) -> dict:
    """Return {chunk: Counter(reading)} for the reference."""
    out = {}
    for (t, r), n in cand.reference(texts).items():
        out.setdefault(t, Counter())[r] += n
    return out


def check(texts, tmp_path):
    """Assert that the lexicon and examples yield exactly the reference readings in both formats."""
    lexicon, _, path = build(texts, tmp_path)
    ref = expected(texts)
    assert set(lexicon) == set(ref)
    for t, c in ref.items():
        assert lexicon[t] == {r: [n, n] for r, n in c.items()}, t
    ambiguous = {t for t, c in ref.items() if len(c) >= 2}
    assert cand.ambiguous(lexicon) == ambiguous
    seen = Counter()
    for f in cand.read_examples(path):
        assert cand.canonico(f["frase"][f["inicio"]:f["fin"]]) == f["trozo"]
        seen[(f["trozo"], f["lectura"], f["corpus"])] += 1
    assert seen == Counter({(t, r, c): n for t in ambiguous for r, n in ref[t].items() for c in cand.CORPUS})
    return lexicon, ref


def test_normalize_spoken_readings():
    assert cand.normalize("トーキョー") == "とうきょう"
    assert cand.normalize("せんせー") == "せんせい"
    assert cand.normalize("おーきい", Counter({"おおきい": 3})) == "おおきい"
    assert cand.normalize("ねーさん", Counter({"ねえさん": 1, "ねいさん": 0})) == "ねえさん"
    assert cand.normalize("すざく おおじ") == "すざくおおじ"
    assert cand.normalize("かー") == "かあ" and cand.normalize("にー") == "にい" and cand.normalize("くー") == "くう"
    assert cand.normalize("ゔぇーる") == "ゔぇえる" or cand.normalize("ゔぇーる") == "ゔぇいる"
    assert cand.normalize("ーあ") is None and cand.normalize("んー") is None
    assert cand.normalize("23") is None


def test_spoken_reading_round_trip():
    """The test conversion matches braille behavior, and normalization reverses it."""
    assert spoken("とうきょう") == "とーきょー" and spoken("せんせい") == "せんせー"
    assert spoken("おおぜい") == "おーぜー" and spoken("おかあさん") == "おかーさん"
    assert cand.normalize(spoken("おおぜい"), Counter({"おおぜい": 1})) == "おおぜい"


def test_tanaka_chunks_with_okurigana():
    assert cand.tanaka_chunks("開く", "あく", "窓が開いた。", 2, 5) == [(2, 3, "開", "あ")]
    assert cand.tanaka_chunks("取り扱い", "とりあつかい", "取り扱いに注意", 0, 4) == [
        (0, 1, "取", "と"), (2, 3, "扱", "あつか")]
    assert cand.tanaka_chunks("一日", "ついたち", "四月一日", 2, 4) == [(2, 4, "一日", "ついたち")]
    assert cand.tanaka_chunks("開く", "ひらく", "窓が開いた。", 2, 5) == [(2, 3, "開", "ひら")]
    assert cand.tanaka_chunks("3ヶ月", "さんかげつ", "3ヶ月前", 0, 3) == [(0, 3, "3ヶ月", "さんかげつ")]
    assert cand.tanaka_chunks("足", "あし", "脚が痛い", 0, 1) is None
    assert cand.tanaka_chunks("開く", "あける", "窓を開ける", 2, 5) is None


def test_tanaka_with_other_spelling(tmp_path):
    """If the sentence spells the word differently (脚 for 足, １日 for 一日), use that canonical form."""
    path = tmp_path / "examples.utf.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write("A: 脚が痛い。\tMy leg hurts.#ID=1_2\nB: 足(あし){脚} が 痛い(いたい)\n"
                "A: １日に出発する。\tWe leave on the 1st.#ID=3_4\nB: 一日(ついたち){１日} に 出発\n")
    discards = Counter()
    sentences = list(cand.read_tanaka(path, discards))
    assert sentences == [("tanaka:1", "脚が痛い。", [(0, 1, "脚", "あし", ""), (2, 3, "痛", "いた", "")]),
                         ("tanaka:2", "１日に出発する。", [(0, 2, "一日", "ついたち", "")])]
    assert not discards


def test_key_has_number_in_kanji():
    """A chunk key carries the number in kanji, as written in Japanese."""
    cases = {"１日": "一日", "1日": "一日", "10分": "十分", "20歳": "二十歳", "21日": "二十一日",
             "105": "百五", "2019年": "二千十九年", "3ヶ月": "三ヶ月", "二十日": "二十日", "007": "007", "12345": "12345"}
    assert {x: cand.canonico(x) for x in cases} == cases


def _aozora_zip(path, sentences):
    """Write a corpus zip: [(text, [(surface, reading, type)])]."""
    lines = []
    for n, (text, chunks) in enumerate(sentences, 1):
        lines += [f"行番号: {n}\t\t", f"{text}\t\t[入力文]", "\t-\t[入力 読み]"]
        lines += ["\t".join(f) for f in chunks]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aozora_dataset/a/o/o.txt", "\r\n".join(lines) + "\r\n")
    return path


def test_aozora_number_and_counter(tmp_path):
    """Kanji numeral + counter merge only if the data have a single whole reading that fits."""
    path = _aozora_zip(tmp_path / "a.zip", [
        ("四月一日だ。", [("四月", "しがつ", "漢字"), ("一日", "ついたち", "漢字"), ("だ", "だ", "ひらがな")]),
        ("一日中。", [("一日", "いちにち", "漢字"), ("中", "じゅう", "漢字")]),
        ("十分だ。", [("十分", "じゅうぶん", "漢字"), ("だ", "だ", "ひらがな")]),
        ("十分後。", [("十分", "じっぷん", "漢字"), ("後", "ご", "漢字")]),
        ("十分前。", [("十分", "じゅっぷん", "漢字"), ("前", "まえ", "漢字")]),
        ("一日休む。", [("一", "1", "漢数字"), ("日", "にち", "漢字"), ("休", "やす", "漢字"), ("む", "む", "ひらがな")]),
        ("十分待つ。", [("十", "10", "漢数字"), ("分", "ぷん", "漢字"), ("待", "ま", "漢字"), ("つ", "つ", "ひらがな")]),
        ("三人だ。", [("三", "3", "漢数字"), ("人", "にん", "漢字"), ("だ", "だ", "ひらがな")]),
    ])
    raw, _, discards = cand.count(None, path)
    lexicon, mapping = cand.build(raw)
    assert lexicon["一日"] == {"ついたち": [0, 1], "いちにち": [0, 2]}
    assert lexicon["分"] == {"ぷん": [0, 1]}
    assert lexicon["人"] == {"にん": [0, 1]}
    examples = tmp_path / "e.tsv.gz"
    cand.write_examples(mapping, cand.ambiguous(lexicon), examples, None, path)
    rows = [(f["frase"][f["inicio"]:f["fin"]], f["trozo"], f["lectura"]) for f in cand.read_examples(examples)]
    assert ("一日", "一日", "いちにち") in rows and rows.count(("一日", "一日", "いちにち")) == 2


def test_aozora_real_format(tmp_path):
    """Sentence like the corpus: CRLF, ruby `|`, 漢数字 (digit in the reading) and a spaced reading."""
    text = "\r\n".join([
        "行番号: 1\t\t", "所々|丹塗の朱雀大路に二三人。\t\t[入力文]", "\tところどころ ...\t[入力 読み]",
        "所々\tところどころ\t漢字", "\t \t分かち書き", "丹塗\tにぬり\t漢字", "の\tの\tひらがな",
        "朱雀大路\tすざく おーじ\t漢字", "に\tに\tひらがな", "二三\t23\t漢数字", "人\tにん\t漢字",
        "\t…\t記号", "。\t。\t記号", ""])
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aozora_dataset/芥川/羅生門/r.txt", text)
    discards = Counter()
    (origin, sentence, chunks), = list(cand.read_aozora(path, discards))
    assert origin == "芥川/羅生門" and sentence == "所々丹塗の朱雀大路に二三人。"
    assert [(sentence[i:j], t, r, num) for i, j, t, r, num in chunks] == [
        ("所々", "所々", "ところどころ", ""), ("丹塗", "丹塗", "にぬり", ""),
        ("朱雀大路", "朱雀大路", "すざくおーじ", ""), ("人", "人", "にん", "二三")]
    assert not discards


def test_own_texts_give_their_reference(tmp_path):
    """The own texts yield exactly their reference; ambiguous words, with all their readings."""
    texts = cand.read_texts(PROPIOS)
    lexicon, ref = check(texts, tmp_path)
    for t in AMBIGUAS_PROPIOS + SINGLE_READING_OWN:
        assert lexicon[t] == {r: [n, n] for r, n in ref[t].items()}, t
        assert (t in cand.ambiguous(lexicon)) == (t in AMBIGUAS_PROPIOS), t
    assert lexicon["分"] == {"ぶん": [3, 3], "ふん": [2, 2], "ぷん": [1, 1]}
    unique = {t for t, c in ref.items() if len(c) == 1}
    assert unique and not unique & cand.ambiguous(lexicon)


def test_single_corpus(tmp_path):
    """With a single corpus, counts go to its column; a ー without data falls back to the default form."""
    texts = cand.read_texts(PROPIOS)
    ref = expected(texts)
    tanaka_only, _, _ = build(texts, tmp_path, aozora=False)
    assert tanaka_only == {t: {r: [n, 0] for r, n in c.items()} for t, c in ref.items()}
    aozora_only, mapping, _ = build(texts, tmp_path, tanaka=False)
    for t, c in ref.items():
        for r, n in c.items():
            form = cand.normalize(spoken(r))
            assert aozora_only[t][form][1] >= n, (t, r)


@pytest.mark.data
@pytest.mark.parametrize("ruta", [PRENSA, NOTICIA], ids=["prensa", "noticia"])
def test_unversioned_texts(ruta, tmp_path):
    if not ruta.exists():
        pytest.skip(f"falta {ruta.name} (no se versiona)")
    check(cand.read_texts(ruta), tmp_path)


def test_all_texts_together(tmp_path):
    """All texts together add up their counts (words repeated from one text to another)."""
    texts = {}
    for path in (PROPIOS, PRENSA, NOTICIA):
        if path.exists():
            texts.update(cand.read_texts(path))
    check(texts, tmp_path)


def test_lexicon_coverage():
    lexicon = {"方": {"ほう": [3, 9], "かた": [1, 4]}, "山": {"やま": [5, 5]}, "日": {"ひ": [0, 30], "にち": [0, 2]}}
    cov = cand.coverage(lexicon, [("方", ["かた"]), ("山", ["さん"]), ("日", ["にち"]), ("空", ["そら"])])
    assert cov["palabras"] == 4 and cov["en el léxico"] == 3 and cov["referencia entre las candidatas"] == 2
    assert cov["≥ 2 lecturas con ≥ 1"] == 2 and cov["≥ 2 lecturas con ≥ 5"] == 1 and cov["≥ 2 lecturas con ≥ 20"] == 0


@pytest.mark.data
def test_real_data_give_both_readings():
    """With the real corpora, the current-model words come out with both readings."""
    if not cand.LEXICON_PATH.exists():
        pytest.skip("falta ml/datos/candidatas_lexico.json.gz (python ml/candidates.py)")
    lexicon = cand.load_lexicon()
    expected_readings = {"方": {"ほう", "かた"}, "何": {"なに", "なん"}, "開": {"あ", "ひら"},
                         "分": {"ふん", "ぶん"}, "一日": {"いちにち", "ついたち"}, "側": {"がわ", "そば"}}
    for t, readings in expected_readings.items():
        assert readings <= set(cand.readings_with(lexicon[t], 10)), (t, lexicon[t])
    amb = cand.ambiguous(lexicon, 10)
    assert set(expected_readings) <= amb
    assert "今後" in lexicon and "こんご" in lexicon["今後"]
    assert lexicon["一日"]["いちにち"][1] >= 100
