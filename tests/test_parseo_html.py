"""Parseo del HTML con lxml (Fase 2): lo que el paso de regex y HTMLParser a lxml no puede cambiar.

Casos que la comparación antes/después de la Fase 2 encontró rotos en la primera versión con lxml.
"""
import pytest

from furiedit import document, export, readings
from furiedit.html_utils import etiquetas_bien_escritas
from furiedit.readings import Segment, tiene_kanji
from furiedit.render import furiganize_html


def falso(texto):
    return [Segment(c, "x") if tiene_kanji(c) else Segment(c) for c in texto]


def test_furigana_conserva_el_salto_y_los_espacios_del_principio():
    # lxml.html.fragments_fromstring tira el texto inicial que solo tiene espacios: en pre-wrap se ve.
    assert furiganize_html("\n  <div>日</div>", falso) == "\n  <div><ruby>日<rt>x</rt></ruby></div>"


def test_furigana_no_toca_los_comentarios():
    html = "<!--StartFragment--><div>日</div><!--EndFragment-->"
    assert furiganize_html(html, falso) == (
        "<!--StartFragment--><div><ruby>日<rt>x</rt></ruby></div><!--EndFragment-->"
    )


def test_furigana_con_html_invalido_lo_devuelve_tal_cual():
    assert furiganize_html("a<b&c", falso) == "a<b&c"


@pytest.mark.parametrize("html", ["日<b", "日<a<b>x", "日</>", "<div class=\"x>日</div>", "日<!-- sin cerrar"])
def test_furigana_con_etiquetas_mal_escritas_lo_devuelve_tal_cual(html):
    # No depende de libxml2: su versión 2.11 corta «a<b&c» como <b></b> y otras dan error al escribirlo.
    assert furiganize_html(html, falso) == html


def test_etiquetas_bien_escritas_acepta_el_html_del_editor():
    validos = [
        "日本<br>語",
        "<div style=\"color: red\" title=\"a>b\">日</div>",
        "<ruby>日<rt>に</rt></ruby>",
        "a &lt; b &amp; c",
        "1 < 2",  # un «<» seguido de un espacio o una cifra es texto
        "<!--StartFragment--><p>日<p>本<!-- a<b -->",
        "<br/><BR>",
    ]
    assert all(etiquetas_bien_escritas(html) for html in validos)


def test_furigana_con_html_valido_no_se_devuelve_intacto():
    assert furiganize_html("<div title=\"a>b\">日</div>", falso) == "<div title=\"a&gt;b\"><ruby>日<rt>x</rt></ruby></div>"


def test_texto_plano_conserva_el_salto_del_principio():
    assert export.to_text("\n<div>二行目</div>") == "\n二行目\n"


def test_texto_plano_sin_comentarios():
    assert export.to_text("<!--StartFragment-->本<!-- nota -->です") == "本です\n"


def test_texto_plano_un_br_dentro_de_rt_corta_la_linea():
    # Como el HTMLParser de antes: el texto de <rt> no cuenta, pero sus <br> y sus bloques sí.
    assert export.to_text("<ruby>本<rt>ほ<br>ん</rt></ruby>だ") == "本\nだ\n"
    assert export.to_text("a<rt><div>x</div></rt>b") == "a\nb\n"


def test_abrir_conserva_las_entidades_del_texto_inicial(tmp_path):
    # El texto antes de la primera etiqueta se escapa al leerlo: «&lt;b&gt;» no puede volverse una etiqueta.
    ruta = tmp_path / "doc.html"
    document.save(str(ruta), "&lt;b&gt; y &amp;<div>二</div>")
    contenido, _ = document.load(str(ruta))
    assert contenido == "&lt;b&gt; y &amp;<div>二</div>"


def test_abrir_conserva_el_salto_del_principio(tmp_path):
    ruta = tmp_path / "doc.html"
    document.save(str(ruta), "\n<div>二</div>")
    assert document.load(str(ruta))[0] == "\n<div>二</div>"


def test_diccionario_personal_cambia_entradas_y_regex_a_la_vez():
    # Un análisis en segundo plano no puede ver la regex nueva con las entradas viejas (KeyError).
    d = readings.PersonalDictionaryService({"田中": "たなか"})
    d.actualizar({"美咲": "みさき"})
    assert d.partir("美咲と田中") == [(0, 2, "みさき"), (2, 5, None)]
    d.actualizar({})
    assert d.partir("美咲") == [(0, 2, None)]
