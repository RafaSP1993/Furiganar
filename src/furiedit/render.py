"""Segmentos -> HTML con <ruby>, y furigana sobre un fragmento HTML del editor. No importa Qt."""
import re
import unicodedata
from html import escape, unescape
from typing import Callable

from .readings import Segment, add_furigana, kata_to_hira, tiene_kanji, trozos_kanji

_ETIQUETA = re.compile(r"(<[^>]*>)")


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
    if not corto or corto.groups() != largo.groups():
        return None
    segmentos = []
    for t, g in zip(trozos, corto.groups()):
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
        if not lectura.startswith(_normal(kana)):  # ni igual ni predicción
            segmentos = alineado
    if not any(s.ruby for s in segmentos):
        return None
    return to_html(segmentos)


def furiganize_html(
    html: str, analyze: Callable[[str], list[Segment]] = add_furigana
) -> str:
    """Añade furigana al texto de un fragmento HTML del editor.

    - Las etiquetas (<div>, <br>, ...) se conservan tal cual.
    - El texto que ya está dentro de un <ruby> no se toca (no se duplica).
    """
    out = []
    dentro_ruby = 0
    for trozo in _ETIQUETA.split(html):
        if not trozo:
            continue
        if trozo.startswith("<"):
            nombre = trozo.strip("</> ").split()[0].lower() if trozo.strip("</> ") else ""
            if nombre == "ruby":
                dentro_ruby += -1 if trozo.startswith("</") else 1
                dentro_ruby = max(dentro_ruby, 0)
            out.append(trozo)
        elif dentro_ruby or not tiene_kanji(unescape(trozo)):
            out.append(trozo)
        else:
            out.append(to_html(analyze(unescape(trozo))))
    return "".join(out)
