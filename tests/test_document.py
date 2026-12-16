import codecs
import json

import pytest

from furiganar.document import (
    DEFAULT_COLORS,
    DEFAULT_DATA,
    DEFAULT_STYLES,
    data_css,
    load,
    normalize,
    save,
)

OTHER_DATA = {
    "resaltados": [
        {"id": "r1", "nombre": "Adjetivos", "color": "#ffcccc"},
        {"id": "r7", "nombre": "Vocabulario nuevo", "color": "#cdebc5"},
    ],
}
OTHER = normalize(OTHER_DATA)


def test_roundtrip(tmp_path):
    src = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rt>べんきょう</rt></ruby>する。"
    f = tmp_path / "doc.html"
    save(str(f), src)
    assert load(str(f)) == (src, DEFAULT_DATA)


def test_roundtrip_empty(tmp_path):
    f = tmp_path / "vacio.html"
    save(str(f), "")
    assert load(str(f))[0] == ""


def test_roundtrip_newlines_and_braces(tmp_path):
    src = "<div>一行目</div><div>{二行目}</div><br>"
    f = tmp_path / "doc.html"
    save(str(f), src)
    assert load(str(f))[0] == src


def test_foreign_file(tmp_path):
    f = tmp_path / "otro.html"
    f.write_text("<html><body>hola</body></html>", encoding="utf-8")
    with pytest.raises(ValueError):
        load(str(f))


def test_roundtrip_with_data(tmp_path):
    src = '<mark data-r="r7">新しい</mark>'
    f = tmp_path / "doc.html"
    save(str(f), src, OTHER_DATA)
    assert load(str(f)) == (src, OTHER)


def test_old_document_without_data(tmp_path):
    """A document without data opens with the default highlights."""
    old = (
        '<!DOCTYPE html>\n<html lang="ja"><head><meta charset="utf-8">\n'
        "<style>rt { font-size: 0.5em; }</style></head>\n"
        '<body><div id="editor">私は<ruby>元気<rt>げんき</rt></ruby>です。'
        "</div></body></html>"
    )
    f = tmp_path / "viejo.html"
    f.write_text(old, encoding="utf-8")
    html, data = load(str(f))
    assert html == "私は<ruby>元気<rt>げんき</rt></ruby>です。"
    assert data == DEFAULT_DATA


def test_corrupted_data(tmp_path):
    """Broken JSON does not prevent opening the document."""
    f = tmp_path / "doc.html"
    save(str(f), "texto", OTHER_DATA)
    f.write_text(f.read_text(encoding="utf-8").replace('"resaltados"', "{{{roto"), encoding="utf-8")
    html, data = load(str(f))
    assert html == "texto"
    assert data == DEFAULT_DATA


def test_normalize_is_idempotent_and_rejects_trailing_newline():
    """Normalization is idempotent and rejects trailing newlines."""
    once = normalize({"estilos": [{"id": "x", "fuente": "a" * 63 + " b"}]})
    assert normalize(once) == once
    dirty = normalize({"resaltados": [{"id": "r9\n", "color": "#fff"}, {"id": "r8", "color": "#fff\n"}]})
    assert [r["id"] for r in dirty["resaltados"]] == ["r1", "r2", "r3", "r4"]


def test_json_does_not_close_the_script(tmp_path):
    """A name containing "</script>" cannot break the <head> tag."""
    data = {"resaltados": [{"id": "r1", "nombre": "</script><b>ja</b>", "color": "#ffe9a8"}]}
    f = tmp_path / "doc.html"
    save(str(f), "texto", data)
    raw = f.read_text(encoding="utf-8")
    assert "</script><b>" not in raw
    assert load(str(f)) == ("texto", normalize(data))


def test_normalize_drops_invalid_entries():
    data = {
        "resaltados": [
            {"id": "r1", "nombre": "Bueno", "color": "#ffe9a8"},
            {"id": "r1", "nombre": "Repetido", "color": "#000000"},
            {"id": "mal id", "nombre": "x", "color": "#ffe9a8"},
            {"id": "r2", "nombre": "x", "color": "red; } body { display:none"},
            {"id": "r3", "color": "#abc"},
            "no es un dict",
        ],
    }
    assert normalize(data)["resaltados"] == [
        {"id": "r1", "nombre": "Bueno", "color": "#ffe9a8"},
        {"id": "r3", "nombre": "r3", "color": "#abc"},
    ]


def test_normalize_without_highlights_uses_defaults():
    assert normalize({"resaltados": []}) == DEFAULT_DATA
    assert normalize({}) == DEFAULT_DATA
    assert normalize(None) == DEFAULT_DATA
    assert normalize("vaya") == DEFAULT_DATA


def test_normalize_keeps_unknown_keys():
    """Whatever a later version writes is not lost when saving again."""
    data = normalize({"resaltados": DEFAULT_DATA["resaltados"], "plantillas": {"x": 1}})
    assert data["plantillas"] == {"x": 1}


def test_normalize_keeps_unknown_keys_inside_blocks(tmp_path):
    """C-01: an unknown key inside a style, highlight, color or numbering survives save and load."""
    data = normalize({
        "resaltados": [{"id": "r1", "nombre": "r1", "color": "#aabbcc", "futuro": 1}],
        "colores": [{"id": "c1", "nombre": "c1", "claro": "#111111", "oscuro": "#222222", "futuro": 2}],
        "estilos": [{"id": "normal", "nombre": "Normal", "futuro": 3}],
        "numeracion": {"activa": True, "posicion": "basura", "futuro": 4},
    })
    assert data["resaltados"][0]["futuro"] == 1
    assert data["colores"][0]["futuro"] == 2
    assert data["estilos"][0]["futuro"] == 3
    assert data["numeracion"]["futuro"] == 4
    assert data["numeracion"]["posicion"] == "abajo-centro"
    f = tmp_path / "doc.html"
    save(str(f), "", data)
    assert load(str(f))[1] == data


def test_normalize_does_not_mutate_the_original():
    data = {"resaltados": []}
    normalize(data)
    assert data == {"resaltados": []}
    normalize(DEFAULT_DATA)["resaltados"][0]["nombre"] = "cambiado"
    assert DEFAULT_DATA["resaltados"][0]["nombre"] == "Amarillo"


def test_data_css():
    css = data_css(OTHER_DATA)
    assert 'mark[data-r="r1"] { background: #ffcccc; }' in css
    assert 'mark[data-r="r7"] { background: #cdebc5; }' in css
    assert ':root.tema-oscuro mark[data-r="r1"]' in css
    assert "color-mix(in srgb, #ffcccc 32%, transparent)" in css
    assert "Adjetivos" not in css


def test_data_css_is_pure():
    assert data_css(OTHER_DATA) == data_css(OTHER_DATA)
    assert data_css({}) == data_css(DEFAULT_DATA)


def test_saved_file_contains_format_rules(tmp_path):
    """The 傍点 dots and the highlight must show when the file is opened in a browser."""
    f = tmp_path / "doc.html"
    save(str(f), '<em class="bouten">傍点</em><mark data-r="r1">色</mark>')
    raw = f.read_text(encoding="utf-8")
    assert "em.bouten" in raw
    assert "text-emphasis: filled sesame" in raw
    assert "text-emphasis-position: under right" in raw
    assert "text-emphasis: none" in raw
    assert "print-color-adjust: exact" in raw
    assert 'mark[data-r="r1"] { background: #ffe9a8; }' in raw


def test_default_styles():
    ids = [e["id"] for e in DEFAULT_DATA["estilos"]]
    assert ids == ["normal", "titulo1", "titulo2", "jisage", "centrado", "derecha", "cita", "nota"]
    assert [e["id"] for e in DEFAULT_STYLES] == ids
    normal = DEFAULT_DATA["estilos"][0]
    assert normal["tamano"] == 15
    assert (normal["negrita"], normal["color"], normal["alineacion"]) == (False, "", "izquierda")


def test_style_is_filled_with_defaults():
    """A style in the file only states its own fields; the rest are the defaults."""
    e = normalize({"estilos": [{"id": "aviso", "nombre": "Aviso", "negrita": True}]})["estilos"]
    assert [x["id"] for x in e] == ["normal", "aviso"]
    assert e[1] == {
        "id": "aviso", "nombre": "Aviso", "fuente": "", "tamano": 0, "negrita": True,
        "subrayado": False, "bouten": False, "color": "", "alineacion": "izquierda",
        "sangria": 0, "primera": 0, "interlineado": 0, "espaciado": 0, "antes": 0, "despues": 0,
    }


def test_normal_always_comes_first():
    e = normalize({"estilos": [
        {"id": "titulo1", "nombre": "T1"},
        {"id": "normal", "nombre": "Base"},
    ]})["estilos"]
    assert [x["id"] for x in e] == ["normal", "titulo1"]
    assert e[0]["nombre"] == "Base"


def test_styles_drop_invalid_entries():
    e = normalize({"estilos": [
        {"id": "normal", "tamano": "15"},
        {"id": "mal id", "nombre": "x"},
        {"id": "x1", "tamano": -5, "antes": 999},
        {"id": "x2", "color": "red; } body { display:none"},
        {"id": "x3", "fuente": 'Yu "Mincho"; } * {'},
        {"id": "x4", "alineacion": "diagonal"},
        {"id": "x1", "nombre": "repetido"},
        "no es un dict",
    ]})["estilos"]
    by_id = {x["id"]: x for x in e}
    assert [x["id"] for x in e] == ["normal", "x1", "x2", "x3", "x4"]
    assert by_id["normal"]["tamano"] == 15
    assert by_id["x1"]["tamano"] == 0
    assert by_id["x1"]["antes"] == 20
    assert by_id["x2"]["color"] == ""
    assert by_id["x3"]["fuente"] == "Yu Mincho *"
    assert by_id["x4"]["alineacion"] == "izquierda"


def test_styles_css():
    css = data_css(DEFAULT_DATA)
    assert "#editor { font-size: 15pt;" in css
    assert "#editor .e-titulo1 {" in css
    assert "font-size: 26pt" in css
    assert "font-weight: 700" in css
    assert "margin-block: 1.2em 0.5em" in css
    assert "margin-inline-start: 2em" in [x for x in css.splitlines() if ".e-cita" in x][0]
    assert "text-align: start" in css
    assert css.count("text-decoration: none") == 8
    assert css.count("font-weight: 400") == 6


def test_css_of_fully_configured_style():
    css = data_css({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15},
        {"id": "aviso", "nombre": "Aviso", "fuente": "Yu Mincho", "tamano": 18,
         "negrita": True, "subrayado": True, "bouten": True, "color": "#aa0000",
         "alineacion": "centro", "sangria": 1.5, "antes": 0.5, "despues": 0.25},
    ]})
    rule = [x for x in css.splitlines() if ".e-aviso" in x][0]
    for part in ('font-family: "Yu Mincho"', "font-size: 18pt", "font-weight: 700",
                 "text-decoration: underline", "text-emphasis: filled sesame",
                 "text-emphasis-position: under right", "color: #aa0000",
                 "text-align: center", "margin-inline-start: 1.5em",
                 "margin-block: 0.5em 0.25em"):
        assert part in rule, part


def test_normal_has_no_margin_or_indent():
    """The editor "paper" provides the space around the text."""
    css = data_css({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15, "sangria": 3, "antes": 2},
    ]})
    normal = [x for x in css.splitlines() if x.startswith("  #editor {")][0]
    assert "margin-inline-start" not in normal
    assert "padding-inline-start" not in normal
    assert "margin-block" not in normal


def test_saved_file_contains_styles(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), '<div class="e-titulo1">題名</div>')
    raw = f.read_text(encoding="utf-8")
    assert "#editor .e-titulo1 {" in raw
    assert '"id": "titulo1"' in raw


def test_saved_file_data_is_json(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", OTHER_DATA)
    raw = f.read_text(encoding="utf-8")
    inside = raw.split('id="furiganar-datos">', 1)[1].split("</script>", 1)[0]
    assert json.loads(inside) == OTHER


def test_default_new_styles():
    by_id = {e["id"]: e for e in DEFAULT_DATA["estilos"]}
    assert by_id["jisage"]["primera"] == 1.0
    assert by_id["centrado"]["alineacion"] == "centro"
    assert by_id["derecha"]["alineacion"] == "derecha"
    css = data_css(DEFAULT_DATA)
    rule = lambda ident: [x for x in css.splitlines() if f".e-{ident} " in x][0]  # noqa: E731
    assert "text-indent: 1em" in rule("jisage")
    assert "text-align: center" in rule("centrado")
    assert "text-align: end" in rule("derecha")


def test_first_line_line_height_and_spacing():
    css = data_css({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15, "interlineado": 2.5, "espaciado": 0.05},
        {"id": "x", "nombre": "X", "primera": 2, "interlineado": 3, "espaciado": -0.1},
        {"id": "y", "nombre": "Y"},
    ]})
    normal = [x for x in css.splitlines() if x.startswith("  #editor {")][0]
    x = [x for x in css.splitlines() if ".e-x " in x][0]
    y = [x for x in css.splitlines() if ".e-y " in x][0]
    assert "line-height: 2.5" in normal and "letter-spacing: 0.05em" in normal
    assert "text-indent: 2em" in x and "line-height: 3" in x and "letter-spacing: -0.1em" in x
    assert "text-indent: 0em" in y
    assert "line-height" not in y and "letter-spacing" not in y


def test_line_height_and_spacing_are_clamped():
    e = normalize({"estilos": [
        {"id": "a", "interlineado": 1.2, "espaciado": 5},
        {"id": "b", "interlineado": 9, "espaciado": -3},
        {"id": "c", "interlineado": "nada", "espaciado": "nada", "primera": -1},
    ]})["estilos"]
    by_id = {x["id"]: x for x in e}
    assert (by_id["a"]["interlineado"], by_id["a"]["espaciado"]) == (1.8, 1.0)
    assert (by_id["b"]["interlineado"], by_id["b"]["espaciado"]) == (4.0, -0.2)
    assert (by_id["c"]["interlineado"], by_id["c"]["espaciado"], by_id["c"]["primera"]) == (0, 0, 0)


def test_default_colors():
    assert DEFAULT_DATA["colores"] == DEFAULT_COLORS
    for c in DEFAULT_COLORS:
        assert c["claro"] != c["oscuro"]


def test_colors_drop_invalid_entries():
    c = normalize({"colores": [
        {"id": "c1", "nombre": "Rojo", "claro": "#cc0000", "oscuro": "#ff9999"},
        {"id": "c2", "claro": "#0000cc", "oscuro": "azul"},
        {"id": "c3", "claro": "red; } * {"},
        {"id": "c1", "claro": "#00cc00"},
        {"id": "x y", "claro": "#00cc00"},
    ]})["colores"]
    assert [x["id"] for x in c] == ["c1", "c2"]
    assert c[1] == {"id": "c2", "nombre": "c2", "claro": "#0000cc", "oscuro": "#0000cc"}


def test_colors_css():
    css = data_css(DEFAULT_DATA)
    assert '#editor [data-c="c1"] { color: #c62828; }' in css
    assert ':root.tema-oscuro #editor [data-c="c1"] { color: #ff8a80; }' in css


def test_dark_theme_css_only_on_screen():
    """Dark-theme rules apply on screen only."""
    css = data_css(DEFAULT_DATA)
    screen = css.split("@media screen {", 1)[1]
    outside = css.split("@media screen {", 1)[0]
    assert ":root.tema-oscuro" not in outside
    assert screen.count(":root.tema-oscuro") == 13  # 4 highlights, 4 shadings, links and 4 colors


def test_saved_file_contains_colors(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), '<span data-c="c2">青</span><s>消</s>')
    html, data = load(str(f))
    assert html == '<span data-c="c2">青</span><s>消</s>'
    assert data["colores"] == DEFAULT_COLORS
    raw = f.read_text(encoding="utf-8")
    assert '#editor [data-c="c2"] { color: #1565c0; }' in raw
    assert "letter-spacing: normal" in raw


def test_document_without_data_opens(tmp_path):
    """Without colors or additional properties: they are filled in; its styles are respected."""
    f = tmp_path / "doc.html"
    old = {"resaltados": OTHER_DATA["resaltados"],
           "estilos": [{"id": "normal", "nombre": "Normal", "tamano": 14}]}
    save(str(f), "texto", old)
    _html, data = load(str(f))
    assert [e["id"] for e in data["estilos"]] == ["normal"]
    assert data["estilos"][0]["primera"] == 0
    assert data["colores"] == DEFAULT_COLORS


def test_saved_file_contains_kinsoku_and_horizontal_digits(tmp_path):
    """The saved (and exported) HTML breaks lines and sets 縦中横 like the editor."""
    f = tmp_path / "doc.html"
    src = '<div>平成<span class="tcy">12</span>年</div>'
    save(str(f), src)
    assert load(str(f))[0] == src
    raw = f.read_text(encoding="utf-8")
    assert "line-break: strict" in raw
    assert ".tcy { text-combine-upright: all; }" in raw


def test_furigana_default_and_clamped():
    assert DEFAULT_DATA["furigana"] == 50
    assert normalize({"furigana": 45})["furigana"] == 45
    assert normalize({"furigana": 30})["furigana"] == 40
    assert normalize({"furigana": 90})["furigana"] == 60
    assert normalize({"furigana": 41})["furigana"] == 40
    assert normalize({"furigana": 52.6})["furigana"] == 55
    assert normalize({"furigana": 53})["furigana"] == 55
    for bad in ("grande", None, True, [], float("nan")):
        assert normalize({"furigana": bad})["furigana"] == 50


def test_old_document_has_furigana_at_50(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"resaltados": OTHER_DATA["resaltados"]})
    raw = f.read_text(encoding="utf-8")
    data = json.loads(raw.split('id="furiganar-datos">', 1)[1].split("</script>", 1)[0])
    data.pop("furigana")
    f.write_text(raw.replace(raw.split('id="furiganar-datos">', 1)[1].split("</script>", 1)[0],
                             json.dumps(data, ensure_ascii=False)), encoding="utf-8")
    assert load(str(f))[1]["furigana"] == 50


def test_furigana_size_css():
    assert "#editor rt { font-size: 0.5em; }" in data_css(DEFAULT_DATA)
    assert "#editor rt { font-size: 0.45em; }" in data_css({"furigana": 45})
    assert "#editor rt { font-size: 0.6em; }" in data_css({"furigana": 60})


def test_saved_file_contains_furigana_size(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "<ruby>漢<rt>かん</rt></ruby>", {"furigana": 55})
    raw = f.read_text(encoding="utf-8")
    assert "#editor rt { font-size: 0.55em; }" in raw
    assert load(str(f))[1]["furigana"] == 55


def test_minimum_line_height_by_furigana():
    from furiganar.document import LINE_HEIGHT_MIN, minimum_line_height
    assert minimum_line_height(50) == LINE_HEIGHT_MIN == 1.8
    assert minimum_line_height(55) == 1.9
    assert minimum_line_height(60) == 2.0
    assert minimum_line_height(40) == 1.8


def test_large_furigana_raises_line_height():
    styles = [{"id": "normal", "interlineado": 1.8}, {"id": "cita", "interlineado": 2.5}]
    css = data_css({"estilos": styles, "furigana": 60})
    assert "#editor { " in css and "line-height: 2;" in css
    assert "line-height: 2.5" in css
    assert normalize({"estilos": styles, "furigana": 60})["estilos"][0]["interlineado"] == 1.8
    assert "line-height: 1.8" in data_css({"estilos": styles, "furigana": 50})


def test_saved_file_contains_page_break(tmp_path):
    f = tmp_path / "doc.html"
    src = '<div>一</div><div class="salto"></div><div>二</div>'
    save(str(f), src)
    assert load(str(f))[0] == src
    raw = f.read_text(encoding="utf-8")
    assert ".salto { break-after: page;" in raw
    assert "@media print { .salto { border: 0; height: 0; margin: 0; } }" in raw


from furiganar.document import decode, import_text, text_to_html  # noqa: E402

JAPANESE = "日本語のテキスト。①と髙橋さん"


def test_import_utf8(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes((JAPANESE + "\n二行目\n").encode("utf-8"))
    assert import_text(str(f)) == (f"<div>{JAPANESE}</div><div>二行目</div>", "utf-8")


def test_import_utf8_with_bom(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(("\ufeff" + JAPANESE).encode("utf-8"))
    assert import_text(str(f)) == (f"<div>{JAPANESE}</div>", "utf-8-bom")


def test_import_shift_jis(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes((JAPANESE + "\r\n\r\n終わり\r\n").encode("cp932"))
    html, encoding = import_text(str(f))
    assert encoding == "shift-jis"
    assert html == f"<div>{JAPANESE}</div><div><br></div><div>終わり</div>"


def test_import_utf16_with_bom(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(JAPANESE.encode("utf-16"))
    assert import_text(str(f)) == (f"<div>{JAPANESE}</div>", "utf-16")


def test_utf8_first():
    assert decode("アイウ".encode("utf-8")) == ("アイウ", "utf-8")
    assert decode(b"abc") == ("abc", "utf-8")


def test_neither_utf8_nor_shift_jis():
    text, encoding = decode("あ".encode("cp932") + b"\x81")
    assert text.startswith("あ") and "\ufffd" in text
    assert encoding == "shift-jis-replace"


def test_utf8_bom_with_unreadable_bytes_warns():
    text, encoding = decode(codecs.BOM_UTF8 + b"\xff")
    assert "\ufffd" in text and encoding == "utf-8-bom-replace"


def test_utf16_bom_with_unreadable_bytes_warns():
    text, encoding = decode(codecs.BOM_UTF16_LE + b"\x00\xd8")
    assert "\ufffd" in text and encoding == "utf-16-replace"


def test_text_to_html_escapes_and_keeps_spaces():
    assert text_to_html("a<b>&c\n　字下げ\n\tx") == (
        "<div>a&lt;b&gt;&amp;c</div><div>　字下げ</div><div>\tx</div>")


def test_text_to_html_empty_and_newlines():
    assert text_to_html("") == ""
    assert text_to_html("\n") == ""
    assert text_to_html("a\r\rb") == "<div>a</div><div><br></div><div>b</div>"
    assert text_to_html("a\n\n") == "<div>a</div><div><br></div>"


def test_imported_text_roundtrips(tmp_path):
    from furiganar.export import to_text
    original = f"{JAPANESE}\n\n　二行目 con <etiquetas> & cosas\n"
    f = tmp_path / "a.txt"
    f.write_bytes(original.encode("cp932", errors="ignore"))
    html, _ = import_text(str(f))
    assert to_text(html) == original


from furiganar.document import DEFAULT_NUMBERING, formatted_number, number_text  # noqa: E402


def test_missing_key_means_no_numbering(tmp_path):
    """Both an old document (without the key) and a new one open without numbering."""
    assert DEFAULT_DATA["numeracion"] == DEFAULT_NUMBERING
    assert DEFAULT_NUMBERING["activa"] is False
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"resaltados": OTHER_DATA["resaltados"]})
    raw = f.read_text(encoding="utf-8")
    raw_json = raw.split('id="furiganar-datos">', 1)[1].split("</script>", 1)[0]
    data = json.loads(raw_json)
    data.pop("numeracion")
    f.write_text(raw.replace(raw_json, json.dumps(data, ensure_ascii=False)), encoding="utf-8")
    assert load(str(f))[1]["numeracion"] == DEFAULT_NUMBERING


def test_valid_numbering():
    good = {"activa": True, "posicion": "arriba-derecha", "formato": "kanji", "inicio": 9,
            "primera": False, "prefijo": "- ", "sufijo": " -", "total": True}
    assert normalize({"numeracion": good})["numeracion"] == good
    assert normalize({"numeracion": {"activa": True}})["numeracion"] == {**DEFAULT_NUMBERING, "activa": True}


def test_numbering_drops_invalid_entries():
    bad = {"activa": "sí", "posicion": "en medio", "formato": "romano", "inicio": "9",
           "primera": 0, "prefijo": 5, "sufijo": None, "total": "no"}
    assert normalize({"numeracion": bad})["numeracion"] == DEFAULT_NUMBERING
    for not_a_dict in (None, "abajo", [1, 2], 3):
        assert normalize({"numeracion": not_a_dict})["numeracion"] == DEFAULT_NUMBERING
    assert normalize({"numeracion": {"inicio": 0}})["numeracion"]["inicio"] == 1
    assert normalize({"numeracion": {"inicio": -5}})["numeracion"]["inicio"] == 1
    assert normalize({"numeracion": {"inicio": 123456}})["numeracion"]["inicio"] == 9999
    assert normalize({"numeracion": {"inicio": 7.6}})["numeracion"]["inicio"] == 8
    for bad_start in (True, float("nan"), [3]):
        assert normalize({"numeracion": {"inicio": bad_start}})["numeracion"]["inicio"] == 1
    n = normalize({"numeracion": {"prefijo": "pá\ngi\tna\x00 ", "sufijo": "123456789012345"}})["numeracion"]
    assert n["prefijo"] == "página "
    assert n["sufijo"] == "1234567890"


def test_numbering_is_saved_and_keeps_text(tmp_path):
    f = tmp_path / "doc.html"
    text = "<div><ruby>漢<rt>かん</rt></ruby>字</div>"
    numbering = {**DEFAULT_NUMBERING, "activa": True, "formato": "ancho", "inicio": 3}
    save(str(f), text, {"numeracion": numbering})
    html, data = load(str(f))
    assert data["numeracion"] == numbering
    assert html == text


def test_normalize_keeps_other_keys_with_numbering():
    data = normalize({"furigana": 55, "numeracion": {"activa": True}, "futura": {"x": 1}})
    assert data["furigana"] == 55
    assert data["futura"] == {"x": 1}
    assert data["numeracion"]["activa"] is True


def test_page_number_with_format():
    assert formatted_number(12, "arabe") == "12"
    assert formatted_number(12, "ancho") == "１２"
    for v, kanji in [(1, "一"), (10, "十"), (11, "十一"), (20, "二十"), (99, "九十九"), (100, "百"),
                     (101, "百一"), (110, "百十"), (1000, "千"), (1234, "千二百三十四"), (2005, "二千五"),
                     (9999, "九千九百九十九")]:
        assert formatted_number(v, "kanji") == kanji
    assert formatted_number(10000, "kanji") == "10000"


def test_page_number_text():
    n = {**DEFAULT_NUMBERING, "activa": True}
    assert [number_text(n, k, 3) for k in range(3)] == ["1", "2", "3"]
    assert number_text({**n, "activa": False}, 0, 3) == ""
    cover = {**n, "primera": False, "inicio": 9, "prefijo": "- ", "sufijo": " -"}
    assert [number_text(cover, k, 3) for k in range(3)] == ["", "- 10 -", "- 11 -"]
    assert number_text({**n, "total": True}, 0, 12) == "1 / 12"
    assert number_text({**n, "total": True, "inicio": 9}, 2, 3) == "11 / 3"
    assert number_text({**n, "total": True, "formato": "kanji"}, 1, 12) == "二 / 十二"


def test_no_numbering_means_no_page_rule():
    assert "@page" not in data_css(DEFAULT_DATA)
    assert "@page" not in data_css({"numeracion": {"activa": False, "total": True}})


def test_numbering_css():
    css = data_css({"numeracion": {"activa": True}})
    assert "@page { @bottom-center { content: counter(page, decimal); font: 14px/1 " in css
    assert "@page :first" not in css and "@counter-style furiganar-ancho" not in css
    boxes = {"abajo-centro": "bottom-center", "abajo-derecha": "bottom-right", "abajo-izquierda": "bottom-left",
             "arriba-centro": "top-center", "arriba-derecha": "top-right"}
    for position, box in boxes.items():
        assert f"@page {{ @{box} {{" in data_css({"numeracion": {"activa": True, "posicion": position}})
    assert "counter(page, japanese-informal)" in data_css({"numeracion": {"activa": True, "formato": "kanji"}})
    fullwidth = data_css({"numeracion": {"activa": True, "formato": "ancho"}})
    assert '@counter-style furiganar-ancho { system: numeric; symbols: "０" "１" "２" "３" "４" "５" "６" "７" "８" "９"; }' in fullwidth
    assert "counter(page, furiganar-ancho)" in fullwidth


def test_numbering_css_start_cover_and_total():
    css = data_css({"numeracion": {"activa": True, "inicio": 9, "primera": False, "total": True,
                                       "prefijo": "- ", "sufijo": " -", "formato": "kanji"}})
    assert ('content: "- " counter(page, japanese-informal) " / " counter(pages, japanese-informal) " -";'
            in css)
    assert "@page :first { counter-set: page 9; @bottom-center { content: none; } }" in css
    assert "@page :first { counter-set: page 3; }" in data_css({"numeracion": {"activa": True, "inicio": 3}})


def test_text_around_number_does_not_break_css(tmp_path):
    """The user writes the prefix: quotes, backslashes and </style> are escaped."""
    css = data_css({"numeracion": {"activa": True, "prefijo": '"</style>', "sufijo": "\\"}})
    assert '"</style>' not in css and "</style>" not in css
    assert r'content: "\22 \3c /style\3e " counter(page, decimal) "\5c ";' in css
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"numeracion": {"activa": True, "prefijo": "</style>"}})
    html, data = load(str(f))
    assert html == "texto" and data["numeracion"]["prefijo"] == "</style>"


def test_saved_file_contains_numbering(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"numeracion": {"activa": True, "posicion": "abajo-derecha"}})
    raw = f.read_text(encoding="utf-8")
    assert "@page { @bottom-right { content: counter(page, decimal);" in raw
