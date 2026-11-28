"""Ayuda → Atajos de teclado y Ayuda → Acerca de (RF-39). Salen de `main_window.py` en F3.4: solo pintan."""
from typing import TYPE_CHECKING

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QMessageBox

from .. import __version__
from .actions import FORMATOS

if TYPE_CHECKING:
    from .main_window import MainWindow


def mostrar_atajos(v: "MainWindow") -> None:
    """Tabla de atajos, sacada de los propios menús (siempre al día)."""
    filas = []

    def recorrer(menu, ruta: str) -> None:
        for accion in menu.actions():
            nombre = accion.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
            nombre = nombre.rstrip("…")
            if accion.menu():
                recorrer(accion.menu(), f"{ruta}{nombre} → ")
            elif accion.shortcuts():
                teclas = " o ".join(
                    a.toString(QKeySequence.SequenceFormat.NativeText) for a in accion.shortcuts()
                )
                filas.append((teclas, ruta + nombre))

    for accion in v.menuBar().actions():
        recorrer(accion.menu(), "")
    # Los del formato los recoge el editor, no Qt: no están en los menús.
    filas += [(teclas, f"Formato → {texto.replace('&', '')}")
              for texto, _clave, _letra, teclas in FORMATOS]
    filas.append(("Ctrl+Espacio", "Formato → Quitar formato"))
    filas.append(("Ctrl+Intro", "Insertar → Salto de página"))
    filas.append(("Ctrl+Mayús+8", "Ver → Mostrar marcas de formato"))
    filas += [
        ("Doble clic", "Furigana → Editar lectura (sobre una palabra con furigana)"),
        ("Esc", "Salir del modo concentración / cerrar la búsqueda"),
        ("Alt+Mayús", "Cambiar al teclado japonés (Windows)"),
    ]
    tabla = "".join(
        f"<tr><td style='padding:2px 16px 2px 0'><b>{t}</b></td><td>{d}</td></tr>"
        for t, d in filas
    )
    caja = QMessageBox(v)
    caja.setWindowTitle("Atajos de teclado")
    caja.setText(f"<table>{tabla}</table>")
    caja.exec()


def mostrar_acerca_de(v: "MainWindow") -> None:
    QMessageBox.about(
        v,
        "Acerca de FuriEdit",
        f"<h3>FuriEdit {__version__}</h3>"
        "<p>Editor de texto japonés con furigana sobre los kanjis.<br>"
        "Lo que ves es lo que se guarda: un archivo HTML estándar.</p>"
        "<p>Hecho con PySide6 (Qt, LGPLv3), fugashi (MeCab) y unidic-lite (UniDic).<br>"
        "El modelo de lecturas se entrenó con el corpus Tanaka (CC BY), KWDLC y el corpus anotado de "
        "Wikipedia (CC BY-SA 4.0) de ku-nlp.</p>",
    )
