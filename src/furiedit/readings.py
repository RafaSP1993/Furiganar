"""Lecturas automáticas: análisis morfológico y alineado de okurigana. No importa Qt."""
import re
import threading
import unicodedata
from dataclasses import dataclass, replace
from typing import Any

from . import modelo

Vecinas = tuple[list["Token"], list[int], list[int]]

# Kanji (incluye extensión A) y los signos que se comportan como kanji.
_KANJI = re.compile(r"[㐀-䶿一-鿿々〆ヶ]")
_TROZOS = re.compile(r"[㐀-䶿一-鿿々〆ヶ]+|[^㐀-䶿一-鿿々〆ヶ]+")

# Lecturas preferidas cuando UniDic elige una variante menos habitual.
# Clave: palabra tal como la corta el analizador. Valor: lectura en katakana.
# Para casos sueltos están F2 y el diccionario personal; aquí solo los muy comunes.
LECTURAS_PREFERIDAS = {
    "日本": "ニホン",  # UniDic da ニッポン; en el uso diario (日本語, 日本人, 日本に…) es にほん
    "私": "ワタシ",  # UniDic da ワタクシ (formal); lo habitual es わたし
}
# Compuestos en los que lo establecido es la lectura de UniDic: ahí no se aplica
# la preferencia (日本銀行 = にっぽんぎんこう). Clave: palabra; valor: lo que la sigue.
SIN_PREFERENCIA = {
    "日本": ("銀行", "放送", "郵便", "武道館"),
}
# Lecturas alternativas conocidas que se ofrecen en F2, antes que las del léxico del modelo.
LECTURAS_ALTERNATIVAS = {
    "日本": ["にほん", "にっぽん"],
    "私": ["わたし", "わたくし"],
    "辛": ["から", "つら"],
    "今日": ["きょう", "こんにち"],
    "人気": ["にんき", "ひとけ"],
    "生物": ["せいぶつ", "なまもの"],
    "上手": ["じょうず", "うま"],
    "下手": ["へた", "しも"],
    "明日": ["あした", "あす", "みょうにち"],
    "昨日": ["きのう", "さくじつ"],
    "大人": ["おとな", "たいじん"],
    "行": ["い", "おこな"],
    "生": ["なま", "い", "う", "せい"],
}
# Contadores detrás de un número en cifras (12日, ３人): MeCab, sin contexto,
# puede leer 12日 como 12か. Aquí la lectura del contador es fija.
# 分 depende del número (ふん/ぷん; ぶん en 2分の1): lo resuelve lectura_contador.
# 本, 匹, 杯, 階… también cambian de sonido y se dejan a MeCab.
CONTADORES = {
    "日": "にち", "月": "がつ", "年": "ねん", "時": "じ", "分": "ふん", "人": "にん", "歳": "さい",
    "回": "かい", "円": "えん", "個": "こ", "枚": "まい", "台": "だい", "冊": "さつ", "度": "ど",
}
# Número + contador con lectura propia: el furigana va sobre los dos (2日 -> ふつか).
LECTURAS_NUMERO = {
    "日": {2: "ふつか", 3: "みっか", 4: "よっか", 5: "いつか", 6: "むいか", 7: "なのか",
           8: "ようか", 9: "ここのか", 10: "とおか", 14: "じゅうよっか", 20: "はつか",
           24: "にじゅうよっか"},
    "人": {1: "ひとり", 2: "ふたり"},
    "歳": {20: "はたち"},
}
# Lo que, justo detrás, anula esas lecturas propias: 1人前 (いちにんまえ), 20歳代 (にじゅっさいだい).
SIN_LECTURA_NUMERO = {"人": ("前",), "歳": ("代",)}
# Sufijos que MeCab pega al contador en una sola palabra (3日間 -> 3 + 日間 «かかん»,
# 1日中 -> 1 + 日中 «にっちゅう»). Se separan y se leen así. 中 solo tras 日 y 年
# (1日中, 1年中: «durante todo»); en 4月中 se deja a MeCab.
SUFIJOS_CONTADOR = {"間": "かん", "中": "じゅう", "目": "め", "前": "まえ", "後": "ご", "分": "ぶん", "代": "だい"}
SUFIJO_SOLO_TRAS = {"中": ("日", "年")}
# 分 de fracción (2分の1, 3分の一) frente a minutos (6分の遅れ).
_FRACCION = re.compile(r"の[0-9０-９一二三四五六七八九十百千]")
# Minutos que terminan en estas cifras llevan ぷん: いっぷん, さんぷん, よんぷん, ろっぷん, はっぷん, じゅっぷん.
_CIFRAS_PUN = set("134680")
_CIFRAS = "0-9０-９"
_CON_CONTADOR = re.compile(
    rf"([{_CIFRAS}]*)({'|'.join(CONTADORES)})({'|'.join(SUFIJOS_CONTADOR)})?"
)
_CIFRAS_AL_FINAL = re.compile(rf"[{_CIFRAS}]*$")


@dataclass
class Segment:
    text: str
    ruby: str | None = None  # None = sin furigana


def tiene_kanji(texto: str) -> bool:
    return bool(_KANJI.search(texto))


def trozos_kanji(texto: str) -> list[str]:
    """Parte el texto en trozos alternos de kanji y de no-kanji."""
    return _TROZOS.findall(texto)


def kata_to_hira(s: str) -> str:
    """Katakana -> hiragana (ァ..ヶ están a 0x60 de ぁ..ゖ). El resto no cambia.

    Una de tres funciones parecidas, a propósito distintas (H-29; no se unifican porque cambiaría lecturas): esta es
    la de las lecturas de MeCab y de los kana de las palabras; incluye ヵ y ヶ y no toca ヽヾ ni el medio ancho.
    `furiedit.conversion.a_hiragana` (menú Tipo de carácter) pasa también el medio ancho y ヽヾ, y no toca ヵ ヶ;
    `ml.candidatas.a_hiragana` hace lo mismo que esta y además quita los espacios.
    """
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def split_okurigana(surface: str, reading: str) -> list[tuple[str, str | None]]:
    """Reparte la lectura entre los trozos de kanji de una palabra.

    食べる / たべる     -> [('食', 'た'), ('べる', None)]
    取り扱う / とりあつかう -> [('取', 'と'), ('り', None), ('扱', 'あつか'), ('う', None)]

    Idea: los trozos en kana de la palabra deben aparecer tal cual en la lectura;
    lo que queda entre ellos es la lectura de cada trozo de kanji. Si no encaja,
    se pone la lectura entera sobre la palabra (siempre corregible a mano).
    """
    reading = kata_to_hira(reading)
    if not tiene_kanji(surface):
        return [(surface, None)]
    trozos = trozos_kanji(surface)
    patron = "".join(
        "(.+?)" if tiene_kanji(t) else f"({re.escape(kata_to_hira(t))})" for t in trozos
    )
    m = re.fullmatch(patron, reading)
    if not m:
        return [(surface, reading)]
    return [(t, g if tiene_kanji(t) else None) for t, g in zip(trozos, m.groups(), strict=True)]


@dataclass
class Token:
    """Palabra tal como la corta MeCab."""

    inicio: int  # posición en el texto analizado
    texto: str
    lectura: str | None  # katakana, o None si UniDic no la da
    base: str  # forma de diccionario (開い -> 開く)
    tipo: str  # categoría gramatical (名詞, 動詞, 接尾辞…)
    pos2: str = ""  # subcategoría (固有名詞, 数詞, 非自立可能…); la usa gramatica.py
    pos3: str = ""  # más detalle (サ変可能, 形状詞可能…)


def _campo(palabra: Any, nombre: str) -> str | None:
    valor = getattr(palabra.feature, nombre, None)
    return str(valor) if valor and valor != "*" else None


class PersonalDictionaryService:
    """Diccionario personal activo {palabra: lectura} con la expresión regular ya compilada.

    La regex se compila una vez al actualizar, no en cada análisis. Entradas y regex se guardan juntas
    en una tupla que se cambia de golpe: un análisis en segundo plano (Fase 2) nunca ve una regex
    nueva con las entradas viejas.
    """

    def __init__(self, entradas: dict[str, str] | None = None) -> None:
        self._estado: tuple[dict[str, str], re.Pattern[str] | None] = ({}, None)
        if entradas:
            self.actualizar(entradas)

    @property
    def entradas(self) -> dict[str, str]:
        """Copia de las entradas activas (en hiragana y sin vacíos)."""
        return dict(self._estado[0])

    def actualizar(self, entradas: dict[str, str]) -> None:
        """Cambia las entradas y compila la regex (las palabras largas primero)."""
        limpio: dict[str, str] = {}
        for palabra, lectura in entradas.items():
            p, lect = palabra.strip(), kata_to_hira(lectura.strip())
            if p and lect:
                limpio[p] = lect
        patron = (
            re.compile("|".join(re.escape(p) for p in sorted(limpio, key=len, reverse=True))) if limpio else None
        )
        self._estado = (limpio, patron)

    def obtener(self, palabra: str, defecto: str = "") -> str:
        """Lectura personal de `palabra`, o `defecto` si no está."""
        return self._estado[0].get(palabra, defecto)

    def partir(self, text: str) -> list[tuple[int, int, str | None]]:
        """Trozos (inicio, fin, lectura): los del diccionario personal llevan su lectura."""
        entradas, patron = self._estado
        if not patron:
            return [(0, len(text), None)]
        out: list[tuple[int, int, str | None]] = []
        pos = 0
        for m in patron.finditer(text):
            if m.start() > pos:
                out.append((pos, m.start(), None))
            out.append((m.start(), m.end(), entradas[m.group()]))
            pos = m.end()
        if pos < len(text):
            out.append((pos, len(text), None))
        return out


class ReadingAnalyzer:
    """Servicio inyectable de análisis morfológico (MeCab) y asignación de furigana."""

    def __init__(
        self,
        model_provider: modelo.ReadingModelProvider | None = None,
        dictionary: PersonalDictionaryService | None = None,
        tagger: Any = None,
    ) -> None:
        self._model_provider = model_provider or modelo._default_provider
        self._dictionary = dictionary or _default_dictionary
        self._tagger = tagger
        self._tagger_lock = threading.Lock()

    @property
    def dictionary(self) -> PersonalDictionaryService:
        return self._dictionary

    @property
    def model_provider(self) -> modelo.ReadingModelProvider:
        return self._model_provider

    def tokens(self, text: str) -> list[Token]:
        """Analiza text con MeCab (fugashi + unidic-lite) de forma segura entre hilos."""
        with self._tagger_lock:
            if self._tagger is None:
                import fugashi  # importado aquí para que el resto del módulo no dependa de él

                self._tagger = fugashi.Tagger()
            palabras = list(self._tagger(text))
        out: list[Token] = []
        pos = 0
        for palabra in palabras:
            surface = palabra.surface
            inicio = text.find(surface, pos)
            pos = inicio + len(surface)
            base = _campo(palabra, "orthBase") or (_campo(palabra, "lemma") or surface).split("-")[0]
            out.append(Token(
                inicio, surface, _campo(palabra, "kana"), base, _campo(palabra, "pos1") or "",
                _campo(palabra, "pos2") or "", _campo(palabra, "pos3") or "",
            ))
        return out

    def _tokenize(self, text: str) -> list[Token]:
        if self is _default_analyzer:
            return tokens(text)
        return self.tokens(text)

    def add_furigana(self, text: str, usar_modelo: bool = True) -> list[Segment]:
        """Analiza text y devuelve segmentos con la lectura sobre los kanjis."""
        segmentos: list[Segment] = []
        for ini, fin, fija in self._dictionary.partir(text):
            if fija is not None:
                segmentos += [Segment(t, r) for t, r in split_okurigana(text[ini:fin], fija)]
            else:
                segmentos += self._analizar(text, ini, fin, usar_modelo)
        return _unir(segmentos)

    def _analizar(
        self, text: str, ini: int, fin: int, usar_modelo: bool, vecinas: Vecinas | None = None
    ) -> list[Segment]:
        trozo = text[ini:fin]
        lista = self._tokenize(trozo)
        if usar_modelo and vecinas is None:
            vecinas = _vecinas(lista, ini)
        segmentos: list[Segment] = []
        pos = 0
        contador_previo = ""
        for k, tok in enumerate(lista):
            if tok.inicio > pos:
                segmentos.append(Segment(trozo[pos:tok.inicio]))
                contador_previo = ""
            pos = tok.inicio + len(tok.texto)
            hecho = _contador(tok, trozo, segmentos)
            if hecho == "reanalizar":
                return segmentos + self._analizar(text, ini + pos, fin, usar_modelo, vecinas)
            if hecho:
                contador_previo = hecho
                continue
            if contador_previo and _es_sufijo(tok.texto, contador_previo):
                segmentos.append(Segment(tok.texto, SUFIJOS_CONTADOR[tok.texto]))
                contador_previo = ""
                continue
            contador_previo = ""
            siguiente = lista[k + 1].texto if k + 1 < len(lista) else ""
            lectura = _preferida(tok.texto, siguiente) or tok.lectura
            if lectura and tiene_kanji(tok.texto):
                partes = split_okurigana(tok.texto, lectura)
                if usar_modelo and vecinas is not None:
                    partes = self._con_modelo(tok, partes, text, ini + tok.inicio, vecinas)
                segmentos += [Segment(t, r) for t, r in partes]
            else:
                segmentos.append(Segment(tok.texto))
        if pos < len(trozo):
            segmentos.append(Segment(trozo[pos:]))
        return segmentos

    def _con_modelo(
        self,
        tok: Token,
        partes: list[tuple[str, str | None]],
        text: str,
        inicio: int,
        vecinas: Vecinas,
    ) -> list[tuple[str, str | None]]:
        m = self._model_provider.get()
        if m is None:
            return partes
        toks, inicios, finales = vecinas
        out: list[tuple[str, str | None]] = []
        pos = inicio
        for t, r in partes:
            if r and not modelo.frenado(tok.tipo, t, LECTURAS_PREFERIDAS):
                trozo = modelo.canonico(t)
                if trozo in m.lexico:
                    r = m.decidir(trozo, r, modelo.contexto_mecab(toks, text, pos, pos + len(t), inicios, finales))
            out.append((t, r))
            pos += len(t)
        return out

    def lecturas_candidatas(self, base: str, actual: str = "") -> list[str]:
        """Lecturas para ofrecer en F2: la actual, la personal, las conocidas y las del léxico del modelo (RF-12)."""
        m = self._model_provider.get()
        candidatas = [actual, self._dictionary.obtener(base)]
        candidatas += LECTURAS_ALTERNATIVAS.get(base, []) + (m.lecturas(base) if m else [])
        vistos: set[str] = set()
        out: list[str] = []
        for x in candidatas:
            if x and x not in vistos:
                vistos.add(x)
                out.append(x)
        return out


_default_dictionary = PersonalDictionaryService()
_default_analyzer = ReadingAnalyzer(modelo._default_provider, _default_dictionary)


def analizador() -> ReadingAnalyzer:
    """El analizador de la app (el que usan las funciones de este módulo)."""
    return _default_analyzer


def diccionario_personal() -> PersonalDictionaryService:
    """El diccionario personal activo de la app. En los tests se cambia con
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", PersonalDictionaryService({...}))."""
    return _default_analyzer.dictionary


def tokens(text: str) -> list[Token]:
    """Analiza text con MeCab (fugashi + unidic-lite)."""
    return _default_analyzer.tokens(text)


def lectura_contador(numero: str, contador: str, antes: str, despues: str) -> tuple[str, bool]:
    """Lectura de un contador detrás de un número en cifras.

    Devuelve (lectura, sobre_el_numero): si sobre_el_numero es True, la lectura
    es de número + contador juntos (2日 -> ふつか); si no, solo del contador
    (12日 -> にち; la cifra se lee sola). antes/después: texto que rodea a número + contador.
    """
    if contador == "分":  # depende de la última cifra, no de lo que va delante
        if _FRACCION.match(despues):
            return "ぶん", False
        cifra = unicodedata.normalize("NFKC", numero)[-1]
        return ("ぷん" if cifra in _CIFRAS_PUN else "ふん"), False
    general = (CONTADORES[contador], False)
    if antes[-1:] in (".", "．", ",", "，") or despues.startswith(SIN_LECTURA_NUMERO.get(contador, ())):
        return general  # 3.5日, 1,000人, 1人前, 20歳代
    n = int(unicodedata.normalize("NFKC", numero))
    if contador == "日" and n == 1:
        # Fecha (10月1日, 毎月1日) o duración (1日中, 1日に3回, 1日目).
        return ("ついたち" if antes.endswith("月") else "いちにち"), True
    especial = LECTURAS_NUMERO.get(contador, {}).get(n)
    return (especial, True) if especial else general


def add_furigana(text: str, usar_modelo: bool = True) -> list[Segment]:
    """Analiza text y devuelve segmentos con la lectura sobre los kanjis.

    Orden (RF-09): diccionario personal > contadores > tabla de preferencias > modelo > UniDic.
    """
    return _default_analyzer.add_furigana(text, usar_modelo=usar_modelo)


def _partir_por_diccionario(text: str) -> list[tuple[int, int, str | None]]:
    """Trozos (inicio, fin, lectura): los del diccionario personal llevan su lectura."""
    return diccionario_personal().partir(text)


def _vecinas(lista: list[Token], ini: int) -> Vecinas:
    """(tokens con su posición en el texto entero, inicios, finales): el contexto de MeCab para el modelo."""
    toks = lista if ini == 0 else [replace(tk, inicio=tk.inicio + ini) for tk in lista]
    return toks, [tk.inicio for tk in toks], [tk.inicio + len(tk.texto) for tk in toks]


def _es_sufijo(texto: str, contador: str) -> bool:
    """texto es un sufijo de contador que puede ir detrás de contador (中 solo tras 日 y 年)."""
    return texto in SUFIJOS_CONTADOR and contador in SUFIJO_SOLO_TRAS.get(texto, (contador,))


def _contador(tok: Token, trozo: str, segmentos: list[Segment]) -> str:
    """Si tok es un contador detrás de cifras, añade sus segmentos y devuelve el
    contador ("reanalizar" si venía pegado a un sufijo y hay que analizar de nuevo
    lo que sigue); si no, devuelve "".

    Las cifras pueden venir en el mismo token (１日) o en los anteriores (12 + 日,
    1 + 2日): se miran en el texto, no en cómo lo haya cortado MeCab.
    """
    m = _CON_CONTADOR.fullmatch(tok.texto)
    if not m:
        return ""
    cifras_en_token, contador, sufijo = m.group(1), m.group(2), m.group(3) or ""
    if sufijo and not _es_sufijo(sufijo, contador):
        return ""  # 4月中: lo decide MeCab
    m_cifras = _CIFRAS_AL_FINAL.search(trozo, 0, tok.inicio)
    cifras_previas = m_cifras.group() if m_cifras else ""
    numero = cifras_previas + cifras_en_token
    if not numero:
        return ""
    inicio_numero = tok.inicio - len(cifras_previas)
    despues = sufijo + trozo[tok.inicio + len(tok.texto):]
    lectura, sobre_el_numero = lectura_contador(numero, contador, trozo[:inicio_numero], despues)
    hecho = "reanalizar" if sufijo else contador
    if sobre_el_numero:
        # Las cifras previas ya están al final de los segmentos (sin furigana): se recogen.
        recortados = _sin_final(segmentos, cifras_previas)
        if recortados is not None:
            segmentos[:] = [*recortados, Segment(cifras_previas + cifras_en_token + contador, lectura)]
            if sufijo:
                segmentos.append(Segment(sufijo, SUFIJOS_CONTADOR[sufijo]))
            return hecho
        lectura = CONTADORES[contador]  # cifras dentro de otra palabra (第１…): solo el contador
    if cifras_en_token:
        segmentos.append(Segment(cifras_en_token))
    segmentos.append(Segment(contador, lectura))
    if sufijo:
        segmentos.append(Segment(sufijo, SUFIJOS_CONTADOR[sufijo]))
    return hecho


def _sin_final(segmentos: list[Segment], texto: str) -> list[Segment] | None:
    """Los segmentos sin texto al final (puede estar repartido entre varios sin
    furigana), o None si el final no es ese texto."""
    out = list(segmentos)
    while texto:
        if not out or out[-1].ruby:
            return None
        ultimo = out.pop().text
        comun = min(len(texto), len(ultimo))
        if not comun or ultimo[len(ultimo) - comun:] != texto[len(texto) - comun:]:
            return None
        if comun < len(ultimo):
            out.append(Segment(ultimo[:-comun]))
        texto = texto[:-comun]
    return out


def _preferida(palabra: str, siguiente: str) -> str | None:
    if siguiente.startswith(SIN_PREFERENCIA.get(palabra, ())):
        return None
    return LECTURAS_PREFERIDAS.get(palabra)


def lecturas_candidatas(base: str, actual: str = "") -> list[str]:
    """Lecturas para ofrecer en F2: la actual, la personal, las conocidas y las del léxico del modelo (RF-12)."""
    return _default_analyzer.lecturas_candidatas(base, actual)


def _unir(segmentos: list[Segment]) -> list[Segment]:
    """Junta segmentos contiguos sin furigana (HTML más limpio)."""
    out: list[Segment] = []
    for s in segmentos:
        if out and s.ruby is None and out[-1].ruby is None:
            out[-1] = Segment(out[-1].text + s.text)
        else:
            out.append(s)
    return out
