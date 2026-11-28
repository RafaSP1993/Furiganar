"""Generación compartida de CSS (datos del documento, numeración y análisis WCAG). No importa Qt."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, cast

from ..schemas import (
    ALINEACIONES,
    FURIGANA_NORMAL,
    INTERLINEADO_MIN,
    DocumentoDatos,
)

FUENTE_NUMERO = (
    '"BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", '
    '"Noto Serif CJK JP", "Hiragino Mincho ProN", serif'
)
TAMANO_NUMERO_PX = 14
CAJAS_NUMERO = {
    "abajo-centro": "bottom-center",
    "abajo-derecha": "bottom-right",
    "abajo-izquierda": "bottom-left",
    "arriba-centro": "top-center",
    "arriba-derecha": "top-right",
}
ESTILOS_NUMERO = {"arabe": "decimal", "ancho": "furiedit-ancho", "kanji": "japanese-informal"}
MEZCLA_OSCURO = 32

# Categorías gramaticales: (clave, nombre, color en temas claros, color en tema oscuro).
CATEGORIAS: list[tuple[str, str, str, str]] = [
    ("verbo", "Verbo", "#e03131", "#ff8787"),
    ("adjetivo-i", "Adjetivo -i", "#f08c00", "#ffc078"),
    ("adjetivo-na", "Adjetivo -na", "#f2b705", "#ffe066"),
    ("adverbio", "Adverbio", "#2f9e44", "#8ce99a"),
    ("sustantivo", "Sustantivo", "#1c7ed6", "#74c0fc"),
    ("nombre-propio", "Nombre propio", "#5f3dc4", "#b197fc"),
    ("numero", "Número", "#0c8599", "#63e6be"),
    ("pronombre", "Pronombre personal", "#d6336c", "#faa2c1"),
    ("demostrativo", "Demostrativo", "#ae3ec9", "#e599f7"),
    ("adnominal", "Adnominal", "#a0652a", "#e0a96d"),
    ("conjuncion", "Conjunción", "#74870f", "#c0d460"),
    ("interjeccion", "Interjección", "#15aabf", "#66d9e8"),
    ("particula", "Partícula", "#868e96", "#ced4da"),
    ("auxiliar", "Auxiliar", "#82c91e", "#c0eb75"),
]
CLAVES: list[str] = [c[0] for c in CATEGORIAS]

# Papel y tinta de cada tema: los mismos --papel y --tinta de editor.html.
TEMAS = {
    "claro": ("#fcfbf8", "#1f1f1f"),
    "sepia": ("#f6eedc", "#3b2f22"),
    "oscuro": ("#242427", "#e6e3dc"),
}
ALFA_FONDO = {"claro": 0.30, "sepia": 0.30, "oscuro": 0.32}
CONTRASTE_TRAZO = 3.0  # mínimo para el subrayado (WCAG, elementos que no son texto)


def interlineado_minimo(furigana: int) -> float:
    """Interlineado mínimo para que el furigana no choque con la línea superior."""
    return round(max(INTERLINEADO_MIN, 1.8 + (furigana - FURIGANA_NORMAL) * 0.02), 2)


def _cifra(n: float) -> str:
    """15.0 -> «15»; 1.2 -> «1.2» (el CSS no quiere comas decimales)."""
    return f"{n:g}"


def _cadena_css(texto: str) -> str:
    """Un texto como cadena de CSS. Las comillas, la barra y < > van escapados."""
    return '"' + "".join(f"\\{ord(c):x} " if c in '\\"<>' else c for c in texto) + '"'


def _css_numeracion(n: dict[str, Any]) -> list[str]:
    """Los números de página del PDF (RF-41): @page con su caja de margen."""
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
    lineas: list[str] = []
    if n["formato"] == "ancho":
        cifras = " ".join(f'"{chr(0xFF10 + i)}"' for i in range(10))
        lineas.append(f"  @counter-style furiedit-ancho {{ system: numeric; symbols: {cifras}; }}")
    lineas.append(
        f"  @page {{ @{caja} {{ content: {contenido}; font: {TAMANO_NUMERO_PX}px/1 {FUENTE_NUMERO}; "
        "color: #1f1f1f; } }"
    )
    primera: list[str] = []
    if n["inicio"] != 1:
        primera.append(f"counter-set: page {n['inicio']};")
    if not n["primera"]:
        primera.append(f"@{caja} {{ content: none; }}")
    if primera:
        lineas.append(f"  @page :first {{ {' '.join(primera)} }}")
    return lineas


def _css_estilo(e: dict[str, Any], minimo: float = INTERLINEADO_MIN) -> str:
    """Un estilo de párrafo como regla CSS."""
    normal = e["id"] == "normal"
    selector = "#editor" if normal else f'#editor .e-{e["id"]}'
    props: list[str] = []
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
    props.append(f'text-indent: {_cifra(e["primera"])}em')
    if e["interlineado"]:
        props.append(f'line-height: {_cifra(max(e["interlineado"], minimo))}')
    if e["espaciado"]:
        props.append(f'letter-spacing: {_cifra(e["espaciado"])}em')
    if not normal:
        if e["sangria"]:
            props.append(f'padding-inline-start: {_cifra(e["sangria"])}em')
        props.append(f'margin-block: {_cifra(e["antes"])}em {_cifra(e["despues"])}em')
    return f"  {selector} {{ {'; '.join(props)}; }}"


def css_de_datos(datos: dict[str, Any] | None) -> str:
    """CSS de los datos del documento. Función pura: entra un dict, sale texto."""
    modelo = DocumentoDatos.desde_bruto(datos)
    lineas: list[str] = []
    oscuras: list[str] = []
    for r in modelo.resaltados:
        selector = f'mark[data-r="{r.id}"]'
        lineas.append(f"  {selector} {{ background: {r.color}; }}")
        oscuras.append(
            f"    :root.tema-oscuro {selector} {{ background: "
            f"color-mix(in srgb, {r.color} {MEZCLA_OSCURO}%, transparent); }}"
        )
    for c in modelo.colores:
        selector = f'#editor [data-c="{c.id}"]'
        lineas.append(f"  {selector} {{ color: {c.claro}; }}")
        oscuras.append(f"    :root.tema-oscuro {selector} {{ color: {c.oscuro}; }}")
    lineas.append(f"  #editor rt {{ font-size: {_cifra(modelo.furigana / 100)}em; }}")
    minimo = interlineado_minimo(modelo.furigana)
    for e in modelo.estilos:
        lineas.append(_css_estilo(e.model_dump(), minimo))
    lineas.append("  @media screen {")
    lineas.extend(oscuras)
    lineas.append("  }")
    lineas.extend(_css_numeracion(modelo.numeracion.model_dump()))
    return "\n".join(lineas)


def _rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return (r, g, b)


def _hex(rgb: Iterable[float]) -> str:
    return "#" + "".join(f"{round(max(0, min(255, c))):02x}" for c in rgb)


def luminancia(color: str) -> float:
    def canal(c: int) -> float:
        x = c / 255.0
        return cast(float, x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)

    r, g, b = (canal(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mezcla(color: str, fondo: str, alfa: float) -> str:
    """Color que se ve al poner color con transparencia alfa sobre fondo."""
    return _hex(alfa * c + (1 - alfa) * f for c, f in zip(_rgb(color), _rgb(fondo), strict=True))


def color_tema(clave: str, tema: str) -> str:
    _c, _n, claro, oscuro = next(c for c in CATEGORIAS if c[0] == clave)
    return oscuro if tema == "oscuro" else claro


def fondo(clave: str, tema: str) -> str:
    """Fondo de color con transparencia (#rrggbbaa)."""
    return color_tema(clave, tema) + f"{round(ALFA_FONDO[tema] * 255):02x}"


def trazo(clave: str, tema: str) -> str:
    """Color del subrayado: el de la categoría, oscurecido (o aclarado en el tema oscuro)."""
    color, papel = color_tema(clave, tema), TEMAS[tema][0]
    hacia = "#ffffff" if tema == "oscuro" else "#000000"
    paso = 0.0
    while contraste(color, papel) < CONTRASTE_TRAZO and paso < 1:
        paso += 0.05
        color = mezcla(hacia, color_tema(clave, tema), paso)
    return color


def css_analisis() -> str:
    """CSS de los colores del análisis. Solo en pantalla: el PDF sale sin análisis."""
    reglas = []
    for clave, *_ in CATEGORIAS:
        h = f"::highlight(g-{clave})"
        reglas.append(f":root {h} {{ background-color: {fondo(clave, 'claro')}; }}")
        reglas.append(f":root.tema-sepia {h} {{ background-color: {fondo(clave, 'sepia')}; }}")
        reglas.append(f":root.tema-oscuro {h} {{ background-color: {fondo(clave, 'oscuro')}; }}")
    for clave, *_ in CATEGORIAS:
        h = f"::highlight(g-{clave})"
        for tema, raiz in [("claro", ":root"), ("sepia", ":root.tema-sepia"), ("oscuro", ":root.tema-oscuro")]:
            reglas.append(
                f"{raiz}.analisis-subrayado:not(.vertical) {h} {{ background-color: transparent; "
                f"text-decoration: underline 0.12em {trazo(clave, tema)}; }}"
            )
    return "@media screen {\n  " + "\n  ".join(reglas) + "\n}\n"
