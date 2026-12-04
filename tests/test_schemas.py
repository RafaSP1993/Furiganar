"""Unit tests for Pydantic v2 schemas, atomic writes, and logging."""

from __future__ import annotations

import logging

import pytest

from furiganar import io_utils, log
from furiganar.schemas import DocumentData, ReadingModelData, RecoveryMeta


def test_document_data_from_raw_preserves_extras_and_validates():
    data = DocumentData.from_raw({"furigana": 55, "futura": {"a": 1}})
    assert data.furigana == 55
    dumped = data.model_dump()
    assert dumped["futura"] == {"a": 1}
    assert data.estilos[0].id == "normal"


def test_reading_model_data_validates_json():
    m = ReadingModelData.model_validate({
        "tipo": "svm-candidatas",
        "nota": "test",
        "umbral": 0.5,
        "lexico": {"方": {"ほう": 10, "かた": 5}},
        "pesos": {"c=ほう": 0.25},
    })
    assert m.umbral == 0.5
    assert m.lexico["方"]["かた"] == 5


def test_recovery_meta_validates_and_serializes():
    recovery = RecoveryMeta(ruta="C:/docs/a.html", fecha=123.5)
    loaded = RecoveryMeta.model_validate_json(recovery.model_dump_json())
    assert loaded == recovery


def test_atomic_write_text_writes_and_leaves_no_temporaries(tmp_path):
    target = tmp_path / "sub" / "doc.txt"
    io_utils.atomic_write_text(target, "hola 日本語")
    assert target.read_text(encoding="utf-8") == "hola 日本語"
    assert [p.name for p in target.parent.iterdir()] == ["doc.txt"]


def test_atomic_write_text_does_not_corrupt_if_replace_fails(tmp_path, monkeypatch):
    target = tmp_path / "doc.txt"
    target.write_text("original", encoding="utf-8")

    def boom(_src, _dst):
        raise OSError("disco lleno")

    monkeypatch.setattr(io_utils.os, "replace", boom)
    with pytest.raises(OSError, match="disco lleno"):
        io_utils.atomic_write_text(target, "nuevo")
    assert target.read_text(encoding="utf-8") == "original"
    assert [p.name for p in tmp_path.iterdir()] == ["doc.txt"]


def test_configure_logging_sets_handler_only_once():
    root = logging.getLogger(log.PACKAGE_LOGGER)
    previous_handlers = list(root.handlers)
    try:
        root.handlers.clear()
        log.configure_logging(logging.DEBUG)
        assert len(root.handlers) == 1
        assert root.level == logging.DEBUG
        log.configure_logging(logging.WARNING)
        assert len(root.handlers) == 1
        assert root.level == logging.WARNING
    finally:
        root.handlers[:] = previous_handlers
