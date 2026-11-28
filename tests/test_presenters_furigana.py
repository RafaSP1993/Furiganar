"""Añadir furigana, furigana al escribir, editar la lectura, quitarla y el diccionario personal (RF-01 a RF-03, RF-13).

Los presentadores hablan con el editor por selección o por palabra (nunca por nodos ni por HTML interno: la 6i.4
cambiará el ruby por una marca de ProseMirror). Sin Qt.
"""
from vistas_falsas import Montaje

from furiedit.presenters import LIMITE_ESPERA

# ---------- Añadir furigana (en segundo plano) ----------


def _pedido(html="<div>日</div>", version=4):
    return {"html": html, "version": version}


def test_anadir_furigana_pide_la_seleccion_al_editor():
    m = Montaje()
    m.principal.anadir_furigana()
    assert m.editor.nombres() == ["pedir_seleccion_para_furigana"]


def test_anadir_furigana_sin_seleccion_no_lanza_nada():
    m = Montaje(pedir_seleccion_para_furigana={"html": "", "version": 1})
    m.principal.anadir_furigana()
    assert m.trabajos.lanzados == {}


def test_anadir_furigana_lo_hace_en_segundo_plano_y_se_lo_devuelve_al_editor_con_su_version():
    m = Montaje(pedir_seleccion_para_furigana=_pedido(), terminar_pedido_furigana=True)
    m.principal.anadir_furigana()
    assert list(m.trabajos.lanzados) == ["furigana"]
    m.trabajos.terminar("furigana")
    assert m.editor.argumentos("terminar_pedido_furigana") == [(4, "<div><ruby>日<rt>ひ</rt></ruby></div>")]
    assert m.vista.avisos() == []


def test_anadir_furigana_sin_cambios_manda_none_para_no_marcar_el_documento():
    m = Montaje(pedir_seleccion_para_furigana=_pedido("<div>abc</div>"), terminar_pedido_furigana=True)
    m.principal.anadir_furigana()
    m.trabajos.terminar("furigana")
    assert m.editor.argumentos("terminar_pedido_furigana") == [(4, None)]
    assert m.vista.avisos() == []  # no es un fallo: no había nada que cambiar


def test_anadir_furigana_si_el_texto_cambio_mientras_tanto_avisa():
    m = Montaje(pedir_seleccion_para_furigana=_pedido(), terminar_pedido_furigana=False)
    m.principal.anadir_furigana()
    m.trabajos.terminar("furigana")
    assert "vuelve a pulsar Añadir furigana" in m.vista.avisos()[0]


def test_anadir_furigana_muestra_la_espera_solo_en_textos_largos():
    corto = Montaje(pedir_seleccion_para_furigana=_pedido("<div>日</div>"), terminar_pedido_furigana=True)
    corto.principal.anadir_furigana()
    assert "empezar_espera" not in corto.vista.nombres()
    corto.trabajos.terminar("furigana")
    assert corto.vista.argumentos("terminar_espera") == [(False,)]

    largo = Montaje(pedir_seleccion_para_furigana=_pedido("日" * (LIMITE_ESPERA + 1)), terminar_pedido_furigana=True)
    largo.principal.anadir_furigana()
    assert largo.vista.argumentos("empezar_espera") == [("Añadiendo furigana…",)]
    largo.trabajos.terminar("furigana")
    assert largo.vista.argumentos("terminar_espera") == [(True,)]


def test_anadir_furigana_que_falla_quita_la_espera_y_enseña_el_error():
    m = Montaje(pedir_seleccion_para_furigana=_pedido("日" * (LIMITE_ESPERA + 1)))

    def roto(_html):
        raise RuntimeError("falta el diccionario")

    m.principal._furiganizar = roto
    m.principal.anadir_furigana()
    m.trabajos.terminar("furigana")
    assert m.vista.argumentos("terminar_espera") == [(True,)]
    titulo, error = m.vista.argumentos("mostrar_error")[0]
    assert titulo == "No se pudo añadir el furigana" and "falta el diccionario" in str(error)


def test_abrir_otro_documento_descarta_el_furigana_en_marcha_y_quita_la_espera():
    m = Montaje(pedir_seleccion_para_furigana=_pedido())
    m.principal.anadir_furigana()
    m.principal.descartar_furigana()
    assert m.trabajos.descartados == ["furigana"]
    assert m.vista.argumentos("terminar_espera") == [(True,)]


def test_descartar_sin_furigana_en_marcha_no_toca_el_cursor():
    m = Montaje()
    m.principal.descartar_furigana()
    assert "terminar_espera" not in m.vista.nombres()


# ---------- Furigana al escribir con el IME ----------


def test_el_ime_confirma_un_texto_y_se_le_pone_la_lectura_tecleada():
    m = Montaje(pedir_texto_pendiente={"texto": "日本", "kana": "にほん"})
    m.principal.al_pedir_furigana(9)
    assert m.editor.argumentos("poner_furigana_pendiente") == [(9, "<ruby>日本<rt>にほん</rt></ruby>")]


def test_el_ime_sin_texto_pendiente_no_hace_nada():
    m = Montaje(pedir_texto_pendiente=None)
    m.principal.al_pedir_furigana(9)
    assert "poner_furigana_pendiente" not in m.editor.nombres()


def test_el_ime_sin_lectura_que_dar_no_toca_el_texto():
    m = Montaje(pedir_texto_pendiente={"texto": "abc", "kana": ""})
    m.principal.al_pedir_furigana(9)
    assert "poner_furigana_pendiente" not in m.editor.nombres()


def test_activar_el_furigana_al_escribir_se_manda_y_se_recuerda():
    m = Montaje()
    m.principal.aplicar_furigana_al_escribir(True)
    assert m.editor.argumentos("activar_furigana_al_escribir") == [(True,)]
    assert m.ajustes.valores["furigana/auto"] is True


# ---------- F2: editar la lectura de la palabra junto al cursor ----------


def test_f2_sin_palabra_con_furigana_avisa():
    m = Montaje(lectura_de_la_palabra=None)
    m.principal.editar_lectura()
    assert "junto a una palabra con furigana" in m.vista.avisos()[0]


def test_f2_ofrece_las_lecturas_conocidas_y_pone_la_elegida_en_la_palabra():
    m = Montaje(lectura_de_la_palabra={"base": "辛", "lectura": "から"})
    m.vista.lectura = ("つら", False)
    m.principal.editar_lectura()
    assert m.vista.dialogos == [("lectura", ("Editar lectura", "辛", ["から", "つら"], True))]
    assert m.editor.argumentos("poner_lectura") == [("辛", "つら")]
    assert m.diccionario.guardados == []


def test_f2_cancelado_no_cambia_nada():
    m = Montaje(lectura_de_la_palabra={"base": "辛", "lectura": "から"})
    m.vista.lectura = None
    m.principal.editar_lectura()
    assert "poner_lectura" not in m.editor.nombres()


def test_f2_recordando_la_lectura_la_guarda_en_el_diccionario_personal():
    m = Montaje(lectura_de_la_palabra={"base": "辛", "lectura": "から"})
    m.vista.lectura = ("ツラ", True)
    m.principal.editar_lectura()
    assert m.diccionario.guardados == [{"辛": "つら"}]  # en hiragana
    assert m.vista.avisos() == ["Diccionario personal guardado."]
    assert m.vista.argumentos("mostrar_aviso")[0][1] == 3000


# ---------- Furigana manual y quitar ----------


def test_furigana_manual_sin_seleccion_avisa():
    m = Montaje(texto_seleccionado={"texto": "  ", "multilinea": False})
    m.principal.furigana_manual()
    assert "Selecciona primero el texto" in m.vista.avisos()[0]


def test_furigana_manual_con_varias_lineas_avisa():
    m = Montaje(texto_seleccionado={"texto": "日\n本", "multilinea": True})
    m.principal.furigana_manual()
    assert "una sola línea" in m.vista.avisos()[0]


def test_furigana_manual_pone_la_lectura_a_la_seleccion_sin_recortar_el_texto():
    m = Montaje(texto_seleccionado={"texto": " 日本 ", "multilinea": False})
    m.vista.lectura = ("にほん", False)
    m.principal.furigana_manual()
    assert m.vista.dialogos[0] == ("lectura", ("Furigana manual", "日本", ["から", "つら"], False))
    assert m.editor.argumentos("poner_lectura_a_seleccion") == [(" 日本 ", "にほん")]


def test_furigana_manual_con_lectura_vacia_no_hace_nada():
    m = Montaje(texto_seleccionado={"texto": "日本", "multilinea": False})
    m.vista.lectura = ("", True)
    m.principal.furigana_manual()
    assert "poner_lectura_a_seleccion" not in m.editor.nombres()
    assert m.diccionario.guardados == []


def test_quitar_furigana_avisa_si_no_habia_nada_que_quitar():
    m = Montaje(quitar_furigana=False)
    m.principal.quitar_furigana()
    assert m.vista.avisos() == ["No hay furigana que quitar aquí."]


def test_quitar_furigana_no_avisa_si_quito_algo():
    m = Montaje(quitar_furigana=True)
    m.principal.quitar_furigana()
    assert m.vista.avisos() == []


# ---------- Diccionario personal ----------


def test_recordar_con_lectura_vacia_quita_la_entrada():
    m = Montaje()
    m.diccionario._entradas = {"辛": "つら", "日": "ひ"}
    m.principal.recordar("辛", "  ")
    assert m.diccionario.guardados == [{"日": "ひ"}]


def test_recordar_no_modifica_las_entradas_que_devuelve_el_servicio():
    m = Montaje()
    m.diccionario._entradas = {"日": "ひ"}
    m.principal.recordar("辛", "つら")
    assert m.diccionario.entradas() == {"日": "ひ", "辛": "つら"}


def test_editar_el_diccionario_guarda_lo_que_devuelve_el_dialogo():
    m = Montaje()
    m.diccionario._entradas = {"日": "ひ"}
    m.vista.diccionario = {"月": "つき"}
    m.principal.editar_diccionario()
    assert m.vista.dialogos == [("diccionario", ({"日": "ひ"},))]
    assert m.diccionario.guardados == [{"月": "つき"}]


def test_editar_el_diccionario_cancelado_no_guarda():
    m = Montaje()
    m.vista.diccionario = None
    m.principal.editar_diccionario()
    assert m.diccionario.guardados == []


def test_si_no_se_puede_escribir_el_diccionario_se_enseña_el_error_y_no_se_dice_que_se_guardo():
    m = Montaje()
    m.diccionario.falla = True
    m.principal.guardar_diccionario({"日": "ひ"})
    titulo, error = m.vista.argumentos("mostrar_error")[0]
    assert titulo == "No se pudo guardar el diccionario personal" and isinstance(error, OSError)
    assert m.vista.avisos() == []
