"""Five-layer test bench: KNP reader, corpora, and leaks."""
import zipfile
from pathlib import Path

import pytest

from ml import benchmark, knp
from ml import candidates as cand

ROOT = Path(__file__).resolve().parents[2]

KNP_EJEMPLO = """# S-ID:doc1-1 JUMAN:6.1 KNP:3.1 MOD:2023/05/21
* 2D
+ 1D
日本 にっぽん/にほん 日本 名詞 6 地名 4 * 0 * 0 NIL
は は は 助詞 9 副助詞 2 * 0 * 0 NIL
* -1D
+ -1D
３ さん ３ 名詞 6 数詞 7 * 0 * 0 NIL
回 かい 回 接尾辞 14 名詞性名詞助数辞 3 * 0 * 0 NIL
一 ひと 一 名詞 6 数詞 7 * 0 * 0 NIL
人 り 人 接尾辞 14 名詞性名詞助数辞 3 * 0 * 0 NIL
\\  \\  \\  特殊 1 空白 6 * 0 * 0 NIL
何 なに 何 名詞 6 数詞 7 * 0 * 0 NIL
を を を 助詞 9 格助詞 1 * 0 * 0 NIL
取り扱った とりあつかった 取り扱う 動詞 2 * 0 子音動詞ワ行 12 タ形 10 NIL
。 。 。 特殊 1 句点 1 * 0 * 0 NIL
EOS
# S-ID:doc1-2 JUMAN:6.1 KNP:3.1
* -1D
+ -1D
表 おもて 表 名詞 6 普通名詞 1 * 0 * 0 NIL
が が が 助詞 9 格助詞 1 * 0 * 0 NIL
出た でた 出る 動詞 2 * 0 母音動詞 1 タ形 10 NIL
EOS
"""


def _zip_corpus(path: Path, corpus: str, docs: dict[str, tuple[str, str, str]]) -> Path:
    r"""Build a user-style corpus zip (Compress-Archive keeps «\» in names)."""
    with zipfile.ZipFile(path, "w") as z:
        for part, filename in knp.SPLITS[corpus].items():
            ids = "\n".join(d for d, (p, _, _) in docs.items() if p == part)
            z.writestr(filename.replace("/", "\\"), ids + "\n")
        for doc, (_, knp_text, org) in docs.items():
            z.writestr(f"knp\\x\\{doc}.knp", knp_text)
            z.writestr(f"org\\x\\{doc}.org", org)
    return path


def test_knp_sentences_and_morphemes():
    sentences = list(knp.sentences(KNP_EJEMPLO))
    assert [sid for sid, _ in sentences] == ["doc1-1", "doc1-2"]
    ms = sentences[0][1]
    assert ms[0] == ("日本", "にっぽん/にほん", "名詞", "地名")
    assert ms[6] == (" ", " ", "特殊", "空白")
    sentence, _, _ = knp.chunks(ms)
    assert sentence == "日本は３回一人 何を取り扱った。"


def test_knp_chunks_and_conventions():
    sentence, chunks, mismatches = knp.chunks(list(knp.sentences(KNP_EJEMPLO))[0][1])
    assert mismatches == 0
    seen = [(sentence[i:j], t, r, num) for i, j, t, r, num in chunks]
    assert seen == [
        ("日本", "日本", "にっぽん/にほん", ""),
        ("回", "回", "かい", "三"),
        ("人", "人", "り", "一"),
        ("何", "何", "なに", ""),
        ("取", "取", "と", ""),
        ("扱", "扱", "あつか", ""),
    ]
    sentence, chunks, _ = knp.chunks(list(knp.sentences(KNP_EJEMPLO))[1][1])
    assert [(t, r) for _, _, t, r, _ in chunks] == [("表", "おもて"), ("出", "で")]


def test_knp_number_and_counter_join_like_in_aozora():
    _, chunks, _ = knp.chunks(list(knp.sentences(KNP_EJEMPLO))[0][1])
    raw = {"tanaka": cand.Counter({("一人", "ひとり", ""): 5}), "aozora": cand.Counter()}
    raw["aozora"].update((t, r, num) for _, _, t, r, num in chunks if "/" not in r)
    lexicon, mapping = cand.build(raw)
    assert mapping[("人", "り", "一")] == ("一人", "ひとり", 1)
    assert lexicon["一人"]["ひとり"] == [5, 1]


def test_knp_partition_and_zip(tmp_path):
    org = "# S-ID:doc1-1\n日本は３回一人 何を取り扱った。\n# S-ID:doc1-2\n表が出た\n"
    path = _zip_corpus(tmp_path / "k.zip", "kwdlc", {"doc1": ("test", KNP_EJEMPLO, org),
                                                     "doc2": ("train", KNP_EJEMPLO.replace("doc1", "doc2"), org)})
    assert knp.partition("kwdlc", path) == {"doc1": "test", "doc2": "train"}
    rows = list(knp.read("kwdlc", path))
    assert [(p, d, s) for p, d, s, *_ in rows] == [("test", "doc1", "doc1-1"), ("test", "doc1", "doc1-2"),
                                                   ("train", "doc2", "doc2-1"), ("train", "doc2", "doc2-2")]
    assert [x[0] for x in knp.read("kwdlc", path, splits=("train",))] == ["train", "train"]
    assert list(knp.read_org("kwdlc", path))[1] == ("test", "doc1", "表が出た")


def test_paragraphs_and_sentences_from_furiganar_html(tmp_path):
    html = ('<html><head><script id="furiganar-datos">{"a": "<div>no</div>"}</script></head><body>'
            '<div id="editor"><div>天気は<ruby>晴<rt>は</rt></ruby>れ。明日も</div><div><b>雨</b>です</div>'
            '<div><br></div></div><div>fuera</div></body></html>')
    path = tmp_path / "pegado_web_9.html"
    path.write_text(html, encoding="utf-8")
    assert benchmark.paragraphs_from_html(path) == ["天気は晴れ。明日も", "雨です"]
    assert benchmark.split_sentences("天気は晴れ。明日も") == ["天気は晴れ。", "明日も"]


def test_watched_texts():
    watched = benchmark.watched_texts()
    assert "textos_control_propios.md" in watched and "lecturas_contexto.tsv" in watched
    assert len(watched["lecturas_contexto.tsv"]) == 28
    assert all("《" not in f for fs in watched.values() for f in fs)


def test_leaks_exact_and_near_matches():
    watched = {"control": ["今日は天気がとてもいいので、公園まで散歩に行きました。", "短い。"]}
    corpus = [("aozora", "", "a/b", "今日は天気がとてもいいので公園まで散歩に行きました"),
              ("tanaka", "", "tanaka:1", "今日は天気がとてもいいので、公園まで散歩に行った。"),
              ("kwdlc", "train", "w1", "明日は雨が降るので、家で本を読みます。")]
    found = benchmark.leaks(watched, corpus)
    assert [(h[2], h[6]) for h in found] == [("aozora", "igual"), ("tanaka", "casi igual")]
    assert found[1][7] >= benchmark.SIMILARITY


_FALTA = [r for r in (*knp.ZIPS.values(), cand.LEXICON_PATH) if not r.exists()]


@pytest.mark.data
@pytest.mark.skipif(bool(_FALTA), reason=f"faltan {', '.join(r.name for r in _FALTA)} en ml/datos/")
def test_corpus_report():
    lexicon = cand.load_lexicon(cand.LEXICON_PATH)
    results = {c: benchmark.counts(c, lexicon) for c in knp.ZIPS}
    for corpus, (by_part, _) in results.items():
        assert set(by_part) == {"train", "dev", "test"}, corpus
        for part, c in by_part.items():
            assert c["trozos de kanji"] > 0
            assert c["morfemas con kanji sin alinear"] < 0.01 * c["trozos de kanji"], (corpus, part)
    assert sum(len(set(knp.partition(c))) for c in knp.ZIPS) == sum(
        len(knp.partition(c)) for c in knp.ZIPS)

    watched = benchmark.watched_texts()
    found = benchmark.leaks(watched, benchmark.corpus_sentences())
    entries = benchmark.wikipedia_entries()
    samples = {c: benchmark.sample(c) for c in knp.ZIPS}
    assert all(len(m) == benchmark.PER_CORPUS for m in samples.values())

    benchmark.BANCO.mkdir(parents=True, exist_ok=True)
    (benchmark.BANCO / "corpus_report.md").write_text(
        benchmark.corpus_report(lexicon, results, found, entries, watched), encoding="utf-8")
    (benchmark.BANCO / "corpus_report_sample.md").write_text(benchmark.sample_md(samples), encoding="utf-8")


def test_near_duplicate_sentence_groups():
    sentences = {"t:1": "今日は雨が降るでしょう。", "t:2": "今日は雨が降るでしょうか。", "t:3": "明日は晴れるでしょう。",
                 "t:4": "私は3時に来ました。", "t:5": "私は5時に来ました。", "t:6": "彼は本を読んでいる。"}
    g = benchmark.near_duplicate_groups(sentences)
    assert g["t:1"] == g["t:2"] == "t:1"
    assert g["t:4"] == g["t:5"] == "t:4"
    assert len({g["t:1"], g["t:3"], g["t:4"], g["t:6"]}) == 4


def test_train_dev_test_split():
    sizes = {f"g{k}": 1 + k % 3 for k in range(1000)}
    r = benchmark.split_groups(sizes)
    assert r == benchmark.split_groups(dict(reversed(list(sizes.items()))))
    sentences = {p: sum(sizes[g] for g, (q, _) in r.items() if q == p) for p in ("train", "dev", "test")}
    total = sum(sizes.values())
    assert abs(sentences["train"] / total - 0.6) < 0.01 and abs(sentences["test"] / total - 0.2) < 0.01
    assert {pl for p, pl in r.values() if p == "test"} == {""}
    assert {pl for p, pl in r.values() if p != "test"} == {"0", "1", "2", "3", "4"}


def test_small_partition(tmp_path):
    import gzip as _gzip
    tanaka = tmp_path / "examples.utf.gz"
    lines = []
    for k, (sentence, b) in enumerate([("彼は字が下手だ。", "彼(かれ) は 字(じ) が 下手(へた) だ"),
                                       ("方の人が来た。", "方(かた) の 人(ひと) が 来る(くる){来た}"),
                                       ("方の人が来た！", "方(かた) の 人(ひと) が 来る(くる){来た}")]):
        lines += [f"A: {sentence}\tx#ID={k}", f"B: {b}"]
    with _gzip.open(tanaka, "wt", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    leaked_org = "# S-ID:d2-1\n電車は空いていた。\n"
    org = "# S-ID:d1-1\n日本は３回一人 何を取り扱った。\n"
    zips = {"kwdlc": _zip_corpus(tmp_path / "k.zip", "kwdlc", {
        "d1": ("train", KNP_EJEMPLO, org), "d2": ("dev", KNP_EJEMPLO.replace("doc1", "d2"), leaked_org),
        "d3": ("test", KNP_EJEMPLO.replace("doc1", "d3"), leaked_org)})}
    watched = {"control": ["彼は字が下手だ。", "電車は空いていた。"]}
    rows, leaks_, summary = benchmark.build_partition(watched, {}, tanaka=tanaka, aozora=None, zips=zips)
    by_unit = {(c, u): (g, p, pl) for c, u, g, p, pl in rows}
    assert by_unit[("tanaka", "tanaka:1")][1] == "excluido"
    assert by_unit[("tanaka", "tanaka:2")][0] == by_unit[("tanaka", "tanaka:3")][0]
    assert by_unit[("tanaka", "tanaka:2")][1] == by_unit[("tanaka", "tanaka:3")][1]
    assert by_unit[("kwdlc", "d1")][1] == "train"
    assert by_unit[("kwdlc", "d2")][1] == "excluido"
    assert by_unit[("kwdlc", "d3")] == ("d3", "test", "")
    assert leaks_ == [("tanaka", "tanaka:1", "彼は字が下手だ。")]
    benchmark.save_partition(rows, leaks_, tmp_path / "p.tsv.gz", tmp_path / "f.tsv")
    assert benchmark.load_partition(tmp_path / "p.tsv.gz") == rows
    assert benchmark.load_leaks(tmp_path / "f.tsv") == leaks_


_FALTA_PARTICION = _FALTA + [r for r in (cand.TANAKA, cand.AOZORA, benchmark.PARTICION, benchmark.FUGAS) if not r.exists()]


@pytest.mark.data
@pytest.mark.skipif(bool(_FALTA_PARTICION),
                    reason=f"faltan {', '.join(r.name for r in _FALTA_PARTICION)}")
def test_frozen_partition_matches():
    """Rebuild the frozen partition and check it is unchanged and follows its rules."""
    rows, leaks_, summary = benchmark.build_partition(benchmark.watched_texts(), cand.load_lexicon(cand.LEXICON_PATH))
    frozen, frozen_leaks = benchmark.load_partition(), benchmark.load_leaks()
    identical = rows == frozen and leaks_ == frozen_leaks
    group_parts = {}
    for corpus, u, g, part, fold in frozen:
        assert group_parts.setdefault((corpus, g), part) == part, (corpus, g)
        assert (fold == "") == (part in ("test", "excluido")), (corpus, u)
    for corpus in knp.ZIPS:
        official = knp.partition(corpus)
        for c, u, _, part, _ in frozen:
            if c == corpus:
                assert part in (official[u], "excluido")
                assert not (part == "excluido" and official[u] == "test")
    (benchmark.BANCO / "informe_particion.md").write_text(
        "# Banco de pruebas: comprobación de la partición congelada\n\n"
        f"- Rehecha con los datos de este equipo: **{'idéntica' if identical else 'DISTINTA'}** a la congelada "
        f"({len(rows)} unidades, {len(leaks_)} leaks).\n"
        "- Reglas: un grupo en una sola parte, partición oficial de KWDLC y Wikipedia respetada, pliegues solo en "
        "train y dev: **bien**.\n\n" + benchmark.readme(summary, leaks_, {}, {}).split("## Recuentos", 1)[1].join(
            ["## Recuentos (rehechos)", ""]), encoding="utf-8")
    assert identical, "la partición rehecha no es la congelada: ¿han cambiado los datos? (sha256 en LEEME.md)"


def test_leaks_file_is_the_versioned_one():
    assert benchmark.FUGAS.name == "fugas.tsv" and benchmark.load_leaks()
