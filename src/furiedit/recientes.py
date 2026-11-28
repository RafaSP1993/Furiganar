"""Lista de archivos recientes (Archivo → Abrir reciente). No importa Qt.

La lista se guarda en QSettings (main_window.py); aquí solo está la regla:
el último abierto o guardado va primero, sin repetidos y como mucho diez.
"""
import os

MAXIMO = 10


def _clave(ruta: str) -> str:
    """Forma de comparar dos rutas: en Windows, C:\\A\\b.html y c:/a/B.HTML son el mismo archivo."""
    return os.path.normcase(os.path.normpath(ruta))


def anadir(lista: list[str], ruta: str, maximo: int = MAXIMO) -> list[str]:
    """La lista con ruta delante (si ya estaba, se sube) y cortada a maximo."""
    clave = _clave(ruta)
    resto = [r for r in lista if _clave(r) != clave]
    return [ruta, *resto][:maximo]


def quitar(lista: list[str], ruta: str) -> list[str]:
    """La lista sin ruta (p. ej. porque el archivo ya no existe)."""
    clave = _clave(ruta)
    return [r for r in lista if _clave(r) != clave]


def limpiar(valor: object) -> list[str]:
    """Lo que devuelve QSettings -> lista de textos. Con un solo elemento,
    QSettings devuelve un texto en vez de una lista, y sin nada, None."""
    if isinstance(valor, str):
        items: list[object] = [valor]
    elif isinstance(valor, (list, tuple)):
        items = list(valor)
    else:
        items = []
    out: list[str] = []
    for r in items:
        if isinstance(r, str) and r.strip() and _clave(r) not in map(_clave, out):
            out.append(r)
    return out[:MAXIMO]
