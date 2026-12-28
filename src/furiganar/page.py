"""The A4 page: portrait with 15 mm margins. Does not import Qt."""

PAGE_WIDTH_MM = 210
PAGE_HEIGHT_MM = 297
MARGIN_MM = 15
PX_PER_MM = 96 / 25.4


def content_mm() -> tuple[float, float]:
    """Return the text area size in mm: paper minus margins."""
    return PAGE_WIDTH_MM - 2 * MARGIN_MM, PAGE_HEIGHT_MM - 2 * MARGIN_MM


def content_px() -> tuple[float, float]:
    """Return the text area size in CSS pixels."""
    width, height = content_mm()
    return width * PX_PER_MM, height * PX_PER_MM


def editor_metrics() -> dict[str, int | float]:
    """Return the page measurements that the editor needs, in mm and px."""
    width_px, height_px = content_px()
    return {
        "anchoMm": PAGE_WIDTH_MM,
        "altoMm": PAGE_HEIGHT_MM,
        "margenMm": MARGIN_MM,
        "anchoUtilPx": round(width_px, 3),
        "altoUtilPx": round(height_px, 3),
    }
