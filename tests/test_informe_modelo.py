"""Modelo de lecturas frente a MeCab (genera tests/datos/modelo_informe.txt)."""
import pytest


def test_modelo_no_empeora_a_mecab():
    pytest.importorskip("fugashi")
    from informe_modelo import main

    resumen = main()
    assert resumen["final"] >= resumen["mecab"]
