"""La página de la v1: A4 vertical con márgenes de 15 mm. No importa Qt.

Es fija en la v1 (decisión del 2026-11-19; ver `docs/INSTRUCCIONES_UI_UX.md`,
sección 10.5). La usan los dos sitios que tienen que coincidir: la exportación
a PDF (`QPageLayout` en main_window.py) y el modo página de la 6h, que calcula
dónde empieza cada hoja en pantalla (el editor recibe estas medidas con
`configurarPagina`). Cuando los márgenes sean configurables, saldrán de una
clave `pagina` de los datos del documento en vez de estas constantes.
"""

ANCHO_MM = 210   # A4
ALTO_MM = 297
MARGEN_MM = 15   # los cuatro iguales
PX_POR_MM = 96 / 25.4  # 96 px por pulgada, como CSS


def util_mm() -> tuple[float, float]:
    """(ancho, alto) del texto en la hoja: el papel menos los márgenes."""
    return ANCHO_MM - 2 * MARGEN_MM, ALTO_MM - 2 * MARGEN_MM


def util_px() -> tuple[float, float]:
    """Lo mismo en px de CSS. El alto es el «alto nominal» del modo página:
    (297 − 2 × 15) × 96 / 25,4 = 1009,13 px, el que coincide con el PDF del
    Chromium de PySide6 (test_pantalla_igual_al_pdf_qt.py; sección 10.5)."""
    ancho, alto = util_mm()
    return ancho * PX_POR_MM, alto * PX_POR_MM


def para_editor() -> dict[str, int | float]:
    """Las medidas que necesita el editor (configurarPagina), en mm y en px."""
    ancho_px, alto_px = util_px()
    return {
        "anchoMm": ANCHO_MM,
        "altoMm": ALTO_MM,
        "margenMm": MARGEN_MM,
        "anchoUtilPx": round(ancho_px, 3),
        "altoUtilPx": round(alto_px, 3),
    }
