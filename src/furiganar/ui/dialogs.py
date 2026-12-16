"""Dialogs: readings, links, highlights, styles, and page numbering."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..document import NUMBER_START_MAX, NUMBER_TEXT_MAX, number_text
from ..links import MAX_LINK_LENGTH, complete_link, valid_link
from ..presenters.style import can_remove_row, is_base_style, new_id, paragraphs_text, sites_text
from ..schemas import IMAGE_ALIGNMENTS, IMAGE_ALT_MAX, IMAGE_WIDTHS, TABLE_MAX_COLUMNS, TABLE_MAX_ROWS
from ..texts import t
from .icons import color_icon, japanese_fonts

NEW_COLOR = "#e3d7f4"
NEW_TEXT_COLOR = ("#6a1b9a", "#ce93d8")


class ReadingDialog(QDialog):
    """Reading for a word: type it or choose among the candidates."""

    def __init__(self, parent, title: str, base: str, candidates: list[str], empty_removes: bool):
        super().__init__(parent)
        self.setWindowTitle(title)
        word_label = QLabel(base)
        font = word_label.font()
        font.setPointSizeF(font.pointSizeF() * 2)
        word_label.setFont(font)
        word_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.reading_combo = QComboBox()
        self.reading_combo.setEditable(True)
        self.reading_combo.addItems(candidates)
        self.reading_combo.setMinimumWidth(300)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        hints = []
        if len(candidates) > 1:
            hints.append(t("dialogo.lectura.pista_lista"))
        if empty_removes:
            hints.append(t("dialogo.lectura.pista_vacia"))
        layout = QVBoxLayout(self)
        layout.addWidget(word_label)
        layout.addWidget(QLabel(t("dialogo.lectura.lectura")))
        layout.addWidget(self.reading_combo)
        if hints:
            help_label = QLabel("\n".join(hints))
            help_label.setEnabled(False)
            layout.addWidget(help_label)
        layout.addWidget(buttons)
        self.reading_combo.lineEdit().selectAll()
        self.reading_combo.setFocus()

    def reading(self) -> str:
        return self.reading_combo.currentText().strip()


class LinkDialog(QDialog):
    """Link text and address; OK only with a valid address (http, https or mailto)."""

    def __init__(self, parent, text: str, address: str, text_editable: bool):
        super().__init__(parent)
        self.setWindowTitle(t("dialogo.enlace.titulo_editar" if address else "dialogo.enlace.titulo"))
        self.text_edit = QLineEdit(text)
        self.text_edit.setEnabled(text_editable)
        self.address_edit = QLineEdit(address)
        self.address_edit.setMaxLength(MAX_LINK_LENGTH)
        self.address_edit.setPlaceholderText("https://")
        self.address_edit.setMinimumWidth(360)
        self.hint = QLabel(t("dialogo.enlace.pista"))
        self.hint.setEnabled(False)
        self.hint.setWordWrap(True)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(t("dialogo.enlace.texto"), self.text_edit)
        form.addRow(t("dialogo.enlace.direccion"), self.address_edit)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.hint)
        layout.addWidget(self.buttons)
        self.address_edit.textChanged.connect(self._check)
        self._check()
        (self.address_edit if text or not text_editable else self.text_edit).setFocus()
        self.address_edit.selectAll()

    def _check(self) -> None:
        ok = valid_link(self.address())
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)
        self.hint.setText(t("dialogo.enlace.pista" if ok or not self.address_edit.text().strip()
                            else "dialogo.enlace.no_valida"))

    def address(self) -> str:
        return complete_link(self.address_edit.text())

    def link(self) -> tuple[str, str]:
        return self.text_edit.text().strip(), self.address()


class ImageDialog(QDialog):
    """Width, alignment and alternative text of the selected image."""

    def __init__(self, parent, width: str, alignment: str, alt: str, vertical: bool):
        super().__init__(parent)
        self.setWindowTitle(t("dialogo.imagen.titulo"))
        self.width_combo = QComboBox()
        for value in IMAGE_WIDTHS:
            self.width_combo.addItem(f"{value} %", value)
        self.width_combo.setCurrentIndex(max(0, self.width_combo.findData(width)))
        self.alignment_combo = QComboBox()
        for value in IMAGE_ALIGNMENTS:
            key = f"dialogo.imagen.{value}" + (".vertical" if vertical and value != "centro" else "")
            self.alignment_combo.addItem(t(key), value)
        self.alignment_combo.setCurrentIndex(max(0, self.alignment_combo.findData(alignment)))
        self.alt_edit = QLineEdit(alt)
        self.alt_edit.setMaxLength(IMAGE_ALT_MAX)
        self.alt_edit.setMinimumWidth(320)
        hint = QLabel(t("dialogo.imagen.pista"))
        hint.setEnabled(False)
        hint.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(t("dialogo.imagen.ancho"), self.width_combo)
        form.addRow(t("dialogo.imagen.alineacion"), self.alignment_combo)
        form.addRow(t("dialogo.imagen.alt"), self.alt_edit)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)

    def image(self) -> tuple[str, str, str]:
        return self.width_combo.currentData(), self.alignment_combo.currentData(), self.alt_edit.text().strip()


class TableDialog(QDialog):
    """Rows and columns of a new table, 3 × 3 by default."""

    DEFAULT = 3

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("dialogo.tabla.titulo"))
        self.rows_box = self._box(TABLE_MAX_ROWS)
        self.columns_box = self._box(TABLE_MAX_COLUMNS)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(t("dialogo.tabla.filas"), self.rows_box)
        form.addRow(t("dialogo.tabla.columnas"), self.columns_box)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.rows_box.setFocus()
        self.rows_box.selectAll()

    def _box(self, maximum: int) -> QSpinBox:
        box = QSpinBox()
        box.setRange(1, maximum)
        box.setValue(self.DEFAULT)
        return box

    def table(self) -> tuple[int, int]:
        return self.rows_box.value(), self.columns_box.value()


class ColorsDialog(QDialog):
    """Table of the document's named colors: highlights and text colors."""

    def __init__(self, parent, title: str, rows: list[dict], columns: list[tuple[str, str]],
                 uses: dict | None, help_text: str, prefix: str, new_entry: dict, kind: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(460, 340)
        self.columns = columns
        self.uses = uses or {}
        self.prefix, self.new_entry, self.kind = prefix, new_entry, kind
        self.table = QTableWidget(0, 1 + len(columns))
        self.table.setHorizontalHeaderLabels([t("dialogo.colores.nombre")] + [c[1] for c in columns])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(len(columns)):
            header.setSectionResizeMode(i + 1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        for f in rows:
            self._row(f["id"], f["nombre"], [f[c] for c, _ in columns])

        add_button = QPushButton(t("boton.anadir"))
        add_button.clicked.connect(self._add)
        color_button = QPushButton(t("boton.cambiar_color"))
        color_button.clicked.connect(self._choose_color)
        remove_button = QPushButton(t("boton.quitar"))
        remove_button.clicked.connect(self._remove)
        button_row = QHBoxLayout()
        for button in (add_button, color_button, remove_button):
            button_row.addWidget(button)
        button_row.addStretch()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(help_text))
        layout.addWidget(self.table)
        layout.addLayout(button_row)
        layout.addWidget(buttons)

    def _row(self, ident: str, name: str, colors: list[str]) -> int:
        n = self.table.rowCount()
        self.table.insertRow(n)
        name_cell = QTableWidgetItem(name)
        name_cell.setData(Qt.ItemDataRole.UserRole, ident)
        self.table.setItem(n, 0, name_cell)
        for i, color in enumerate(colors):
            self.table.setItem(n, i + 1, self._color_cell(color))
        return n

    def _color_cell(self, color: str) -> QTableWidgetItem:
        """Color is chosen with the system dialog, not typed."""
        cell = QTableWidgetItem(color)
        cell.setIcon(color_icon(color))
        cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return cell

    def _add(self) -> None:
        name = t(f"dialogo.colores.nuevo_{self.kind}")
        n = self._row(self._new_id(), name, [self.new_entry[c] for c, _ in self.columns])
        self.table.setCurrentCell(n, 0)
        self.table.editItem(self.table.item(n, 0))

    def _new_id(self) -> str:
        """An unused id: those in the text must remain valid."""
        used_ids = {
            self.table.item(n, 0).data(Qt.ItemDataRole.UserRole)
            for n in range(self.table.rowCount())
        } | set(self.uses)
        return new_id(self.prefix, used_ids)

    def _on_double_click(self, row: int, column: int) -> None:
        if column >= 1:
            self._change_color(row, column)

    def _choose_color(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            column = max(1, self.table.currentColumn())
            self._change_color(row, column)

    def _change_color(self, row: int, column: int) -> None:
        current = QColor(self.table.item(row, column).text())
        header = self.columns[column - 1][1]
        title = t(f"dialogo.colores.color_del_{self.kind}", columna=header.lower())
        chosen = QColorDialog.getColor(current, self, title)
        if chosen.isValid():
            self.table.setItem(row, column, self._color_cell(chosen.name()))

    def _remove(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        if not can_remove_row(self.table.rowCount()):
            QMessageBox.information(self, self.windowTitle(), t(f"dialogo.colores.queda_uno_{self.kind}"))
            return
        cell = self.table.item(row, 0)
        use_count = self.uses.get(cell.data(Qt.ItemDataRole.UserRole), 0)
        if use_count:
            sites = sites_text(use_count)
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, self.windowTitle(),
                t("dialogo.colores.quitar_usado", nombre=cell.text(), sitios=sites),
                buttons.Yes | buttons.No, buttons.No,
            )
            if answer != buttons.Yes:
                return
        self.table.removeRow(row)

    def result(self) -> list[dict]:
        out = []
        for n in range(self.table.rowCount()):
            name_item = self.table.item(n, 0)
            if not name_item:
                continue
            ident = name_item.data(Qt.ItemDataRole.UserRole)
            row_data = {"id": ident, "nombre": name_item.text().strip() or ident}
            for i, (key, _header) in enumerate(self.columns):
                row_data[key] = self.table.item(n, i + 1).text()
            out.append(row_data)
        return out


class HighlightsDialog(ColorsDialog):
    """Name and color of the document highlights ("Green: new vocabulary")."""

    def __init__(self, parent, highlights: list[dict], uses: dict | None = None):
        super().__init__(
            parent, t("dialogo.resaltados.titulo"), highlights, [("color", t("dialogo.resaltados.color"))], uses,
            t("dialogo.resaltados.ayuda"),
            "r", {"color": NEW_COLOR}, "resaltado",
        )

    def highlights(self) -> list[dict]:
        return self.result()


class TextColorsDialog(ColorsDialog):
    """Named text colors, each with its shade for the dark theme."""

    def __init__(self, parent, colors: list[dict], uses: dict | None = None):
        super().__init__(
            parent, t("dialogo.colores_texto.titulo"), colors,
            [("claro", t("dialogo.colores_texto.claro")), ("oscuro", t("dialogo.colores_texto.oscuro"))], uses,
            t("dialogo.colores_texto.ayuda"),
            "c", {"claro": NEW_TEXT_COLOR[0], "oscuro": NEW_TEXT_COLOR[1]}, "color",
        )


ALINEACIONES = [
    ("izquierda", "alineacion.izquierda"),
    ("centro", "alineacion.centro"),
    ("derecha", "alineacion.derecha"),
    ("justificado", "alineacion.justificado"),
]


class StylesDialog(QDialog):
    """The document's paragraph styles: Normal, Heading 1, Quote..."""

    def __init__(self, parent, styles: list[dict], base: dict | None = None,
                 uses: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle(t("dialogo.estilos.titulo"))
        self.resize(580, 500)
        self.styles = [dict(e) for e in styles]
        self.base = base or {}
        self.uses = uses or {}
        self._loading = False
        self._current = -1

        self.list_widget = QListWidget()
        self.list_widget.setMaximumWidth(170)
        self.list_widget.currentRowChanged.connect(self._change_style)

        self.name_edit = QLineEdit()
        self.font_combo = QComboBox()
        self.size_spin = QSpinBox()
        self.size_spin.setRange(0, 200)
        self.size_spin.setSuffix(" pt")
        self.bold_check = QCheckBox(t("dialogo.estilos.negrita"))
        self.underline_check = QCheckBox(t("dialogo.estilos.subrayado"))
        self.emphasis_check = QCheckBox(t("dialogo.estilos.bouten"))
        self.color_button = QPushButton()
        self.color_button.clicked.connect(self._choose_color)
        self.no_color_button = QPushButton(t("dialogo.estilos.remove_color"))
        self.no_color_button.setToolTip(t("pista.estilos.remove_color"))
        self.no_color_button.clicked.connect(lambda: self._set_color(""))
        self.alignment_combo = QComboBox()
        for key, text in ALINEACIONES:
            self.alignment_combo.addItem(t(text), key)
        self.indent_spin, self.first_line_spin, self.before_spin, self.after_spin = (self._medida() for _ in range(4))
        self.first_line_spin.setToolTip(t("pista.estilos.primera"))
        self.line_height_spin = QDoubleSpinBox()
        self.line_height_spin.setRange(1.7, 4.0)
        self.line_height_spin.setSingleStep(0.1)
        self.line_height_spin.setDecimals(2)
        self.line_height_spin.setToolTip(t("pista.estilos.interlineado"))
        self.spacing_spin = QDoubleSpinBox()
        self.spacing_spin.setRange(-0.2, 1.0)
        self.spacing_spin.setSingleStep(0.05)
        self.spacing_spin.setDecimals(2)
        self.spacing_spin.setSuffix(" em")
        self.spacing_spin.setToolTip(t("pista.estilos.espaciado"))
        self._current_color = ""

        color_row = QHBoxLayout()
        color_row.addWidget(self.color_button, 1)
        color_row.addWidget(self.no_color_button)
        marks_layout = QVBoxLayout()
        for check_box in (self.bold_check, self.underline_check, self.emphasis_check):
            marks_layout.addWidget(check_box)
        form = QFormLayout()
        form.addRow(t("dialogo.estilos.nombre"), self.name_edit)
        form.addRow(t("dialogo.estilos.fuente"), self.font_combo)
        form.addRow(t("dialogo.estilos.tamano"), self.size_spin)
        form.addRow("", marks_layout)
        form.addRow(t("dialogo.estilos.color"), color_row)
        form.addRow(t("dialogo.estilos.alineacion"), self.alignment_combo)
        form.addRow(t("dialogo.estilos.sangria"), self.indent_spin)
        form.addRow(t("dialogo.estilos.primera"), self.first_line_spin)
        form.addRow(t("dialogo.estilos.interlineado"), self.line_height_spin)
        form.addRow(t("dialogo.estilos.espaciado"), self.spacing_spin)
        form.addRow(t("dialogo.estilos.antes"), self.before_spin)
        form.addRow(t("dialogo.estilos.despues"), self.after_spin)
        self.pista = QLabel()
        self.pista.setWordWrap(True)
        self.pista.setEnabled(False)
        form.addRow("", self.pista)
        right_box = QWidget()
        right_box.setLayout(form)

        new_button = QPushButton(t("dialogo.estilos.nuevo"))
        new_button.clicked.connect(self._new_style)
        self.delete_button = QPushButton(t("dialogo.estilos.eliminar"))
        self.delete_button.clicked.connect(self._delete)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        top = QHBoxLayout()
        top.addWidget(self.list_widget)
        top.addWidget(right_box, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(new_button)
        bottom.addWidget(self.delete_button)
        bottom.addStretch()
        layout = QVBoxLayout(self)
        layout.addLayout(top, 1)
        layout.addLayout(bottom)
        layout.addWidget(buttons)

        self._fill_list()
        self.list_widget.setCurrentRow(0)

    def _medida(self) -> QDoubleSpinBox:
        field = QDoubleSpinBox()
        field.setRange(0, 20)
        field.setSingleStep(0.1)
        field.setDecimals(2)
        field.setSuffix(" em")
        return field

    def _fill_list(self) -> None:
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for style in self.styles:
            self.list_widget.addItem(style["nombre"])
        self.list_widget.blockSignals(False)

    def _change_style(self, row: int) -> None:
        self._save_current()
        self._current = row
        if not 0 <= row < len(self.styles):
            return
        style = self.styles[row]
        is_normal = is_base_style(style["id"])
        self._loading = True
        self.name_edit.setText(style["nombre"])
        self.font_combo.clear()
        inherited_font = t("dialogo.estilos.fuente_editor" if is_normal else "dialogo.estilos.fuente_normal")
        japanese_fonts(self.font_combo, inherited_font)
        if style["fuente"] and self.font_combo.findData(style["fuente"]) < 0:
            self.font_combo.addItem(t("dialogo.estilos.no_instalada", fuente=style["fuente"]), style["fuente"])
        self.font_combo.setCurrentIndex(max(0, self.font_combo.findData(style["fuente"])))
        inherited_text = t("dialogo.estilos.el_del_editor" if is_normal else "dialogo.estilos.el_de_normal")
        self.size_spin.setSpecialValueText(inherited_text)
        self.size_spin.setValue(int(style["tamano"]))
        self.bold_check.setChecked(style["negrita"])
        self.underline_check.setChecked(style["subrayado"])
        self.emphasis_check.setChecked(style["bouten"])
        self._set_color(style["color"])
        self.alignment_combo.setCurrentIndex(max(0, self.alignment_combo.findData(style["alineacion"])))
        for field, key in ((self.indent_spin, "sangria"), (self.before_spin, "antes"),
                           (self.after_spin, "despues")):
            field.setValue(float(style[key]))
            field.setEnabled(not is_normal)
        self.first_line_spin.setValue(float(style["primera"]))
        self.line_height_spin.setSpecialValueText(inherited_text)
        self.line_height_spin.setValue(float(style["interlineado"]) or 1.7)
        self.spacing_spin.setValue(float(style["espaciado"]))
        self.delete_button.setEnabled(not is_normal)
        self.pista.setText(t("dialogo.estilos.pista_normal" if is_normal else "dialogo.estilos.pista_color"))
        self._loading = False

    def _save_current(self) -> None:
        if self._loading or not 0 <= self._current < len(self.styles):
            return
        style = self.styles[self._current]
        style["nombre"] = self.name_edit.text().strip() or style["id"]
        style["fuente"] = self.font_combo.currentData() or ""
        style["tamano"] = self.size_spin.value()
        style["negrita"] = self.bold_check.isChecked()
        style["subrayado"] = self.underline_check.isChecked()
        style["bouten"] = self.emphasis_check.isChecked()
        style["color"] = self._current_color
        style["alineacion"] = self.alignment_combo.currentData()
        style["sangria"] = self.indent_spin.value()
        style["primera"] = self.first_line_spin.value()
        style["interlineado"] = 0 if self.line_height_spin.value() < 1.75 else self.line_height_spin.value()
        style["espaciado"] = self.spacing_spin.value()
        style["antes"] = self.before_spin.value()
        style["despues"] = self.after_spin.value()
        self.list_widget.item(self._current).setText(style["nombre"])

    def _set_color(self, color: str) -> None:
        self._current_color = color
        self.color_button.setText(color or t("dialogo.estilos.color_del_tema"))
        self.color_button.setIcon(color_icon(color) if color else QIcon())

    def _choose_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._current_color or "#000000"), self, t("dialogo.estilos.color_del_texto")
        )
        if chosen.isValid():
            self._set_color(chosen.name())

    def _new_style(self) -> None:
        """New style using the formatting currently applied to the selected text."""
        self._save_current()
        new_style = {
            "id": self._new_id(),
            "nombre": t("dialogo.estilos.estilo_nuevo"),
            "fuente": self.base.get("fuente", "") or "",
            "tamano": int(self.base.get("tamano") or 0),
            "negrita": bool(self.base.get("negrita")),
            "subrayado": bool(self.base.get("subrayado")),
            "bouten": bool(self.base.get("bouten")),
            "color": "",
            "alineacion": "izquierda",
            "sangria": 0,
            "primera": 0,
            "interlineado": 0,
            "espaciado": float(self.base.get("espaciado") or 0),
            "antes": 0,
            "despues": 0,
        }
        self.styles.append(new_style)
        self._fill_list()
        self.list_widget.setCurrentRow(len(self.styles) - 1)
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    def _delete(self) -> None:
        """Remove the current style; its paragraphs revert to Normal (except Normal, the base)."""
        row = self.list_widget.currentRow()
        if not 0 <= row < len(self.styles) or is_base_style(self.styles[row]["id"]):
            return
        style = self.styles[row]
        use_count = self.uses.get(style["id"], 0)
        if use_count:
            paragraphs = paragraphs_text(use_count)
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, t("dialogo.estilos.eliminar_titulo"),
                t("dialogo.estilos.eliminar_usado", nombre=style["nombre"], parrafos=paragraphs),
                buttons.Yes | buttons.No, buttons.No,
            )
            if answer != buttons.Yes:
                return
        self._current = -1
        del self.styles[row]
        self._fill_list()
        next_row = min(row, len(self.styles) - 1)
        self.list_widget.blockSignals(True)
        self.list_widget.setCurrentRow(next_row)
        self.list_widget.blockSignals(False)
        self._change_style(next_row)

    def _new_id(self) -> str:
        used_ids = {style["id"] for style in self.styles} | set(self.uses)
        return new_id("estilo", used_ids)

    def _accept(self) -> None:
        self._save_current()
        self.accept()

    def result(self) -> list[dict]:
        return self.styles


POSICIONES_NUMERO = [
    ("numeracion.abajo_centro", "abajo-centro"),
    ("numeracion.abajo_derecha", "abajo-derecha"),
    ("numeracion.abajo_izquierda", "abajo-izquierda"),
    ("numeracion.arriba_centro", "arriba-centro"),
    ("numeracion.arriba_derecha", "arriba-derecha"),
]
FORMATOS_NUMERO = [
    ("numeracion.arabe", "arabe"),
    ("numeracion.ancho", "ancho"),
    ("numeracion.kanji", "kanji"),
]


class NumberingDialog(QDialog):
    """Page numbering dialog: changes document data, not text."""

    def __init__(self, parent, numbering_data: dict):
        super().__init__(parent)
        self.setWindowTitle(t("dialogo.numeracion.titulo"))
        self._original = dict(numbering_data)
        self.active_check = QCheckBox(t("dialogo.numeracion.activa"))
        self.active_check.setChecked(True)
        self.position_combo = QComboBox()
        for label_key, value in POSICIONES_NUMERO:
            self.position_combo.addItem(t(label_key), value)
        self.format_combo = QComboBox()
        for label_key, value in FORMATOS_NUMERO:
            self.format_combo.addItem(t(label_key), value)
        self.start_spin = QSpinBox()
        self.start_spin.setRange(1, NUMBER_START_MAX)
        self.first_line_spin = QCheckBox(t("dialogo.numeracion.primera"))
        self.first_line_spin.setToolTip(t("pista.numeracion.primera"))
        self.prefix = QLineEdit()
        self.suffix = QLineEdit()
        for field in (self.prefix, self.suffix):
            field.setMaxLength(NUMBER_TEXT_MAX)
            field.setPlaceholderText(t("dialogo.numeracion.nada"))
        self.prefix.setToolTip(t("pista.numeracion.prefijo"))
        self.suffix.setToolTip(t("pista.numeracion.sufijo"))
        self.total_check = QCheckBox(t("dialogo.numeracion.total"))
        self.total_check.setToolTip(t("pista.numeracion.total"))
        self.preview = QLabel()
        font = self.preview.font()
        font.setPointSizeF(font.pointSizeF() * 1.4)
        self.preview.setFont(font)

        self.position_combo.setCurrentIndex(max(0, self.position_combo.findData(numbering_data.get("posicion"))))
        self.format_combo.setCurrentIndex(max(0, self.format_combo.findData(numbering_data.get("formato"))))
        self.start_spin.setValue(int(numbering_data.get("inicio") or 1))
        self.first_line_spin.setChecked(bool(numbering_data.get("primera", True)))
        self.prefix.setText(numbering_data.get("prefijo") or "")
        self.suffix.setText(numbering_data.get("sufijo") or "")
        self.total_check.setChecked(bool(numbering_data.get("total")))

        form = QFormLayout()
        form.addRow(t("dialogo.numeracion.posicion"), self.position_combo)
        form.addRow(t("dialogo.numeracion.formato"), self.format_combo)
        form.addRow(t("dialogo.numeracion.inicio"), self.start_spin)
        form.addRow("", self.first_line_spin)
        form.addRow(t("dialogo.numeracion.prefijo"), self.prefix)
        form.addRow(t("dialogo.numeracion.sufijo"), self.suffix)
        form.addRow("", self.total_check)
        form.addRow(t("dialogo.numeracion.previa"), self.preview)
        self.options = QWidget()
        self.options.setLayout(form)
        note = QLabel(t("dialogo.numeracion.nota"))
        note.setEnabled(False)
        note.setWordWrap(True)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.active_check)
        layout.addWidget(self.options)
        layout.addWidget(note)
        layout.addWidget(buttons)

        self.active_check.toggled.connect(self.options.setEnabled)
        for signal in (self.position_combo.currentIndexChanged, self.format_combo.currentIndexChanged,
                       self.start_spin.valueChanged, self.first_line_spin.toggled, self.prefix.textChanged,
                       self.suffix.textChanged, self.total_check.toggled, self.active_check.toggled):
            signal.connect(lambda *_: self._update_preview())
        self._update_preview()

    def numbering(self) -> dict:
        """The chosen options, using the document data keys."""
        return {
            **self._original,
            "activa": self.active_check.isChecked(),
            "posicion": self.position_combo.currentData(),
            "formato": self.format_combo.currentData(),
            "inicio": self.start_spin.value(),
            "primera": self.first_line_spin.isChecked(),
            "prefijo": self.prefix.text(),
            "sufijo": self.suffix.text(),
            "total": self.total_check.isChecked(),
        }

    def _update_preview(self) -> None:
        """The first two pages of a 12-page document, with the current options."""
        data = self.numbering()
        if not data["activa"]:
            self.preview.setText(t("dialogo.numeracion.sin_numeros"))
            return
        pages = [number_text(data, k, 12) or "—" for k in (0, 1)]
        self.preview.setText(f"{pages[0]}   ·   {pages[1]}   ·   …")
