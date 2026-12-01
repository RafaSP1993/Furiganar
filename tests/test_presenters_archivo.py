"""`FilePresenter` (F3.3): Nuevo, Abrir, Abrir reciente, Guardar, Importar, Exportar, cambios sin guardar y
autorrecuperación, sin Qt (RF-16 a RF-21, RNF-08). Los archivos son de verdad (en `tmp_path`); la vista, el editor,
los ajustes y los candados son falsos (`vistas_falsas.py`).
"""
from pathlib import Path

import pytest
from vistas_falsas import Montaje

from furiedit import document, recuperacion
from furiedit.presenters import filtro, filtro_texto
from furiedit.services.recientes import CLAVE

HTML = "<div>日本<b>語</b></div>"


@pytest.fixture
def m(tmp_path):
    montaje = Montaje(html_documento=HTML, html_actual=HTML, poner_contenido=None, quitar_foco=None)
    return montaje.con_archivo(tmp_path / "copias")


def copia(m) -> Path:
    return m.copias.carpeta / f"{m.copias.ident}.html"


def ruta_imposible(tmp_path) -> Path:
    """Una ruta donde no se puede escribir: su carpeta es un archivo."""
    archivo = tmp_path / "soy_un_archivo"
    archivo.write_text("x")
    return archivo / "doc.html"


def con_cambios(m):
    m.principal.marcar_modificado()
    assert m.estado.dirty


# ---------- poner el contenido (abrir otro documento) ----------


def test_poner_contenido_deja_el_documento_limpio_con_sus_datos_y_su_nombre(m, tmp_path):
    con_cambios(m)
    datos = document.normalizar({"furigana": 55})
    m.archivo.poner_contenido("<div>x</div>", tmp_path / "a.html", datos)
    assert m.editor.argumentos("poner_contenido") == [("<div>x</div>",)]
    assert m.estado.path == tmp_path / "a.html" and not m.estado.dirty
    assert m.estado.datos == datos and m.estado.datos is not datos  # copia: el documento no comparte los datos
    assert m.vista.argumentos("poner_titulo")[-1] == ("a.html - FuriEdit", "Guardado")


def test_poner_contenido_sin_datos_usa_los_de_por_defecto(m):
    m.estado.datos = document.normalizar({"furigana": 60})
    m.archivo.poner_contenido("", None, None)
    assert m.estado.datos == document.DATOS_POR_DEFECTO


def test_al_abrir_otro_documento_se_descartan_el_analisis_y_el_furigana_en_marcha(m):
    m.trabajos.lanzados["furigana"] = (lambda: "", lambda _r: None, lambda _e: None)
    m.trabajos.lanzados["analisis"] = (lambda: "", lambda _r: None, lambda _e: None)
    m.archivo.poner_contenido("<div>x</div>", None)
    assert {"analisis", "furigana"} <= set(m.trabajos.descartados)
    assert not m.trabajos.lanzados  # sus resultados ya no se entregan
    # Orden de siempre: datos al editor, análisis borrado y luego el contenido nuevo.
    nombres = m.editor.nombres()
    assert nombres.index("aplicar_css_datos") < nombres.index("borrar_analisis") < nombres.index("poner_contenido")


def test_con_el_contenido_puesto_se_cuenta_y_el_panel_abierto_sale_analizado(m):
    m.vista.panel_analisis_abierto = True
    m.vista.panel_navegacion_abierto = True
    m.archivo.poner_contenido("<div>x</div>", None)
    assert {"datos_estadisticas", "datos_analisis", "esquema"} <= set(m.editor.nombres())


def test_poner_contenido_borra_la_copia_del_documento_de_antes(m):
    con_cambios(m)
    m.archivo.autoguardar()
    assert copia(m).exists()
    m.archivo.poner_contenido("", None)
    assert not copia(m).exists() and m.estado.cambios_copia == m.estado.cambios


# ---------- cambios sin guardar (RF-17) ----------


def test_sin_cambios_no_se_pregunta(m):
    hecho = []
    m.archivo.confirmar_descartar(lambda: hecho.append(1))
    assert hecho == [1] and not m.vista.dialogos


@pytest.mark.parametrize(("respuesta", "sigue"), [(None, False), ("descartar", True)])
def test_con_cambios_cancelar_no_hace_nada_y_descartar_sigue(m, respuesta, sigue):
    con_cambios(m)
    m.vista.guardar_cambios = respuesta
    hecho = []
    m.archivo.confirmar_descartar(lambda: hecho.append(1))
    assert m.vista.dialogos == [("cambios", ())]
    assert hecho == ([1] if sigue else []) and m.estado.dirty


def test_con_cambios_guardar_guarda_y_luego_sigue(m, tmp_path):
    con_cambios(m)
    m.estado.path = tmp_path / "doc.html"
    m.vista.guardar_cambios = "guardar"
    hecho = []
    m.archivo.confirmar_descartar(lambda: hecho.append(not m.estado.dirty))
    assert hecho == [True]  # cuando sigue, ya está guardado
    assert document.load(str(tmp_path / "doc.html"))[0] == HTML


def test_si_guardar_falla_no_se_sigue_ni_se_da_por_guardado(m, tmp_path):
    # RNF-08: Nuevo, Abrir o cerrar no siguen si el documento no se ha podido guardar.
    con_cambios(m)
    m.estado.path = ruta_imposible(tmp_path)
    m.vista.guardar_cambios = "guardar"
    hecho = []
    m.archivo.confirmar_descartar(lambda: hecho.append(1))
    assert hecho == [] and m.estado.dirty
    assert m.vista.argumentos("mostrar_error")[0][0] == "No se pudo guardar el archivo"


def test_si_guardar_como_se_cancela_no_se_sigue(m):
    con_cambios(m)
    m.vista.guardar_cambios = "guardar"  # sin nombre: Guardar como, y se cancela
    hecho = []
    m.archivo.confirmar_descartar(lambda: hecho.append(1))
    assert hecho == [] and m.estado.dirty and ("guardar", ("Guardar como", "", filtro())) in m.vista.dialogos


def test_cerrar_bien_borra_la_copia_y_suelta_el_candado(m):
    con_cambios(m)
    m.archivo.autoguardar()
    m.archivo.al_cerrar()
    assert not copia(m).exists()
    assert m.candados.eventos[-1] == ("soltar", str(m.copias.carpeta / "estaventana.lock"))


# ---------- Nuevo, Abrir, Abrir reciente e Importar ----------


def test_nuevo_pone_un_documento_vacio_sin_nombre(m, tmp_path):
    m.estado.path = tmp_path / "a.html"
    m.archivo.nuevo()
    assert m.editor.argumentos("poner_contenido") == [("",)] and m.estado.path is None


def test_nuevo_con_cambios_y_cancelar_no_toca_el_documento(m):
    con_cambios(m)
    m.archivo.nuevo()
    assert "poner_contenido" not in m.editor.nombres()


def test_abrir_lee_el_archivo_y_lo_pone_el_primero_de_los_recientes(m, tmp_path):
    ruta = tmp_path / "doc.html"
    datos = document.normalizar({"furigana": 45})
    document.save(str(ruta), "<div>abierto</div>", datos)
    m.ajustes.valores[CLAVE] = [str(tmp_path / "otro.html")]
    m.vista.ruta_abrir = str(ruta)
    m.archivo.abrir()
    assert m.vista.dialogos == [("abrir", ("Abrir", filtro()))]
    assert m.editor.argumentos("poner_contenido") == [("<div>abierto</div>",)]
    assert m.estado.path == ruta and m.estado.datos["furigana"] == 45
    assert m.archivo.lista_recientes() == [str(ruta), str(tmp_path / "otro.html")]


def test_abrir_y_cancelar_no_hace_nada(m):
    m.archivo.abrir()
    assert "poner_contenido" not in m.editor.nombres()


def test_un_archivo_que_no_se_puede_leer_avisa_y_deja_el_documento_como_estaba(m, tmp_path):
    assert m.archivo.abrir_ruta(tmp_path / "no_existe.html") is False
    assert m.vista.argumentos("mostrar_error")[0][0] == "No se pudo abrir el archivo"
    assert "poner_contenido" not in m.editor.nombres() and m.archivo.lista_recientes() == []


def test_abrir_reciente_que_ya_no_existe_lo_quita_de_la_lista_con_un_aviso(m, tmp_path):
    perdido, otro = str(tmp_path / "perdido.html"), str(tmp_path / "otro.html")
    m.ajustes.valores[CLAVE] = [perdido, otro]
    m.archivo.abrir_reciente(perdido)
    assert m.archivo.lista_recientes() == [otro]
    titulo, texto = m.vista.argumentos("mostrar_advertencia")[0]
    assert titulo == "No se encuentra el archivo" and texto.startswith(perdido) and "No existe" in texto
    assert "poner_contenido" not in m.editor.nombres()


def test_abrir_reciente_que_existe_lo_abre(m, tmp_path):
    ruta = tmp_path / "doc.html"
    document.save(str(ruta), "<div>r</div>")
    m.archivo.abrir_reciente(str(ruta))
    assert m.estado.path == ruta and m.archivo.lista_recientes() == [str(ruta)]


def test_abrir_reciente_con_cambios_pregunta_antes(m, tmp_path):
    ruta = tmp_path / "doc.html"
    document.save(str(ruta), "<div>r</div>")
    con_cambios(m)
    m.archivo.abrir_reciente(str(ruta))  # Cancelar
    assert m.vista.dialogos == [("cambios", ())] and m.estado.path is None


def test_importar_un_texto_es_un_documento_nuevo_sin_guardar_que_no_va_a_recientes(m, tmp_path):
    txt = tmp_path / "notas.txt"
    txt.write_bytes("一行目\n二行目\n".encode("cp932"))
    m.vista.ruta_abrir = str(txt)
    m.archivo.importar()
    assert m.vista.dialogos == [("abrir", ("Importar texto", filtro_texto()))]
    assert m.editor.argumentos("poner_contenido") == [("<div>一行目</div><div>二行目</div>",)]
    assert m.estado.path is None and m.estado.dirty and m.archivo.lista_recientes() == []
    aviso = [a for n, a in m.vista.eventos if n == "mostrar_aviso"][-1]
    assert "notas.txt" in aviso[0] and "Shift-JIS" in aviso[0] and aviso[1] == 10000


def test_importar_un_archivo_que_no_existe_avisa(m, tmp_path):
    m.archivo.importar_ruta(tmp_path / "no.txt")
    assert m.vista.argumentos("mostrar_error")[0][0] == "No se pudo importar el archivo"
    assert "poner_contenido" not in m.editor.nombres()


# ---------- Guardar y Guardar como (RF-16) ----------


def test_guardar_como_sin_extension_le_pone_html_y_deja_el_documento_guardado(m, tmp_path):
    con_cambios(m)
    m.archivo.autoguardar()
    m.vista.ruta_guardar = str(tmp_path / "nuevo")
    hecho = []
    m.archivo.guardar(lambda: hecho.append(1))
    ruta = tmp_path / "nuevo.html"
    html, datos = document.load(str(ruta))
    assert html == HTML and datos == m.estado.datos
    assert m.estado.path == ruta and not m.estado.dirty and hecho == [1]
    assert not copia(m).exists()  # ya está guardado: la copia sobra
    assert m.archivo.lista_recientes() == [str(ruta)]
    assert m.vista.argumentos("poner_titulo")[-1] == ("nuevo.html - FuriEdit", "Guardado")


def test_guardar_con_nombre_no_pregunta_donde(m, tmp_path):
    m.estado.path = tmp_path / "doc.html"
    m.archivo.guardar()
    assert m.vista.dialogos == [] and (tmp_path / "doc.html").exists()


def test_guardar_pide_el_documento_limpio_al_editor(m, tmp_path):
    m.archivo.escribir(tmp_path / "doc.html", None)
    assert "html_documento" in m.editor.nombres() and "html_actual" not in m.editor.nombres()


def test_si_no_se_puede_guardar_se_avisa_y_la_copia_se_queda(m, tmp_path):
    con_cambios(m)
    m.archivo.autoguardar()
    m.archivo.escribir(ruta_imposible(tmp_path), None)
    assert m.estado.dirty and m.estado.path is None and copia(m).exists()


# ---------- Exportar (RF-21) ----------


@pytest.mark.parametrize(("metodo", "titulo", "sufijo"), [
    ("exportar_html", "Exportar a HTML", ".html"),
    ("exportar_texto", "Exportar a texto plano", ".txt"),
])
def test_exportar_propone_el_nombre_del_documento_y_no_lo_cambia(m, tmp_path, metodo, titulo, sufijo):
    m.estado.path = tmp_path / "doc.html"
    con_cambios(m)
    m.vista.ruta_guardar = str(tmp_path / "salida")
    getattr(m.archivo, metodo)()
    propuesta = m.vista.dialogos[0][1]
    assert propuesta[0] == titulo and propuesta[1] == str(tmp_path / f"doc{sufijo}")
    ruta = tmp_path / f"salida{sufijo}"
    assert ruta.exists() and m.vista.avisos()[-1] == f"Exportado: {ruta}"
    assert m.estado.path == tmp_path / "doc.html" and m.estado.dirty  # el documento abierto no cambia


def test_exportar_sin_nombre_propone_documento(m):
    m.archivo.exportar_html()  # se cancela
    assert m.vista.dialogos[0][1][1] == "documento.html" and "html_documento" not in m.editor.nombres()


def test_exportar_texto_quita_las_lecturas(m, tmp_path):
    m.editor.respuestas["html_documento"] = "<div><ruby>日<rt>ひ</rt></ruby>本</div>"
    m.vista.ruta_guardar = str(tmp_path / "t.txt")
    m.archivo.exportar_texto()
    assert (tmp_path / "t.txt").read_text(encoding="utf-8").strip() == "日本"


def test_si_no_se_puede_exportar_se_avisa(m, tmp_path):
    m.vista.ruta_guardar = str(ruta_imposible(tmp_path))
    m.archivo.exportar_html()
    assert m.vista.argumentos("mostrar_error")[0][0] == "No se pudo exportar"


def test_el_pdf_sale_en_claro_al_100_y_sin_cursor(m, tmp_path):
    m.vista.ruta_guardar = str(tmp_path / "libro")
    m.archivo.exportar_pdf()
    assert m.vista.nombres()[-3:] == ["mostrar_aviso", "preparar_pdf", "imprimir_pdf"]
    assert m.vista.avisos()[-1] == "Generando PDF…"
    assert m.editor.nombres()[-1] == "quitar_foco"  # se imprime cuando el editor ya no tiene el foco
    assert m.vista.argumentos("imprimir_pdf") == [(str(tmp_path / "libro.pdf"),)]


def test_al_acabar_el_pdf_vuelven_el_tema_el_zoom_y_el_foco(m):
    m.archivo.pdf_terminado("a.pdf", True)
    assert "restaurar_tras_pdf" in m.vista.nombres() and m.editor.nombres() == ["dar_foco"]
    assert m.vista.avisos() == ["Exportado: a.pdf"]
    m.archivo.pdf_terminado("b.pdf", False)
    assert m.vista.argumentos("mostrar_advertencia") == [("No se pudo exportar", "No se pudo crear b.pdf")]


# ---------- autorrecuperación (RF-19) ----------


def test_sin_cambios_o_sin_editor_no_se_deja_copia(m):
    m.archivo.autoguardar()
    assert not copia(m).exists()
    con_cambios(m)
    m.vista.cargado = False
    m.archivo.autoguardar()
    assert not copia(m).exists()


def test_con_cambios_se_deja_una_copia_con_el_contenido_tal_como_esta(m, tmp_path):
    con_cambios(m)
    m.estado.path = tmp_path / "doc.html"
    m.archivo.autoguardar()
    assert "html_actual" in m.editor.nombres() and "html_documento" not in m.editor.nombres()
    assert document.load(str(copia(m)))[0] == HTML
    assert recuperacion.pendientes(m.copias.carpeta, lambda _i: False)[0]["ruta"] == str(tmp_path / "doc.html")
    assert m.estado.cambios_copia == m.estado.cambios


def test_sin_cambios_nuevos_no_se_vuelve_a_escribir(m):
    con_cambios(m)
    m.archivo.autoguardar()
    m.editor.llamadas.clear()
    m.archivo.autoguardar()
    assert m.editor.nombres() == []


def test_la_copia_que_llega_tarde_cuenta_los_cambios_de_cuando_se_pidio(m):
    con_cambios(m)
    del m.editor.respuestas["html_actual"]
    m.archivo.autoguardar()
    m.principal.marcar_modificado()  # se escribe mientras el editor contesta
    m.editor.contestar("html_actual", HTML)
    assert m.estado.cambios_copia == m.estado.cambios - 1  # el minuto siguiente vuelve a copiar


def test_si_la_copia_no_se_puede_escribir_se_reintenta_luego(m, monkeypatch):
    con_cambios(m)

    def falla(*_a):
        raise OSError("disco lleno")

    monkeypatch.setattr(m.copias, "guardar", falla)
    m.archivo.autoguardar()
    assert m.estado.cambios_copia != m.estado.cambios


def test_la_recuperacion_se_ofrece_una_sola_vez_y_fuera_de_la_carga(m):
    m.archivo.al_cargar_editor()
    m.archivo.al_cargar_editor()
    assert [ms for ms, _f in m.programar.pendientes] == [0]


def dejar_copia(m, ident, ruta=None, html="<div>perdido</div>", datos=None):
    recuperacion.guardar(m.copias.carpeta, ident, html, datos, ruta)


def test_recuperar_pone_la_copia_sin_guardar_con_el_nombre_del_original(m, tmp_path):
    dejar_copia(m, "rota", str(tmp_path / "perdido.html"), datos=document.normalizar({"furigana": 55}))
    m.vista.recuperaciones = ["recuperar"]
    m.archivo.ofrecer_recuperacion()
    nombre, fecha = m.vista.dialogos[0][1]
    assert nombre == "perdido.html" and " a las " in fecha
    assert m.editor.argumentos("poner_contenido") == [("<div>perdido</div>",)]
    assert m.estado.path == tmp_path / "perdido.html" and m.estado.dirty and m.estado.datos["furigana"] == 55
    assert not (tmp_path / "perdido.html").exists()  # el original no se toca hasta Guardar
    # La copia pasa a ser de esta ventana.
    assert not (m.copias.carpeta / "rota.html").exists() and copia(m).exists()
    assert m.estado.cambios_copia == m.estado.cambios
    assert m.vista.eventos[-1] == ("mostrar_aviso", ("Documento recuperado: guárdalo para no perder los cambios.",
                                                     10000))


def test_descartar_la_borra_y_pasa_a_la_siguiente(m):
    dejar_copia(m, "una")
    dejar_copia(m, "dos")
    m.vista.recuperaciones = ["descartar", None]
    m.archivo.ofrecer_recuperacion()
    assert [d[1][0] for d in m.vista.dialogos] == ["Sin título", "Sin título"]
    assert len(list(m.copias.carpeta.glob("*.html"))) == 1  # «Ahora no» deja la segunda
    assert "poner_contenido" not in m.editor.nombres()


def test_ahora_no_la_deja_para_la_proxima_vez(m):
    dejar_copia(m, "una")
    m.archivo.ofrecer_recuperacion()
    assert (m.copias.carpeta / "una.html").exists() and len(m.vista.dialogos) == 1


def test_no_se_ofrece_la_copia_de_una_ventana_que_sigue_abierta(tmp_path):
    carpeta = tmp_path / "copias"
    m = Montaje().con_archivo(carpeta, ocupados={str(carpeta / "abierta.lock")})
    recuperacion.guardar(carpeta, "abierta", "<div>a</div>", None, None)
    recuperacion.guardar(carpeta, "estaventana", "<div>mia</div>", None, None)
    m.archivo.ofrecer_recuperacion()
    assert m.vista.dialogos == []  # ni la de otro FuriEdit abierto ni la de esta ventana


def test_una_copia_que_no_se_puede_leer_avisa(m, tmp_path):
    m.archivo.recuperar({"id": "no_esta", "ruta": "", "fecha": 0})
    assert m.vista.argumentos("mostrar_error")[0][0] == "No se pudo recuperar la copia"
    assert "poner_contenido" not in m.editor.nombres()
