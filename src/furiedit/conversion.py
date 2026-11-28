"""Tipo de carácter (文字種変換) y normalización para buscar. No importa Qt.

Dos usos:

- **Formato → Tipo de carácter** sobre la selección, como en Word japonés:
  ひらがな ⇄ カタカナ y 半角 ⇄ 全角 (letras, cifras, signos ASCII y katakana).
  `convertir(texto, tipo)` recibe el texto de un trozo de la selección y
  devuelve el texto convertido. El largo puede cambiar (ｶﾞ son dos caracteres
  y ガ uno), así que el editor sustituye el trozo entero.
- **Buscar con «Ignorar ancho completo/medio» e «Ignorar hiragana/katakana»**:
  `tablas_busqueda()` da dos tablas «carácter -> texto» que el editor aplica
  letra a letra al documento y a lo buscado (así sabe a qué letras del
  documento corresponde cada coincidencia). Las tablas salen de aquí para que
  la regla esté en un solo sitio y tenga tests; `normalizar_busqueda` las
  aplica igual que el editor.

Solo se usa la biblioteca estándar (unicodedata).
"""

import unicodedata
from collections.abc import Callable, Iterable, Iterator

TIPOS = ("hiragana", "katakana", "completo", "medio")

ESPACIO_COMPLETO = "　"
# Marcas de sonoro sueltas: combinables (las deja NFKC/NFD) y de ancho completo.
SONORO, SEMISONORO = "゙", "゚"
SONORO_SUELTO, SEMISONORO_SUELTO = "゛", "゜"  # ゛ ゜

# Katakana de medio ancho: ｦ (FF66) .. ﾟ (FF9F), ｰ incluida. La puntuación de
# medio ancho (｡｢｣､･, FF61-FF65) no es katakana: va aparte.
_KATA_MEDIO_INI, _KATA_MEDIO_FIN = "ｦ", "ﾟ"
_PUNTUACION_MEDIA_INI, _PUNTUACION_MEDIA_FIN = "｡", "･"


def _es_kata_medio(c: str) -> bool:
    return _KATA_MEDIO_INI <= c <= _KATA_MEDIO_FIN


# Katakana de ancho completo -> medio ancho. Sale de NFKC (medio -> completo)
# dado la vuelta; las sonoras (ガ = カ + ゛) se escriben con dos caracteres.
_A_MEDIO: dict[str, str] = {}
for _cp in range(0xFF66, 0xFFA0):
    _medio = chr(_cp)
    _completo = unicodedata.normalize("NFKC", _medio)
    if len(_completo) == 1 and _completo not in (SONORO, SEMISONORO):
        _A_MEDIO.setdefault(_completo, _medio)
for _cp in range(0x30A1, 0x30FB):
    _c = chr(_cp)
    _partes = unicodedata.normalize("NFD", _c)
    if len(_partes) == 2 and _partes[0] in _A_MEDIO:
        _A_MEDIO[_c] = _A_MEDIO[_partes[0]] + ("ﾞ" if _partes[1] == SONORO else "ﾟ")


# ---------- tipo de carácter ----------


def a_katakana(texto: str) -> str:
    """ひらがな -> カタカナ (de ancho completo). Lo demás no cambia."""
    out = []
    for c in texto:
        if "ぁ" <= c <= "ゖ" or c in "ゝゞ":  # ゝゞ: marcas de repetición
            out.append(chr(ord(c) + 0x60))
        else:
            out.append(c)
    return "".join(out)


def a_hiragana(texto: str) -> str:
    """カタカナ -> ひらがな; la katakana de medio ancho también (ｶﾅ -> かな).

    No se tocan ヵ y ヶ (casi siempre son contadores: 一ヶ月, y ゕ ゖ apenas
    existen en las fuentes), ni ヷ..ヺ, que no tienen hiragana, ni ー.

    Hay otras dos funciones parecidas, a propósito distintas (H-29; no se
    unifican porque cambiaría lecturas): `readings.kata_to_hira` (lecturas de
    MeCab) solo pasa la katakana de ancho completo ァ..ヶ, con ヵ ヶ incluidas, y
    no toca ヽヾ ni el medio ancho; `ml.candidatas.a_hiragana` hace lo mismo que
    `kata_to_hira` y además quita los espacios.
    """
    out = []
    for c in _kata_medio_a_completo(texto):
        if "ァ" <= c <= "ヴ" or c in "ヽヾ":
            out.append(chr(ord(c) - 0x60))
        else:
            out.append(c)
    return "".join(out)


def a_ancho_completo(texto: str) -> str:
    """半角 -> 全角: letras, cifras, signos ASCII, espacio y katakana.

    Las sonoras de medio ancho se juntan (ｶﾞ -> ガ). La puntuación japonesa de
    medio ancho (｡｢｣､･) pasa también a la normal.
    """
    out = []
    for c in _kata_medio_a_completo(texto, con_puntuacion=True):
        if "!" <= c <= "~":
            out.append(chr(ord(c) + 0xFEE0))
        elif c == " ":
            out.append(ESPACIO_COMPLETO)
        else:
            out.append(c)
    return "".join(out)


def a_medio_ancho(texto: str) -> str:
    """全角 -> 半角: letras, cifras, signos ASCII, espacio y katakana.

    Las sonoras se parten (ガ -> ｶﾞ). La ー pasa a ｰ solo detrás de katakana
    (en すごーい se queda). La puntuación japonesa (。「」、・) no cambia: es
    del texto japonés, no de la katakana. Las que no tienen medio ancho (ヮ,
    ヰ, ヱ, ヵ, ヶ) y la hiragana tampoco.
    """
    out: list[str] = []
    for c in texto:
        if "！" <= c <= "～":
            out.append(chr(ord(c) - 0xFEE0))
        elif c == ESPACIO_COMPLETO:
            out.append(" ")
        elif c == "ー":
            out.append("ｰ" if out and _es_kata_medio(out[-1][-1]) else c)
        else:
            out.append(_A_MEDIO.get(c, c))
    return "".join(out)


_CONVERSIONES = {
    "hiragana": a_hiragana,
    "katakana": a_katakana,
    "completo": a_ancho_completo,
    "medio": a_medio_ancho,
}


def convertir(texto: str, tipo: str) -> str:
    """Convierte texto al tipo de carácter ("hiragana", "katakana", "completo", "medio")."""
    try:
        return _CONVERSIONES[tipo](texto)
    except KeyError:
        raise ValueError(f"Tipo de carácter desconocido: {tipo!r}") from None


def _kata_medio_a_completo(texto: str, con_puntuacion: bool = False) -> str:
    """Pasa a ancho completo los tramos de katakana de medio ancho (y, si se
    pide, la puntuación de medio ancho), juntando las sonoras: NFKC de
    «ｶﾞ» es «ガ». Una ﾞ o ﾟ suelta (sin letra delante) queda como ゛ o ゜."""
    out: list[str] = []
    tramo: list[str] = []

    def cerrar() -> None:
        if tramo:
            hecho = unicodedata.normalize("NFKC", "".join(tramo))
            hecho = hecho.replace(SONORO, SONORO_SUELTO).replace(SEMISONORO, SEMISONORO_SUELTO)
            out.append(hecho)
            tramo.clear()

    for c in texto:
        puntuacion = _PUNTUACION_MEDIA_INI <= c <= _PUNTUACION_MEDIA_FIN
        if _es_kata_medio(c) or (con_puntuacion and puntuacion):
            tramo.append(c)
        else:
            cerrar()
            out.append(c)
    cerrar()
    return "".join(out)


# ---------- normalización para buscar ----------


def _ancho_letra(c: str) -> str:
    """Una letra sin el ancho: ＡＢＣ -> ABC, ｶ -> カ, 　 -> espacio, y las
    sonoras partidas en letra + marca combinable (ガ -> カ + ゙), que es lo que
    da ｶﾞ letra a letra. Así ガ, ｶﾞ y ガ (ya partida) se encuentran igual."""
    if "＀" <= c <= "￯" or c == ESPACIO_COMPLETO:
        c = unicodedata.normalize("NFKC", c)
    return "".join(unicodedata.normalize("NFD", x) if "぀" <= x <= "ヿ" else x for x in c)


def _kana_letra(c: str) -> str:
    """Una letra con la katakana pasada a hiragana (カ -> か, ヽ -> ゝ)."""
    if "ァ" <= c <= "ヶ" or c in "ヽヾ":
        return chr(ord(c) - 0x60)
    return c


def _rango(ini: int, fin: int) -> Iterator[str]:
    return (chr(cp) for cp in range(ini, fin + 1))


def _tabla(funcion: Callable[[str], str], letras: Iterable[str]) -> dict[str, str]:
    return {c: funcion(c) for c in letras if funcion(c) != c}


def tablas_busqueda() -> dict[str, dict[str, str]]:
    """Las dos tablas que usa el editor para buscar ignorando el ancho y el
    tipo de kana: {"ancho": {letra: texto}, "kana": {letra: letra}}. Solo
    llevan las letras que cambian; la de kana se aplica después de la de ancho."""
    japones = list(_rango(0x3000, 0x30FF))
    return {
        "ancho": _tabla(_ancho_letra, japones + list(_rango(0xFF00, 0xFFEF))),
        "kana": _tabla(_kana_letra, japones),
    }


_TABLAS = tablas_busqueda()


def normalizar_busqueda(texto: str, ancho: bool, kana: bool) -> str:
    """El texto como lo compara la búsqueda con esas opciones (igual que el editor)."""
    out = []
    for c in texto:
        s = _TABLAS["ancho"].get(c, c) if ancho else c
        if kana:
            s = "".join(_TABLAS["kana"].get(x, x) for x in s)
        out.append(s)
    return "".join(out)
