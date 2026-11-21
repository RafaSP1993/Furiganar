"""Análisis gramatical (Fase 6d): categoría de cada palabra para colorearla. No importa Qt.

Usa los mismos tokens de MeCab que las lecturas (readings.tokens) y los agrupa
como lo haría un libro de japonés: 食べ + ました es un verbo, 勉強 + する
también, 私 + たち es un pronombre. El resultado son tramos
(inicio, fin, categoría) que el editor pinta con CSS.highlights sin tocar el
texto. También están aquí los colores de cada categoría y el CSS que los pinta,
para que el panel (iconos) y el editor (CSS) usen los mismos.
"""
from typing import Callable

from . import readings

# Categorías que ve el usuario, en el orden del panel: (clave, nombre, color en
# temas claros, color en tema oscuro). La clave da nombre al resaltado: g-verbo.
# Catorce colores no pueden ser todos muy distintos: los parecidos van en
# categorías que casi nunca van juntas, y el panel deja quedarse con pocas.
CATEGORIAS = [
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
CLAVES = [c[0] for c in CATEGORIAS]

# pos1 de UniDic -> categoría. 名詞, 代名詞 y 形状詞 se deciden en categoria().
# Lo que no está (接頭辞, 接尾辞, 記号, 補助記号, 空白) no se colorea por sí solo.
POR_POS1 = {
    "動詞": "verbo",
    "形容詞": "adjetivo-i",
    "副詞": "adverbio",
    "連体詞": "adnominal",
    "接続詞": "conjuncion",
    "感動詞": "interjeccion",
    "助詞": "particula",
    "助動詞": "auxiliar",
}
# UniDic no distingue 私 de これ (los dos son 代名詞): los personales van en esta lista.
PRONOMBRES_PERSONALES = {
    "私", "わたし", "わたくし", "あたし", "僕", "ぼく", "俺", "おれ", "あなた", "貴方",
    "あんた", "君", "きみ", "彼", "かれ", "彼女", "かのじょ", "我", "われ", "我々",
    "われわれ", "誰", "だれ", "どなた", "お前", "おまえ",
}
# Categorías de sustantivo: un sufijo (たち, さん, 人, 日) se colorea con ellas.
NOMINALES = {"sustantivo", "nombre-propio", "numero", "pronombre", "demostrativo"}
# Sufijos que cambian lo que es la palabra: 日本的 (-na), 子供っぽい (-i), 汗ばむ (verbo).
SUFIJO_CAMBIA = {"形状詞的": "adjetivo-na", "形容詞的": "adjetivo-i", "動詞的": "verbo"}
# Palabras que llevan terminaciones (食べました, 高かった, 静かな).
CONJUGABLES = {"verbo", "adjetivo-i", "adjetivo-na"}
# Partículas que forman parte de la conjugación (食べて, 高くて, 行けば, 食べたり).
TERMINACIONES_PARTICULA = {"て", "で", "ば", "たり", "だり"}


def categoria(tok: readings.Token) -> str | None:
    """Categoría de una palabra suelta, o None si no se colorea."""
    if tok.tipo == "名詞":
        if tok.pos2 == "固有名詞":
            return "nombre-propio"
        if tok.pos2 == "数詞":
            return "numero"
        if tok.pos2 == "助動詞語幹":  # よう (ようだ)
            return "auxiliar"
        return "sustantivo"
    if tok.tipo == "代名詞":
        personal = tok.texto in PRONOMBRES_PERSONALES or tok.base in PRONOMBRES_PERSONALES
        return "pronombre" if personal else "demostrativo"
    if tok.tipo == "形状詞":
        return "auxiliar" if tok.pos2 == "助動詞語幹" else "adjetivo-na"  # そう (食べそう)
    return POR_POS1.get(tok.tipo)


def _es_terminacion(tok: readings.Token, previo: readings.Token) -> bool:
    """tok continúa la conjugación de la palabra anterior (食べ + ます, 高く + ない)."""
    if categoria(tok) == "auxiliar":
        return True
    if tok.tipo == "助詞":
        return tok.pos2 == "接続助詞" and tok.texto in TERMINACIONES_PARTICULA
    if tok.tipo == "形容詞" and tok.base in ("ない", "無い"):  # 高くない, 食べたくない
        return True
    # Verbos de apoyo tras て: 食べている, 食べてしまう, 来てほしい.
    return tok.tipo in ("動詞", "形容詞") and tok.pos2 == "非自立可能" and previo.texto in ("て", "で")


def analizar(
    texto: str,
    terminaciones: bool = True,
    analizador: Callable[[str], list[readings.Token]] | None = None,
) -> list[tuple[int, int, str]]:
    """Tramos (inicio, fin, categoría) de una línea de texto, en posiciones de Python.

    terminaciones: las terminaciones van con su palabra (食べました entero es
    verbo); si no, cada trozo lleva su categoría (食べ verbo, まし た auxiliar).
    """
    lista = (analizador or readings.tokens)(texto)
    grupos: list[list] = []  # [inicio, fin, categoría]
    prefijo: int | None = None  # inicio de un prefijo (お, ご, 第) que espera su palabra
    for k, tok in enumerate(lista):
        ini, fin = tok.inicio, tok.inicio + len(tok.texto)
        previo = lista[k - 1] if k else None
        pegado = grupos[-1] if grupos and grupos[-1][1] == ini and previo else None
        if pegado and _une(pegado, tok, previo, terminaciones):
            pegado[1] = fin
            continue
        if tok.tipo == "接頭辞":
            prefijo = ini
            continue
        cat = categoria(tok)
        if cat is None and tok.tipo == "接尾辞":  # sufijo sin sustantivo delante (食べ方)
            cat = SUFIJO_CAMBIA.get(tok.pos2, "sustantivo")
        if cat is not None:
            pegado_al_prefijo = prefijo is not None and previo is not None and previo.inicio == prefijo \
                and prefijo + len(previo.texto) == ini
            grupos.append([prefijo if pegado_al_prefijo else ini, fin, cat])
        prefijo = None
    return [(a, b, c) for a, b, c in grupos]


def _une(grupo: list, tok: readings.Token, previo: readings.Token, terminaciones: bool) -> bool:
    """¿tok se colorea junto con el grupo que tiene justo delante? Puede cambiar su categoría."""
    cat = grupo[2]
    if cat in NOMINALES and tok.tipo == "接尾辞":  # 私たち, 田中さん, 三人, 日本的
        grupo[2] = SUFIJO_CAMBIA.get(tok.pos2, cat)
        return True
    if cat in NOMINALES and previo.tipo == "名詞" and previo.pos3 == "サ変可能" \
            and tok.tipo == "動詞" and tok.base in ("する", "為る"):  # 勉強する
        grupo[2] = "verbo"
        return True
    if cat in NOMINALES and previo.tipo == "名詞" and previo.pos3 == "形状詞可能" \
            and tok.tipo == "助動詞" and tok.texto == "な":  # 元気な: es un adjetivo -na
        grupo[2] = "adjetivo-na"
        return terminaciones
    return terminaciones and cat in CONJUGABLES and _es_terminacion(tok, previo)


def analizar_documento(
    texto: str,
    cortes: list[int] = (),
    terminaciones: bool = True,
    analizador: Callable[[str], list[readings.Token]] | None = None,
) -> list[list]:
    """Tramos [inicio, fin, categoría] del texto visible del editor.

    Las posiciones van en unidades UTF-16, que son las que cuenta JavaScript
    (letras() en editor.html): un kanji raro como 𠮟 ocupa dos. cortes son las
    posiciones (UTF-16) donde empieza cada línea: cada línea se analiza aparte,
    para que MeCab no junte el final de un párrafo con el principio del siguiente.
    """
    u16 = [0]  # u16[i] = posición UTF-16 del carácter i de Python
    for c in texto:
        u16.append(u16[-1] + (2 if ord(c) > 0xFFFF else 1))
    a_python = {v: i for i, v in enumerate(u16)}
    limites = sorted({0, len(texto), *(a_python[c] for c in cortes if c in a_python)})
    out = []
    for a, b in zip(limites, limites[1:]):
        for ini, fin, cat in analizar(texto[a:b], terminaciones, analizador):
            out.append([u16[a + ini], u16[a + fin], cat])
    return out


def recuento(tramos) -> dict[str, int]:
    """Cuántas palabras hay de cada categoría (todas las claves, aunque sea 0)."""
    out = dict.fromkeys(CLAVES, 0)
    for _ini, _fin, cat in tramos:
        out[cat] = out.get(cat, 0) + 1
    return out


# ---------- colores ----------

# Papel y tinta de cada tema: los mismos --papel y --tinta de editor.html
# (prueba_analisis.py comprueba que no se separan).
TEMAS = {
    "claro": ("#fcfbf8", "#1f1f1f"),
    "sepia": ("#f6eedc", "#3b2f22"),
    "oscuro": ("#242427", "#e6e3dc"),
}
ALFA_FONDO = {"claro": 0.30, "sepia": 0.30, "oscuro": 0.32}  # transparencia del fondo de color
CONTRASTE_TRAZO = 3.0  # mínimo para el subrayado (WCAG, elementos que no son texto)


def _rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{round(max(0, min(255, c))):02x}" for c in rgb)


def luminancia(color: str) -> float:
    def canal(c: int) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mezcla(color: str, fondo: str, alfa: float) -> str:
    """Color que se ve al poner color con transparencia alfa sobre fondo."""
    return _hex(alfa * c + (1 - alfa) * f for c, f in zip(_rgb(color), _rgb(fondo)))


def color_tema(clave: str, tema: str) -> str:
    _c, _n, claro, oscuro = next(c for c in CATEGORIAS if c[0] == clave)
    return oscuro if tema == "oscuro" else claro


def fondo(clave: str, tema: str) -> str:
    """Fondo de color con transparencia (#rrggbbaa)."""
    return color_tema(clave, tema) + f"{round(ALFA_FONDO[tema] * 255):02x}"


def trazo(clave: str, tema: str) -> str:
    """Color del subrayado: el de la categoría, oscurecido (o aclarado en el tema
    oscuro) lo justo para que se distinga del papel."""
    color, papel = color_tema(clave, tema), TEMAS[tema][0]
    hacia = "#ffffff" if tema == "oscuro" else "#000000"
    paso = 0.0
    while contraste(color, papel) < CONTRASTE_TRAZO and paso < 1:
        paso += 0.05
        color = mezcla(hacia, color_tema(clave, tema), paso)
    return color


def css_analisis() -> str:
    """CSS de los colores del análisis. Solo en pantalla: el PDF sale sin análisis.

    Fondo de color por defecto; con la clase analisis-subrayado en <html>,
    subrayado de color (así no choca con los resaltados manuales de la Fase 6c).
    En vertical se queda el fondo: Chromium no pinta el subrayado de
    ::highlight en texto vertical (comprobado con Chrome 153 el 2026-11-19).
    """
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
