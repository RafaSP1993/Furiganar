"""Textos que enseña la ventana, calculados sin Qt (antes eran métodos de `MainWindow`)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any


def cifra(n: int) -> str:
    """1234 -> «1.234», como se escriben los números en español."""
    return f"{n:,}".replace(",", ".")


def titulo_ventana(path: Path | None, dirty: bool) -> str:
    nombre = path.name if path else "Sin título"
    return f"{nombre}{'*' if dirty else ''} - FuriEdit"


def texto_guardado(path: Path | None, dirty: bool) -> str:
    """Lo que dice la barra de estado a la izquierda: «Sin guardar», «Guardado» o nada (documento nuevo)."""
    if dirty:
        return "Sin guardar"
    return "Guardado" if path else ""


def texto_recuento(n: int, en_seleccion: int | None = None) -> str:
    texto = f"{cifra(n)} {'carácter' if n == 1 else 'caracteres'}"
    if en_seleccion is not None:  # como Word: «12 de 418 caracteres»
        texto = f"{cifra(en_seleccion)} de {texto}"
    return texto


def texto_pagina(info: dict[str, Any] | None) -> str | None:
    """«Página X de Y» (RF-42), o None si no hay que enseñarlo (fuera del modo página o sin hojas)."""
    info = info or {}
    total = info.get("paginas") or 0
    if not (info.get("activo") and total):
        return None
    return f"Página {cifra(info.get('actual') or 1)} de {cifra(total)}"


def tabla_estadisticas(doc: dict[str, Any], sel: dict[str, Any] | None) -> str:
    """La tabla del diálogo: una columna para el documento y otra para la selección."""
    columnas = [("Documento", doc)] + ([("Selección", sel)] if sel else [])

    def paginas(e: dict[str, Any]) -> str:
        return f"{cifra(e['paginas_400'])} ({cifra(e['lineas_400'])} líneas)"

    def hojas_a4(e: dict[str, Any]) -> str:
        if e is sel:
            return ""  # de la selección no se calculan
        n = e.get("paginas_a4")
        return cifra(n) if n else "— (activa el modo página)"

    filas: list[tuple[str, Callable[[dict[str, Any]], str]]] = [
        ("Caracteres (文字数)", lambda e: cifra(e["caracteres"])),
        ("Caracteres con espacios", lambda e: cifra(e["caracteres_con_espacios"])),
        ("Párrafos", lambda e: cifra(e["parrafos"])),
        ("Páginas de 400字詰め", paginas),
        ("Páginas A4 (modo página)", hojas_a4),
    ]
    celda = "<td style='padding:2px 0 2px 18px' align='right'>{}</td>"
    cabecera = "<tr><td></td>" + "".join(celda.format(f"<b>{t}</b>") for t, _e in columnas) + "</tr>"
    cuerpo = "".join(
        f"<tr><td>{nombre}</td>" + "".join(celda.format(valor(e)) for _t, e in columnas) + "</tr>"
        for nombre, valor in filas
    )
    nota = ("<p style='color:gray'>Sin furigana. 400字詰め: 20 × 20 casillas, cada párrafo en "
            "una línea nueva y un carácter por casilla.</p>")
    return f"<table>{cabecera}{cuerpo}</table>{nota}"
