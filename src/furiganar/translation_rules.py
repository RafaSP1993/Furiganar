"""Rules that help the translation model with names, places, numbers and years. Does not import Qt."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from .readings import Token, has_kanji, kata_to_hira

NAMES_PATH = Path(__file__).with_name("translation_names.tsv")

# Words that the model nearly always copies to the translation. They take the place of what it does not know.
_CITIES = {
    "パリ": "Paris", "ロンドン": "London", "ベルリン": "Berlin", "マドリード": "Madrid",
    "ローマ": "Rome", "モスクワ": "Moscow", "ウィーン": "Vienna", "シドニー": "Sydney",
}
_SURNAMES = {
    "スミス": "Smith", "ジョンソン": "Johnson", "ブラウン": "Brown", "ウィルソン": "Wilson", "テイラー": "Taylor",
}
_NUMBERS = {number: number for number in ("37", "48", "59", "73")}
_FEASTS = {"クリスマス": "Christmas"}

# The year before the first one of each era, and its last year. Reiwa has no last year yet.
_ERAS = {"明治": (1867, 45), "大正": (1911, 15), "昭和": (1925, 64), "平成": (1988, 31), "令和": (2018, 99)}
_ERA_YEAR = re.compile("(明治|大正|昭和|平成|令和)([0-9]+|[〇一二三四五六七八九十]+|元)年(?!代)")
_YEAR_TWICE = re.compile(r"(?<!\d)(\d{4})年[（(]\1年[）)]")
_TENTHS = re.compile(
    "(?<![0-9〇一二三四五六七八九十百、,，.~〜～・-])([1-9一二三四五六七八九十])割(?![合るりっれらろ])"
    "(?:([1-9一二三四五六七八九])分)?(?![0-9一二三四五六七八九]*[分厘])"
)

_KANJI_DIGITS = "〇一二三四五六七八九"
_KANJI_UNITS = {"十": 10, "百": 100, "千": 1000}
_COUNTERS = (
    "億|万|年|月|日|時|分(?!の[0-9一二三四五六七八九十])|秒|人|円|歳|回|度|名|件|本|台|冊|枚|点|周年|[かカヶ]月|週間|"
    "メートル|キロ|グラム|パーセント|%"
)
_KANJI_NUMBER = re.compile(
    "(?<![0-9〇一二三四五六七八九十百千万億兆第数何幾])(?!十分|千日前|十人十色|百人一首|千本桜|十日[町市])"
    f"([〇一二三四五六七八九十百千]+)(?={_COUNTERS})"
)
_WITH_UNITS = re.compile("(?:D?千)?(?:D?百)?(?:D?十)?D?".replace("D", "[一二三四五六七八九]"))

_AMOUNT = r"\d[\d,]*(?:\.\d+)?千?"
_LARGE_NUMBER = re.compile(rf"(?<![\d.,第])(?:{_AMOUNT}[兆億万])+(?:{_AMOUNT})?(?!分の|[\d千])")
_LARGE_NUMBER_PART = re.compile(r"(\d[\d,]*(?:\.\d+)?)(千?)([兆億万]?)")
_LARGE_UNITS = {"兆": 10**12, "億": 10**8, "万": 10**4, "": 1}
_ENGLISH_UNITS = ((10**12, "trillion"), (10**9, "billion"), (10**6, "million"))

_HOLIDAYS = {"年末年始": "the New Year holidays", "お盆": "the Obon holidays", "大型連休": "the long holidays"}
_HOLIDAY = re.compile("|".join(_HOLIDAYS))
# With any of these, お盆 is a tray.
_TRAY = re.compile("茶|皿|料理|食器|コップ|グラス|[載乗の]せ|運[ばびぶべぼん]")

_TITLE = re.compile(
    "さん|氏|選手|容疑者|被告|監督|君|くん|ちゃん|様|議員|知事|市長|首相|大臣|会長|社長|教授|博士|投手"
)
_WRITTEN_READING = re.compile("[（(][ぁ-んァ-ヶー・ ]+[）)]")
_PLACE_SUFFIXES = {"県": " Prefecture", "府": " Prefecture", "市": "", "区": " Ward", "町": " Town", "村": " Village"}
_FACILITIES = {
    "駅": " Station", "空港": " Airport", "港": " Port", "川": " River", "サービスエリア": " Service Area",
    "パーキングエリア": " Parking Area", "インターチェンジ": " Interchange",
    "スマートインターチェンジ": " Smart Interchange",
}
_FACILITY = re.compile("|".join(sorted(_FACILITIES, key=len, reverse=True)))
_PLACE_PREFIXES = {"東": "Higashi-", "西": "Nishi-", "南": "Minami-", "北": "Kita-", "新": "Shin-"}
# The model knows these places, and MeCab gives the Japanese reading of the Chinese ones.
_KNOWN_PLACES = {
    "日本", "東京", "大阪", "京都", "北海道",
    "北京", "上海", "南京", "天津", "重慶", "広州", "武漢", "台北", "香港",
}
# The same characters with another meaning: "reads the newspaper every day" and "daily production".
_NOT_A_NAME = re.compile(r"毎日新聞を読|日産(?:約|\d)")
_KATAKANA_BEFORE = re.compile("[ァ-ヶー]$")

_ROMAJI = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "を": "o", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゔ": "vu",
}
_SMALL_VOWELS = {"ゃ": "a", "ゅ": "u", "ょ": "o"}


@dataclass(frozen=True)
class Protected:
    """A sentence for the model, and the name for each stand-in of its translation."""

    text: str
    stand_ins: dict[str, str]


@dataclass(frozen=True)
class _Change:
    """A piece of a sentence that gets a stand-in from a pool."""

    start: int
    end: int
    english: str
    pool: dict[str, str]


def rewrite(sentence: str) -> str:
    """Return the sentence with western years, percentages and digits, which the model translates better."""
    sentence = _YEAR_TWICE.sub(r"\1年", _ERA_YEAR.sub(_western_year, sentence))
    sentence = _TENTHS.sub(_percentage, sentence)
    return _KANJI_NUMBER.sub(_digits, sentence)


def protect(sentence: str, words: list[Token], *, only_known: bool = False) -> Protected:
    """Return the sentence with a stand-in for each name, place, holiday and large number.

    ``words`` are its MeCab words. With ``only_known``, only the names of the dictionary get a stand-in."""
    found = [*_known_names(sentence, words)]
    if not only_known:
        found += [*_holidays(sentence), *_people(sentence, words), *_facilities(sentence, words),
                  *_places(sentence, words), *_large_numbers(sentence)]
    changes: list[_Change] = []
    for change in found:
        if all(change.end <= other.start or change.start >= other.end for other in changes):
            changes.append(change)
    used: dict[str, str] = {}
    stand_ins: dict[str, str] = {}
    text, end = "", 0
    for change in sorted(changes, key=lambda change: change.start):
        original = sentence[change.start : change.end]
        if original not in used:
            free = [word for word in change.pool if word not in sentence and word not in used.values()]
            if not free:
                continue
            used[original] = free[0]
            stand_ins[change.pool[free[0]]] = change.english
        text += sentence[end : change.start] + used[original]
        end = change.end
    return Protected(text + sentence[end:], stand_ins)


def restore(translation: str, stand_ins: dict[str, str]) -> str | None:
    """Return the translation with the names in place of the stand-ins, or None when one is missing."""
    if not stand_ins:
        return translation
    # "37" is not lost in "37 people", but it is in "37,000 people".
    pattern = re.compile(rf"(?:\b(the|an?) )?(?<![\w.,])({'|'.join(stand_ins)})(?!\w|[.,]\d)", re.IGNORECASE)
    if {match[2].lower() for match in pattern.finditer(translation)} != {word.lower() for word in stand_ins}:
        return None
    by_word = {word.lower(): name for word, name in stand_ins.items()}

    def name(match: re.Match[str]) -> str:
        english, article = by_word[match[2].lower()], match[1]
        if not article:
            return english
        if english.startswith("the "):
            return ("The" if article[0].isupper() else "the") + english[3:]
        return f"{article} {english}"

    translation = pattern.sub(name, translation)
    for english in stand_ins.values():
        last = re.escape(english.split()[-1])
        translation = re.sub(rf"({re.escape(english)}) {last}\b", r"\1", translation, flags=re.IGNORECASE)
    return translation[:1].upper() + translation[1:]


def _small_number(text: str) -> int:
    """Return a number under 10,000 written with digits or kanji."""
    if text.isdigit() and text.isascii():
        return int(text)
    total = digits = 0
    for char in text:
        if char in _KANJI_UNITS:
            total += (digits or 1) * _KANJI_UNITS[char]
            digits = 0
        else:
            digits = digits * 10 + _KANJI_DIGITS.index(char)
    return total + digits


def _western_year(match: re.Match[str]) -> str:
    before, last = _ERAS[match[1]]
    year = 1 if match[2] == "元" else _small_number(match[2])
    return f"{before + year}年" if 1 <= year <= last else match[0]


def _percentage(match: re.Match[str]) -> str:
    return f"{_small_number(match[1]) * 10 + _small_number(match[2] or '〇')}%"


def _digits(match: re.Match[str]) -> str:
    """Return a kanji number in digits. One digit alone and approximate numbers (二三日) do not change."""
    text = match[1]
    if _KANJI_UNITS.keys() & set(text):
        return str(_small_number(text)) if _WITH_UNITS.fullmatch(text) else text
    approximate = len(text) == 2 and _KANJI_DIGITS.index(text[1]) == _KANJI_DIGITS.index(text[0]) + 1
    return text if len(text) == 1 or approximate else str(_small_number(text))


def _load_names() -> dict[str, str]:
    lines = NAMES_PATH.read_text(encoding="utf-8").splitlines()
    return dict(line.split("\t") for line in lines if line)


_NAMES = _load_names()
_NAME = re.compile("|".join(map(re.escape, sorted(_NAMES, key=len, reverse=True))))


def _known_names(sentence: str, words: list[Token]) -> Iterator[_Change]:
    """Yield the names of the dictionary. A name starts and ends where MeCab splits the words."""
    starts = {word.start for word in words}
    ends = {word.start + len(word.text) for word in words}
    foreign = {word.start + len(word.text) for word in words if word.pos4 == "国" or _KATAKANA_BEFORE.search(word.text)}
    for match in _NAME.finditer(sentence):
        if match.start() not in starts or match.end() not in ends or match.start() in foreign:
            continue
        if not _NOT_A_NAME.match(sentence, match.start()):
            yield _Change(match.start(), match.end(), _NAMES[match[0]], _CITIES)


def _holidays(sentence: str) -> Iterator[_Change]:
    for match in _HOLIDAY.finditer(sentence):
        if match[0] != "お盆" or not _TRAY.search(sentence):
            yield _Change(match.start(), match.end(), _HOLIDAYS[match[0]], _FEASTS)


def _is_person(word: Token) -> bool:
    return word.pos2 == "固有名詞" and word.pos3 == "人名" and has_kanji(word.text) and bool(word.reading)


def _people(sentence: str, words: list[Token]) -> Iterator[_Change]:
    """Yield the people with surname and given name, or with a title. A name with its written reading does not count."""
    index = 0
    while index < len(words):
        name = [word for word in words[index : index + 2] if _is_person(word)] if _is_person(words[index]) else []
        index += len(name) or 1
        if not name:
            continue
        end = name[-1].start + len(name[-1].text)
        full = [word.pos4 for word in name] == ["姓", "名"]
        if (full or _TITLE.match(sentence, end)) and not _WRITTEN_READING.match(sentence, end):
            english = " ".join(_romaji(word.reading or "") for word in reversed(name))
            yield _Change(name[0].start, end, english, _SURNAMES)


def _places(sentence: str, words: list[Token]) -> Iterator[_Change]:
    """Yield the prefectures, cities, wards, towns and villages."""
    for word, suffix in pairwise(words):
        is_place = word.pos2 == "固有名詞" and word.pos3 == "地名" and word.pos4 != "国" and has_kanji(word.text)
        if is_place and word.reading and word.text not in _KNOWN_PLACES and suffix.text in _PLACE_SUFFIXES:
            english = _romaji(word.reading) + _PLACE_SUFFIXES[suffix.text]
            yield _Change(word.start, suffix.start + len(suffix.text), english, _CITIES)


def _facilities(sentence: str, words: list[Token]) -> Iterator[_Change]:
    """Yield the stations, airports, ports, rivers and motorway areas."""
    ends = {word.start + len(word.text) for word in words}
    before = None
    for word in words:
        previous, before = before, word
        end = word.start + len(word.text)
        facility = _FACILITY.match(sentence, end)
        if not facility or facility.end() not in ends or word.pos2 != "固有名詞" or not has_kanji(word.text):
            continue
        prefix = _PLACE_PREFIXES.get(previous.text, "") if previous else ""
        # 猪津駅 split as 猪 and 津: the name is longer than the word.
        cut = previous is not None and previous.type == "名詞" and len(previous.text) == 1 and has_kanji(previous.text)
        if not word.reading or (not prefix and (cut or word.text in _KNOWN_PLACES)):
            continue
        start = previous.start if previous and prefix else word.start
        yield _Change(start, facility.end(), prefix + _romaji(word.reading) + _FACILITIES[facility[0]], _CITIES)


def _large_numbers(sentence: str) -> Iterator[_Change]:
    for match in _LARGE_NUMBER.finditer(sentence):
        yield _Change(match.start(), match.end(), _english_number(match[0]), _NUMBERS)


def _english_number(text: str) -> str:
    """Return a number with 万, 億 or 兆 in English: 1億2,400万 is "124 million"."""
    value = int(sum(
        Decimal(amount.replace(",", "")) * (1000 if thousand else 1) * _LARGE_UNITS[unit]
        for amount, thousand, unit in _LARGE_NUMBER_PART.findall(text)
    ))
    for size, unit in _ENGLISH_UNITS:
        if value >= size:
            # Up to three decimals; a more exact number stays in digits.
            return f"{Decimal(value) / size:f} {unit}" if value % (size // 1000) == 0 else f"{value:,}"
    return f"{value:,}"


def _romaji(reading: str) -> str:
    """Return a reading in Hepburn romanization, without marks for long vowels."""
    text = ""
    double = False
    for char in kata_to_hira(reading):
        if char == "っ":
            double = True
        elif char in _SMALL_VOWELS:
            text = text[:-1] + ("" if text.endswith(("shi", "chi", "ji")) else "y") + _SMALL_VOWELS[char]
        elif char in _ROMAJI:
            sound = _ROMAJI[char]
            if double:
                text += "t" if sound.startswith("c") else sound[0]
            text += sound
            double = False
    return re.sub("uu", "u", re.sub("ou|oo", "o", text)).capitalize()
