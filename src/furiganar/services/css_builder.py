"""Shared CSS generation (document data, numbering, and WCAG analysis). Does not import Qt."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, cast

from ..page import content_mm
from ..schemas import (
    ALIGNMENTS,
    BULLETS,
    FURIGANA_NORMAL,
    IMAGE_WIDTHS,
    INDENT_MAX,
    LINE_HEIGHT_MIN,
    LINE_SPACINGS,
    NUMBERINGS,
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

# Lists: the marker sits inside the box and ends in a tab, with a hanging indent of LIST_INDENT em (3.5 em for 一、:
# up to 十九、 fits in one tab stop). A box adds BOX_PADDING em on each side.
LIST_INDENT = {"disco": 2.0, "punto": 2.0, "cifras": 2.0, "circulo": 2.0, "kanji": 3.5}
LIST_MARKERS = {
    "disco": '"\\2022\\9"',
    "punto": '"\\30FB\\9"',
    "cifras": 'counter(furiganar-n) ".\\9"',
    "circulo": 'counter(furiganar-n, furiganar-circulo) "\\9"',
    "kanji": 'counter(furiganar-n, japanese-informal) "\\3001\\9"',
}
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
BOX_PADDING = 0.5
BORDER = "1px solid var(--tinta, #1f1f1f)"
# Links: underlined, in a blue that reads on light, sepia and the PDF; lighter on the dark theme (screen only).
LINK_COLOR = "#1a5fb4"
LINK_COLOR_DARK = "#8ab4f8"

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
            properties.append(f'margin-inline-start: {_number(style["sangria"])}em')
        properties.append(f'margin-block: {_number(style["antes"])}em {_number(style["despues"])}em')
    return f"  {selector} {{ {'; '.join(properties)}; }}"


def paragraph_css(minimum: float = LINE_HEIGHT_MIN) -> list[str]:
    """Return the rules for direct paragraph format; they go after the styles so they win."""
    lines = [f"  #editor .a-{name} {{ text-align: {value}; }}" for name, value in ALIGNMENTS.items()]
    lines += [f"  #editor .s-{em} {{ margin-inline-start: {em}em; }}" for em in range(INDENT_MAX + 1)]
    lines += ["  #editor .p-0 { text-indent: 0; }", "  #editor .p-1 { text-indent: 1em; }"]
    lines += [
        f"  #editor .il-{suffix} {{ line-height: {_number(max(value, minimum))}; }}"
        for suffix, value in LINE_SPACINGS.items()
    ]
    return lines + _list_css() + _border_css() + image_css() + table_css()


def image_css() -> list[str]:
    """Return the image rules: width in % of the line, alignment, and at most one page.

    ``object-fit: contain`` keeps the aspect ratio when the size limit applies."""
    # The limit is the text area height minus 2 px for rounding; in vertical text, the text area width.
    width_mm, height_mm = content_mm()
    lines = [
        "  #editor .imagen { margin: 0; padding: 0; text-indent: 0; break-inside: avoid; }",
        "  #editor .imagen img { display: block; block-size: auto; max-inline-size: 100%; "
        f"max-block-size: calc({_number(height_mm)}mm - 2px); object-fit: contain; }}",
        f"  #editor.vertical .imagen img {{ max-block-size: {_number(width_mm)}mm; }}",
    ]
    lines += [f"  #editor .imagen img.w-{width} {{ inline-size: {width}%; }}" for width in IMAGE_WIDTHS]
    lines += [
        "  #editor .imagen.a-izquierda img { object-position: left; }",
        "  #editor .imagen.a-centro img { margin-inline: auto; }",
        "  #editor .imagen.a-derecha img { margin-inline-start: auto; object-position: right; }",
        "  #editor.vertical .imagen.a-izquierda img { object-position: top; }",
        "  #editor.vertical .imagen.a-derecha img { object-position: bottom; }",
    ]
    return lines


def table_css() -> list[str]:
    """Return the table rules: equal columns over the whole line, cell borders, and rows that do not split.

    Each cell starts its own list numbering, a paragraph that is not numbered starts it again, and after the table the
    count starts at 1 (the table restarts it as any child of #editor). Inside a cell that paragraph sets the counter
    instead of resetting it: Chromium would keep counting after a new counter in a cell."""
    not_numbered = "".join(f":not(.{_list_class(kind)})" for kind in NUMBERINGS)
    return [
        "  #editor table { border-collapse: collapse; table-layout: fixed; inline-size: 100%; margin-block: 0.5em; }",
        f"  #editor td {{ border: {BORDER}; padding: 0.2em 0.4em; vertical-align: top; }}",
        "  #editor tr { break-inside: avoid; }",
        "  #editor td { counter-reset: furiganar-n; }",
        f"  #editor td > {not_numbered} {{ counter-set: furiganar-n 0; }}",
    ]


def _list_class(kind: str) -> str:
    return ("l-" if kind in BULLETS else "n-") + kind


def _list_css() -> list[str]:
    """Return the list rules: marker inside with a tab and a hanging indent, and the numbering counter."""
    numbered = ", ".join(f"#editor .{_list_class(kind)}" for kind in NUMBERINGS)
    not_numbered = "".join(f":not(.{_list_class(kind)})" for kind in NUMBERINGS)
    symbols = " ".join(f'"{char}"' for char in CIRCLED)
    lines = [f"  @counter-style furiganar-circulo {{ system: fixed; symbols: {symbols}; fallback: decimal; }}"]
    for kind, indent in LIST_INDENT.items():
        lines.append(
            f"  #editor .{_list_class(kind)} {{ display: list-item; list-style-position: inside; "
            f"padding-inline-start: {_number(indent)}em; text-indent: -{_number(indent)}em; "
            f"tab-size: {_number(indent)}em; }}"
        )
        lines.append(f"  #editor .{_list_class(kind)}::marker {{ content: {LIST_MARKERS[kind]}; }}")
    lines.append(f"  {numbered} {{ counter-increment: furiganar-n; }}")
    # A paragraph that is not numbered starts the count again; a page break and an image do not.
    lines.append(f"  #editor > {not_numbered}:not(.salto):not(.imagen) {{ counter-reset: furiganar-n; }}")
    return lines


def _border_css() -> list[str]:
    """Return the border rules; paragraphs in a row with the same border share one box."""
    lines = [
        f"  #editor .b-caja {{ border: {BORDER}; padding-block: 0.2em; padding-inline: {_number(BOX_PADDING)}em; }}",
        f"  #editor .b-abajo {{ border-block-end: {BORDER}; padding-block-end: 0.2em; }}",
    ]
    for kind, indent in LIST_INDENT.items():
        lines.append(
            f"  #editor .b-caja.{_list_class(kind)} {{ padding-inline-start: {_number(indent + BOX_PADDING)}em; }}"
        )
    for border in ("caja", "abajo"):
        lines.append(
            f"  #editor .b-{border} + .b-{border} {{ border-block-start: 0; padding-block-start: 0; "
            "margin-block-start: 0; }"
        )
        lines.append(
            f"  #editor .b-{border}:has(+ .b-{border}) {{ border-block-end: 0; padding-block-end: 0; "
            "margin-block-end: 0; }"
        )
    return lines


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
    shading: list[str] = []
    for highlight in model.resaltados:
        selector = f'#editor [data-s="{highlight.id}"]'
        shading.append(
            f"  {selector} {{ background: {highlight.color}; -webkit-print-color-adjust: exact; "
            "print-color-adjust: exact; }"
        )
        dark.append(
            f"    :root.tema-oscuro {selector} {{ background: "
            f"color-mix(in srgb, {highlight.color} {DARK_BLEND}%, transparent); }}"
        )
    lines.append(f"  #editor a {{ color: {LINK_COLOR}; text-decoration: underline; }}")
    dark.append(f"    :root.tema-oscuro #editor a {{ color: {LINK_COLOR_DARK}; }}")
    for color in model.colores:
        selector = f'#editor [data-c="{color.id}"]'
        lines.append(f"  {selector} {{ color: {color.claro}; }}")
        dark.append(f"    :root.tema-oscuro {selector} {{ color: {color.oscuro}; }}")
    lines.append(f"  #editor rt {{ font-size: {_number(model.furigana / 100)}em; }}")
    minimum = minimum_line_height(model.furigana)
    for style in model.estilos:
        lines.append(_style_css(style.model_dump(), minimum))
    lines.extend(paragraph_css(minimum))
    lines.extend(shading)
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
