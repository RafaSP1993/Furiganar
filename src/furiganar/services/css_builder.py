"""Shared CSS generation (document data, numbering, and WCAG analysis). Does not import Qt."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, cast

from ..schemas import (
    ALIGNMENTS,
    FURIGANA_NORMAL,
    LINE_HEIGHT_MIN,
    DocumentData,
)

NUMBER_FONT = (
    '"BIZ UDMincho Medium", "BIZ UDMincho", "Yu Mincho", "Noto Serif JP", '
    '"Noto Serif CJK JP", "Hiragino Mincho ProN", serif'
)
NUMBER_SIZE_PX = 14
NUMBER_BOXES = {
    "abajo-centro": "bottom-center",
    "abajo-derecha": "bottom-right",
    "abajo-izquierda": "bottom-left",
    "arriba-centro": "top-center",
    "arriba-derecha": "top-right",
}
NUMBER_STYLES = {"arabe": "decimal", "ancho": "furiganar-ancho", "kanji": "japanese-informal"}
DARK_BLEND = 32

CATEGORIES: list[tuple[str, str, str, str]] = [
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
CATEGORY_KEYS: list[str] = [category[0] for category in CATEGORIES]

THEMES = {
    "claro": ("#fcfbf8", "#1f1f1f"),
    "sepia": ("#f6eedc", "#3b2f22"),
    "oscuro": ("#242427", "#e6e3dc"),
}
BACKGROUND_ALPHA = {"claro": 0.30, "sepia": 0.30, "oscuro": 0.32}
STROKE_CONTRAST = 3.0


def minimum_line_height(furigana: int) -> float:
    """Return the minimum line height so furigana does not hit the line above."""
    return round(max(LINE_HEIGHT_MIN, 1.8 + (furigana - FURIGANA_NORMAL) * 0.02), 2)


def _number(value: float) -> str:
    """Return 15.0 as "15" and 1.2 as "1.2" (CSS does not accept decimal commas)."""
    return f"{value:g}"


def _css_string(text: str) -> str:
    """Return text as a CSS string; quotes, backslash, and < > are escaped."""
    return '"' + "".join(f"\\{ord(char):x} " if char in '\\"<>' else char for char in text) + '"'


def _numbering_css(numbering: dict[str, Any]) -> list[str]:
    """Return PDF page numbers: ``@page`` with its margin box."""
    if not numbering["activa"]:
        return []
    style = NUMBER_STYLES[numbering["formato"]]
    content = f"counter(page, {style})"
    if numbering["total"]:
        content += f' " / " counter(pages, {style})'
    if numbering["prefijo"]:
        content = f"{_css_string(numbering['prefijo'])} {content}"
    if numbering["sufijo"]:
        content = f"{content} {_css_string(numbering['sufijo'])}"
    box = NUMBER_BOXES[numbering["posicion"]]
    lines: list[str] = []
    if numbering["formato"] == "ancho":
        digits = " ".join(f'"{chr(0xFF10 + index)}"' for index in range(10))
        lines.append(f"  @counter-style furiganar-ancho {{ system: numeric; symbols: {digits}; }}")
    lines.append(
        f"  @page {{ @{box} {{ content: {content}; font: {NUMBER_SIZE_PX}px/1 {NUMBER_FONT}; "
        "color: #1f1f1f; } }"
    )
    first: list[str] = []
    if numbering["inicio"] != 1:
        first.append(f"counter-set: page {numbering['inicio']};")
    if not numbering["primera"]:
        first.append(f"@{box} {{ content: none; }}")
    if first:
        lines.append(f"  @page :first {{ {' '.join(first)} }}")
    return lines


def _style_css(style: dict[str, Any], minimum: float = LINE_HEIGHT_MIN) -> str:
    """Return one paragraph style as a CSS rule."""
    normal = style["id"] == "normal"
    selector = "#editor" if normal else f'#editor .e-{style["id"]}'
    properties: list[str] = []
    if style["fuente"]:
        properties.append(f'font-family: "{style["fuente"]}"')
    if style["tamano"]:
        properties.append(f'font-size: {_number(style["tamano"])}pt')
    properties.append(f'font-weight: {700 if style["negrita"] else 400}')
    properties.append(f'text-decoration: {"underline" if style["subrayado"] else "none"}')
    mark = "filled sesame" if style["bouten"] else "none"
    properties.append(f"-webkit-text-emphasis: {mark}")
    properties.append(f"text-emphasis: {mark}")
    if style["bouten"]:
        properties.append("-webkit-text-emphasis-position: under right")
        properties.append("text-emphasis-position: under right")
    if style["color"]:
        properties.append(f'color: {style["color"]}')
    properties.append(f'text-align: {ALIGNMENTS[style["alineacion"]]}')
    properties.append(f'text-indent: {_number(style["primera"])}em')
    if style["interlineado"]:
        properties.append(f'line-height: {_number(max(style["interlineado"], minimum))}')
    if style["espaciado"]:
        properties.append(f'letter-spacing: {_number(style["espaciado"])}em')
    if not normal:
        if style["sangria"]:
            properties.append(f'padding-inline-start: {_number(style["sangria"])}em')
        properties.append(f'margin-block: {_number(style["antes"])}em {_number(style["despues"])}em')
    return f"  {selector} {{ {'; '.join(properties)}; }}"


def data_css(data: dict[str, Any] | None) -> str:
    """Return CSS for document data. Pure function: a dict goes in, text comes out."""
    model = DocumentData.from_raw(data)
    lines: list[str] = []
    dark: list[str] = []
    for highlight in model.resaltados:
        selector = f'mark[data-r="{highlight.id}"]'
        lines.append(f"  {selector} {{ background: {highlight.color}; }}")
        dark.append(
            f"    :root.tema-oscuro {selector} {{ background: "
            f"color-mix(in srgb, {highlight.color} {DARK_BLEND}%, transparent); }}"
        )
    for color in model.colores:
        selector = f'#editor [data-c="{color.id}"]'
        lines.append(f"  {selector} {{ color: {color.claro}; }}")
        dark.append(f"    :root.tema-oscuro {selector} {{ color: {color.oscuro}; }}")
    lines.append(f"  #editor rt {{ font-size: {_number(model.furigana / 100)}em; }}")
    minimum = minimum_line_height(model.furigana)
    for style in model.estilos:
        lines.append(_style_css(style.model_dump(), minimum))
    lines.append("  @media screen {")
    lines.extend(dark)
    lines.append("  }")
    lines.extend(_numbering_css(model.numeracion.model_dump()))
    return "\n".join(lines)


def _rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    red, green, blue = (int(color[index:index + 2], 16) for index in (0, 2, 4))
    return (red, green, blue)


def _hex(rgb: Iterable[float]) -> str:
    return "#" + "".join(f"{round(max(0, min(255, channel))):02x}" for channel in rgb)


def luminance(color: str) -> float:
    def channel(value: int) -> float:
        scaled = value / 255.0
        return cast(float, scaled / 12.92 if scaled <= 0.03928 else ((scaled + 0.055) / 1.055) ** 2.4)

    red, green, blue = (channel(value) for value in _rgb(color))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def blend(color: str, background_color: str, alpha: float) -> str:
    """Return the visible color of ``color`` at ``alpha`` over ``background_color``."""
    return _hex(alpha * foreground + (1 - alpha) * base
                for foreground, base in zip(_rgb(color), _rgb(background_color), strict=True))


def theme_color(key: str, theme: str) -> str:
    _key, _name, light, dark = next(category for category in CATEGORIES if category[0] == key)
    return dark if theme == "oscuro" else light


def background(key: str, theme: str) -> str:
    """Return a color background with transparency (#rrggbbaa)."""
    return theme_color(key, theme) + f"{round(BACKGROUND_ALPHA[theme] * 255):02x}"


def stroke(key: str, theme: str) -> str:
    """Return the underline color: the category color, darkened (or lightened in dark theme)."""
    color, paper = theme_color(key, theme), THEMES[theme][0]
    toward = "#ffffff" if theme == "oscuro" else "#000000"
    step = 0.0
    while contrast(color, paper) < STROKE_CONTRAST and step < 1:
        step += 0.05
        color = blend(toward, theme_color(key, theme), step)
    return color


def analysis_css() -> str:
    """Return CSS for analysis colors. Screen only: the PDF has no analysis."""
    rules = []
    for key, *_ in CATEGORIES:
        highlight = f"::highlight(g-{key})"
        rules.append(f":root {highlight} {{ background-color: {background(key, 'claro')}; }}")
        rules.append(f":root.tema-sepia {highlight} {{ background-color: {background(key, 'sepia')}; }}")
        rules.append(f":root.tema-oscuro {highlight} {{ background-color: {background(key, 'oscuro')}; }}")
    for key, *_ in CATEGORIES:
        highlight = f"::highlight(g-{key})"
        for theme, root in [("claro", ":root"), ("sepia", ":root.tema-sepia"), ("oscuro", ":root.tema-oscuro")]:
            rules.append(
                f"{root}.analisis-subrayado:not(.vertical) {highlight} {{ background-color: transparent; "
                f"text-decoration: underline 0.12em {stroke(key, theme)}; }}"
            )
    return "@media screen {\n  " + "\n  ".join(rules) + "\n}\n"
