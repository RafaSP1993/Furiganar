"""Calidad de las lecturas (genera tests/datos/lecturas_informe.txt).

Referencia unidic-lite (2026-11-11): 21/28. El test falla si baja de ahí,
o si el modelo de lecturas empeora a unidic-lite.
"""
import pytest


def test_calidad_lecturas():
    pytest.importorskip("fugashi")
    from informe_lecturas import main

    aciertos = main()
    assert aciertos["unidic-lite"] >= 21
    assert aciertos["unidic+modelo"] >= aciertos["unidic-lite"]
