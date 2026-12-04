"""Help → Keyboard shortcuts and Help → About. They only paint."""

from typing import TYPE_CHECKING

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QMessageBox

from .. import __version__
from ..texts import t
from .actions import FORMATS, format_name

if TYPE_CHECKING:
    from .main_window import MainWindow


def show_shortcuts(window: "MainWindow") -> None:
    """Shortcut table taken from the menus themselves (always up to date)."""
    rows = []
    arrow = " → "

    def walk(menu, path: str) -> None:
        for action in menu.actions():
            name = action.text().split("\t")[0]
            name = name.replace("&&", "\0").replace("&", "").replace("\0", "&")
            name = _strip_japanese_shortcut(name.rstrip("…")).rstrip("…")
            if action.menu():
                walk(action.menu(), f"{path}{name}{arrow}")
            elif action.shortcuts():
                keys = t("atajos.o").join(
                    shortcut.toString(QKeySequence.SequenceFormat.NativeText)
                    for shortcut in action.shortcuts()
                )
                rows.append((keys, path + name))

    for action in window.menuBar().actions():
        walk(action.menu(), "")
    format_menu = _strip_japanese_shortcut(t("menu.formato").replace("&", ""))
    rows += [(t(f"formato.{key}.teclas"), f"{format_menu}{arrow}{format_name(key)}")
             for key in FORMATS]
    rows += [
        (t("atajos.ctrl_espacio"), t("atajos.remove_format")),
        (t("atajos.ctrl_intro"), t("atajos.salto_de_pagina")),
        (t("atajos.ctrl_mayus_8"), t("atajos.marcas")),
        (t("atajos.doble_clic"), t("atajos.editar_lectura")),
        ("Esc", t("atajos.esc")),
        (t("atajos.alt_mayus"), t("atajos.teclado_japones")),
    ]
    table = "".join(
        f"<tr><td style='padding:2px 16px 2px 0'><b>{keys}</b></td><td>{what}</td></tr>"
        for keys, what in rows
    )
    box = QMessageBox(window)
    box.setWindowTitle(t("dialogo.atajos.titulo"))
    box.setText(f"<table>{table}</table>")
    box.exec()


def _strip_japanese_shortcut(name: str) -> str:
    """Turn "ファイル(F)" into "ファイル": in Japanese the shortcut letter is in trailing parentheses."""
    if len(name) > 3 and name.endswith(")") and name[-3] == "(" and name[-2].isascii():
        return name[:-3]
    return name


def show_about(window: "MainWindow") -> None:
    QMessageBox.about(
        window,
        t("dialogo.acerca_de.titulo"),
        f"<h3>Furiganar {__version__}</h3>" + t("dialogo.acerca_de.texto"),
    )
