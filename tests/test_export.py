from furiedit.document import load, normalizar
from furiedit.export import contar_caracteres, estadisticas, export_html, export_text, to_text


def test_quita_furigana():
    html = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rp>(</rp><rt>べんきょう</rt><rp>)</rp></ruby>する。"
    assert to_text(html) == "漢字を勉強する。\n"


def test_lineas_de_chromium():
    # Así guarda Chromium las líneas: la primera suelta, el resto en <div>,
    # y una línea vacía como <div><br></div>.
    html = "一行目<div>二行目</div><div><br></div><div>四行目</div>"
    assert to_text(html) == "一行目\n二行目\n\n四行目\n"


def test_entidades_y_br():
    assert to_text("a &amp; b<br>c &lt;d&gt;") == "a & b\nc <d>\n"


def test_vacio():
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


def test_export_html_lleva_los_datos(tmp_path):
    """La copia independiente se ve igual: lleva los resaltados del documento."""
    f = tmp_path / "copia.html"
    datos = {"resaltados": [{"id": "r1", "nombre": "Adjetivos", "color": "#ffcccc"}]}
    export_html(str(f), '<mark data-r="r1">赤い</mark>', datos)
    assert load(str(f))[1] == normalizar(datos)
    assert 'mark[data-r="r1"] { background: #ffcccc; }' in f.read_text(encoding="utf-8")


def test_contar_sin_lecturas():
    # 漢字を勉強する。 = 8 caracteres; las lecturas no cuentan.
    html = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rt>べんきょう</rt></ruby>する。"
    assert contar_caracteres(html) == 8


def test_contar_sin_espacios_ni_saltos():
    html = "一 二<div>三　四</div><div><br></div><div>五</div>"
    assert contar_caracteres(html) == 5


def test_contar_vacio_y_anclas():
    assert contar_caracteres("") == 0
    assert contar_caracteres("<div><br></div>") == 0
    assert contar_caracteres("<ruby>本<rt>ほん</rt></ruby>​") == 1


def test_contar_con_formato():
    """Las etiquetas de formato (Fase 6c) no cuentan como caracteres."""
    html = (
        '<b>私</b>は<u><ruby>今日<rt>きょう</rt></ruby></u>'
        '<em class="bouten">とても</em>'
        '<span style="font-size: 24pt">元気</span>'
        '<mark data-r="r1">です</mark>。'
    )
    assert contar_caracteres(html) == 12


def test_texto_plano_con_formato():
    html = '<b>赤い</b><mark data-r="r1"><ruby>本<rt>ほん</rt></ruby></mark>'
    assert to_text(html) == "赤い本\n"


# ---------- Estadísticas (Fase 6f) ----------

def test_estadisticas_basicas():
    html = "<div><ruby>漢字<rt>かんじ</rt></ruby>を　書く。</div><div><br></div><div>二 行</div>"
    e = estadisticas(html)
    assert e["caracteres"] == 8  # 漢字を書く。二行: sin lecturas ni espacios
    assert e["caracteres"] == contar_caracteres(html)
    assert e["caracteres_con_espacios"] == 10  # + 　 y el espacio
    assert e["parrafos"] == 2  # la línea vacía no cuenta
    assert e["lineas_400"] == 3  # la vacía ocupa una línea del manuscrito
    assert e["paginas_400"] == 1


def test_estadisticas_de_documento_vacio():
    for html in ("", "<div><br></div>"):
        assert estadisticas(html) == {"caracteres": 0, "caracteres_con_espacios": 0, "parrafos": 0,
                                      "lineas_400": 0, "paginas_400": 0}


def test_400_un_parrafo_largo_ocupa_varias_lineas():
    assert estadisticas("<div>" + "あ" * 20 + "</div>")["lineas_400"] == 1
    assert estadisticas("<div>" + "あ" * 21 + "</div>")["lineas_400"] == 2
    assert estadisticas("<div>" + "あ" * 400 + "</div>")["paginas_400"] == 1
    assert estadisticas("<div>" + "あ" * 401 + "</div>")["paginas_400"] == 2


def test_400_cada_parrafo_empieza_en_linea_nueva():
    # 21 párrafos de un carácter: 21 líneas, dos hojas (aunque son 21 caracteres).
    e = estadisticas("".join("<div>あ</div>" for _ in range(21)))
    assert (e["caracteres"], e["lineas_400"], e["paginas_400"]) == (21, 21, 2)


def test_estadisticas_de_una_seleccion_que_corta_parrafos():
    # Lo que da cloneContents de una selección que empieza y acaba a medias.
    e = estadisticas("<div>の題</div><div>本文</div>")
    assert (e["caracteres"], e["parrafos"]) == (4, 2)


def test_estadisticas_ignoran_anclas_y_formato():
    html = '<div>\u200b<ruby>今日<rt>きょう</rt></ruby>\u200b<b><s>は</s></b><span class="tcy">12</span></div>'
    e = estadisticas(html)
    assert (e["caracteres"], e["caracteres_con_espacios"]) == (5, 5)


# ---------- salto de página (Fase 6g) ----------

SALTO = '<div class="salto"></div>'


def test_el_salto_no_es_texto():
    html = f"<div>一</div>{SALTO}<div>二</div>"
    assert to_text(html) == "一\n二\n"
    assert contar_caracteres(html) == 2
    e = estadisticas(html)
    assert (e["parrafos"], e["lineas_400"]) == (2, 2)


def test_el_salto_separa_lineas_sueltas_sin_anadir_una_vacia():
    assert to_text(f"一{SALTO}二") == "一\n二\n"
    assert to_text(f"{SALTO}<div>一</div>") == "一\n"
    assert to_text(f"<div>一</div>{SALTO}") == "一\n"
    assert to_text(f"<div>一</div>{SALTO}{SALTO}<div>二</div>") == "一\n二\n"


def test_lo_que_haya_dentro_del_salto_no_cuenta():
    html = '<div>一</div><div class="salto"><br>x</div><div><br></div><div>二</div>'
    assert to_text(html) == "一\n\n二\n"   # la línea vacía es el <div><br></div> de después
    assert contar_caracteres(html) == 2


def test_un_div_con_otra_clase_si_cuenta():
    assert to_text('<div class="e-salto">一</div>') == "一\n"
