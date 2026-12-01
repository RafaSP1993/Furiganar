"""Ayuda → Atajos de teclado y Ayuda → Acerca de (RF-39). Salen de `main_window.py` en F3.4: solo pintan.

Desde la 6j, en el idioma de la interfaz (RF-43, criterio 5): la tabla se saca de los menús (ya traducidos) y lo
que no está en ellos sale de `t()`.
"""
from typing import TYPE_CHECKING

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QMessageBox

from .. import __version__
from ..textos import t
from .actions import FORMATOS, nombre_formato

if TYPE_CHECKING:
    from .main_window import MainWindow


def mostrar_atajos(v: "MainWindow") -> None:
    """Tabla de atajos, sacada de los propios menús (siempre al día)."""
    filas = []
    flecha = " → "

    def recorrer(menu, ruta: str) -> None:
        for accion in menu.actions():
            nombre = accion.text().split("\t")[0]  # sin la tecla que enseña el menú
            nombre = nombre.replace("&&", "\0").replace("&", "").replace("\0", "&")
            nombre = _sin_atajo_japones(nombre.rstrip("…")).rstrip("…")
            if accion.menu():
                recorrer(accion.menu(), f"{ruta}{nombre}{flecha}")
            elif accion.shortcuts():
                teclas = t("atajos.o").join(
                    a.toString(QKeySequence.SequenceFormat.NativeText) for a in accion.shortcuts()
                )
                filas.append((teclas, ruta + nombre))

    for accion in v.menuBar().actions():
        recorrer(accion.menu(), "")
    # Los del formato los recoge el editor, no Qt: no están en los menús.
    menu_formato = _sin_atajo_japones(t("menu.formato").replace("&", ""))
    filas += [(t(f"formato.{clave}.teclas"), f"{menu_formato}{flecha}{nombre_formato(clave)}")
              for clave in FORMATOS]
    filas += [
        (t("atajos.ctrl_espacio"), t("atajos.quitar_formato")),
        (t("atajos.ctrl_intro"), t("atajos.salto_de_pagina")),
        (t("atajos.ctrl_mayus_8"), t("atajos.marcas")),
        (t("atajos.doble_clic"), t("atajos.editar_lectura")),
        ("Esc", t("atajos.esc")),
        (t("atajos.alt_mayus"), t("atajos.teclado_japones")),
    ]
    tabla = "".join(
        f"<tr><td style='padding:2px 16px 2px 0'><b>{teclas}</b></td><td>{que}</td></tr>"
        for teclas, que in filas
    )
    caja = QMessageBox(v)
    caja.setWindowTitle(t("dialogo.atajos.titulo"))
    caja.setText(f"<table>{tabla}</table>")
    caja.exec()


def _sin_atajo_japones(nombre: str) -> str:
    """«ファイル(F)» -> «ファイル»: en japonés la letra del atajo va entre paréntesis al final."""
    if len(nombre) > 3 and nombre.endswith(")") and nombre[-3] == "(" and nombre[-2].isascii():
        return nombre[:-3]
    return nombre


def mostrar_acerca_de(v: "MainWindow") -> None:
    QMessageBox.about(
        v,
        t("dialogo.acerca_de.titulo"),
        f"<h3>FuriEdit {__version__}</h3>" + t("dialogo.acerca_de.texto"),
    )
