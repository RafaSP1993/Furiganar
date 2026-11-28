"""Vista (vertical, modo página, zoom, marcas) y página (RF-40 a RF-42): las decisiones, sin Qt."""
import pytest
from vistas_falsas import Montaje

from furiedit.presenters import ZOOM_MAX, ZOOM_MIN, ZOOM_PASO


def test_vertical_se_manda_al_editor_se_recuerda_y_desactiva_el_modo_pagina():
    m = Montaje()
    m.vista.vertical = True
    m.principal.aplicar_vista()
    assert m.editor.argumentos("aplicar_vertical") == [(True,)]
    assert m.ajustes.valores["vista/vertical"] is True
    assert m.vista.argumentos("permitir_modo_pagina") == [(False,)]


def test_vertical_con_modo_pagina_marcado_avisa_de_que_se_ve_continuo():
    m = Montaje()
    m.vista.vertical, m.vista.pagina_marcada = True, True
    m.principal.aplicar_vista()
    assert any("solo está en horizontal" in a for a in m.vista.avisos())


def test_vertical_antes_de_cargar_el_editor_no_avisa():
    m = Montaje()
    m.vista.vertical, m.vista.pagina_marcada, m.vista.cargado = True, True, False
    m.principal.aplicar_vista()
    assert m.vista.avisos() == []


def test_en_horizontal_y_sin_modo_pagina_el_zoom_lo_hace_qt():
    m = Montaje()
    m.principal.cambiar_zoom(+1)
    assert m.principal.zoom == pytest.approx(1 + ZOOM_PASO)
    assert m.vista.argumentos("poner_zoom_qt")[-1] == (pytest.approx(1.1),)
    assert m.editor.argumentos("poner_zoom_vista")[-1] == (1,)
    assert m.ajustes.valores["vista/zoom"] == pytest.approx(1.1)
    assert m.vista.avisos()[-1] == "Zoom: 110 %"


def test_en_modo_pagina_el_zoom_lo_hace_el_editor_y_qt_se_queda_en_uno():
    m = Montaje()
    m.vista.pagina_marcada = True
    m.principal.cambiar_zoom(+1)
    assert m.vista.argumentos("poner_zoom_qt")[-1] == (1.0,)
    assert m.editor.argumentos("poner_zoom_vista")[-1] == (pytest.approx(1.1),)


def test_el_zoom_tiene_limites_y_cero_vuelve_al_cien_por_cien():
    m = Montaje()
    for _ in range(100):
        m.principal.cambiar_zoom(+1)
    assert m.principal.zoom == ZOOM_MAX
    for _ in range(100):
        m.principal.cambiar_zoom(-1)
    assert m.principal.zoom == ZOOM_MIN
    m.principal.cambiar_zoom(0)
    assert m.principal.zoom == 1.0
    assert m.vista.avisos()[-1] == "Zoom: 100 %"


def test_el_zoom_inicial_llega_del_ajuste_guardado():
    from furiedit.presenters import MainPresenter

    m = Montaje()
    p = MainPresenter(m.editor, m.vista, m.estado, m.ajustes, m.trabajos, m.diccionario, m.programar, zoom=1.5)
    p.aplicar_zoom()
    assert m.vista.argumentos("poner_zoom_qt") == [(1.5,)]


def test_modo_pagina_se_manda_al_editor_y_se_recuerda():
    m = Montaje()
    m.vista.pagina_marcada = True
    m.principal.aplicar_pagina()
    assert m.editor.argumentos("modo_pagina") == [(True,)]
    assert m.ajustes.valores["vista/pagina"] is True


def test_marcas_de_formato_se_mandan_y_se_recuerdan():
    m = Montaje()
    m.principal.aplicar_marcas(True)
    assert m.editor.argumentos("mostrar_marcas") == [(True,)]
    assert m.ajustes.valores["vista/marcas"] is True


def test_pagina_x_de_y_se_oculta_fuera_del_modo_pagina_sin_preguntar_al_editor():
    m = Montaje()
    m.principal.actualizar_pagina()
    assert m.vista.argumentos("poner_pagina") == [(None,)]
    assert m.editor.nombres() == []


def test_pagina_x_de_y_se_pide_al_editor_en_modo_pagina():
    m = Montaje(info_paginas={"activo": True, "paginas": 5, "actual": 2})
    m.vista.pagina_marcada = True
    m.principal.actualizar_pagina()
    assert m.vista.argumentos("poner_pagina") == [("Página 2 de 5",)]


def test_ir_a_pagina_en_vertical_avisa_y_no_hace_nada_mas():
    m = Montaje()
    m.vista.vertical = True
    m.principal.ir_a_pagina()
    assert "Ctrl+Alt+V" in m.vista.avisos()[0]
    assert m.editor.llamadas == []


def test_ir_a_pagina_activa_el_modo_pagina_pregunta_y_manda_al_editor():
    m = Montaje(info_paginas={"activo": True, "paginas": 9, "actual": 2}, ir_a_pagina=True)
    m.vista.hoja = 4
    m.principal.ir_a_pagina()
    assert "activar_modo_pagina" in m.vista.nombres()
    assert m.vista.argumentos("pedir_pagina") == [(9, 2)]
    assert m.editor.argumentos("ir_a_pagina") == [(4,)]


def test_ir_a_pagina_cancelado_no_mueve_el_cursor():
    m = Montaje(info_paginas={"activo": True, "paginas": 9, "actual": 2})
    m.vista.hoja = None
    m.principal.ir_a_pagina()
    assert "ir_a_pagina" not in m.editor.nombres()


def test_ir_a_pagina_sin_hojas_no_pregunta():
    m = Montaje(info_paginas={"activo": True, "paginas": 0})
    m.principal.ir_a_pagina()
    assert "pedir_pagina" not in m.vista.nombres()


def test_ir_a_pagina_con_el_ime_en_marcha_pide_terminar_la_palabra():
    m = Montaje(info_paginas={"activo": True, "paginas": 3, "actual": 1}, ir_a_pagina=False)
    m.vista.hoja = 2
    m.principal.ir_a_pagina()
    assert "IME" in m.vista.avisos()[0]


def test_al_cargar_el_editor_se_le_dan_las_tablas_de_busqueda_y_la_pagina_fija():
    m = Montaje()
    m.principal.preparar_editor()
    assert m.editor.nombres() == ["tablas_busqueda", "configurar_pagina"]
