"""La página fija de la v1 (A4 vertical, 15 mm): Fase 6g."""
from furiedit import pagina


def test_a4_vertical_con_15_mm():
    assert (pagina.ANCHO_MM, pagina.ALTO_MM, pagina.MARGEN_MM) == (210, 297, 15)
    assert pagina.util_mm() == (180, 267)


def test_alto_nominal_del_modo_pagina():
    # El que coincide con el PDF en el Chromium de PySide6 (sección 10.5).
    ancho, alto = pagina.util_px()
    assert round(alto, 2) == 1009.13
    assert round(ancho, 2) == 680.31


def test_para_editor():
    p = pagina.para_editor()
    assert p["altoUtilPx"] == round((297 - 2 * 15) * 96 / 25.4, 3)
    assert set(p) == {"anchoMm", "altoMm", "margenMm", "anchoUtilPx", "altoUtilPx"}
