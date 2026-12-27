"""Readers of the openly licensed corpora."""
import bz2
import gzip
import zipfile
from collections import Counter

from ml import clean_corpora as corpora


def test_tatoeba_reads_per_character_and_whole_word_readings():
    sentence = corpora.tatoeba_sentence("tatoeba:1", "[場所|ば|しょ]で[食べる|たべる]と[今日|きょう]。")
    assert sentence.text == "場所で食べると今日。"
    assert sentence.spans == [(0, 2, "ばしょ"), (3, 4, "た"), (7, 9, "きょう")]


def test_tatoeba_drops_badly_split_marks():
    assert corpora.tatoeba_sentence("tatoeba:1", "[・豆類|まめ|るい]") is None
    assert corpora.tatoeba_sentence("tatoeba:1", "[[a|えい][n|えぬ]]が") is None


def test_tatoeba_skips_automatic_transcriptions(tmp_path):
    path = tmp_path / "t.tsv.bz2"
    path.write_bytes(bz2.compress("1\tjpn\tHrkt\t\t[犬|いぬ]\n2\tjpn\tHrkt\tana\t[猫|ねこ]\n".encode()))
    discards = Counter()
    assert [s.unit for s in corpora.read_tatoeba(path, discards)] == ["tatoeba:2"]
    assert discards["tatoeba: sin revisar por una persona"] == 1


def test_ita_reads_parenthesised_readings(tmp_path):
    path = tmp_path / "ita.txt"
    path.write_text("E_001:人間(にんげん)は、見習(みなら)う。,ニンゲンワ、ミナラウ。\n", encoding="utf-8")
    [sentence] = corpora.read_ruby_list("ita", [path])
    assert sentence.text == "人間は、見習う。" and sentence.spans == [(0, 2, "にんげん"), (4, 6, "みなら")]


def test_rohan_and_ita_share_the_reader(tmp_path):
    path = tmp_path / "rohan.txt"
    path.write_text("ROHAN4600_0001:斬(ぎ)り,ギリ\nROHAN4600_0002:ＧＰＵ(じー),ジー\n", encoding="utf-8")
    assert [s.unit for s in corpora.read_ruby_list("rohan", [path])] == ["rohan:ROHAN4600_0001"]


def test_ndl_skips_errata_titles(tmp_path):
    block = "行番号: {}\t\t\n{}\t\t[入力文]\n\tヨミ\t[入力 読み]\n{}\t{}\t漢字\n"
    path = tmp_path / "ndl.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("shosi_dataset/tsv_file0001.txt",
                         block.format(1, "動画", "動画", "どうが") + block.format(2, "研究", "研究", "けんきゅう"))
    titles = list(corpora.read_ndl(path, {("tsv_file0001.txt", 1)}))
    assert [(t.unit, t.text, t.spans) for t in titles] == [("tsv_file0001.txt:2", "研究", [(0, 2, "けんきゅう")])]


def test_public_domain_tanaka_keeps_circled_numbers(tmp_path):
    path = tmp_path / "pd.gz"
    path.write_bytes(gzip.compress("A: 額が①痛い。\tMy forehead hurts.#ID=1\nB: 額(ひたい) が 痛い\n".encode("euc_jis_2004")))
    [sentence] = corpora.read_public_domain_tanaka(path)
    assert sentence.unit == "tanaka_pd:1" and sentence.spans == [(0, 1, "ひたい")]
