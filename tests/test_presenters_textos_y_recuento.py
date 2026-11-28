"""Título, «Guardado», recuento y estadísticas: los textos que antes armaba MainWindow (RF-21, RF-42; sin Qt)."""
from pathlib import Path

import pytest
from vistas_falsas import Montaje

from furiedit.presenters.textos import (
    cifra,
    tabla_estadisticas,
    texto_guardado,
    texto_pagina,
    texto_recuento,
    titulo_ventana,
)


@pytest.mark.parametrize(
    ("n", "texto"), [(0, "0"), (999, "999"), (1234, "1.234"), (1234567, "1.234.567")]
)
def test_las_cifras_se_escriben_con_punto_de_millar(n, texto):
    assert cifra(n) == texto


@pytest.mark.parametrize(
    ("path", "dirty", "titulo", "guardado"),
    [
        (None, False, "Sin título - FuriEdit", ""),
        (None, True, "Sin título* - FuriEdit", "Sin guardar"),
        (Path("a/novela.html"), False, "novela.html - FuriEdit", "Guardado"),
        (Path("a/novela.html"), True, "novela.html* - FuriEdit", "Sin guardar"),
    ],
)
def test_titulo_y_estado_de_guardado(path, dirty, titulo, guardado):
    assert titulo_ventana(path, dirty) == titulo
    assert texto_guardado(path, dirty) == guardado


@pytest.mark.parametrize(
    ("n", "seleccion", "texto"),
    [
        (1, None, "1 carácter"),
        (418, None, "418 caracteres"),
        (1418, 12, "12 de 1.418 caracteres"),  # como Word
        (1, 1, "1 de 1 carácter"),
    ],
)
def test_recuento_de_caracteres_con_y_sin_seleccion(n, seleccion, texto):
    assert texto_recuento(n, seleccion) == texto


def test_pagina_x_de_y_solo_en_modo_pagina_y_con_hojas():
    assert texto_pagina({"activo": True, "paginas": 12, "actual": 3}) == "Página 3 de 12"
    assert texto_pagina({"activo": True, "paginas": 1500}) == "Página 1 de 1.500"
    assert texto_pagina({"activo": False, "paginas": 12}) is None
    assert texto_pagina({"activo": True, "paginas": 0}) is None
    assert texto_pagina(None) is None


def test_la_tabla_de_estadisticas_tiene_columna_de_seleccion_solo_si_hay_seleccion():
    doc = {"caracteres": 1500, "caracteres_con_espacios": 1600, "parrafos": 4, "paginas_400": 4,
           "lineas_400": 75, "paginas_a4": 3}
    sel = {"caracteres": 12, "caracteres_con_espacios": 13, "parrafos": 1, "paginas_400": 1, "lineas_400": 1}
    sola = tabla_estadisticas(doc, None)
    con = tabla_estadisticas(doc, sel)
    assert "Selección" not in sola and "Selección" in con
    assert "1.500" in sola and "4 (75 líneas)" in sola
    assert "— (activa el modo página)" not in sola  # hay hojas A4 en el documento


def test_las_hojas_a4_sin_modo_pagina_piden_activarlo():
    doc = {"caracteres": 1, "caracteres_con_espacios": 1, "parrafos": 1, "paginas_400": 1, "lineas_400": 1,
           "paginas_a4": None}
    assert "— (activa el modo página)" in tabla_estadisticas(doc, None)


def test_contar_pide_el_contenido_y_pone_el_recuento_con_la_seleccion():
    m = Montaje(datos_estadisticas={"documento": "<div>日本語です</div>", "seleccion": "日本"})
    m.principal.contar()
    assert m.estado.caracteres == 5
    assert m.vista.argumentos("poner_recuento") == [("2 de 5 caracteres",)]


def test_contar_sin_seleccion_enseña_solo_el_total():
    m = Montaje(datos_estadisticas={"documento": "<div>日</div>", "seleccion": ""})
    m.principal.contar()
    assert m.vista.argumentos("poner_recuento") == [("1 carácter",)]


def test_contar_con_la_pagina_vacia_no_falla():
    m = Montaje(datos_estadisticas=None)
    m.principal.contar()
    assert m.vista.argumentos("poner_recuento") == [("0 caracteres",)]


def test_estadisticas_junta_las_hojas_a4_del_editor():
    m = Montaje(datos_estadisticas_con_paginas={
        "documento": "<div>日本語</div>", "seleccion": "", "paginas": {"activo": True, "paginas": 2}})
    m.principal.mostrar_estadisticas()
    (tabla,) = m.vista.argumentos("mostrar_estadisticas")[0]
    assert "Páginas A4" in tabla and "<td style='padding:2px 0 2px 18px' align='right'>2</td>" in tabla
