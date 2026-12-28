"""Texts that the window shows: title, counts and statistics. Does not import Qt."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..texts import format_number, t

__all__ = ["count_text", "format_number", "page_text", "saved_text", "statistics_table", "window_title"]


def window_title(path: Path | None, dirty: bool) -> str:
    name = path.name if path else t("titulo.sin_titulo")
    return f"{name}{'*' if dirty else ''} - Furiganar"


def saved_text(path: Path | None, dirty: bool) -> str:
    """Return the save state for the status bar: "Unsaved", "Saved", or empty for a new document."""
    if dirty:
        return t("estado.sin_guardar")
    return t("estado.guardado") if path else ""


def count_text(total: int, selected: int | None = None) -> str:
    """Return "418 characters" or, with a selection, "12 of 418 characters"."""
    if selected is None:
        return t("recuento.caracter" if total == 1 else "recuento.caracteres", n=format_number(total))
    key = "recuento.seleccion_uno" if total == 1 else "recuento.seleccion"
    return t(key, sel=format_number(selected), total=format_number(total))


def page_text(info: dict[str, Any] | None) -> str | None:
    """Return "Page X of Y", or None outside page mode."""
    info = info or {}
    total = info.get("paginas") or 0
    if not (info.get("activo") and total):
        return None
    return t("estado.pagina_x_de_y", x=format_number(info.get("actual") or 1), y=format_number(total))


def statistics_table(document: dict[str, Any], selection: dict[str, Any] | None) -> str:
    """Return the HTML table of the statistics, with a column for the document and one for the selection."""
    columns = [(t("statistics.documento"), document)] + ([(t("statistics.seleccion"), selection)] if selection else [])

    def pages(entry: dict[str, Any]) -> str:
        return t(
            "statistics.paginas_lineas",
            paginas=format_number(entry["paginas_400"]),
            lineas=format_number(entry["lineas_400"]),
        )

    def a4_sheets(entry: dict[str, Any]) -> str:
        if entry is selection:
            return ""
        count = entry.get("paginas_a4")
        return format_number(count) if count else t("statistics.activa_page_mode")

    rows: list[tuple[str, Callable[[dict[str, Any]], str]]] = [
        (t("statistics.caracteres"), lambda entry: format_number(entry["caracteres"])),
        (t("statistics.caracteres_con_espacios"), lambda entry: format_number(entry["caracteres_con_espacios"])),
        (t("statistics.parrafos"), lambda entry: format_number(entry["parrafos"])),
        (t("statistics.paginas_400"), pages),
        (t("statistics.paginas_a4"), a4_sheets),
    ]
    cell = "<td style='padding:2px 0 2px 18px' align='right'>{}</td>"
    header = "<tr><td></td>" + "".join(cell.format(f"<b>{title}</b>") for title, _entry in columns) + "</tr>"
    body = "".join(
        f"<tr><td>{name}</td>" + "".join(cell.format(value(entry)) for _title, entry in columns) + "</tr>"
        for name, value in rows
    )
    note = f"<p style='color:gray'>{t('statistics.nota')}</p>"
    return f"<table>{header}{body}</table>{note}"
