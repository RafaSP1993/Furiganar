import json

import pytest

from furiedit.document import (
    COLORES_POR_DEFECTO,
    DATOS_POR_DEFECTO,
    ESTILOS_POR_DEFECTO,
    css_de_datos,
    load,
    normalizar,
    save,
)

# Datos «de un documento del usuario», tal como estarían en el archivo (sin
# rellenar): lo que se guarda y se lee es su versión normalizada.
OTROS_DATOS = {
    "resaltados": [
        {"id": "r1", "nombre": "Adjetivos", "color": "#ffcccc"},
        {"id": "r7", "nombre": "Vocabulario nuevo", "color": "#cdebc5"},
    ],
}
OTROS = normalizar(OTROS_DATOS)


def test_roundtrip(tmp_path):
    src = "<ruby>漢字<rt>かんじ</rt></ruby>を<ruby>勉強<rt>べんきょう</rt></ruby>する。"
    f = tmp_path / "doc.html"
    save(str(f), src)
    assert load(str(f)) == (src, DATOS_POR_DEFECTO)


def test_roundtrip_vacio(tmp_path):
    f = tmp_path / "vacio.html"
    save(str(f), "")
    assert load(str(f))[0] == ""


def test_roundtrip_saltos_y_llaves(tmp_path):
    src = "<div>一行目</div><div>{二行目}</div><br>"
    f = tmp_path / "doc.html"
    save(str(f), src)
    assert load(str(f))[0] == src


def test_archivo_ajeno(tmp_path):
    f = tmp_path / "otro.html"
    f.write_text("<html><body>hola</body></html>", encoding="utf-8")
    with pytest.raises(ValueError):
        load(str(f))


# ---------- datos del documento (Fase 6c) ----------


def test_roundtrip_con_datos(tmp_path):
    src = '<mark data-r="r7">新しい</mark>'
    f = tmp_path / "doc.html"
    save(str(f), src, OTROS_DATOS)
    assert load(str(f)) == (src, OTROS)


def test_documento_viejo_sin_datos(tmp_path):
    """Lo guardado antes de la Fase 6c se abre con los resaltados por defecto."""
    viejo = (
        '<!DOCTYPE html>\n<html lang="ja"><head><meta charset="utf-8">\n'
        "<style>rt { font-size: 0.5em; }</style></head>\n"
        '<body><div id="editor">私は<ruby>元気<rt>げんき</rt></ruby>です。'
        "</div></body></html>"
    )
    f = tmp_path / "viejo.html"
    f.write_text(viejo, encoding="utf-8")
    html, datos = load(str(f))
    assert html == "私は<ruby>元気<rt>げんき</rt></ruby>です。"
    assert datos == DATOS_POR_DEFECTO


def test_datos_estropeados(tmp_path):
    """Un JSON roto no impide abrir el documento."""
    f = tmp_path / "doc.html"
    save(str(f), "texto", OTROS_DATOS)
    f.write_text(f.read_text(encoding="utf-8").replace('"resaltados"', "{{{roto"), encoding="utf-8")
    html, datos = load(str(f))
    assert html == "texto"
    assert datos == DATOS_POR_DEFECTO


def test_normalizar_es_idempotente_y_no_admite_un_salto_de_linea_final():
    """Cortar la fuente en 64 no deja un espacio al final (normalizar dos veces da lo mismo) y un id o un color
    con un salto de línea al final no valen (RF-16)."""
    una = normalizar({"estilos": [{"id": "x", "fuente": "a" * 63 + " b"}]})
    assert normalizar(una) == una
    sucios = normalizar({"resaltados": [{"id": "r9\n", "color": "#fff"}, {"id": "r8", "color": "#fff\n"}]})
    assert [r["id"] for r in sucios["resaltados"]] == ["r1", "r2", "r3", "r4"]  # los dos se descartan


def test_el_json_no_cierra_el_script(tmp_path):
    """Un nombre con «</script>» no puede partir la etiqueta del <head>."""
    datos = {"resaltados": [{"id": "r1", "nombre": "</script><b>ja</b>", "color": "#ffe9a8"}]}
    f = tmp_path / "doc.html"
    save(str(f), "texto", datos)
    crudo = f.read_text(encoding="utf-8")
    assert "</script><b>" not in crudo
    assert load(str(f)) == ("texto", normalizar(datos))


def test_normalizar_tira_lo_que_no_vale():
    datos = {
        "resaltados": [
            {"id": "r1", "nombre": "Bueno", "color": "#ffe9a8"},
            {"id": "r1", "nombre": "Repetido", "color": "#000000"},  # id ya usado
            {"id": "mal id", "nombre": "x", "color": "#ffe9a8"},     # id con espacio
            {"id": "r2", "nombre": "x", "color": "red; } body { display:none"},
            {"id": "r3", "color": "#abc"},                           # sin nombre
            "no es un dict",
        ],
    }
    assert normalizar(datos)["resaltados"] == [
        {"id": "r1", "nombre": "Bueno", "color": "#ffe9a8"},
        {"id": "r3", "nombre": "r3", "color": "#abc"},  # sin nombre: se usa el id
    ]


def test_normalizar_sin_resaltados_usa_los_de_por_defecto():
    assert normalizar({"resaltados": []}) == DATOS_POR_DEFECTO
    assert normalizar({}) == DATOS_POR_DEFECTO
    assert normalizar(None) == DATOS_POR_DEFECTO
    assert normalizar("vaya") == DATOS_POR_DEFECTO


def test_normalizar_conserva_lo_que_no_conoce():
    """Lo que escriba una versión posterior no se pierde al volver a guardar."""
    datos = normalizar({"resaltados": DATOS_POR_DEFECTO["resaltados"], "plantillas": {"x": 1}})
    assert datos["plantillas"] == {"x": 1}


def test_normalizar_no_toca_el_original():
    datos = {"resaltados": []}
    normalizar(datos)
    assert datos == {"resaltados": []}
    normalizar(DATOS_POR_DEFECTO)["resaltados"][0]["nombre"] = "cambiado"
    assert DATOS_POR_DEFECTO["resaltados"][0]["nombre"] == "Amarillo"


def test_css_de_datos():
    css = css_de_datos(OTROS_DATOS)
    assert 'mark[data-r="r1"] { background: #ffcccc; }' in css
    assert 'mark[data-r="r7"] { background: #cdebc5; }' in css
    # En oscuro, el mismo color con transparencia para que el texto se lea.
    assert ':root.tema-oscuro mark[data-r="r1"]' in css
    assert "color-mix(in srgb, #ffcccc 32%, transparent)" in css
    assert "Adjetivos" not in css  # el nombre no pinta nada: no va al CSS


def test_css_de_datos_es_pura():
    assert css_de_datos(OTROS_DATOS) == css_de_datos(OTROS_DATOS)
    assert css_de_datos({}) == css_de_datos(DATOS_POR_DEFECTO)


def test_el_archivo_lleva_las_reglas_del_formato(tmp_path):
    """El 傍点 y el resaltado tienen que verse al abrir el archivo en un navegador."""
    f = tmp_path / "doc.html"
    save(str(f), '<em class="bouten">傍点</em><mark data-r="r1">色</mark>')
    crudo = f.read_text(encoding="utf-8")
    assert "em.bouten" in crudo
    assert "text-emphasis: filled sesame" in crudo
    assert "text-emphasis-position: under right" in crudo
    assert "text-emphasis: none" in crudo              # la lectura, sin puntos
    assert "print-color-adjust: exact" in crudo        # el resaltado, al imprimir
    assert 'mark[data-r="r1"] { background: #ffe9a8; }' in crudo


# ---------- estilos de párrafo ----------


def test_estilos_por_defecto():
    ids = [e["id"] for e in DATOS_POR_DEFECTO["estilos"]]
    assert ids == ["normal", "titulo1", "titulo2", "jisage", "centrado", "derecha", "cita", "nota"]
    assert [e["id"] for e in ESTILOS_POR_DEFECTO] == ids
    normal = DATOS_POR_DEFECTO["estilos"][0]
    # Normal es la base: lleva el tamaño del documento y nada raro puesto.
    assert normal["tamano"] == 15
    assert (normal["negrita"], normal["color"], normal["alineacion"]) == (False, "", "izquierda")


def test_estilo_se_rellena_con_lo_que_falta():
    """Un estilo del archivo solo dice lo suyo; el resto son los de por defecto."""
    e = normalizar({"estilos": [{"id": "aviso", "nombre": "Aviso", "negrita": True}]})["estilos"]
    assert [x["id"] for x in e] == ["normal", "aviso"]  # Normal se añade y va primero
    assert e[1] == {
        "id": "aviso", "nombre": "Aviso", "fuente": "", "tamano": 0, "negrita": True,
        "subrayado": False, "bouten": False, "color": "", "alineacion": "izquierda",
        "sangria": 0, "primera": 0, "interlineado": 0, "espaciado": 0, "antes": 0, "despues": 0,
    }


def test_normal_siempre_va_primero():
    e = normalizar({"estilos": [
        {"id": "titulo1", "nombre": "T1"},
        {"id": "normal", "nombre": "Base"},
    ]})["estilos"]
    assert [x["id"] for x in e] == ["normal", "titulo1"]
    assert e[0]["nombre"] == "Base"  # se respeta el nombre que trae


def test_estilos_tiran_lo_que_no_vale():
    e = normalizar({"estilos": [
        {"id": "normal", "tamano": "15"},                      # número como texto
        {"id": "mal id", "nombre": "x"},                       # id con espacio
        {"id": "x1", "tamano": -5, "antes": 999},              # fuera de rango
        {"id": "x2", "color": "red; } body { display:none"},   # no es un color
        {"id": "x3", "fuente": 'Yu "Mincho"; } * {'},          # comillas y llaves
        {"id": "x4", "alineacion": "diagonal"},
        {"id": "x1", "nombre": "repetido"},
        "no es un dict",
    ]})["estilos"]
    por_id = {x["id"]: x for x in e}
    assert [x["id"] for x in e] == ["normal", "x1", "x2", "x3", "x4"]
    assert por_id["normal"]["tamano"] == 15        # "15" se entiende
    assert por_id["x1"]["tamano"] == 0             # negativo -> sin tamaño propio
    assert por_id["x1"]["antes"] == 20             # recortado al máximo
    assert por_id["x2"]["color"] == ""
    assert por_id["x3"]["fuente"] == "Yu Mincho *"  # sin comillas, llaves ni ;
    assert por_id["x4"]["alineacion"] == "izquierda"


def test_css_de_los_estilos():
    css = css_de_datos(DATOS_POR_DEFECTO)
    # Normal va sobre #editor: así vale también para el texto sin párrafo.
    assert "#editor { font-size: 15pt;" in css
    assert "#editor .e-titulo1 {" in css
    assert "font-size: 26pt" in css
    assert "font-weight: 700" in css
    assert "margin-block: 1.2em 0.5em" in css
    assert "padding-inline-start: 2em" in css        # la sangría de Cita
    assert "text-align: start" in css                # valor lógico, vale en vertical
    # Se escriben también apagadas, para que un título no herede de Normal el
    # subrayado o los puntos de énfasis.
    assert css.count("text-decoration: none") == 8
    assert css.count("font-weight: 400") == 6


def test_css_de_un_estilo_con_todo_puesto():
    css = css_de_datos({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15},
        {"id": "aviso", "nombre": "Aviso", "fuente": "Yu Mincho", "tamano": 18,
         "negrita": True, "subrayado": True, "bouten": True, "color": "#aa0000",
         "alineacion": "centro", "sangria": 1.5, "antes": 0.5, "despues": 0.25},
    ]})
    regla = [x for x in css.splitlines() if ".e-aviso" in x][0]
    for trozo in ('font-family: "Yu Mincho"', "font-size: 18pt", "font-weight: 700",
                  "text-decoration: underline", "text-emphasis: filled sesame",
                  "text-emphasis-position: under right", "color: #aa0000",
                  "text-align: center", "padding-inline-start: 1.5em",
                  "margin-block: 0.5em 0.25em"):
        assert trozo in regla, trozo


def test_normal_no_lleva_espacio_ni_sangria():
    """El espacio alrededor del texto lo pone el «papel» del editor."""
    css = css_de_datos({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15, "sangria": 3, "antes": 2},
    ]})
    assert "padding-inline-start" not in css
    assert "margin-block" not in css


def test_el_archivo_lleva_los_estilos(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), '<div class="e-titulo1">題名</div>')
    crudo = f.read_text(encoding="utf-8")
    assert "#editor .e-titulo1 {" in crudo
    assert '"id": "titulo1"' in crudo


def test_los_datos_del_archivo_son_json(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", OTROS_DATOS)
    crudo = f.read_text(encoding="utf-8")
    dentro = crudo.split('id="furiedit-datos">', 1)[1].split("</script>", 1)[0]
    assert json.loads(dentro) == OTROS


# ---------- Fase 6e: propiedades nuevas, estilos nuevos y colores ----------


def test_estilos_nuevos_por_defecto():
    por_id = {e["id"]: e for e in DATOS_POR_DEFECTO["estilos"]}
    assert por_id["jisage"]["primera"] == 1.0
    assert por_id["centrado"]["alineacion"] == "centro"
    assert por_id["derecha"]["alineacion"] == "derecha"
    css = css_de_datos(DATOS_POR_DEFECTO)
    regla = lambda ident: [x for x in css.splitlines() if f".e-{ident} " in x][0]  # noqa: E731
    assert "text-indent: 1em" in regla("jisage")
    assert "text-align: center" in regla("centrado")
    assert "text-align: end" in regla("derecha")         # lógico: vale en vertical


def test_primera_linea_interlineado_y_espaciado():
    css = css_de_datos({"estilos": [
        {"id": "normal", "nombre": "Normal", "tamano": 15, "interlineado": 2.5, "espaciado": 0.05},
        {"id": "x", "nombre": "X", "primera": 2, "interlineado": 3, "espaciado": -0.1},
        {"id": "y", "nombre": "Y"},
    ]})
    normal = [x for x in css.splitlines() if x.startswith("  #editor {")][0]
    x = [x for x in css.splitlines() if ".e-x " in x][0]
    y = [x for x in css.splitlines() if ".e-y " in x][0]
    assert "line-height: 2.5" in normal and "letter-spacing: 0.05em" in normal
    assert "text-indent: 2em" in x and "line-height: 3" in x and "letter-spacing: -0.1em" in x
    # 字下げ se escribe siempre (se hereda); interlineado y espaciado, solo si tienen valor.
    assert "text-indent: 0em" in y
    assert "line-height" not in y and "letter-spacing" not in y


def test_interlineado_y_espaciado_se_acotan():
    e = normalizar({"estilos": [
        {"id": "a", "interlineado": 1.2, "espaciado": 5},     # el furigana chocaría; demasiado ancho
        {"id": "b", "interlineado": 9, "espaciado": -3},      # demasiado alto; demasiado estrecho
        {"id": "c", "interlineado": "nada", "espaciado": "nada", "primera": -1},
    ]})["estilos"]
    por_id = {x["id"]: x for x in e}
    assert (por_id["a"]["interlineado"], por_id["a"]["espaciado"]) == (1.8, 1.0)
    assert (por_id["b"]["interlineado"], por_id["b"]["espaciado"]) == (4.0, -0.2)
    assert (por_id["c"]["interlineado"], por_id["c"]["espaciado"], por_id["c"]["primera"]) == (0, 0, 0)


def test_colores_por_defecto():
    assert DATOS_POR_DEFECTO["colores"] == COLORES_POR_DEFECTO
    for c in COLORES_POR_DEFECTO:
        assert c["claro"] != c["oscuro"]  # cada uno con su tono para el tema oscuro


def test_colores_tiran_lo_que_no_vale():
    c = normalizar({"colores": [
        {"id": "c1", "nombre": "Rojo", "claro": "#cc0000", "oscuro": "#ff9999"},
        {"id": "c2", "claro": "#0000cc", "oscuro": "azul"},   # oscuro malo -> el claro
        {"id": "c3", "claro": "red; } * {"},                   # no es un color
        {"id": "c1", "claro": "#00cc00"},                      # repetido
        {"id": "x y", "claro": "#00cc00"},                     # id con espacio
    ]})["colores"]
    assert [x["id"] for x in c] == ["c1", "c2"]
    assert c[1] == {"id": "c2", "nombre": "c2", "claro": "#0000cc", "oscuro": "#0000cc"}


def test_css_de_los_colores():
    css = css_de_datos(DATOS_POR_DEFECTO)
    assert '#editor [data-c="c1"] { color: #c62828; }' in css
    assert ':root.tema-oscuro #editor [data-c="c1"] { color: #ff8a80; }' in css


def test_lo_del_tema_oscuro_solo_en_pantalla():
    """Al exportar el PDF con el tema oscuro puesto, el papel es blanco: ahí
    tienen que salir el color claro y el resaltado sin transparencia."""
    css = css_de_datos(DATOS_POR_DEFECTO)
    pantalla = css.split("@media screen {", 1)[1]
    fuera = css.split("@media screen {", 1)[0]
    assert ":root.tema-oscuro" not in fuera
    assert pantalla.count(":root.tema-oscuro") == 8      # 4 resaltados + 4 colores


def test_el_archivo_lleva_los_colores(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), '<span data-c="c2">青</span><s>消</s>')
    html, datos = load(str(f))
    assert html == '<span data-c="c2">青</span><s>消</s>'
    assert datos["colores"] == COLORES_POR_DEFECTO
    crudo = f.read_text(encoding="utf-8")
    assert '#editor [data-c="c2"] { color: #1565c0; }' in crudo
    assert "letter-spacing: normal" in crudo           # la lectura, sin espaciado


def test_un_documento_de_la_6c_se_abre(tmp_path):
    """Sin colores ni propiedades nuevas: se rellenan; sus estilos se respetan."""
    f = tmp_path / "doc.html"
    viejo = {"resaltados": OTROS_DATOS["resaltados"],
             "estilos": [{"id": "normal", "nombre": "Normal", "tamano": 14}]}
    save(str(f), "texto", viejo)
    _html, datos = load(str(f))
    assert [e["id"] for e in datos["estilos"]] == ["normal"]   # no se le añaden los nuevos
    assert datos["estilos"][0]["primera"] == 0
    assert datos["colores"] == COLORES_POR_DEFECTO


# ---------- Fase 6f ----------

def test_el_archivo_lleva_kinsoku_y_cifras_en_horizontal(tmp_path):
    """El HTML guardado (y el exportado) parte las líneas y pone el 縦中横 igual que el editor."""
    f = tmp_path / "doc.html"
    src = '<div>平成<span class="tcy">12</span>年</div>'
    save(str(f), src)
    assert load(str(f))[0] == src
    crudo = f.read_text(encoding="utf-8")
    assert "line-break: strict" in crudo
    assert ".tcy { text-combine-upright: all; }" in crudo


# ---------- Fase 6g ----------

def test_furigana_por_defecto_y_acotado():
    assert DATOS_POR_DEFECTO["furigana"] == 50
    assert normalizar({"furigana": 45})["furigana"] == 45
    assert normalizar({"furigana": 30})["furigana"] == 40       # se acota
    assert normalizar({"furigana": 90})["furigana"] == 60
    assert normalizar({"furigana": 52.6})["furigana"] == 53     # entero
    for malo in ("grande", None, True, [], float("nan")):
        assert normalizar({"furigana": malo})["furigana"] == 50


def test_un_documento_viejo_tiene_furigana_al_50(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"resaltados": OTROS_DATOS["resaltados"]})
    crudo = f.read_text(encoding="utf-8")
    datos = json.loads(crudo.split('id="furiedit-datos">', 1)[1].split("</script>", 1)[0])
    datos.pop("furigana")  # como los de antes de la 6g
    f.write_text(crudo.replace(crudo.split('id="furiedit-datos">', 1)[1].split("</script>", 1)[0],
                               json.dumps(datos, ensure_ascii=False)), encoding="utf-8")
    assert load(str(f))[1]["furigana"] == 50


def test_css_del_tamano_del_furigana():
    assert "#editor rt { font-size: 0.5em; }" in css_de_datos(DATOS_POR_DEFECTO)
    assert "#editor rt { font-size: 0.45em; }" in css_de_datos({"furigana": 45})
    assert "#editor rt { font-size: 0.6em; }" in css_de_datos({"furigana": 60})


def test_el_archivo_lleva_el_tamano_del_furigana(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "<ruby>漢<rt>かん</rt></ruby>", {"furigana": 55})
    crudo = f.read_text(encoding="utf-8")
    assert "#editor rt { font-size: 0.55em; }" in crudo
    assert load(str(f))[1]["furigana"] == 55


def test_interlineado_minimo_segun_el_furigana():
    from furiedit.document import INTERLINEADO_MIN, interlineado_minimo
    assert interlineado_minimo(50) == INTERLINEADO_MIN == 1.8
    assert interlineado_minimo(55) == 1.9
    assert interlineado_minimo(60) == 2.0
    assert interlineado_minimo(40) == 1.8   # no baja del mínimo que se guarda


def test_con_furigana_grande_el_interlineado_sube():
    estilos = [{"id": "normal", "interlineado": 1.8}, {"id": "cita", "interlineado": 2.5}]
    css = css_de_datos({"estilos": estilos, "furigana": 60})
    assert "#editor { " in css and "line-height: 2;" in css       # 1,8 -> 2,0
    assert "line-height: 2.5" in css                               # el que ya cabe, igual
    # Lo guardado no cambia: si el furigana vuelve al 50 %, vuelve el 1,8.
    assert normalizar({"estilos": estilos, "furigana": 60})["estilos"][0]["interlineado"] == 1.8
    assert "line-height: 1.8" in css_de_datos({"estilos": estilos, "furigana": 50})


def test_el_archivo_lleva_el_salto_de_pagina(tmp_path):
    f = tmp_path / "doc.html"
    src = '<div>一</div><div class="salto"></div><div>二</div>'
    save(str(f), src)
    assert load(str(f))[0] == src
    crudo = f.read_text(encoding="utf-8")
    assert ".salto { break-after: page;" in crudo
    assert "@media print { .salto { border: 0; height: 0; margin: 0; } }" in crudo


# ---------- importar texto plano (Fase 6g) ----------

from furiedit.document import decodificar, importar_texto, texto_a_html  # noqa: E402

JAPONES = "日本語のテキスト。①と髙橋さん"   # ① y 髙: solo en cp932, no en Shift-JIS a secas


def test_importar_utf8(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes((JAPONES + "\n二行目\n").encode("utf-8"))
    assert importar_texto(str(f)) == (f"<div>{JAPONES}</div><div>二行目</div>", "UTF-8")


def test_importar_utf8_con_bom(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(("\ufeff" + JAPONES).encode("utf-8"))
    assert importar_texto(str(f)) == (f"<div>{JAPONES}</div>", "UTF-8 (con BOM)")


def test_importar_shift_jis(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes((JAPONES + "\r\n\r\n終わり\r\n").encode("cp932"))
    html, codificacion = importar_texto(str(f))
    assert codificacion == "Shift-JIS"
    assert html == f"<div>{JAPONES}</div><div><br></div><div>終わり</div>"


def test_importar_utf16_con_bom(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(JAPONES.encode("utf-16"))     # con BOM, como el Bloc de notas antiguo
    assert importar_texto(str(f)) == (f"<div>{JAPONES}</div>", "UTF-16")


def test_utf8_primero():
    # Texto que sería Shift-JIS válido también: manda UTF-8.
    assert decodificar("アイウ".encode("utf-8")) == ("アイウ", "UTF-8")
    assert decodificar(b"abc") == ("abc", "UTF-8")


def test_ni_utf8_ni_shift_jis():
    texto, codificacion = decodificar("あ".encode("cp932") + b"\x81")  # 0x81 sin su segundo byte
    assert texto.startswith("あ") and "\ufffd" in texto
    assert codificacion.startswith("Shift-JIS") and "no se pudieron leer" in codificacion


def test_texto_a_html_escapa_y_respeta_espacios():
    assert texto_a_html("a<b>&c\n　字下げ\n\tx") == (
        "<div>a&lt;b&gt;&amp;c</div><div>　字下げ</div><div>\tx</div>")


def test_texto_a_html_vacio_y_saltos():
    assert texto_a_html("") == ""
    assert texto_a_html("\n") == ""                     # solo el salto del final
    assert texto_a_html("a\r\rb") == "<div>a</div><div><br></div><div>b</div>"  # Mac antiguo
    assert texto_a_html("a\n\n") == "<div>a</div><div><br></div>"


def test_el_texto_importado_se_guarda_y_se_lee_igual(tmp_path):
    from furiedit.export import to_text
    original = f"{JAPONES}\n\n　二行目 con <etiquetas> & cosas\n"
    f = tmp_path / "a.txt"
    f.write_bytes(original.encode("cp932", errors="ignore"))
    html, _ = importar_texto(str(f))
    assert to_text(html) == original


# ---------- numeración de las páginas (Fase 6h, RF-41) ----------

from furiedit.document import NUMERACION_POR_DEFECTO, numero_con_formato, texto_numero  # noqa: E402


def test_sin_la_clave_no_hay_numeracion(tmp_path):
    """Un documento antiguo (sin la clave) y uno nuevo se abren sin numeración."""
    assert DATOS_POR_DEFECTO["numeracion"] == NUMERACION_POR_DEFECTO
    assert NUMERACION_POR_DEFECTO["activa"] is False
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"resaltados": OTROS_DATOS["resaltados"]})
    crudo = f.read_text(encoding="utf-8")
    json_crudo = crudo.split('id="furiedit-datos">', 1)[1].split("</script>", 1)[0]
    datos = json.loads(json_crudo)
    datos.pop("numeracion")  # como los de antes de la 6h
    f.write_text(crudo.replace(json_crudo, json.dumps(datos, ensure_ascii=False)), encoding="utf-8")
    assert load(str(f))[1]["numeracion"] == NUMERACION_POR_DEFECTO


def test_numeracion_valida():
    buena = {"activa": True, "posicion": "arriba-derecha", "formato": "kanji", "inicio": 9,
             "primera": False, "prefijo": "- ", "sufijo": " -", "total": True}
    assert normalizar({"numeracion": buena})["numeracion"] == buena
    # Lo que falta se rellena con lo de por defecto.
    assert normalizar({"numeracion": {"activa": True}})["numeracion"] == {**NUMERACION_POR_DEFECTO, "activa": True}


def test_numeracion_tira_lo_que_no_vale():
    mala = {"activa": "sí", "posicion": "en medio", "formato": "romano", "inicio": "9",
            "primera": 0, "prefijo": 5, "sufijo": None, "total": "no"}
    assert normalizar({"numeracion": mala})["numeracion"] == NUMERACION_POR_DEFECTO
    for no_es_un_dict in (None, "abajo", [1, 2], 3):
        assert normalizar({"numeracion": no_es_un_dict})["numeracion"] == NUMERACION_POR_DEFECTO
    # «Empezar en» de 1 a 9999 (el kanji llega hasta ahí), entero.
    assert normalizar({"numeracion": {"inicio": 0}})["numeracion"]["inicio"] == 1
    assert normalizar({"numeracion": {"inicio": -5}})["numeracion"]["inicio"] == 1
    assert normalizar({"numeracion": {"inicio": 123456}})["numeracion"]["inicio"] == 9999
    assert normalizar({"numeracion": {"inicio": 7.6}})["numeracion"]["inicio"] == 8
    for malo in (True, float("nan"), [3]):
        assert normalizar({"numeracion": {"inicio": malo}})["numeracion"]["inicio"] == 1
    # Prefijo y sufijo: en una línea y como mucho 10 caracteres.
    n = normalizar({"numeracion": {"prefijo": "pá\ngi\tna\x00 ", "sufijo": "123456789012345"}})["numeracion"]
    assert n["prefijo"] == "página "
    assert n["sufijo"] == "1234567890"


def test_numeracion_se_guarda_y_no_toca_el_texto(tmp_path):
    f = tmp_path / "doc.html"
    texto = "<div><ruby>漢<rt>かん</rt></ruby>字</div>"
    numeracion = {**NUMERACION_POR_DEFECTO, "activa": True, "formato": "ancho", "inicio": 3}
    save(str(f), texto, {"numeracion": numeracion})
    html, datos = load(str(f))
    assert datos["numeracion"] == numeracion
    assert html == texto


def test_normalizar_conserva_las_otras_claves_con_numeracion():
    datos = normalizar({"furigana": 55, "numeracion": {"activa": True}, "futura": {"x": 1}})
    assert datos["furigana"] == 55
    assert datos["futura"] == {"x": 1}
    assert datos["numeracion"]["activa"] is True


def test_numero_de_pagina_con_formato():
    assert numero_con_formato(12, "arabe") == "12"
    assert numero_con_formato(12, "ancho") == "１２"
    # Como counter(page, japanese-informal).
    for v, kanji in [(1, "一"), (10, "十"), (11, "十一"), (20, "二十"), (99, "九十九"), (100, "百"),
                     (101, "百一"), (110, "百十"), (1000, "千"), (1234, "千二百三十四"), (2005, "二千五"),
                     (9999, "九千九百九十九")]:
        assert numero_con_formato(v, "kanji") == kanji
    assert numero_con_formato(10000, "kanji") == "10000"


def test_texto_del_numero_de_pagina():
    n = {**NUMERACION_POR_DEFECTO, "activa": True}
    assert [texto_numero(n, k, 3) for k in range(3)] == ["1", "2", "3"]
    assert texto_numero({**n, "activa": False}, 0, 3) == ""
    portada = {**n, "primera": False, "inicio": 9, "prefijo": "- ", "sufijo": " -"}
    assert [texto_numero(portada, k, 3) for k in range(3)] == ["", "- 10 -", "- 11 -"]
    # El total es el número de hojas, como counter(pages) en el PDF.
    assert texto_numero({**n, "total": True}, 0, 12) == "1 / 12"
    assert texto_numero({**n, "total": True, "inicio": 9}, 2, 3) == "11 / 3"
    assert texto_numero({**n, "total": True, "formato": "kanji"}, 1, 12) == "二 / 十二"


def test_sin_numeracion_no_hay_regla_page():
    assert "@page" not in css_de_datos(DATOS_POR_DEFECTO)
    assert "@page" not in css_de_datos({"numeracion": {"activa": False, "total": True}})


def test_css_de_la_numeracion():
    css = css_de_datos({"numeracion": {"activa": True}})
    assert "@page { @bottom-center { content: counter(page, decimal); font: 14px/1 " in css
    assert "@page :first" not in css and "@counter-style" not in css
    cajas = {"abajo-centro": "bottom-center", "abajo-derecha": "bottom-right", "abajo-izquierda": "bottom-left",
             "arriba-centro": "top-center", "arriba-derecha": "top-right"}
    for posicion, caja in cajas.items():
        assert f"@page {{ @{caja} {{" in css_de_datos({"numeracion": {"activa": True, "posicion": posicion}})
    assert "counter(page, japanese-informal)" in css_de_datos({"numeracion": {"activa": True, "formato": "kanji"}})
    ancho = css_de_datos({"numeracion": {"activa": True, "formato": "ancho"}})
    assert '@counter-style furiedit-ancho { system: numeric; symbols: "０" "１" "２" "３" "４" "５" "６" "７" "８" "９"; }' in ancho
    assert "counter(page, furiedit-ancho)" in ancho


def test_css_de_la_numeracion_empezar_portada_y_total():
    css = css_de_datos({"numeracion": {"activa": True, "inicio": 9, "primera": False, "total": True,
                                       "prefijo": "- ", "sufijo": " -", "formato": "kanji"}})
    assert ('content: "- " counter(page, japanese-informal) " / " counter(pages, japanese-informal) " -";'
            in css)
    assert "@page :first { counter-set: page 9; @bottom-center { content: none; } }" in css
    assert "@page :first { counter-set: page 3; }" in css_de_datos({"numeracion": {"activa": True, "inicio": 3}})


def test_el_texto_alrededor_del_numero_no_rompe_el_css(tmp_path):
    """El prefijo lo escribe el usuario: comillas, barras y </style> van escapados."""
    css = css_de_datos({"numeracion": {"activa": True, "prefijo": '"</style>', "sufijo": "\\"}})
    assert '"</style>' not in css and "</style>" not in css
    assert r'content: "\22 \3c /style\3e " counter(page, decimal) "\5c ";' in css
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"numeracion": {"activa": True, "prefijo": "</style>"}})
    html, datos = load(str(f))
    assert html == "texto" and datos["numeracion"]["prefijo"] == "</style>"


def test_el_archivo_lleva_la_numeracion(tmp_path):
    f = tmp_path / "doc.html"
    save(str(f), "texto", {"numeracion": {"activa": True, "posicion": "abajo-derecha"}})
    crudo = f.read_text(encoding="utf-8")
    assert "@page { @bottom-right { content: counter(page, decimal);" in crudo
