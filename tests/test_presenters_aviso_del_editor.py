"""Los avisos del editor (hoy en el título de la página; en la 6i.3, por el puente) y lo que provoca cada uno.

RF-03 (el furigana se mueve con su palabra): el aviso `furi:` es la entrada de «pon la lectura de lo que acaba de
escribir el IME», y la misma que usará el editor de la 6i.4 tras Retroceso. RNF-03: sin Qt.
"""
import pytest
from vistas_falsas import Montaje

from furiedit.presenters import Aviso, parsear_aviso


@pytest.mark.parametrize(
    ("titulo", "esperado"),
    [
        ("furi:7", Aviso("furi", 7)),
        ("f2:", Aviso("f2", None)),
        ("sel:", Aviso("sel", None)),
        ("pag:", Aviso("pag", None)),
        ("marcas:", Aviso("marcas", None)),
        ("mod:12", Aviso("mod", None)),
        ("Sin título", None),
        ("", None),
        ("furi:no-es-un-numero", None),
    ],
)
def test_aviso_del_titulo_se_reconoce_o_se_ignora(titulo, esperado):
    assert parsear_aviso(titulo) == esperado


def test_aviso_furi_pide_el_texto_pendiente_con_su_id():
    m = Montaje()
    m.principal.al_cambiar_titulo("furi:3")
    assert m.editor.argumentos("pedir_texto_pendiente") == [(3,)]


def test_aviso_f2_abre_la_edicion_de_la_lectura_fuera_de_la_senal():
    m = Montaje()
    m.principal.al_cambiar_titulo("f2:")
    assert m.editor.nombres() == []  # todavía no: se programa para después de la señal de la página
    assert [ms for ms, _f in m.programar.pendientes] == [0]
    m.programar.ejecutar()
    assert m.editor.nombres() == ["lectura_de_la_palabra"]


def test_aviso_sel_refresca_formato_recuento_y_pagina():
    m = Montaje()
    m.principal.al_cambiar_titulo("sel:")
    assert m.editor.nombres() == ["estado_formato"]  # el formato de la selección
    assert m.vista.nombres() == ["reiniciar_recuento", "poner_pagina"]  # y el recuento y la página


def test_aviso_marcas_alterna_las_marcas_de_formato():
    m = Montaje()
    m.principal.al_cambiar_titulo("marcas:")
    assert m.vista.nombres() == ["alternar_marcas"]


def test_aviso_mod_marca_el_documento_modificado_una_vez_y_reinicia_el_recuento():
    m = Montaje()
    m.principal.al_cambiar_titulo("mod:1")
    m.principal.al_cambiar_titulo("mod:2")
    assert m.estado.dirty is True
    assert m.estado.cambios == 2
    # El título solo se repinta al pasar de limpio a modificado
    assert m.vista.nombres().count("poner_titulo") == 1
    assert m.vista.nombres().count("reiniciar_recuento") == 2
    assert m.vista.argumentos("poner_titulo") == [("Sin título* - FuriEdit", "Sin guardar")]


def test_aviso_mod_reinicia_los_paneles_solo_si_hay_alguno_al_dia():
    m = Montaje()
    m.principal.al_cambiar_titulo("mod:1")
    assert "reiniciar_paneles" not in m.vista.nombres()
    m.vista.panel_navegacion_abierto = True
    m.principal.al_cambiar_titulo("mod:2")
    assert "reiniciar_paneles" in m.vista.nombres()


def test_un_titulo_que_no_es_aviso_no_hace_nada():
    m = Montaje()
    m.principal.al_cambiar_titulo("Sin título - FuriEdit")
    assert m.editor.llamadas == [] and m.vista.eventos == []
