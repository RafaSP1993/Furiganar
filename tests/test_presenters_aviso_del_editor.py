"""Los avisos del editor (desde la 6i.3, señales del puente `QWebChannel`; antes, en el título) y lo que provoca cada
uno en `MainPresenter`. La ventana conecta cada señal a su método (`ui/delegaciones._conectar_avisos`).

RF-03 (el furigana se mueve con su palabra): el aviso del IME (`furigana_pedido(N)`, antes `furi:N`) es la entrada
de «pon la lectura de lo que acaba de escribir el IME», y la misma que usará el editor de la 6i.4 tras Retroceso.
RNF-03: sin Qt.
"""
from vistas_falsas import Montaje


def test_aviso_furigana_pide_el_texto_pendiente_con_su_id():
    m = Montaje()
    m.principal.al_pedir_furigana(3)
    assert m.editor.argumentos("pedir_texto_pendiente") == [(3,)]


def test_aviso_de_lectura_abre_la_edicion_de_la_lectura_fuera_de_la_senal():
    m = Montaje()
    m.principal.al_pedir_lectura()
    assert m.editor.nombres() == []  # todavía no: se programa para después de la señal de la página
    assert [ms for ms, _f in m.programar.pendientes] == [0]
    m.programar.ejecutar()
    assert m.editor.nombres() == ["lectura_de_la_palabra"]


def test_aviso_de_seleccion_refresca_formato_recuento_y_pagina():
    m = Montaje()
    m.principal.al_mover_seleccion()
    assert m.editor.nombres() == ["estado_formato"]  # el formato de la selección
    assert m.vista.nombres() == ["reiniciar_recuento", "poner_pagina"]  # y el recuento y la página


def test_aviso_de_marcas_alterna_las_marcas_de_formato():
    m = Montaje()
    m.principal.al_pedir_marcas()
    assert m.vista.nombres() == ["alternar_marcas"]


def test_aviso_de_cambio_marca_el_documento_modificado_una_vez_y_reinicia_el_recuento():
    m = Montaje()
    m.principal.al_cambiar_documento()
    m.principal.al_cambiar_documento()
    assert m.estado.dirty is True
    assert m.estado.cambios == 2
    # El título solo se repinta al pasar de limpio a modificado
    assert m.vista.nombres().count("poner_titulo") == 1
    assert m.vista.nombres().count("reiniciar_recuento") == 2
    assert m.vista.argumentos("poner_titulo") == [("Sin título* - FuriEdit", "Sin guardar")]


def test_aviso_de_cambio_reinicia_los_paneles_solo_si_hay_alguno_al_dia():
    m = Montaje()
    m.principal.al_cambiar_documento()
    assert "reiniciar_paneles" not in m.vista.nombres()
    m.vista.panel_navegacion_abierto = True
    m.principal.al_cambiar_documento()
    assert "reiniciar_paneles" in m.vista.nombres()
