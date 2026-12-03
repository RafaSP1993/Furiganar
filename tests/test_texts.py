"""UI texts: three languages, placeholders, and language switching."""

from collections.abc import Iterator
from string import Formatter

import pytest

from furiedit import texts


@pytest.fixture(autouse=True)
def idioma_por_defecto() -> Iterator[None]:
    yield
    texts.set_language(texts.DEFAULT_LANGUAGE)


def _placeholders(text: str) -> set[str]:
    return {field for _, field, _, _ in Formatter().parse(text) if field}


def test_no_key_is_missing_any_language():
    for key, row in texts.TEXTS.items():
        assert set(row) == set(texts.LANGUAGES), key


def test_no_text_is_empty():
    for key, row in texts.TEXTS.items():
        for code, text in row.items():
            assert text.strip(), f"{key} ({code})"


def test_placeholders_are_identical_in_all_three_languages():
    for key, row in texts.TEXTS.items():
        placeholders = [_placeholders(row[code]) for code in texts.LANGUAGES]
        assert placeholders[0] == placeholders[1] == placeholders[2], key


def test_unknown_key_returns_the_key():
    assert texts.t("no.existe") == "no.existe"


def test_changing_language_changes_what_t_returns():
    texts.set_language("en")
    assert texts.t("menu.ver.idioma") == "Language"
    assert texts.t("recuento.caracteres", n=12) == "12 characters"
    texts.set_language("ja")
    assert texts.t("menu.ver.idioma") == "言語"
    assert texts.t("recuento.caracteres", n=12) == "12文字"


@pytest.mark.parametrize(
    ("locale", "codigo"), [("es_ES", "es"), ("ja_JP", "ja"), ("en-US", "en"), ("fr_FR", "en"), ("C", "en")]
)
def test_first_use_uses_system_language_if_supported_else_english(locale, codigo):
    assert texts.language_from_locale(locale) == codigo
