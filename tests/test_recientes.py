"""Archivo → Abrir reciente: la regla de la lista (Fase 6g)."""
import os

from furiedit import recientes


def test_el_ultimo_va_primero_y_sin_repetir():
    lista = recientes.anadir([], "a.html")
    lista = recientes.anadir(lista, "b.html")
    lista = recientes.anadir(lista, "a.html")
    assert lista == ["a.html", "b.html"]


def test_como_mucho_diez():
    lista = []
    for i in range(15):
        lista = recientes.anadir(lista, f"{i}.html")
    assert len(lista) == 10
    assert lista[0] == "14.html" and lista[-1] == "5.html"


def test_misma_ruta_escrita_de_otra_forma():
    lista = recientes.anadir([], os.path.join("carpeta", "doc.html"))
    lista = recientes.anadir(lista, os.path.join("carpeta", ".", "doc.html"))
    assert len(lista) == 1
    if os.name == "nt":  # en Windows, mayúsculas y minúsculas son el mismo archivo
        assert len(recientes.anadir(lista, os.path.join("CARPETA", "DOC.html"))) == 1


def test_quitar():
    assert recientes.quitar(["a.html", "b.html"], "a.html") == ["b.html"]
    assert recientes.quitar(["a.html"], "c.html") == ["a.html"]


def test_limpiar_lo_que_da_qsettings():
    assert recientes.limpiar(None) == []
    assert recientes.limpiar("a.html") == ["a.html"]            # un solo elemento: texto
    assert recientes.limpiar(["a.html", "", 3, "a.html", "b.html"]) == ["a.html", "b.html"]
    assert len(recientes.limpiar([f"{i}.html" for i in range(20)])) == 10
