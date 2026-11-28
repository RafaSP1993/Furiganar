"""Análisis gramatical y esquema de navegación (RF-37, RF-38): el turno, los reintentos y los paneles, sin Qt."""
from vistas_falsas import Montaje

from furiedit.presenters import LIMITE_PANELES

DATOS = {"texto": "日本語", "cortes": [3], "version": 7}


def test_al_cargar_el_editor_se_le_dan_los_colores_el_modo_y_las_categorias():
    m = Montaje(analisis_disponible=True)
    m.analisis.preparar()
    assert m.editor.argumentos("aplicar_css_analisis") == [("/* css */",)]
    assert m.editor.argumentos("modo_analisis") == [("fondo",)]
    assert m.editor.argumentos("mostrar_categorias") == [(["a", "b"],)]
    assert "desactivar_analisis" not in m.vista.nombres()


def test_si_el_motor_web_no_admite_css_highlights_se_desactiva_el_analisis():
    m = Montaje(analisis_disponible=False)
    m.analisis.preparar()
    assert "CSS.highlights" in m.vista.argumentos("desactivar_analisis")[0][0]


def test_analizar_pide_el_texto_solo_con_el_editor_cargado_y_el_panel_habilitado():
    for cargado, habilitado in [(False, True), (True, False)]:
        m = Montaje()
        m.vista.cargado, m.vista.analisis_on = cargado, habilitado
        m.analisis.analizar()
        assert m.editor.llamadas == []
    m = Montaje()
    m.analisis.analizar()
    assert m.editor.nombres() == ["datos_analisis"]


def test_analizar_va_en_segundo_plano_y_pinta_con_la_version_del_pedido():
    m = Montaje(datos_analisis=DATOS, pintar_analisis=True)
    m.analisis.analizar()
    assert list(m.trabajos.lanzados) == ["analisis"]
    assert m.editor.argumentos("pintar_analisis") == []  # todavía no: el trabajo no ha terminado
    m.trabajos.terminar("analisis")
    assert m.editor.argumentos("pintar_analisis") == [(7, [(0, 3, "sustantivo")])]
    assert m.analisis.recuento_analisis == {"sustantivo": 1}
    assert m.vista.argumentos("poner_recuento_analisis") == [({"sustantivo": 1},)]


def test_analizar_sin_texto_no_lanza_nada():
    m = Montaje(datos_analisis=None)
    m.analisis.analizar()
    assert m.trabajos.lanzados == {}


def test_si_se_escribio_mientras_se_analizaba_se_vuelve_a_pedir_hasta_tres_veces():
    m = Montaje(datos_analisis=DATOS, pintar_analisis=False)
    for _ in range(3):
        m.analisis.analizar()
        m.trabajos.terminar("analisis")
        assert [ms for ms, _f in m.programar.pendientes] == [200]
        m.programar.ejecutar()  # vuelve a analizar
        m.trabajos.lanzados.clear()
    m.analisis.analizar()
    m.trabajos.terminar("analisis")
    assert m.programar.pendientes == []  # a la cuarta se rinde: no se queda en un bucle
    assert m.analisis.recuento_analisis is None


def test_un_analisis_que_se_pinta_pone_a_cero_los_reintentos():
    m = Montaje(datos_analisis=DATOS, pintar_analisis=False)
    m.analisis.analizar()
    m.trabajos.terminar("analisis")
    m.editor.respuestas["pintar_analisis"] = True
    m.analisis.analizar()
    m.trabajos.terminar("analisis")
    assert m.analisis._reintentos == 0


def test_un_fallo_del_analisis_se_enseña_con_su_titulo():
    m = Montaje(datos_analisis=DATOS)
    m.analisis._analizar_documento = lambda *_a: (_ for _ in ()).throw(RuntimeError("sin MeCab"))
    m.analisis.analizar()
    m.trabajos.terminar("analisis")
    titulo, error = m.vista.argumentos("mostrar_error")[0]
    assert titulo == "No se pudo analizar el texto" and "sin MeCab" in str(error)


def test_borrar_descarta_el_analisis_en_marcha_y_limpia_el_editor_y_el_panel():
    m = Montaje(datos_analisis=DATOS)
    m.analisis.analizar()
    m.analisis.recuento_analisis = {"x": 1}
    m.analisis.borrar()
    assert m.trabajos.descartados == ["analisis"] and m.trabajos.lanzados == {}
    assert m.editor.nombres()[-1] == "borrar_analisis"
    assert m.analisis.recuento_analisis is None
    assert m.vista.argumentos("poner_recuento_analisis") == [(None,)]


def test_categorias_modo_y_terminaciones_se_mandan_y_se_recuerdan():
    m = Montaje()
    m.analisis.categorias_cambiadas(["verbo"])
    m.analisis.modo_cambiado("subrayado")
    m.analisis.terminaciones_cambiadas(False)
    assert m.editor.argumentos("mostrar_categorias") == [(["verbo"],)]
    assert m.editor.argumentos("modo_analisis") == [("subrayado",)]
    assert m.ajustes.valores == {"analisis/visibles": ["verbo"], "analisis/modo": "subrayado",
                                 "analisis/terminaciones": False}


def test_cambiar_las_terminaciones_rehace_el_analisis_solo_si_lo_habia():
    m = Montaje()
    m.analisis.terminaciones_cambiadas(True)
    assert m.editor.nombres() == []
    m.analisis.recuento_analisis = {"x": 1}
    m.analisis.terminaciones_cambiadas(True)
    assert m.editor.nombres() == ["datos_analisis"]


def test_abrir_el_panel_de_analisis_analiza_solo_si_no_hay_analisis():
    m = Montaje()
    m.analisis.al_abrir_panel_analisis(False)
    assert m.editor.nombres() == []
    m.analisis.al_abrir_panel_analisis(True)
    assert m.editor.nombres() == ["datos_analisis"]
    m.analisis.recuento_analisis = {"x": 1}
    m.analisis.al_abrir_panel_analisis(True)
    assert m.editor.nombres() == ["datos_analisis"]


# ---------- esquema ----------


def test_el_esquema_se_pide_con_el_editor_cargado_y_se_pasa_al_panel():
    m = Montaje(esquema=[{"nivel": 1, "texto": "Capítulo 1", "linea": 0}])
    m.vista.cargado = False
    m.analisis.actualizar_esquema()
    assert m.editor.llamadas == []
    m.vista.cargado = True
    m.analisis.actualizar_esquema()
    assert m.vista.argumentos("poner_esquema") == [([{"nivel": 1, "texto": "Capítulo 1", "linea": 0}],)]


def test_un_esquema_vacio_llega_como_lista_vacia():
    m = Montaje(esquema=None)
    m.analisis.actualizar_esquema()
    assert m.vista.argumentos("poner_esquema") == [([],)]


def test_abrir_el_panel_de_navegacion_pide_el_esquema():
    m = Montaje(esquema=[])
    m.analisis.al_abrir_panel_navegacion(False)
    assert m.editor.nombres() == []
    m.analisis.al_abrir_panel_navegacion(True)
    assert m.editor.nombres() == ["esquema"]


def test_ir_a_un_titulo_que_ya_no_esta_avisa_y_rehace_el_esquema():
    m = Montaje(ir_a_titulo=False, esquema=[])
    m.analisis.ir_a_titulo(3, "Capítulo 2")
    assert m.editor.argumentos("ir_a_titulo") == [(3, "Capítulo 2")]
    assert m.vista.nombres()[0] == "enfocar_editor"
    assert m.vista.avisos() == ["Ese título ya no está en el documento."]
    assert "esquema" in m.editor.nombres()


def test_ir_a_un_titulo_que_esta_no_avisa():
    m = Montaje(ir_a_titulo=True)
    m.analisis.ir_a_titulo(3, "Capítulo 2")
    assert m.vista.avisos() == []


# ---------- los dos paneles al escribir ----------


def test_paneles_al_dia_solo_con_algun_panel_abierto_que_se_rehaga_solo():
    m = Montaje()
    assert not m.analisis.paneles_al_dia()
    m.vista.panel_analisis_abierto = True  # abierto, pero sin análisis hecho: no se rehace
    assert not m.analisis.paneles_al_dia()
    m.analisis.recuento_analisis = {"x": 1}
    assert m.analisis.paneles_al_dia()
    m.analisis.recuento_analisis = None
    m.vista.panel_navegacion_abierto = True
    assert m.analisis.paneles_al_dia()


def test_actualizar_paneles_rehace_el_esquema_y_el_analisis_si_estan_al_dia():
    m = Montaje(esquema=[])
    m.vista.panel_navegacion_abierto = m.vista.panel_analisis_abierto = True
    m.analisis.recuento_analisis = {"x": 1}
    m.analisis.actualizar_paneles()
    assert m.editor.nombres() == ["esquema", "datos_analisis"]


def test_por_encima_del_limite_los_paneles_no_se_rehacen_solos():
    m = Montaje()
    m.vista.panel_navegacion_abierto = m.vista.panel_analisis_abierto = True
    m.analisis.recuento_analisis = {"x": 1}
    m.estado.caracteres = LIMITE_PANELES + 1
    m.analisis.actualizar_paneles()
    assert m.editor.llamadas == []
    m.estado.caracteres = LIMITE_PANELES
    m.analisis.actualizar_paneles()
    assert m.editor.llamadas != []
