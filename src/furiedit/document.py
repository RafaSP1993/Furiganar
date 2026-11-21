"""Abrir y guardar documentos: HTML estándar con <ruby>. No importa Qt.

Desde la Fase 6c el archivo lleva, además del texto, los **datos del
documento** (los resaltados con nombre, los estilos de párrafo y, desde la 6e,
los colores de texto con nombre) en un `<script
type="application/json">` dentro del `<head>`, y un `<style>` generado a partir
de ellos. Dos ventajas: el archivo se ve bien en cualquier navegador, y
renombrar un resaltado, cambiarle el color o retocar un estilo no toca el
texto, solo la tabla: en el texto va únicamente el id
(`<mark data-r="r1">`, `<div class="e-titulo1">`, `<span data-c="c1">`).

`css_de_datos` es una función pura (datos -> texto CSS) y se usa en los dos
sitios: para el `<style>` del archivo y para el `<style>` de la vista, que
Python le pasa al editor (`aplicarCSSDatos`). Así no hay dos CSS que puedan
acabar diciendo cosas distintas.

Desde la 6g los datos llevan también el tamaño del furigana (`furigana`, en %
de la letra) y aquí está `importar_texto` (Archivo → Importar texto…). Desde la
6h, la numeración de las páginas (`numeracion`, RF-41).
"""
import codecs
import copy
import html as html_mod
import json
import re
import unicodedata
from pathlib import Path

START = '<div id="editor">'
END = "</div></body></html>"
DATOS_INI = '<script type="application/json" id="furiedit-datos">'
DATOS_FIN = "</script>"

# Resaltados de un documento nuevo: cuatro colores suaves con nombres
# genéricos, que el usuario renombra («Rojo: adjetivos», «Verde: vocabulario
# nuevo»…) en Formato → Editar resaltados.
RESALTADOS_POR_DEFECTO = [
    {"id": "r1", "nombre": "Amarillo", "color": "#ffe9a8"},
    {"id": "r2", "nombre": "Verde", "color": "#cdebc5"},
    {"id": "r3", "nombre": "Azul", "color": "#cfe2f7"},
    {"id": "r4", "nombre": "Rosa", "color": "#f8d4e0"},
]

# Colores del texto de un documento nuevo (Fase 6e). Cada uno tiene dos
# tonos: el del tema claro (y sepia, y el PDF) y el del oscuro, más claro, para
# que se lea sobre fondo oscuro. En el texto va solo el id: <span data-c="c1">.
COLORES_POR_DEFECTO = [
    {"id": "c1", "nombre": "Rojo", "claro": "#c62828", "oscuro": "#ff8a80"},
    {"id": "c2", "nombre": "Azul", "claro": "#1565c0", "oscuro": "#82b1ff"},
    {"id": "c3", "nombre": "Verde", "claro": "#2e7d32", "oscuro": "#a5d6a7"},
    {"id": "c4", "nombre": "Gris", "claro": "#6d6d6d", "oscuro": "#b5b5b5"},
]

# Estilos de párrafo de un documento nuevo, como en Word (por documento, sin
# plantillas globales). «normal» es la base: su fuente y su tamaño son los del
# documento, y los demás estilos heredan lo que no digan (fuente vacía o
# tamaño 0). Los tamaños van en puntos; el espacio y las sangrías, en em.
ESTILOS_POR_DEFECTO = [
    {"id": "normal", "nombre": "Normal", "tamano": 15},
    {"id": "titulo1", "nombre": "Título 1", "tamano": 26, "negrita": True,
     "antes": 1.2, "despues": 0.5},
    {"id": "titulo2", "nombre": "Título 2", "tamano": 20, "negrita": True,
     "antes": 1.0, "despues": 0.4},
    # 字下げ: la primera línea entra un carácter, como se abre un párrafo en japonés.
    {"id": "jisage", "nombre": "Párrafo con 字下げ", "primera": 1.0},
    {"id": "centrado", "nombre": "Centrado", "alineacion": "centro"},
    {"id": "derecha", "nombre": "Derecha", "alineacion": "derecha"},
    {"id": "cita", "nombre": "Cita", "sangria": 2.0, "antes": 0.6, "despues": 0.6},
    {"id": "nota", "nombre": "Nota", "tamano": 12, "antes": 0.4, "despues": 0.4},
]

# Lo que guarda un estilo, con su valor cuando no se dice nada. Un estilo
# completo es esto más id y nombre.
ESTILO_VACIO = {
    "fuente": "",          # "" = la de Normal
    "tamano": 0,           # 0 = el de Normal
    "negrita": False,
    "subrayado": False,
    "bouten": False,
    "color": "",           # "" = el del tema (así se lee en claro y en oscuro)
    "alineacion": "izquierda",
    "sangria": 0,          # em, todo el párrafo
    "primera": 0,          # em, solo la primera línea (字下げ)
    "interlineado": 0,     # veces el tamaño de la letra; 0 = el de Normal (o el del editor)
    "espaciado": 0,        # em entre caracteres (文字間隔); 0 = el de Normal
    "antes": 0,            # em de espacio antes del párrafo
    "despues": 0,          # em de espacio después
}
# El interlineado no baja de aquí: por debajo, el furigana (la mitad de la
# letra, encima) choca con la línea de arriba.
INTERLINEADO_MIN, INTERLINEADO_MAX = 1.8, 4.0
# Espaciado entre caracteres: un poco más estrecho o bastante más ancho.
ESPACIADO_MIN, ESPACIADO_MAX = -0.2, 1.0
# Tamaño del furigana (Fase 6g), en % de la letra de su palabra. Lo normal en
# los libros es la mitad; se deja elegir entre 40 y 60 %.
FURIGANA_MIN, FURIGANA_MAX, FURIGANA_NORMAL = 40, 60, 50


# Numeración de las páginas (Fase 6h, RF-41). Es del documento porque cambia
# el PDF. Un documento sin la clave (los de antes y los nuevos) no se numera.
# posicion: la caja de margen de @page; formato: arabe (1), ancho (１) o kanji
# (一, como japanese-informal); inicio: el número de la primera hoja; primera:
# si la primera hoja lleva número; prefijo y sufijo: texto alrededor («- 1 -»);
# total: añade « / » y el número de hojas («1 / 12»).
POSICIONES_NUMERO = ("abajo-centro", "abajo-derecha", "abajo-izquierda", "arriba-centro", "arriba-derecha")
FORMATOS_NUMERO = ("arabe", "ancho", "kanji")
NUMERO_INICIO_MAX = 9999  # el formato en kanji llega hasta 九千九百九十九
NUMERO_TEXTO_MAX = 10     # caracteres del prefijo y del sufijo
# El número en el PDF (y al imprimir el HTML guardado) va en la caja de margen
# de @page; los márgenes los pone la exportación (QPageLayout, 15 mm). Con la
# misma letra que el número de las hojas del modo página (#hojas .numero en
# editor.html, que usa --fuente): la prueba de Chrome comprueba que coinciden.
FUENTE_NUMERO = ('"BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", '
                 '"Noto Serif CJK JP", "Hiragino Mincho ProN", serif')
TAMANO_NUMERO_PX = 14
CAJAS_NUMERO = {"abajo-centro": "bottom-center", "abajo-derecha": "bottom-right",
                "abajo-izquierda": "bottom-left", "arriba-centro": "top-center",
                "arriba-derecha": "top-right"}
ESTILOS_NUMERO = {"arabe": "decimal", "ancho": "furiedit-ancho", "kanji": "japanese-informal"}
NUMERACION_POR_DEFECTO = {
    "activa": False,
    "posicion": "abajo-centro",
    "formato": "arabe",
    "inicio": 1,
    "primera": True,
    "prefijo": "",
    "sufijo": "",
    "total": False,
}


def interlineado_minimo(furigana: int) -> float:
    """El interlineado más bajo con el que el furigana no choca con la línea de
    arriba: 1,8 con el 50 % (INTERLINEADO_MIN) y 0,1 más por cada 5 % de
    furigana (medido en Chrome: el hueco entre la lectura y la línea de arriba
    se queda igual; ver INSTRUCCIONES_UI_UX, 11.3). Por debajo del 50 % no se
    baja de INTERLINEADO_MIN: es el mínimo que se guarda en los estilos."""
    return round(max(INTERLINEADO_MIN, 1.8 + (furigana - FURIGANA_NORMAL) * 0.02), 2)


# Valores lógicos: así valen igual en horizontal y en vertical.
ALINEACIONES = {"izquierda": "start", "centro": "center",
                "derecha": "end", "justificado": "justify"}

# En el tema oscuro el color se pinta con transparencia para que el texto se
# siga leyendo; es el mismo porcentaje para todos los colores.
MEZCLA_OSCURO = 32

# El id y el color acaban dentro del CSS, así que se comprueban: un archivo de
# fuera podría traer cualquier cosa y colarse en la hoja de estilo.
ID_VALIDO = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
COLOR_VALIDO = re.compile(r"^#[0-9A-Fa-f]{3,8}$")

TEMPLATE = (
    """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
"""
    + DATOS_INI
    + "{datos}"
    + DATOS_FIN
    + """
<style>
  body {{ font-family: "Noto Serif JP", "Yu Mincho", "Hiragino Mincho ProN", serif;
         font-size: 20px; line-height: 2.4; padding: 2rem; }}
  /* 禁則処理: ninguna línea empieza por 、。」, kana pequeña (っゃ…) ni ー. */
  #editor {{ white-space: pre-wrap; line-break: strict; }}
  /* 縦中横: de 2 a 4 cifras en una casilla del texto vertical. */
  .tcy {{ text-combine-upright: all; }}
  /* La lectura no hereda los puntos de énfasis ni el espaciado entre caracteres. */
  rt {{ font-size: 0.5em; -webkit-text-emphasis: none; text-emphasis: none;
        letter-spacing: normal; }}
  /* Puntos de énfasis (傍点). Sin esta regla, un <em> se vería en cursiva, que
     en japonés no se usa. La misma regla está en editor.html: esa es la de la
     vista y esta la del documento guardado. */
  em.bouten {{ font-style: normal;
         -webkit-text-emphasis: filled sesame; text-emphasis: filled sesame;
         -webkit-text-emphasis-position: under right; text-emphasis-position: under right; }}
  /* El resaltado no cambia el color de la letra, y se imprime: sin
     print-color-adjust el navegador no pinta los fondos al imprimir. */
  mark {{ color: inherit; background: transparent;
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  /* Salto de página (Fase 6g): una línea en pantalla; al imprimir, la hoja
     acaba ahí y el salto no ocupa nada (CSS probado en la 6h.1). */
  .salto {{ break-after: page; border-top: 1px dashed #999; margin: 1em 0; }}
  @media print {{ .salto {{ border: 0; height: 0; margin: 0; }} }}
{estilo}
</style></head>
<body>"""
    + START
    + "{content}"
    + END
)


def resaltados(datos: dict) -> list[dict]:
    """Los resaltados de unos datos ya normalizados."""
    return datos.get("resaltados", [])


def estilos(datos: dict) -> list[dict]:
    """Los estilos de párrafo de unos datos ya normalizados (Normal primero)."""
    return datos.get("estilos", [])


def normalizar(datos) -> dict:
    """Datos de un archivo cualquiera -> datos usables.

    Lo que no se entiende se descarta (y si no queda nada, se usan los valores
    por defecto). Las claves que no conoce se conservan tal cual, para no
    perder lo que escriba una versión posterior.
    """
    if not isinstance(datos, dict):
        datos = {}
    propias = ("resaltados", "estilos", "colores", "furigana", "numeracion")
    out = {k: v for k, v in datos.items() if k not in propias}
    out["resaltados"] = _resaltados_validos(datos.get("resaltados"))
    out["estilos"] = _estilos_validos(datos.get("estilos"))
    out["colores"] = _colores_validos(datos.get("colores"))
    out["furigana"] = _furigana_valido(datos.get("furigana"))
    out["numeracion"] = _numeracion_valida(datos.get("numeracion"))
    return out


def _numeracion_valida(valor) -> dict:
    """Numeración de las páginas: cada opción que no vale vuelve a su valor por
    defecto. Sin la clave (documento antiguo o nuevo) no hay numeración."""
    n = dict(NUMERACION_POR_DEFECTO)
    if not isinstance(valor, dict):
        return n
    for clave in ("activa", "primera", "total"):
        if isinstance(valor.get(clave), bool):
            n[clave] = valor[clave]
    if valor.get("posicion") in POSICIONES_NUMERO:
        n["posicion"] = valor["posicion"]
    if valor.get("formato") in FORMATOS_NUMERO:
        n["formato"] = valor["formato"]
    inicio = valor.get("inicio")
    if isinstance(inicio, (int, float)) and not isinstance(inicio, bool) and inicio == inicio:
        n["inicio"] = int(round(max(1, min(inicio, NUMERO_INICIO_MAX))))
    for clave in ("prefijo", "sufijo"):
        if isinstance(valor.get(clave), str):
            # Sin saltos de línea ni caracteres de control: va en una línea del margen.
            limpio = "".join(c for c in valor[clave] if not unicodedata.category(c).startswith("C"))
            n[clave] = limpio[:NUMERO_TEXTO_MAX]
    return n


def numero_con_formato(v: int, formato: str) -> str:
    """Un número de página como lo escribe el PDF: 12, １２ o 十二. Es lo mismo
    que hacen numeroConFormato (editor.html) y counter(page, …) en @page."""
    if formato == "ancho":
        return "".join(chr(ord(c) + 0xFEE0) if c.isdigit() else c for c in str(v))
    if formato == "kanji":
        return _numero_kanji(v)
    return str(v)


def _numero_kanji(v: int) -> str:
    """Como counter(page, japanese-informal): 一 … 十 十一 … 百 … 千 (sin 一
    delante de 十, 百 y 千), hasta 9999; más allá, en cifras."""
    if v <= 0 or v > 9999:
        return str(v)
    cifras = "〇一二三四五六七八九"
    s = ""
    for valor, signo in ((1000, "千"), (100, "百"), (10, "十")):
        c = v // valor % 10
        if c:
            s += (cifras[c] if c > 1 else "") + signo
    return s + (cifras[v % 10] if v % 10 else "")


def texto_numero(numeracion: dict, k: int, total: int) -> str:
    """El texto del número de la hoja k (desde 0) de un documento de total
    hojas; "" si esa hoja no lleva número. Lo usa la vista previa del diálogo;
    en pantalla lo escribe el editor (textoNumeroPagina) y en el PDF, @page."""
    n = _numeracion_valida(numeracion)
    if not n["activa"] or (k == 0 and not n["primera"]):
        return ""
    texto = numero_con_formato(n["inicio"] + k, n["formato"])
    if n["total"]:
        texto += " / " + numero_con_formato(total, n["formato"])
    return n["prefijo"] + texto + n["sufijo"]


def _furigana_valido(valor) -> int:
    """Tamaño del furigana en %: un entero entre 40 y 60; si no vale, el 50."""
    if isinstance(valor, bool):
        return FURIGANA_NORMAL
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return FURIGANA_NORMAL
    if n != n:  # «not a number»
        return FURIGANA_NORMAL
    return int(round(max(FURIGANA_MIN, min(n, FURIGANA_MAX))))


def colores(datos: dict) -> list[dict]:
    """Los colores de texto con nombre de unos datos ya normalizados."""
    return datos.get("colores", [])


def _colores_validos(brutos) -> list[dict]:
    """Como los resaltados, pero con dos tonos; sin tono oscuro válido, el claro."""
    buenos, vistos = [], set()
    for bruto in brutos or []:
        if not isinstance(bruto, dict):
            continue
        ident, claro = str(bruto.get("id", "")), str(bruto.get("claro", ""))
        if not ID_VALIDO.match(ident) or not COLOR_VALIDO.match(claro) or ident in vistos:
            continue
        vistos.add(ident)
        oscuro = str(bruto.get("oscuro", ""))
        buenos.append({
            "id": ident,
            "nombre": str(bruto.get("nombre", "")).strip() or ident,
            "claro": claro,
            "oscuro": oscuro if COLOR_VALIDO.match(oscuro) else claro,
        })
    return buenos or copy.deepcopy(COLORES_POR_DEFECTO)


def _resaltados_validos(brutos) -> list[dict]:
    buenos, vistos = [], set()
    for bruto in brutos or []:
        if not isinstance(bruto, dict):
            continue
        ident, color = str(bruto.get("id", "")), str(bruto.get("color", ""))
        if not ID_VALIDO.match(ident) or not COLOR_VALIDO.match(color) or ident in vistos:
            continue
        vistos.add(ident)
        buenos.append({
            "id": ident,
            "nombre": str(bruto.get("nombre", "")).strip() or ident,
            "color": color,
        })
    return buenos or copy.deepcopy(RESALTADOS_POR_DEFECTO)


def _estilos_validos(brutos) -> list[dict]:
    """Estilos usables, con «normal» siempre y siempre el primero."""
    buenos, vistos = [], set()
    for bruto in brutos or []:
        if not isinstance(bruto, dict):
            continue
        ident = str(bruto.get("id", ""))
        if not ID_VALIDO.match(ident) or ident in vistos:
            continue
        vistos.add(ident)
        buenos.append(_estilo(bruto, ident))
    if not buenos:
        return [_estilo(e, e["id"]) for e in ESTILOS_POR_DEFECTO]
    if "normal" not in vistos:
        buenos.insert(0, _estilo(ESTILOS_POR_DEFECTO[0], "normal"))
    else:  # Normal es la base de los demás: va primero
        buenos.sort(key=lambda e: e["id"] != "normal")
    return buenos


def _estilo(bruto: dict, ident: str) -> dict:
    """Un estilo completo: lo que trae el archivo sobre los valores por defecto."""
    out = {"id": ident, "nombre": str(bruto.get("nombre", "")).strip() or ident}
    out.update(copy.deepcopy(ESTILO_VACIO))
    for clave in ("negrita", "subrayado", "bouten"):
        out[clave] = bool(bruto.get(clave, False))
    for clave, maximo in (("tamano", 200), ("sangria", 20), ("primera", 20),
                          ("antes", 20), ("despues", 20)):
        out[clave] = _numero(bruto.get(clave), maximo)
    interlineado = _numero(bruto.get("interlineado"), INTERLINEADO_MAX)
    out["interlineado"] = max(interlineado, INTERLINEADO_MIN) if interlineado else 0
    out["espaciado"] = _numero_con_signo(bruto.get("espaciado"), ESPACIADO_MIN, ESPACIADO_MAX)
    # La fuente acaba dentro del CSS: fuera comillas, llaves y puntos y comas.
    fuente = re.sub(r'["\'\\{};<>]', "", str(bruto.get("fuente", "")))
    out["fuente"] = re.sub(r"\s+", " ", fuente).strip()[:64]
    color = str(bruto.get("color", ""))
    out["color"] = color if COLOR_VALIDO.match(color) else ""
    alineacion = str(bruto.get("alineacion", ""))
    out["alineacion"] = alineacion if alineacion in ALINEACIONES else "izquierda"
    return out


def _numero(valor, maximo: float) -> float:
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return 0
    if n != n or n < 0:  # negativo o «not a number»
        return 0
    return round(min(n, maximo), 2)


def _numero_con_signo(valor, minimo: float, maximo: float) -> float:
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return 0
    if n != n:  # «not a number»
        return 0
    return round(max(minimo, min(n, maximo)), 2)


def css_de_datos(datos: dict) -> str:
    """CSS de los datos del documento. Función pura: entra un dict, sale texto."""
    datos = normalizar(datos)
    lineas, oscuras = [], []
    for r in resaltados(datos):
        selector = f'mark[data-r="{r["id"]}"]'
        lineas.append(f"  {selector} {{ background: {r['color']}; }}")
        # En oscuro, el mismo color pero translúcido.
        oscuras.append(
            f"    :root.tema-oscuro {selector} {{ background: "
            f"color-mix(in srgb, {r['color']} {MEZCLA_OSCURO}%, transparent); }}"
        )
    for c in colores(datos):
        selector = f'#editor [data-c="{c["id"]}"]'
        lineas.append(f"  {selector} {{ color: {c['claro']}; }}")
        oscuras.append(f"    :root.tema-oscuro {selector} {{ color: {c['oscuro']}; }}")
    # Tamaño del furigana: sobre la regla rt de la vista y del archivo.
    lineas.append(f"  #editor rt {{ font-size: {_cifra(datos['furigana'] / 100)}em; }}")
    minimo = interlineado_minimo(datos["furigana"])
    for e in estilos(datos):
        lineas.append(_css_estilo(e, minimo))
    # Lo del tema oscuro (lo pone la clase del tema en la vista; en el archivo
    # guardado no llega a aplicarse) solo en pantalla: al imprimir el PDF con el
    # tema oscuro puesto, el papel es blanco y tiene que salir el tono claro.
    lineas.append("  @media screen {")
    lineas.extend(oscuras)
    lineas.append("  }")
    lineas.extend(_css_numeracion(datos["numeracion"]))
    return "\n".join(lineas)


def _css_numeracion(n: dict) -> list[str]:
    """Los números de página del PDF (RF-41): @page con su caja de margen, como
    los de las hojas del modo página. counter(page) cuenta las páginas del PDF
    y counter(pages) es el total (el número de hojas). En pantalla @page no hace
    nada; en el archivo guardado vale al imprimirlo desde un navegador."""
    if not n["activa"]:
        return []
    estilo = ESTILOS_NUMERO[n["formato"]]
    contenido = f"counter(page, {estilo})"
    if n["total"]:
        contenido += f' " / " counter(pages, {estilo})'
    if n["prefijo"]:
        contenido = f"{_cadena_css(n['prefijo'])} {contenido}"
    if n["sufijo"]:
        contenido = f"{contenido} {_cadena_css(n['sufijo'])}"
    caja = CAJAS_NUMERO[n["posicion"]]
    lineas = []
    if n["formato"] == "ancho":
        cifras = " ".join(f'"{chr(0xFF10 + i)}"' for i in range(10))
        lineas.append(f"  @counter-style furiedit-ancho {{ system: numeric; symbols: {cifras}; }}")
    lineas.append(f"  @page {{ @{caja} {{ content: {contenido}; font: {TAMANO_NUMERO_PX}px/1 {FUENTE_NUMERO}; "
                  "color: #1f1f1f; } }")
    primera = []
    if n["inicio"] != 1:
        primera.append(f"counter-set: page {n['inicio']};")
    if not n["primera"]:
        primera.append(f"@{caja} {{ content: none; }}")
    if primera:
        lineas.append(f"  @page :first {{ {' '.join(primera)} }}")
    return lineas


def _cadena_css(texto: str) -> str:
    """Un texto como cadena de CSS. Las comillas, la barra y < > van escapados:
    el prefijo lo escribe el usuario y acaba dentro de un <style>."""
    return '"' + "".join(f"\\{ord(c):x} " if c in '\\"<>' else c for c in texto) + '"'


def _css_estilo(e: dict, minimo: float = INTERLINEADO_MIN) -> str:
    """Un estilo de párrafo como regla CSS.

    «normal» se escribe sobre `#editor` para que valga también para el texto
    que no está en ningún párrafo; los demás, sobre su clase. Se escriben
    siempre todas las propiedades heredables (negrita, subrayado, puntos,
    alineación) aunque estén desactivadas: si no, un título heredaría de Normal
    el subrayado, por ejemplo. `minimo` es el interlineado más bajo que admite
    el tamaño del furigana del documento (con furigana grande, sube).
    """
    normal = e["id"] == "normal"
    selector = "#editor" if normal else f'#editor .e-{e["id"]}'
    props = []
    if e["fuente"]:
        props.append(f'font-family: "{e["fuente"]}"')
    if e["tamano"]:
        props.append(f'font-size: {_cifra(e["tamano"])}pt')
    props.append(f'font-weight: {700 if e["negrita"] else 400}')
    props.append(f'text-decoration: {"underline" if e["subrayado"] else "none"}')
    marca = "filled sesame" if e["bouten"] else "none"
    props.append(f"-webkit-text-emphasis: {marca}")
    props.append(f"text-emphasis: {marca}")
    if e["bouten"]:
        props.append("-webkit-text-emphasis-position: under right")
        props.append("text-emphasis-position: under right")
    if e["color"]:
        props.append(f'color: {e["color"]}')
    props.append(f'text-align: {ALINEACIONES[e["alineacion"]]}')
    # 字下げ se escribe siempre, también a 0, como la alineación: se hereda, y un
    # título no debe entrar porque Normal entre.
    props.append(f'text-indent: {_cifra(e["primera"])}em')
    if e["interlineado"]:
        props.append(f'line-height: {_cifra(max(e["interlineado"], minimo))}')
    if e["espaciado"]:
        props.append(f'letter-spacing: {_cifra(e["espaciado"])}em')
    # El espacio y la sangría son de cada párrafo; en Normal los pone el
    # «papel» del editor, así que ahí no se tocan.
    if not normal:
        if e["sangria"]:
            props.append(f'padding-inline-start: {_cifra(e["sangria"])}em')
        props.append(f'margin-block: {_cifra(e["antes"])}em {_cifra(e["despues"])}em')
    return f"  {selector} {{ {'; '.join(props)}; }}"


def _cifra(n: float) -> str:
    """15.0 -> «15»; 1.2 -> «1.2» (el CSS no quiere comas decimales)."""
    return f"{n:g}"


def save(path: str, editor_html: str, datos: dict | None = None) -> None:
    """Guarda el contenido del editor como un archivo HTML autocontenido."""
    datos = normalizar(datos)
    Path(path).write_text(
        TEMPLATE.format(
            datos=_json_para_html(datos),
            estilo=css_de_datos(datos),
            content=editor_html,
        ),
        encoding="utf-8",
    )


def load(path: str) -> tuple[str, dict]:
    """Devuelve (contenido del editor, datos del documento).

    Los documentos de antes de la Fase 6c no llevan datos: se abren con los de
    por defecto. Lanza ValueError si el archivo no lo generó save().
    """
    text = Path(path).read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError("El archivo no es un documento de FuriEdit.")
    html = text.split(START, 1)[1].rsplit(END, 1)[0]
    return html, normalizar(_datos_de(text))


def _json_para_html(datos: dict) -> str:
    """JSON para meter dentro de un <script>: sin «<», que cerraría la etiqueta."""
    return json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c")


def _datos_de(text: str):
    if DATOS_INI not in text:
        return None
    crudo = text.split(DATOS_INI, 1)[1].split(DATOS_FIN, 1)[0]
    try:
        return json.loads(crudo)
    except ValueError:
        return None  # datos estropeados: se usan los de por defecto


# ---------- importar texto plano (Fase 6g) ----------

# Codificaciones que se prueban al importar, con el nombre que ve el usuario.
UTF8, UTF8_BOM, UTF16, SHIFT_JIS = "UTF-8", "UTF-8 (con BOM)", "UTF-16", "Shift-JIS"


def decodificar(datos: bytes) -> tuple[str, str]:
    """bytes de un .txt -> (texto, codificación elegida).

    Primero UTF-8 estricto (con o sin BOM); si no lo es, Shift-JIS en su
    variante de Windows (cp932, que añade ①, ㈱, 髙…). Los .txt japoneses
    suelen venir en una de las dos. Un archivo con BOM de UTF-16 (el «Unicode»
    del Bloc de notas antiguo) se lee como tal: con Shift-JIS saldría basura.
    Si ni siquiera es Shift-JIS válido, se lee como Shift-JIS cambiando lo que
    no se entiende por «�», y la codificación lo dice.
    """
    if datos.startswith(codecs.BOM_UTF8):
        return datos[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace"), UTF8_BOM
    if datos.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return datos.decode("utf-16", errors="replace"), UTF16
    try:
        return datos.decode("utf-8"), UTF8
    except UnicodeDecodeError:
        pass
    try:
        return datos.decode("cp932"), SHIFT_JIS
    except UnicodeDecodeError:
        return datos.decode("cp932", errors="replace"), SHIFT_JIS + " (con caracteres que no se pudieron leer)"


def texto_a_html(texto: str) -> str:
    """Texto plano -> contenido del editor: un <div> por línea, como los que
    crea el editor al pulsar Intro (una línea vacía es <div><br></div>).
    El salto del final del archivo no se convierte en una línea vacía."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    if texto.endswith("\n"):
        texto = texto[:-1]
    if not texto:
        return ""
    # html.escape: < > & dejan de ser etiquetas; las comillas no hace falta.
    return "".join(
        f"<div>{html_mod.escape(linea, quote=False)}</div>" if linea else "<div><br></div>"
        for linea in texto.replace("\u200b", "").split("\n")
    )


def importar_texto(path: str) -> tuple[str, str]:
    """Lee un .txt -> (contenido del editor, codificación elegida).
    Sin furigana: se le pone después con Furigana → Añadir furigana."""
    texto, codificacion = decodificar(Path(path).read_bytes())
    return texto_a_html(texto), codificacion


# Datos de un documento nuevo, ya completos: es lo que devuelve load() al abrir
# un archivo que no los lleva.
DATOS_POR_DEFECTO = normalizar({})
