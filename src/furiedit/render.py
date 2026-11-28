"""Segmentos -> HTML con <ruby>, y furigana sobre un fragmento HTML del editor. No importa Qt."""
import re
import unicodedata
from collections.abc import Callable
from html import escape

from .html_utils import (
    HtmlElement,
    es_elemento,
    etiqueta,
    etiquetas_bien_escritas,
    html_nodo,
    nuevo_elemento,
    parsear_fragmento,
)
from .log import get_logger
from .readings import Segment, add_furigana, kata_to_hira, tiene_kanji, trozos_kanji

logger = get_logger(__name__)


def to_html(segments: list[Segment]) -> str:
    out = []
    for s in segments:
        texto = escape(s.text, quote=False)
        if s.ruby:
            out.append(f"<ruby>{texto}<rt>{escape(s.ruby, quote=False)}</rt></ruby>")
        else:
            out.append(texto)
    return "".join(out)


def ruby_html(base: str, lectura: str) -> str:
    """HTML de una palabra con lectura manual. Lectura vacía = sin furigana."""
    lectura = lectura.strip()
    if not lectura:
        return escape(base, quote=False)
    return to_html([Segment(base, lectura)])


def furigana_texto(
    texto: str, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str | None:
    """HTML con furigana para un texto recién escrito, o None si no hay nada que poner."""
    segmentos = analyze(texto)
    if not any(s.ruby for s in segmentos):
        return None
    return to_html(segmentos)


def _normal(s: str) -> str:
    """Forma de comparación: anchura normalizada (３ -> 3, ｶ -> カ) y en hiragana."""
    return kata_to_hira(unicodedata.normalize("NFKC", s))


_SOLO_KANA = re.compile(r"[ぁ-ゖー]+")


def alinear_kana(texto: str, kana: str) -> list[Segment] | None:
    """Reparte el kana tecleado en el IME entre los trozos de kanji del texto confirmado.

    今日は天気がいい / きょうはてんきがいい -> 今日(きょう) は 天気(てんき) がいい

    Misma idea que split_okurigana: lo que no es kanji debe aparecer tal cual en
    el kana; lo que queda entre medias es la lectura de cada trozo de kanji.
    Devuelve None si no encaja o si hay más de un reparto posible
    (母は歯が / ははははが): en ese caso decide MeCab.
    """
    kana = _normal(kana)
    trozos = trozos_kanji(texto)
    if not kana or not any(tiene_kanji(t) for t in trozos):
        return None

    def patron(grupo: str) -> str:
        return "".join(
            grupo if tiene_kanji(t) else f"({re.escape(_normal(t))})" for t in trozos
        )

    corto = re.fullmatch(patron("(.+?)"), kana)
    largo = re.fullmatch(patron("(.+)"), kana)
    if not corto or not largo or corto.groups() != largo.groups():
        return None
    segmentos = []
    for t, g in zip(trozos, corto.groups(), strict=True):
        if not tiene_kanji(t):
            segmentos.append(Segment(t))
        elif _SOLO_KANA.fullmatch(g):
            segmentos.append(Segment(t, g))
        else:  # la "lectura" de un kanji no puede llevar letras, signos…
            return None
    return segmentos


def furigana_ime(
    texto: str, kana: str | None, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str | None:
    """HTML con furigana para un texto confirmado en el IME.

    kana es lo que el usuario tecleó antes de convertir (からい -> 辛い): esa es la
    lectura exacta, no hay que adivinarla. Se usa MeCab (analyze) cuando:
    - no hay kana o no encaja con el texto;
    - MeCab lee lo mismo: sus cortes son más finos (天気予報 -> 天気 + 予報);
    - el kana es solo el principio de la lectura de MeCab: el usuario eligió una
      predicción del IME sin teclear la palabra entera (にほ -> 日本語).
    """
    segmentos = analyze(texto)
    alineado = alinear_kana(texto, kana) if kana else None
    if alineado:
        lectura = "".join(_normal(s.ruby or s.text) for s in segmentos)
        if kana and not lectura.startswith(_normal(kana)):  # ni igual ni predicción
            segmentos = alineado
    if not any(s.ruby for s in segmentos):
        return None
    return to_html(segmentos)


def _texto_furiganizado(texto: str, analyze: Callable[[str], list[Segment]]) -> str:
    if not tiene_kanji(texto):
        return escape(texto, quote=False)
    return to_html(analyze(texto))


def _furiganizar_hijos(elem: HtmlElement, analyze: Callable[[str], list[Segment]]) -> str:
    """El interior de `elem` con <ruby> en el texto que no está ya dentro de un <ruby>."""
    partes = [_texto_furiganizado(elem.text, analyze) if elem.text else ""]
    for hijo in elem:
        partes.append(_furiganizar_elemento(hijo, analyze))
        if hijo.tail:
            partes.append(_texto_furiganizado(hijo.tail, analyze))
    return "".join(partes)


def _furiganizar_elemento(elem: HtmlElement, analyze: Callable[[str], list[Segment]]) -> str:
    """Serializa `elem` (sin su tail) añadiendo <ruby> al texto fuera de <ruby>.

    Un <ruby>, un <script>, un <style> y los comentarios se copian tal cual. En los demás, la etiqueta de
    apertura se saca de un clon vacío (mismos atributos) y el interior se furiganiza; las vacías (<br>) no
    llevan cierre.
    """
    if not es_elemento(elem) or etiqueta(elem) in ("ruby", "script", "style"):
        return html_nodo(elem)
    clon = nuevo_elemento(elem.tag, dict(elem.attrib))
    vacio = html_nodo(clon)
    interior = _furiganizar_hijos(elem, analyze)
    cierre = f"</{elem.tag}>"
    if vacio.endswith(cierre):
        return vacio[: -len(cierre)] + interior + cierre
    return vacio + interior


def furiganize_html(
    html: str, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str:
    """Añade furigana al texto de un fragmento HTML del editor.

    - Las etiquetas (<div>, <br>, ...) se conservan (lxml puede cambiar la forma, no el DOM: comillas
      de los atributos, entidades como &nbsp; escritas como carácter).
    - El texto que ya está dentro de un <ruby> no se toca (no se duplica).
    - Si el fragmento no es HTML válido (una etiqueta mal escrita, como «a<b&c»), se devuelve tal cual. Se
      comprueba antes de leerlo, con `etiquetas_bien_escritas`: lo que lxml hace con ese HTML cambia con la
      versión de libxml2 (en su 2.11 lo corta, en otras versiones da error).
    - Si lxml no puede escribir el HTML aun así, también se devuelve tal cual.
    """
    if not html:
        return ""
    if not etiquetas_bien_escritas(html):
        logger.warning("No se pudo poner furigana a un fragmento HTML con etiquetas mal escritas.")
        return html
    try:
        return _furiganizar_hijos(parsear_fragmento(html), analyze)
    except ValueError as err:
        logger.warning("No se pudo poner furigana a un fragmento HTML: %s", err)
        return html
