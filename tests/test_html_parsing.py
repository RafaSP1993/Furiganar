"""Regression tests for HTML parsing with lxml."""
import pytest

from furiedit import document, export, readings
from furiedit.html_utils import tags_well_formed
from furiedit.readings import Segment, has_kanji
from furiedit.render import furiganize_html


def fake_segmenter(text):
    return [Segment(c, "x") if has_kanji(c) else Segment(c) for c in text]


def test_furigana_keeps_leading_newline_and_spaces():
    assert furiganize_html("\n  <div>日</div>", fake_segmenter) == "\n  <div><ruby>日<rt>x</rt></ruby></div>"


def test_furigana_leaves_comments_alone():
    html = "<!--StartFragment--><div>日</div><!--EndFragment-->"
    assert furiganize_html(html, fake_segmenter) == (
        "<!--StartFragment--><div><ruby>日<rt>x</rt></ruby></div><!--EndFragment-->"
    )


def test_furigana_returns_invalid_html_unchanged():
    assert furiganize_html("a<b&c", fake_segmenter) == "a<b&c"


@pytest.mark.parametrize("html", ["日<b", "日<a<b>x", "日</>", "<div class=\"x>日</div>", "日<!-- sin cerrar"])
def test_furigana_returns_malformed_tags_unchanged(html):
    assert furiganize_html(html, fake_segmenter) == html


def test_tags_well_formed_accepts_editor_html():
    valid_snippets = [
        "日本<br>語",
        "<div style=\"color: red\" title=\"a>b\">日</div>",
        "<ruby>日<rt>に</rt></ruby>",
        "a &lt; b &amp; c",
        "1 < 2",
        "<!--StartFragment--><p>日<p>本<!-- a<b -->",
        "<br/><BR>",
    ]
    assert all(tags_well_formed(snippet) for snippet in valid_snippets)


def test_furigana_does_not_return_valid_html_unchanged():
    assert furiganize_html("<div title=\"a>b\">日</div>", fake_segmenter) == "<div title=\"a&gt;b\"><ruby>日<rt>x</rt></ruby></div>"


def test_plain_text_keeps_leading_newline():
    assert export.to_text("\n<div>二行目</div>") == "\n二行目\n"


def test_plain_text_without_comments():
    assert export.to_text("<!--StartFragment-->本<!-- nota -->です") == "本です\n"


def test_plain_text_br_inside_rt_breaks_line():
    assert export.to_text("<ruby>本<rt>ほ<br>ん</rt></ruby>だ") == "本\nだ\n"
    assert export.to_text("a<rt><div>x</div></rt>b") == "a\nb\n"


def test_open_keeps_entities_in_leading_text(tmp_path):
    path = tmp_path / "doc.html"
    document.save(str(path), "&lt;b&gt; y &amp;<div>二</div>")
    content, _ = document.load(str(path))
    assert content == "&lt;b&gt; y &amp;<div>二</div>"


def test_open_keeps_leading_newline(tmp_path):
    path = tmp_path / "doc.html"
    document.save(str(path), "\n<div>二</div>")
    assert document.load(str(path))[0] == "\n<div>二</div>"


def test_personal_dictionary_swaps_entries_and_regex_atomically():
    d = readings.PersonalDictionaryService({"田中": "たなか"})
    d.update({"美咲": "みさき"})
    assert d.split("美咲と田中") == [(0, 2, "みさき"), (2, 5, None)]
    d.update({})
    assert d.split("美咲") == [(0, 2, None)]
