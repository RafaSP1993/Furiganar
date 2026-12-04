"""The fixed A4 page: portrait with 15 mm margins."""

from furiganar import page


def test_a4_portrait_with_15_mm_margins():
    assert (page.PAGE_WIDTH_MM, page.PAGE_HEIGHT_MM, page.MARGIN_MM) == (210, 297, 15)
    assert page.content_mm() == (180, 267)


def test_page_mode_nominal_height():
    width, height = page.content_px()
    assert round(height, 2) == 1009.13
    assert round(width, 2) == 680.31


def test_editor_metrics():
    metrics = page.editor_metrics()
    assert metrics["altoUtilPx"] == round((297 - 2 * 15) * 96 / 25.4, 3)
    assert set(metrics) == {"anchoMm", "altoMm", "margenMm", "anchoUtilPx", "altoUtilPx"}
