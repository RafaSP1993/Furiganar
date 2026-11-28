"""Análisis gramatical (Fase 6d): categoría de cada palabra para colorearla. No importa Qt.

Usa los mismos tokens de MeCab que las lecturas (readings.tokens) y los agrupa
como lo haría un libro de japonés: 食べ + ました es un verbo, 勉強 + する
también, 私 + たち es un pronombre. El resultado son tramos
(inicio, fin, categoría) que el editor pinta con CSS.highlights sin tocar el
texto. También están aquí los colores de cada categoría y el CSS que los pinta,
para que el panel (iconos) y el editor (CSS) usen los mismos.
"""
import itertools
from collections.abc import Callable, Sequence

from . import readings
from .services.css_builder import (
    ALFA_FONDO,
    CATEGORIAS,
    CLAVES,
    CONTRASTE_TRAZO,
    TEMAS,
    color_tema,
    contraste,
    css_analisis,
    fondo,
    luminancia,
    mezcla,
    trazo,
)

__all__ = [
    "ALFA_FONDO",
    "CATEGORIAS",
    "CLAVES",
    "CONJUGABLES",
    "CONTRASTE_TRAZO",
    "NOMINALES",
    "POR_POS1",
    "PRONOMBRES_PERSONALES",
    "SUFIJO_CAMBIA",
    "TEMAS",
    "TERMINACIONES_PARTICULA",
    "analizar",
    "analizar_documento",
    "categoria",
    "color_tema",
    "contraste",
    "css_analisis",
    "fondo",
    "luminancia",
    "mezcla",
    "recuento",
    "trazo",
]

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
    grupos: list[tuple[int, int, str]] = []  # (inicio, fin, categoría)
    prefijo: int | None = None  # inicio de un prefijo (お, ご, 第) que espera su palabra
    for k, tok in enumerate(lista):
        ini, fin = tok.inicio, tok.inicio + len(tok.texto)
        previo = lista[k - 1] if k else None
        pegado = grupos[-1] if grupos and grupos[-1][1] == ini and previo is not None else None
        if pegado is not None and previo is not None:
            nueva_cat, unir = _une(pegado[2], tok, previo, terminaciones)
            if unir:
                grupos[-1] = (pegado[0], fin, nueva_cat)
                continue
            if nueva_cat != pegado[2]:
                grupos[-1] = (pegado[0], pegado[1], nueva_cat)
        if tok.tipo == "接頭辞":
            prefijo = ini
            continue
        cat = categoria(tok)
        if cat is None and tok.tipo == "接尾辞":  # sufijo sin sustantivo delante (食べ方)
            cat = SUFIJO_CAMBIA.get(tok.pos2, "sustantivo")
        if cat is not None:
            pegado_al_prefijo = (
                prefijo is not None
                and previo is not None
                and previo.inicio == prefijo
                and prefijo + len(previo.texto) == ini
            )
            grupos.append((prefijo if pegado_al_prefijo and prefijo is not None else ini, fin, cat))
        prefijo = None
    return grupos


def _une(cat: str, tok: readings.Token, previo: readings.Token, terminaciones: bool) -> tuple[str, bool]:
    """Devuelve (categoría resultante para el grupo previo, si tok se une al grupo)."""
    if cat in NOMINALES and tok.tipo == "接尾辞":  # 私たち, 田中さん, 三人, 日本的
        return SUFIJO_CAMBIA.get(tok.pos2, cat), True
    if (
        cat in NOMINALES
        and previo.tipo == "名詞"
        and previo.pos3 == "サ変可能"
        and tok.tipo == "動詞"
        and tok.base in ("する", "為る")
    ):  # 勉強する
        return "verbo", True
    if (
        cat in NOMINALES
        and previo.tipo == "名詞"
        and previo.pos3 == "形状詞可能"
        and tok.tipo == "助動詞"
        and tok.texto == "な"
    ):  # 元気な: es un adjetivo -na
        return "adjetivo-na", terminaciones
    if terminaciones and cat in CONJUGABLES and _es_terminacion(tok, previo):
        return cat, True
    return cat, False


def analizar_documento(
    texto: str,
    cortes: Sequence[int] = (),
    terminaciones: bool = True,
    analizador: Callable[[str], list[readings.Token]] | None = None,
) -> list[list[int | str]]:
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
    out: list[list[int | str]] = []
    for a, b in itertools.pairwise(limites):
        for ini, fin, cat in analizar(texto[a:b], terminaciones, analizador):
            out.append([u16[a + ini], u16[a + fin], cat])
    return out


def recuento(tramos: Sequence[tuple[int, int, str] | Sequence[int | str]]) -> dict[str, int]:
    """Cuántas palabras hay de cada categoría (todas las claves, aunque sea 0)."""
    out = dict.fromkeys(CLAVES, 0)
    for _ini, _fin, cat in tramos:
        clave = str(cat)
        out[clave] = out.get(clave, 0) + 1
    return out
