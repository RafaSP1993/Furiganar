"""Los textos de la interfaz (RF-43): tres idiomas, huecos y cambio de idioma."""

from collections.abc import Iterator
from string import Formatter

import pytest

from furiedit import textos


@pytest.fixture(autouse=True)
def idioma_por_defecto() -> Iterator[None]:
    yield
    textos.poner_idioma(textos.IDIOMA_POR_DEFECTO)


def _huecos(texto: str) -> set[str]:
    return {campo for _, campo, _, _ in Formatter().parse(texto) if campo}


def test_a_ninguna_clave_le_falta_ningun_idioma():
    for clave, fila in textos.TEXTOS.items():
        assert set(fila) == set(textos.IDIOMAS), clave


def test_ningun_texto_esta_vacio():
    for clave, fila in textos.TEXTOS.items():
        for codigo, texto in fila.items():
            assert texto.strip(), f"{clave} ({codigo})"


def test_los_huecos_son_los_mismos_en_los_tres_idiomas():
    for clave, fila in textos.TEXTOS.items():
        huecos = [_huecos(fila[codigo]) for codigo in textos.IDIOMAS]
        assert huecos[0] == huecos[1] == huecos[2], clave


def test_clave_desconocida_devuelve_la_clave():
    assert textos.t("no.existe") == "no.existe"


def test_cambiar_de_idioma_cambia_lo_que_devuelve_t():
    textos.poner_idioma("en")
    assert textos.t("menu.ver.idioma") == "Language"
    assert textos.t("recuento.caracteres", n=12) == "12 characters"
    textos.poner_idioma("ja")
    assert textos.t("menu.ver.idioma") == "言語"
    assert textos.t("recuento.caracteres", n=12) == "12文字"


@pytest.mark.parametrize(
    ("locale", "codigo"), [("es_ES", "es"), ("ja_JP", "ja"), ("en-US", "en"), ("fr_FR", "en"), ("C", "en")]
)
def test_la_primera_vez_se_usa_el_idioma_del_sistema_si_es_uno_de_los_tres_y_si_no_ingles(locale, codigo):
    assert textos.idioma_de_locale(locale) == codigo
