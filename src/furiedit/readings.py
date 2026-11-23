"""Lecturas automáticas: análisis morfológico y alineado de okurigana. No importa Qt."""
import re
import unicodedata
from dataclasses import dataclass, replace

from . import modelo

# Kanji (incluye extensión A) y los signos que se comportan como kanji.
_KANJI = re.compile(r"[㐀-䶿一-鿿々〆ヶ]")
_TROZOS = re.compile(r"[㐀-䶿一-鿿々〆ヶ]+|[^㐀-䶿一-鿿々〆ヶ]+")

_tagger = None  # se crea al primer uso: arrancar MeCab cuesta un poco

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
# Diccionario personal activo {palabra: lectura}: manda sobre todo lo demás.
# Lo carga y guarda la interfaz (diccionario.py); aquí solo se aplica.
personal: dict[str, str] = {}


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
    """Katakana -> hiragana (ァ..ヶ están a 0x60 de ぁ..ゖ). El resto no cambia."""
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
    return [(t, g if tiene_kanji(t) else None) for t, g in zip(trozos, m.groups())]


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


def _campo(palabra, nombre: str) -> str | None:
    valor = getattr(palabra.feature, nombre, None)
    return valor if valor and valor != "*" else None


def tokens(text: str) -> list[Token]:
    """Analiza text con MeCab (fugashi + unidic-lite)."""
    global _tagger
    if _tagger is None:
        import fugashi  # importado aquí para que el resto del módulo no dependa de él

        _tagger = fugashi.Tagger()
    out, pos = [], 0
    for palabra in _tagger(text):
        surface = palabra.surface
        inicio = text.find(surface, pos)
        pos = inicio + len(surface)
        base = _campo(palabra, "orthBase") or (_campo(palabra, "lemma") or surface).split("-")[0]
        out.append(Token(
            inicio, surface, _campo(palabra, "kana"), base, _campo(palabra, "pos1") or "",
            _campo(palabra, "pos2") or "", _campo(palabra, "pos3") or "",
        ))
    return out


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
    segmentos: list[Segment] = []
    for ini, fin, fija in _partir_por_diccionario(text):
        if fija is not None:
            segmentos += [Segment(t, r) for t, r in split_okurigana(text[ini:fin], fija)]
        else:
            segmentos += _analizar(text, ini, fin, usar_modelo)
    return _unir(segmentos)


def _partir_por_diccionario(text: str) -> list[tuple[int, int, str | None]]:
    """Trozos (inicio, fin, lectura): los del diccionario personal llevan su lectura."""
    if not personal:
        return [(0, len(text), None)]
    patron = re.compile("|".join(re.escape(p) for p in sorted(personal, key=len, reverse=True)))
    out, pos = [], 0
    for m in patron.finditer(text):
        if m.start() > pos:
            out.append((pos, m.start(), None))
        out.append((m.start(), m.end(), personal[m.group()]))
        pos = m.end()
    if pos < len(text):
        out.append((pos, len(text), None))
    return out


def _vecinas(lista: list[Token], ini: int) -> tuple:
    """(tokens con su posición en el texto entero, inicios, finales): el contexto de MeCab para el modelo."""
    toks = lista if ini == 0 else [replace(tk, inicio=tk.inicio + ini) for tk in lista]
    return toks, [tk.inicio for tk in toks], [tk.inicio + len(tk.texto) for tk in toks]


def _analizar(text: str, ini: int, fin: int, usar_modelo: bool, vecinas: tuple | None = None) -> list[Segment]:
    """Segmentos de text[ini:fin] con las lecturas de MeCab (y del modelo).

    vecinas: los tokens de MeCab de los que el modelo saca el contexto. Se calculan una vez, con el primer análisis
    del tramo (sin volver a llamar a MeCab); si hay que reanalizar lo que sigue a un contador, se siguen usando los
    del primer análisis, como en la comparación de la 6i.
    """
    trozo = text[ini:fin]
    lista = tokens(trozo)
    if usar_modelo and vecinas is None:
        vecinas = _vecinas(lista, ini)
    segmentos: list[Segment] = []
    pos = 0
    contador_previo = ""  # contador de la palabra anterior (para 1年 + 中 sueltos)
    for k, tok in enumerate(lista):
        if tok.inicio > pos:  # espacios u otros caracteres que MeCab no devuelve
            segmentos.append(Segment(trozo[pos:tok.inicio]))
            contador_previo = ""  # 1年 中: ya no va pegado
        pos = tok.inicio + len(tok.texto)
        hecho = _contador(tok, trozo, segmentos)
        if hecho == "reanalizar":
            # MeCab había leído contador + sufijo como otra palabra (日中 = にっちゅう)
            # y eso arrastra a lo siguiente (雨 -> う): se vuelve a analizar el resto.
            return segmentos + _analizar(text, ini + pos, fin, usar_modelo, vecinas)
        if hecho:
            contador_previo = hecho
            continue
        if contador_previo and _es_sufijo(tok.texto, contador_previo):
            # El sufijo viene suelto detrás del contador (1年 + 中 «ちゅう»): misma lectura que pegado.
            segmentos.append(Segment(tok.texto, SUFIJOS_CONTADOR[tok.texto]))
            contador_previo = ""
            continue
        contador_previo = ""
        siguiente = lista[k + 1].texto if k + 1 < len(lista) else ""
        lectura = _preferida(tok.texto, siguiente) or tok.lectura
        if lectura and tiene_kanji(tok.texto):
            partes = split_okurigana(tok.texto, lectura)
            if usar_modelo:
                partes = _con_modelo(tok, partes, text, ini + tok.inicio, vecinas)
            segmentos += [Segment(t, r) for t, r in partes]
        else:
            segmentos.append(Segment(tok.texto))
    if pos < len(trozo):
        segmentos.append(Segment(trozo[pos:]))
    return segmentos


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
    cifras_previas = _CIFRAS_AL_FINAL.search(trozo, 0, tok.inicio).group()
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
            segmentos[:] = recortados + [Segment(cifras_previas + cifras_en_token + contador, lectura)]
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


def _con_modelo(tok: Token, partes, text: str, inicio: int, vecinas: tuple):
    """El modelo decide en cada trozo de kanji del token (RF-11; ADR-16): cambia la lectura de MeCab si el trozo está
    en su léxico y está seguro de otra. Frenos: sufijos, prefijos y LECTURAS_PREFERIDAS (modelo.frenado).

    inicio: posición del token en text; vecinas: los tokens de MeCab del texto (_vecinas). Sin archivo de modelo, no
    cambia nada.
    """
    m = modelo.cargar()
    if m is None:
        return partes
    toks, inicios, finales = vecinas
    out, pos = [], inicio
    for t, r in partes:
        if r and not modelo.frenado(tok.tipo, t, LECTURAS_PREFERIDAS):
            trozo = modelo.canonico(t)
            if trozo in m.lexico:
                r = m.decidir(trozo, r, modelo.contexto_mecab(toks, text, pos, pos + len(t), inicios, finales))
        out.append((t, r))
        pos += len(t)
    return out


def lecturas_candidatas(base: str, actual: str = "") -> list[str]:
    """Lecturas para ofrecer en F2: la actual, la personal, las conocidas y las del léxico del modelo (RF-12)."""
    m = modelo.cargar()
    out = [actual, personal.get(base, "")]
    out += LECTURAS_ALTERNATIVAS.get(base, []) + (m.lecturas(base) if m else [])
    vistos: set[str] = set()
    return [x for x in out if x and not (x in vistos or vistos.add(x))]


def _unir(segmentos: list[Segment]) -> list[Segment]:
    """Junta segmentos contiguos sin furigana (HTML más limpio)."""
    out: list[Segment] = []
    for s in segmentos:
        if out and s.ruby is None and out[-1].ruby is None:
            out[-1] = Segment(out[-1].text + s.text)
        else:
            out.append(s)
    return out
