from furiedit.document import load, normalize
from furiedit.export import count_characters, export_html, export_text, statistics, to_text


def test_removes_furigana():
    html = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rp>(</rp><rt>べんきょう</rt><rp>)</rp></ruby>する。"
    assert to_text(html) == "漢字を勉強する。\n"


def test_chromium_lines():
    html = "一行目<div>二行目</div><div><br></div><div>四行目</div>"
    assert to_text(html) == "一行目\n二行目\n\n四行目\n"


def test_entities_and_br():
    assert to_text("a &amp; b<br>c &lt;d&gt;") == "a & b\nc <d>\n"


def test_empty():
    assert to_text("") == ""
    assert to_text("<div><br></div>") == ""


def test_export_text(tmp_path):
    f = tmp_path / "doc.txt"
    export_text(str(f), "<ruby>本<rt>ほん</rt></ruby><div>二</div>")
    assert f.read_text(encoding="utf-8").splitlines() == ["本", "二"]


def test_export_html(tmp_path):
    f = tmp_path / "copia.html"
    src = "<ruby>本<rt>ほん</rt></ruby>"
    export_html(str(f), src)
    assert load(str(f))[0] == src


def test_export_html_includes_data(tmp_path):
    """Standalone copy looks the same: it carries the document highlights."""
    f = tmp_path / "copia.html"
    data = {"resaltados": [{"id": "r1", "nombre": "Adjetivos", "color": "#ffcccc"}]}
    export_html(str(f), '<mark data-r="r1">赤い</mark>', data)
    assert load(str(f))[1] == normalize(data)
    assert 'mark[data-r="r1"] { background: #ffcccc; }' in f.read_text(encoding="utf-8")


def test_count_without_readings():
    html = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rt>べんきょう</rt></ruby>する。"
    assert count_characters(html) == 8


def test_count_without_spaces_or_breaks():
    html = "一 二<div>三　四</div><div><br></div><div>五</div>"
    assert count_characters(html) == 5


def test_count_empty_and_anchors():
    assert count_characters("") == 0
    assert count_characters("<div><br></div>") == 0
    assert count_characters("<ruby>本<rt>ほん</rt></ruby>​") == 1


def test_count_with_formatting():
    """Formatting tags do not count as characters."""
    html = (
        '<b>私</b>は<u><ruby>今日<rt>きょう</rt></ruby></u>'
        '<em class="bouten">とても</em>'
        '<span style="font-size: 24pt">元気</span>'
        '<mark data-r="r1">です</mark>。'
    )
    assert count_characters(html) == 12


def test_plain_text_with_formatting():
    html = '<b>赤い</b><mark data-r="r1"><ruby>本<rt>ほん</rt></ruby></mark>'
    assert to_text(html) == "赤い本\n"


def test_basic_statistics():
    html = "<div><ruby>漢字<rt>かんじ</rt></ruby>を　書く。</div><div><br></div><div>二 行</div>"
    e = statistics(html)
    assert e["caracteres"] == 8
    assert e["caracteres"] == count_characters(html)
    assert e["caracteres_con_espacios"] == 10
    assert e["parrafos"] == 2
    assert e["lineas_400"] == 3
    assert e["paginas_400"] == 1


def test_empty_document_statistics():
    for html in ("", "<div><br></div>"):
        assert statistics(html) == {"caracteres": 0, "caracteres_con_espacios": 0, "parrafos": 0,
                                      "lineas_400": 0, "paginas_400": 0}


def test_400_long_paragraph_takes_several_lines():
    assert statistics("<div>" + "あ" * 20 + "</div>")["lineas_400"] == 1
    assert statistics("<div>" + "あ" * 21 + "</div>")["lineas_400"] == 2
    assert statistics("<div>" + "あ" * 400 + "</div>")["paginas_400"] == 1
    assert statistics("<div>" + "あ" * 401 + "</div>")["paginas_400"] == 2


def test_400_each_paragraph_starts_a_new_line():
    e = statistics("".join("<div>あ</div>" for _ in range(21)))
    assert (e["caracteres"], e["lineas_400"], e["paginas_400"]) == (21, 21, 2)


def test_statistics_for_selection_cutting_paragraphs():
    e = statistics("<div>の題</div><div>本文</div>")
    assert (e["caracteres"], e["parrafos"]) == (4, 2)


def test_statistics_ignore_anchors_and_formatting():
    html = '<div>\u200b<ruby>今日<rt>きょう</rt></ruby>\u200b<b><s>は</s></b><span class="tcy">12</span></div>'
    e = statistics(html)
    assert (e["caracteres"], e["caracteres_con_espacios"]) == (5, 5)


PAGE_BREAK = '<div class="salto"></div>'


def test_page_break_is_not_text():
    html = f"<div>一</div>{PAGE_BREAK}<div>二</div>"
    assert to_text(html) == "一\n二\n"
    assert count_characters(html) == 2
    e = statistics(html)
    assert (e["parrafos"], e["lineas_400"]) == (2, 2)


def test_page_break_separates_loose_lines_without_extra_empty():
    assert to_text(f"一{PAGE_BREAK}二") == "一\n二\n"
    assert to_text(f"{PAGE_BREAK}<div>一</div>") == "一\n"
    assert to_text(f"<div>一</div>{PAGE_BREAK}") == "一\n"
    assert to_text(f"<div>一</div>{PAGE_BREAK}{PAGE_BREAK}<div>二</div>") == "一\n二\n"


def test_content_inside_page_break_does_not_count():
    html = '<div>一</div><div class="salto"><br>x</div><div><br></div><div>二</div>'
    assert to_text(html) == "一\n\n二\n"
    assert count_characters(html) == 2


def test_div_with_another_class_does_count():
    assert to_text('<div class="e-salto">一</div>') == "一\n"
