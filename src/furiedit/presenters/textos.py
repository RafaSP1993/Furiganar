"""Textos que enseña la ventana, calculados sin Qt (antes eran métodos de `MainWindow`).

Desde la 6j salen de la tabla de `furiedit.textos` (RF-43): aquí solo se arman con los datos del documento.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..textos import cifra, t

__all__ = ["cifra", "tabla_estadisticas", "texto_guardado", "texto_pagina", "texto_recuento", "titulo_ventana"]


def titulo_ventana(path: Path | None, dirty: bool) -> str:
    nombre = path.name if path else t("titulo.sin_titulo")
    return f"{nombre}{'*' if dirty else ''} - FuriEdit"


def texto_guardado(path: Path | None, dirty: bool) -> str:
    """Lo que dice la barra de estado a la izquierda: «Sin guardar», «Guardado» o nada (documento nuevo)."""
    if dirty:
        return t("estado.sin_guardar")
    return t("estado.guardado") if path else ""


def texto_recuento(n: int, en_seleccion: int | None = None) -> str:
    """«418 caracteres»; con selección, como Word: «12 de 418 caracteres»."""
    if en_seleccion is None:
        return t("recuento.caracter" if n == 1 else "recuento.caracteres", n=cifra(n))
    clave = "recuento.seleccion_uno" if n == 1 else "recuento.seleccion"
    return t(clave, sel=cifra(en_seleccion), total=cifra(n))


def texto_pagina(info: dict[str, Any] | None) -> str | None:
    """«Página X de Y» (RF-42), o None si no hay que enseñarlo (fuera del modo página o sin hojas)."""
    info = info or {}
    total = info.get("paginas") or 0
    if not (info.get("activo") and total):
        return None
    return t("estado.pagina_x_de_y", x=cifra(info.get("actual") or 1), y=cifra(total))


def tabla_estadisticas(doc: dict[str, Any], sel: dict[str, Any] | None) -> str:
    """La tabla del diálogo: una columna para el documento y otra para la selección."""
    columnas = [(t("estadisticas.documento"), doc)] + ([(t("estadisticas.seleccion"), sel)] if sel else [])

    def paginas(e: dict[str, Any]) -> str:
        return t("estadisticas.paginas_lineas", paginas=cifra(e["paginas_400"]), lineas=cifra(e["lineas_400"]))

    def hojas_a4(e: dict[str, Any]) -> str:
        if e is sel:
            return ""  # de la selección no se calculan
        n = e.get("paginas_a4")
        return cifra(n) if n else t("estadisticas.activa_modo_pagina")

    filas: list[tuple[str, Callable[[dict[str, Any]], str]]] = [
        (t("estadisticas.caracteres"), lambda e: cifra(e["caracteres"])),
        (t("estadisticas.caracteres_con_espacios"), lambda e: cifra(e["caracteres_con_espacios"])),
        (t("estadisticas.parrafos"), lambda e: cifra(e["parrafos"])),
        (t("estadisticas.paginas_400"), paginas),
        (t("estadisticas.paginas_a4"), hojas_a4),
    ]
    celda = "<td style='padding:2px 0 2px 18px' align='right'>{}</td>"
    cabecera = "<tr><td></td>" + "".join(celda.format(f"<b>{titulo}</b>") for titulo, _e in columnas) + "</tr>"
    cuerpo = "".join(
        f"<tr><td>{nombre}</td>" + "".join(celda.format(valor(e)) for _t, e in columnas) + "</tr>"
        for nombre, valor in filas
    )
    nota = f"<p style='color:gray'>{t('estadisticas.nota')}</p>"
    return f"<table>{cabecera}{cuerpo}</table>{nota}"
