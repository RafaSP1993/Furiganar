"""Formato de la selección, estilos de párrafo, resaltados, colores y datos del documento (RF-22 a RF-25, RF-41).

Incluye las reglas que antes estaban dentro de los diálogos (H-30). Sin Qt.
"""
import pytest
from vistas_falsas import Montaje

from furiedit import document
from furiedit.presenters import EstadoFormato
from furiedit.presenters.estilo import (
    TAMANO_MAX_PT,
    TAMANO_MIN_PT,
    es_estilo_base,
    nuevo_id,
    puede_quitar_fila,
    texto_parrafos,
    texto_sitios,
)

# ---------- reglas de los diálogos ----------


def test_un_id_nuevo_no_choca_con_los_de_la_tabla_ni_con_los_del_texto():
    assert nuevo_id("estilo", set()) == "estilo1"
    assert nuevo_id("estilo", {"estilo1", "estilo2"}) == "estilo3"
    assert nuevo_id("resaltado", {"resaltado1", "resaltado3"}) == "resaltado2"  # el hueco, que no esté usado


def test_siempre_queda_al_menos_una_fila_de_resaltado_o_de_color():  # RF-23, criterio 4
    assert not puede_quitar_fila(1)
    assert puede_quitar_fila(2)


def test_el_estilo_normal_es_la_base_y_no_se_elimina():  # RF-24, criterio 5
    assert es_estilo_base("normal")
    assert not es_estilo_base("titulo1")


def test_textos_de_cuantos_sitios_y_parrafos():
    assert (texto_sitios(1), texto_sitios(3)) == ("1 sitio", "3 sitios")
    assert (texto_parrafos(1), texto_parrafos(2)) == ("1 párrafo", "2 párrafos")


# ---------- el formato de la selección, ya interpretado ----------


def test_estado_del_formato_con_lo_que_contesta_el_editor():
    f = EstadoFormato({"negrita": True, "tcy": 1, "espaciado": 0.1, "fuente": "Meiryo", "tamano": 10.5,
                       "estilo": "titulo1"})
    assert f.marcado("negrita") and not f.marcado("cursiva") and f.tcy
    assert f.espaciado_es(0.1) and f.espaciado_es(0.1004) and not f.espaciado_es(0.2)
    assert (f.fuente, f.tamano, f.estilo) == ("Meiryo", "10.5", "titulo1")


def test_estado_del_formato_vacio_enseña_normal_y_nada_marcado():
    f = EstadoFormato({})
    assert not f.marcado("negrita") and not f.tcy and not f.espaciado_es(0)
    assert (f.fuente, f.tamano, f.estilo) == ("", "", "normal")


def test_estado_del_formato_con_estilos_distintos_deja_el_estilo_en_blanco():
    assert EstadoFormato({"estilo": None}).estilo is None


def test_tamano_entero_se_escribe_sin_decimales():
    assert EstadoFormato({"tamano": 12.0}).tamano == "12"


def test_pedir_formato_lo_enseña_en_la_vista():
    m = Montaje(estado_formato={"negrita": True})
    m.estilo.pedir_formato()
    (formato,) = m.vista.argumentos("mostrar_formato")[0]
    assert isinstance(formato, EstadoFormato) and formato.marcado("negrita")


def test_pedir_formato_con_la_pagina_vacia_enseña_el_formato_por_defecto():
    m = Montaje(estado_formato=None)
    m.estilo.pedir_formato()
    (formato,) = m.vista.argumentos("mostrar_formato")[0]
    assert formato.estilo == "normal"


# ---------- aplicar formatos ----------


def test_un_formato_devuelve_el_foco_al_editor_y_refresca_la_barra():
    m = Montaje(alternar_formato="ok", estado_formato={})
    m.estilo.aplicar_formato("negrita")
    assert m.vista.nombres()[0] == "enfocar_editor"
    assert m.editor.argumentos("alternar_formato") == [("negrita",)]
    assert "estado_formato" in m.editor.nombres()


def test_formato_sin_seleccion_avisa():
    m = Montaje(alternar_formato="sin-seleccion", estado_formato={})
    m.estilo.aplicar_formato("negrita")
    assert "Selecciona primero el texto al que quieres dar formato" in m.vista.avisos()[0]


def test_resaltar_recuerda_el_ultimo_y_rehace_el_menu():
    m = Montaje(resaltar="ok", estado_formato={})
    m.estilo.resaltar("rojo")
    assert m.estado.resaltado_actual == "rojo"
    assert "llenar_menu_resaltados" in m.vista.nombres()
    assert m.editor.argumentos("resaltar") == [("rojo",)]


def test_quitar_el_resaltado_no_cambia_el_ultimo_elegido():
    m = Montaje(quitar_resaltado="ok", estado_formato={})
    antes = m.estado.resaltado_actual
    m.estilo.resaltar("")
    assert m.estado.resaltado_actual == antes
    assert m.editor.nombres()[0] == "quitar_resaltado"


def test_colorear_recuerda_el_ultimo_y_rehace_el_menu():
    m = Montaje(colorear="ok", estado_formato={})
    m.estilo.colorear("azul")
    assert m.estado.color_actual == "azul"
    assert "llenar_menu_colores" in m.vista.nombres()


def test_quitar_el_color_manda_la_orden_de_quitar():
    m = Montaje(quitar_color="ok", estado_formato={})
    m.estilo.colorear("")
    assert m.editor.nombres()[0] == "quitar_color"


@pytest.mark.parametrize(("em", "css"), [(0, ""), (0.1, "0.1em"), (0.05, "0.05em"), (1, "1em")])
def test_espaciado_se_manda_como_valor_css_y_cero_lo_quita(em, css):
    m = Montaje(poner_espaciado="ok", estado_formato={})
    m.estilo.poner_espaciado(em)
    assert m.editor.argumentos("poner_espaciado") == [(css,)]


def test_fuente_vacia_no_hace_nada():
    m = Montaje()
    m.estilo.poner_fuente("")
    assert m.editor.llamadas == [] and m.vista.eventos == []


def test_fuente_se_manda_al_editor():
    m = Montaje(poner_fuente="ok", estado_formato={})
    m.estilo.poner_fuente("Yu Mincho")
    assert m.editor.argumentos("poner_fuente") == [("Yu Mincho",)]


@pytest.mark.parametrize(
    ("escrito", "puntos"),
    [("12", 12), (" 12 ", 12), ("1", TAMANO_MIN_PT), ("500", TAMANO_MAX_PT), ("6", 6), ("200", 200)],
)
def test_tamano_se_ajusta_a_los_limites(escrito, puntos):
    m = Montaje(poner_tamano="ok", estado_formato={})
    m.estilo.poner_tamano(escrito)
    assert m.editor.argumentos("poner_tamano") == [(puntos,)]


@pytest.mark.parametrize("escrito", ["", "abc", "10,5", "-3", "1e3"])
def test_tamano_que_no_es_un_numero_entero_se_ignora(escrito):
    m = Montaje()
    m.estilo.poner_tamano(escrito)
    assert m.editor.llamadas == []


def test_estilo_de_parrafo_sin_seleccion_avisa():
    m = Montaje(aplicar_estilo="sin-seleccion", estado_formato={})
    m.estilo.aplicar_estilo("titulo1")
    assert "Coloca el cursor en el párrafo" in m.vista.avisos()[0]


# ---------- escritura en japonés ----------


def test_convertir_caracteres_manda_los_trozos_convertidos_y_avisa_de_los_ruby_saltados():
    m = Montaje(textos_para_convertir={"textos": ["ＡＢＣ", "１２３"], "rubies": 2}, aplicar_conversion="ok",
                estado_formato={})
    m.estilo.convertir_caracteres("medio")
    (nuevos,) = m.editor.argumentos("aplicar_conversion")[0]
    assert nuevos == ["ABC", "123"]
    assert "Se han saltado 2 palabras con furigana" in m.vista.avisos()[0]


def test_convertir_caracteres_sin_seleccion_avisa():
    m = Montaje(textos_para_convertir=None)
    m.estilo.convertir_caracteres("medio")
    assert "Selecciona primero el texto que quieres convertir" in m.vista.avisos()[0]


def test_convertir_si_el_texto_cambio_o_no_habia_nada_lo_dice():
    m = Montaje(textos_para_convertir={"textos": ["a"], "rubies": 0}, aplicar_conversion="cambiado",
                estado_formato={})
    m.estilo.convertir_caracteres("medio")
    assert "ha cambiado mientras se convertía" in m.vista.avisos()[0]
    n = Montaje(textos_para_convertir={"textos": ["a"], "rubies": 0}, aplicar_conversion="sin-cambio",
                estado_formato={})
    n.estilo.convertir_caracteres("medio")
    assert "No había nada que convertir" in n.vista.avisos()[0]


@pytest.mark.parametrize(
    ("resultado", "fragmento"),
    [("no-cifras", "de 2 a 4 cifras (por ejemplo, 12)"), ("sin-seleccion", "Selecciona primero las cifras")],
)
def test_cifras_en_horizontal_explica_por_que_no_se_pudo(resultado, fragmento):
    m = Montaje(cifras_en_horizontal=resultado, estado_formato={})
    m.estilo.cifras_en_horizontal()
    assert fragmento in m.vista.avisos()[0]


def test_cifras_en_horizontal_en_texto_horizontal_avisa_de_que_se_veran_en_el_vertical():
    # En horizontal no se nota nada (RF-27): se explica para que no parezca que no ha pasado nada.
    m = Montaje(cifras_en_horizontal="ok", estado_formato={})
    m.estilo.cifras_en_horizontal()
    assert "las cifras se verán en horizontal con el texto vertical" in m.vista.avisos()[0]


def test_cifras_en_horizontal_en_texto_vertical_no_hace_falta_avisar():
    m = Montaje(cifras_en_horizontal="ok", estado_formato={})
    m.vista.vertical = True
    m.estilo.cifras_en_horizontal()
    assert m.vista.avisos() == []


def test_insertar_un_simbolo_o_una_pareja():
    m = Montaje()
    m.estilo.insertar_simbolo("「", "」")
    m.estilo.insertar_simbolo("→")
    assert m.editor.argumentos("insertar_simbolo") == [("「", "」"), ("→", "")]


def test_salto_de_pagina_sin_cursor_avisa():
    m = Montaje(insertar_salto="sin-cursor")
    m.estilo.insertar_salto_de_pagina()
    assert "Coloca el cursor donde quieres que acabe la página" in m.vista.avisos()[0]


# ---------- datos del documento: tablas, tamaño del furigana, numeración ----------


def test_cambiar_una_tabla_actualiza_los_datos_marca_modificado_y_rehace_la_barra():
    m = Montaje(estado_formato={})
    filas = [dict(r) for r in m.estado.datos["resaltados"]]
    filas[0]["nombre"] = "Otro nombre"
    m.estilo.cambiar_tabla("resaltados", filas)
    assert m.estado.datos["resaltados"][0]["nombre"] == "Otro nombre"
    assert m.estado.dirty is True
    assert "aplicar_css_datos" in m.editor.nombres() and "refrescar_datos" in m.vista.nombres()
    assert "olvidar_datos" not in m.editor.nombres()  # no se quitó ninguna fila


def test_quitar_una_fila_se_la_quita_tambien_al_texto():
    m = Montaje(estado_formato={})
    filas = [dict(r) for r in m.estado.datos["resaltados"]]
    quitada = filas.pop()["id"]
    m.estilo.cambiar_tabla("resaltados", filas)
    assert m.editor.argumentos("olvidar_datos") == [([quitada], [], [])]


def test_quitar_un_estilo_se_manda_en_la_lista_de_estilos():
    m = Montaje(estado_formato={})
    estilos = [dict(e) for e in document.estilos(m.estado.datos)]
    quitado = next(e for e in estilos if e["id"] != "normal")["id"]
    estilos = [e for e in estilos if e["id"] != quitado]
    m.estilo.cambiar_tabla("estilos", estilos)
    assert m.editor.argumentos("olvidar_datos") == [([], [], [quitado])]


def test_aplicar_datos_manda_el_css_y_la_numeracion_al_editor():
    m = Montaje()
    m.estilo.aplicar_datos()
    assert m.editor.nombres() == ["aplicar_css_datos", "configurar_numeracion"]
    assert m.editor.argumentos("aplicar_css_datos")[0] == (document.css_de_datos(m.estado.datos),)
    assert m.vista.nombres() == ["refrescar_datos"]


def test_tamano_del_furigana_cambia_los_datos_y_avisa():
    m = Montaje()
    m.estilo.poner_tamano_furigana(60)
    assert m.estado.datos["furigana"] == 60 and m.estado.dirty
    assert m.vista.avisos()[-1] == "Furigana al 60 % de la letra."


def test_tamano_del_furigana_igual_al_actual_no_hace_nada():
    m = Montaje()
    m.estilo.poner_tamano_furigana(m.estado.datos["furigana"])
    assert not m.estado.dirty and m.vista.eventos == []


def test_numeracion_cancelada_o_sin_cambios_no_marca_el_documento():
    m = Montaje()
    m.vista.numeracion = None
    m.estilo.editar_numeracion()
    m.vista.numeracion = dict(m.estado.datos["numeracion"])
    m.estilo.editar_numeracion()
    assert not m.estado.dirty


def test_numeracion_activada_explica_donde_se_ve():
    m = Montaje()
    nueva = dict(m.estado.datos["numeracion"], activa=True)
    m.vista.numeracion = nueva
    m.estilo.editar_numeracion()
    assert m.estado.dirty
    assert "los números se ven en modo página (Ctrl+Alt+P) y en el PDF" in m.vista.avisos()[-1]
    m.vista.pagina_marcada = True
    m.vista.numeracion = dict(nueva, inicio=2)
    m.estilo.editar_numeracion()
    assert m.vista.avisos()[-1] == "Páginas numeradas."


def test_numeracion_desactivada_avisa():
    m = Montaje()
    m.estado.datos["numeracion"] = dict(m.estado.datos["numeracion"], activa=True)
    m.vista.numeracion = dict(m.estado.datos["numeracion"], activa=False)
    m.estilo.editar_numeracion()
    assert m.vista.avisos()[-1] == "Páginas sin numerar."


# ---------- diálogos de estilos, resaltados y colores ----------


def test_los_dialogos_reciben_los_datos_y_los_usos_que_da_el_editor():
    m = Montaje(estado_y_usos={"estado": {"negrita": True}, "usos": {"estilos": {"normal": 3}}}, usos_datos={
        "resaltados": {"amarillo": 2}, "colores": {"rojo": 1}})
    m.estilo.editar_estilos()
    m.estilo.editar_resaltados()
    m.estilo.editar_colores()
    estilos, estado, usos = m.vista.dialogos[0][1]
    assert estado == {"negrita": True} and usos == {"normal": 3}
    assert m.vista.dialogos[1] == ("resaltados", (m.estado.datos["resaltados"], {"amarillo": 2}))
    assert m.vista.dialogos[2][1][1] == {"rojo": 1}


def test_un_dialogo_cancelado_no_cambia_los_datos():
    m = Montaje(estado_y_usos={}, usos_datos={})
    m.estilo.editar_estilos()
    m.estilo.editar_resaltados()
    m.estilo.editar_colores()
    assert not m.estado.dirty and "aplicar_css_datos" not in m.editor.nombres()


def test_aceptar_el_dialogo_de_estilos_cambia_la_tabla():
    m = Montaje(estado_y_usos={"estado": {}, "usos": {}}, estado_formato={})
    estilos = [dict(e) for e in document.estilos(m.estado.datos)]
    estilos[0]["nombre"] = "Cambiado"
    m.vista.estilos = estilos
    m.estilo.editar_estilos()
    assert document.estilos(m.estado.datos)[0]["nombre"] == "Cambiado" and m.estado.dirty


# ---------- actualizar el estilo desde la selección ----------


@pytest.mark.parametrize(
    ("info", "aviso"),
    [
        (None, "Selecciona el texto con el formato que quieres para su estilo"),
        ({"estilo": None, "cambios": {"negrita": True}}, "estilos distintos"),
        ({"estilo": "normal", "cambios": {}}, "formato distinto del de su estilo"),
    ],
)
def test_actualizar_el_estilo_explica_por_que_no_se_pudo(info, aviso):
    m = Montaje(formato_para_estilo=info)
    m.estilo.actualizar_estilo_desde_seleccion()
    assert aviso in m.vista.avisos()[0]
    assert not m.estado.dirty


def test_actualizar_el_estilo_pasa_lo_distinto_de_la_seleccion_al_estilo():
    m = Montaje(formato_para_estilo={"estilo": "normal", "cambios": {"negrita": True}}, estado_formato={})
    m.estilo.actualizar_estilo_desde_seleccion()
    normal = next(e for e in document.estilos(m.estado.datos) if e["id"] == "normal")
    assert normal["negrita"] is True and m.estado.dirty
    assert m.vista.avisos()[-1] == f"Estilo «{normal['nombre']}» actualizado."
