"""Tests unitarios para schemas Pydantic v2, escritura atómica y logging."""

from __future__ import annotations

import logging

import pytest

from furiedit import io_utils, log
from furiedit.schemas import DocumentoDatos, ModeloLecturasData, RecuperacionMeta


def test_documento_datos_desde_bruto_preserva_extras_y_valida():
    datos = DocumentoDatos.desde_bruto({"furigana": 55, "futura": {"a": 1}})
    assert datos.furigana == 55
    dumped = datos.model_dump()
    assert dumped["futura"] == {"a": 1}
    assert datos.estilos[0].id == "normal"


def test_modelo_lecturas_data_valida_json():
    m = ModeloLecturasData.model_validate({
        "tipo": "svm-candidatas",
        "nota": "test",
        "umbral": 0.5,
        "lexico": {"方": {"ほう": 10, "かた": 5}},
        "pesos": {"c=ほう": 0.25},
    })
    assert m.umbral == 0.5
    assert m.lexico["方"]["かた"] == 5


def test_recuperacion_meta_valida_y_serializa():
    meta = RecuperacionMeta(ruta="C:/docs/a.html", fecha=123.5)
    leido = RecuperacionMeta.model_validate_json(meta.model_dump_json())
    assert leido == meta


def test_atomic_write_text_escribe_y_no_deja_temporales(tmp_path):
    destino = tmp_path / "sub" / "doc.txt"
    io_utils.atomic_write_text(destino, "hola 日本語")
    assert destino.read_text(encoding="utf-8") == "hola 日本語"
    assert [p.name for p in destino.parent.iterdir()] == ["doc.txt"]


def test_atomic_write_text_no_corrompe_si_falla_reemplazo(tmp_path, monkeypatch):
    destino = tmp_path / "doc.txt"
    destino.write_text("original", encoding="utf-8")

    def boom(_src, _dst):
        raise OSError("disco lleno")

    monkeypatch.setattr(io_utils.os, "replace", boom)
    with pytest.raises(OSError, match="disco lleno"):
        io_utils.atomic_write_text(destino, "nuevo")
    assert destino.read_text(encoding="utf-8") == "original"
    assert [p.name for p in tmp_path.iterdir()] == ["doc.txt"]


def test_configure_logging_configura_handler_una_sola_vez():
    root = logging.getLogger(log.PACKAGE_LOGGER)
    previos = list(root.handlers)
    try:
        root.handlers.clear()
        log.configure_logging(logging.DEBUG)
        assert len(root.handlers) == 1
        assert root.level == logging.DEBUG
        log.configure_logging(logging.WARNING)
        assert len(root.handlers) == 1
        assert root.level == logging.WARNING
    finally:
        root.handlers[:] = previos
