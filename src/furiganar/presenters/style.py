"""Presenter of the format, the links and the document data. Does not import Qt."""

from __future__ import annotations

import copy
from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Any

from .. import conversion, document
from ..links import valid_link
from ..schemas import BULLETS, NUMBERINGS
from ..texts import t
from .ports import EditorStyle, StyleView
from .state import DocumentState

MIN_FONT_SIZE_PT, MAX_FONT_SIZE_PT = 6, 200
BASE_STYLE = "normal"


def new_id(prefix: str, used: Collection[str]) -> str:
    """Return an id that is not in ``used``."""
    number = 1
    while f"{prefix}{number}" in used:
        number += 1
    return f"{prefix}{number}"


def can_remove_row(rows: int) -> bool:
    """Return whether the user can delete a row. At least one highlight and one color remain."""
    return rows > 1


def is_base_style(ident: str) -> bool:
    return ident == BASE_STYLE


def sites_text(count: int) -> str:
    return t("plural.sitio") if count == 1 else t("plural.sitios", n=count)


def paragraphs_text(count: int) -> str:
    return t("plural.parrafo") if count == 1 else t("plural.parrafos", n=count)


@dataclass(frozen=True)
class FormatState:
    """The selection format that the editor sends, as the toolbars need it."""

    raw: dict[str, Any]

    def is_marked(self, key: str) -> bool:
        return bool(self.raw.get(key))

    @property
    def tcy(self) -> bool:
        return bool(self.raw.get("tcy"))

    def has_spacing(self, value: float) -> bool:
        spacing = self.raw.get("espaciado")
        return spacing is not None and abs(spacing - value) < 0.005

    @property
    def font(self) -> str:
        return str(self.raw.get("fuente") or "")

    @property
    def size(self) -> str:
        """Return the text of the size box: "12", "10.5" or empty."""
        points = self.raw.get("tamano") or 0
        return f"{points:g}" if points else ""

    @property
    def style(self) -> Any:
        """Return the style id of the paragraph."""
        return self.raw.get("estilo", BASE_STYLE)

    @property
    def _paragraph(self) -> dict[str, Any]:
        paragraph = self.raw.get("parrafo")
        return paragraph if isinstance(paragraph, dict) else {}

    @property
    def alignment(self) -> str:
        """Return the alignment ("izquierda"…), or empty when the paragraphs differ."""
        return str(self._paragraph.get("alineacion") or "")

    @property
    def first_line(self) -> bool:
        """Return whether every selected paragraph has a first-line indent (字下げ)."""
        return self._paragraph.get("primera") == 1

    @property
    def line_spacing(self) -> str | None:
        """Return the direct line spacing ("23"), empty for the one of the style, or None when the paragraphs differ."""
        value = self._paragraph.get("interlineado", "")
        return None if value is None else str(value)

    @property
    def list_kind(self) -> str:
        """Return the list ("disco", "cifras"…), or empty without one or when the paragraphs differ."""
        return str(self._paragraph.get("lista") or "")

    @property
    def border(self) -> str:
        """Return the border ("caja" or "abajo"), or empty without one or when the paragraphs differ."""
        return str(self._paragraph.get("borde") or "")

    @property
    def shading(self) -> str:
        """Return the highlight id of the shading, or empty without one or when the paragraphs differ."""
        return str(self._paragraph.get("sombreado") or "")


class StylePresenter:
    """Applies formats, links and styles, and changes the document data."""

    def __init__(
        self,
        editor: EditorStyle,
        view: StyleView,
        state: DocumentState,
        on_modified: Callable[[], None],
    ) -> None:
        """``on_modified`` marks the document as changed."""
        self.editor, self.view, self.state = editor, view, state
        self._on_modified = on_modified
        self._format = FormatState({})
        self._bullet, self._numbering = BULLETS[0], NUMBERINGS[0]


    def apply_format(self, key: str) -> None:
        """Turn a format of the selection on or off."""
        self.view.focus_editor()
        self.editor.toggle_format(key, self._after_format)

    def remove_format(self) -> None:
        self.view.focus_editor()
        self.editor.remove_format(self._after_format)

    def highlight(self, ident: str) -> None:
        """Highlight the selection. An empty id removes the highlight."""
        self.view.focus_editor()
        if not ident:
            self.editor.remove_highlight(self._after_format)
            return
        self.state.current_highlight = ident
        self.view.fill_highlight_menu()
        self.editor.highlight(ident, self._after_format)

    def color_text(self, ident: str) -> None:
        """Color the selection. An empty id removes the color."""
        self.view.focus_editor()
        if not ident:
            self.editor.remove_color(self._after_format)
            return
        self.state.current_color = ident
        self.view.fill_color_menu()
        self.editor.color_text(ident, self._after_format)

    def set_spacing(self, em: float) -> None:
        """Set the character spacing of the selection. 0 removes it."""
        self.view.focus_editor()
        self.editor.set_spacing(f"{em:g}em" if em else "", self._after_format)

    def set_font(self, family: str) -> None:
        """Set the font of the selection."""
        if not family:
            return
        self.view.focus_editor()
        self.editor.set_font(family, self._after_format)

    def set_size(self, text: str) -> None:
        """Set the size of the selection in whole points, from 6 to 200."""
        text = text.strip()
        if not text.isdigit():
            return
        points = max(MIN_FONT_SIZE_PT, min(MAX_FONT_SIZE_PT, int(text)))
        self.view.focus_editor()
        self.editor.set_size(points, self._after_format)

    def align(self, value: str) -> None:
        """Align the selected paragraphs. The active value turns off."""
        self.view.focus_editor()
        self.editor.align(value, self._after_paragraph)

    def indent(self, step: int) -> None:
        """Increase (1) or decrease (-1) the indent of the selected paragraphs by 1 em."""
        self.view.focus_editor()
        self.editor.indent(step, self._after_paragraph)

    def toggle_first_line(self) -> None:
        self.view.focus_editor()
        self.editor.toggle_first_line(self._after_paragraph)

    def set_line_spacing(self, value: str) -> None:
        """Set the line spacing of the selected paragraphs. An empty value returns to the style."""
        self.view.focus_editor()
        self.editor.set_line_spacing(value, self._after_paragraph)

    def set_list(self, value: str) -> None:
        """Set the bullets or numbers of the selected paragraphs. An empty or active value removes them."""
        if value in BULLETS:
            self._bullet = value
        elif value in NUMBERINGS:
            self._numbering = value
        self.view.focus_editor()
        self.editor.set_list(value, self._after_paragraph)

    def toggle_bullets(self) -> None:
        """Remove the current bullets, or set the last bullet that the user chose."""
        current = self._format.list_kind
        self.set_list(current if current in BULLETS else self._bullet)

    def toggle_numbering(self) -> None:
        """Remove the current numbers, or set the last numbering that the user chose."""
        current = self._format.list_kind
        self.set_list(current if current in NUMBERINGS else self._numbering)

    def set_border(self, value: str) -> None:
        """Set the border of the selected paragraphs. An empty or active value removes it."""
        self.view.focus_editor()
        self.editor.set_border(value, self._after_paragraph)

    def set_shading(self, ident: str) -> None:
        """Shade the selected paragraphs with a highlight color. An empty or active id removes it."""
        self.view.focus_editor()
        self.editor.set_shading(ident, self._after_paragraph)

    def edit_link(self) -> None:
        """Show the link dialog and put the link on the selection or at the cursor (Ctrl+K)."""

        def on_info(info: Any) -> None:
            info = info or {}
            text = str(info.get("texto") or "")
            answer = self.view.ask_link(text, str(info.get("href") or ""), not info.get("varios"))
            if answer is None:
                self.view.focus_editor()
                return
            new_text, address = answer
            self.view.focus_editor()
            self.editor.set_link(new_text, address, self._after_link)

        self.editor.link_info(on_info)

    def remove_link(self) -> None:
        """Remove the link of the selection or the link at the cursor."""

        def after(result: Any) -> None:
            if result == "sin-enlace":
                self.view.show_notice(t("aviso.sin_enlace"))
            self._after_link(result)

        self.view.focus_editor()
        self.editor.remove_link(after)

    def open_link(self) -> None:
        """Open the address of the link if it is valid (Ctrl+click)."""

        def on_info(info: Any) -> None:
            address = str((info or {}).get("href") or "")
            if valid_link(address):
                self.view.open_link(address)
            elif address:
                self.view.show_notice(t("aviso.enlace_no_valido"))

        self.editor.link_info(on_info)

    def _after_link(self, result: Any) -> None:
        if result == "componiendo":
            self.view.show_notice(t("aviso.termina_ime"))
        elif result == "no-valida":
            self.view.show_notice(t("aviso.enlace_no_valido"))
        self.request_format()

    def _after_paragraph(self, result: Any) -> None:
        if result == "componiendo":
            self.view.show_notice(t("aviso.termina_ime"))
        self.request_format()

    def _after_format(self, result: Any) -> None:
        if result == "sin-seleccion":
            self.view.show_notice(t("aviso.selecciona_para_formato"))
        self.request_format()

    def request_format(self) -> None:
        self.editor.format_state(self._show_format)

    def _show_format(self, state: Any) -> None:
        self._format = FormatState(state or {})
        self.view.show_format(self._format)


    def convert_characters(self, character_type: str) -> None:
        """Convert the selection to a character type (Format → Character type)."""
        self.view.focus_editor()

        def on_info(info: Any) -> None:
            if not info:
                self.view.show_notice(t("aviso.selecciona_para_convertir"))
                return
            new_texts = [conversion.convert(text, character_type) for text in info["textos"]]
            skipped = int(info.get("rubies") or 0)

            def after(result: Any) -> None:
                notices = []
                if result == "cambiado":
                    notices.append(t("aviso.conversion_texto_cambiado"))
                elif result == "sin-cambio":
                    notices.append(t("aviso.nada_que_convertir"))
                if skipped:
                    key = "aviso.saltada_con_furigana" if skipped == 1 else "aviso.saltadas_con_furigana"
                    notices.append(t(key, n=skipped))
                if notices:
                    self.view.show_notice(" ".join(notices))
                self.request_format()

            self.editor.apply_conversion(new_texts, after)

        self.editor.texts_to_convert(on_info)

    def horizontal_digits(self) -> None:
        """Turn horizontal digits (縦中横) on or off for 2 to 4 digits."""
        self.view.focus_editor()

        def after(result: Any) -> None:
            if result == "no-cifras":
                self.view.show_notice(t("aviso.tcy_no_cifras"))
            elif result == "sin-seleccion":
                self.view.show_notice(t("aviso.tcy_sin_seleccion"))
            elif result == "ok" and not self.view.is_vertical():
                self.view.show_notice(t("aviso.tcy_hecho"))
            self.request_format()

        self.editor.horizontal_digits(after)

    def insert_symbol(self, opening: str, closing: str = "") -> None:
        """Insert a symbol, or a pair of symbols around the selection."""
        self.view.focus_editor()
        self.editor.insert_symbol(opening, closing)

    def insert_page_break(self) -> None:
        """Insert a page break at the cursor (Insert → Page break)."""
        self.view.focus_editor()

        def after(result: Any) -> None:
            if result == "sin-cursor":
                self.view.show_notice(t("aviso.salto_sin_cursor"))
            elif result == "en-tabla":
                self.view.show_notice(t("aviso.salto_en_tabla"))

        self.editor.insert_break(after)


    def apply_style(self, ident: str) -> None:
        """Apply a style to the paragraph at the cursor or to the selected paragraphs."""
        self.view.focus_editor()
        self.editor.apply_style(ident, self._after_style)

    def _after_style(self, result: Any) -> None:
        if result == "sin-seleccion":
            self.view.show_notice(t("aviso.estilo_sin_cursor"))
        self.request_format()

    def edit_styles(self) -> None:
        """Show the styles dialog and apply its changes. A new style starts from the selection format."""

        def on_info(info: Any) -> None:
            info = info or {}
            uses = (info.get("usos") or {}).get("estilos", {})
            rows = self.view.ask_styles(document.styles(self.state.data), info.get("estado") or {}, uses)
            if rows is not None:
                self.change_table("estilos", rows)

        self.editor.state_and_uses(on_info)

    def edit_highlights(self) -> None:
        """Show the highlights dialog and apply its changes."""

        def on_uses(uses: Any) -> None:
            rows = self.view.ask_highlights(self.state.data["resaltados"], (uses or {}).get("resaltados"))
            if rows is not None:
                self.change_table("resaltados", rows)

        self.editor.data_uses(on_uses)

    def edit_colors(self) -> None:
        """Show the text colors dialog and apply its changes."""

        def on_uses(uses: Any) -> None:
            rows = self.view.ask_colors(document.colors(self.state.data), (uses or {}).get("colores"))
            if rows is not None:
                self.change_table("colores", rows)

        self.editor.data_uses(on_uses)

    def change_table(self, key: str, rows: list[dict[str, Any]]) -> None:
        """Replace the highlights, colors or styles of the document, and clean the text that used the deleted ones."""
        remaining = {row["id"] for row in rows}
        removed = [row["id"] for row in self.state.data[key] if row["id"] not in remaining]
        self.state.data = document.normalize({**self.state.data, key: rows})
        self.apply_data()
        if removed:
            lists: dict[str, list[str]] = {"resaltados": [], "colores": [], "estilos": []}
            lists[key] = removed
            self.editor.forget_data(lists["resaltados"], lists["colores"], lists["estilos"])
        self._on_modified()
        self.request_format()

    def update_style_from_selection(self) -> None:
        """Add the format of the selection to the style of its paragraph, as in Word."""

        def on_info(info: Any) -> None:
            if not info:
                self.view.show_notice(t("aviso.estilo_sin_seleccion"))
                return
            if not info.get("estilo"):
                self.view.show_notice(t("aviso.estilos_distintos"))
                return
            changes = info.get("cambios") or {}
            if not changes:
                self.view.show_notice(t("aviso.formato_igual_al_estilo"))
                return
            styles = copy.deepcopy(document.styles(self.state.data))
            style = next((item for item in styles if item["id"] == info["estilo"]), None)
            if style is None:
                return
            style.update(changes)
            self.change_table("estilos", styles)
            self.view.show_notice(t("aviso.estilo_actualizado", nombre=style["nombre"]))

        self.view.focus_editor()
        self.editor.format_for_style(on_info)


    def apply_data(self) -> None:
        """Send the document data to the editor and update the menus."""
        self.editor.apply_data_css(document.data_css(self.state.data))
        self.editor.configure_numbering(self.state.data["numeracion"])
        self.view.refresh_data()

    def set_furigana_size(self, percent: int) -> None:
        """Set the furigana size of the document, in % of the text size."""
        if percent == self.state.data.get("furigana"):
            return
        self.state.data = document.normalize({**self.state.data, "furigana": percent})
        self.apply_data()
        self._on_modified()
        self.view.show_notice(t("aviso.tamano_furigana", pct=self.state.data["furigana"]))

    def edit_numbering(self) -> None:
        """Show the page numbering dialog and apply its changes."""
        chosen = self.view.ask_numbering(self.state.data["numeracion"])
        if chosen is None:
            return
        new_data = document.normalize({**self.state.data, "numeracion": chosen})
        if new_data["numeracion"] == self.state.data["numeracion"]:
            return
        self.state.data = new_data
        self.apply_data()
        self._on_modified()
        if not new_data["numeracion"]["activa"]:
            self.view.show_notice(t("aviso.paginas_sin_numerar"))
        elif self.view.page_mode_checked() and self.view.page_mode_allowed():
            self.view.show_notice(t("aviso.paginas_numeradas"))
        else:
            self.view.show_notice(t("aviso.paginas_numeradas_modo"))
