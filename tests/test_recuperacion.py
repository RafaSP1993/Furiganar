"""Autorrecuperación (Fase 6g): copias temporales, sin Qt."""
import json
import time

from furiedit import recuperacion
from furiedit.document import DATOS_POR_DEFECTO, normalizar

HTML = "<div><ruby>漢字<rt>かんじ</rt></ruby>の練習</div>"
NINGUNA = lambda _id: False  # noqa: E731  (ninguna otra ventana abierta)


def test_guardar_y_cargar(tmp_path):
    datos = normalizar({"furigana": 55})
    recuperacion.guardar(tmp_path, "a1", HTML, datos, "C:/docs/texto.html")
    assert recuperacion.cargar(tmp_path, "a1") == (HTML, datos)
    p = recuperacion.pendientes(tmp_path, NINGUNA)
    assert [(x["id"], x["ruta"]) for x in p] == [("a1", "C:/docs/texto.html")]
    assert abs(p[0]["fecha"] - time.time()) < 60


def test_la_copia_es_un_documento_normal(tmp_path):
    """Se puede abrir a mano con Archivo → Abrir."""
    from furiedit.document import load
    recuperacion.guardar(tmp_path, "a1", HTML, None, None)
    assert load(str(tmp_path / "a1.html")) == (HTML, DATOS_POR_DEFECTO)
    assert recuperacion.pendientes(tmp_path, NINGUNA)[0]["ruta"] == ""   # sin nombre


def test_guardar_otra_vez_la_renueva(tmp_path):
    recuperacion.guardar(tmp_path, "a1", "<div>uno</div>", None, None)
    recuperacion.guardar(tmp_path, "a1", "<div>dos</div>", None, None)
    assert recuperacion.cargar(tmp_path, "a1")[0] == "<div>dos</div>"
    assert len(recuperacion.pendientes(tmp_path, NINGUNA)) == 1
    assert not list(tmp_path.glob("*.tmp"))   # sin temporales sueltos


def test_borrar(tmp_path):
    recuperacion.guardar(tmp_path, "a1", HTML, None, None)
    recuperacion.borrar(tmp_path, "a1")
    assert recuperacion.pendientes(tmp_path, NINGUNA) == []
    assert not any(tmp_path.iterdir())
    recuperacion.borrar(tmp_path, "a1")          # otra vez: no pasa nada
    recuperacion.borrar(tmp_path / "no-existe", "a1")


def test_las_de_una_ventana_abierta_no_se_ofrecen(tmp_path):
    recuperacion.guardar(tmp_path, "mia", HTML, None, None)
    recuperacion.guardar(tmp_path, "rota", HTML, None, None)
    p = recuperacion.pendientes(tmp_path, lambda i: i == "mia")
    assert [x["id"] for x in p] == ["rota"]


def test_la_mas_nueva_primero(tmp_path):
    for ident, fecha in (("vieja", 100), ("nueva", 300), ("media", 200)):
        recuperacion.guardar(tmp_path, ident, HTML, None, None)
        (tmp_path / f"{ident}.json").write_text(json.dumps({"ruta": "", "fecha": fecha}), encoding="utf-8")
    assert [x["id"] for x in recuperacion.pendientes(tmp_path, NINGUNA)] == ["nueva", "media", "vieja"]


def test_copias_rotas_no_se_ofrecen(tmp_path):
    recuperacion.guardar(tmp_path, "sin-json", HTML, None, None)
    (tmp_path / "sin-json.json").unlink()
    recuperacion.guardar(tmp_path, "json-roto", HTML, None, None)
    (tmp_path / "json-roto.json").write_text("{no es json", encoding="utf-8")
    recuperacion.guardar(tmp_path, "json-raro", HTML, None, None)
    (tmp_path / "json-raro.json").write_text("[1, 2]", encoding="utf-8")
    (tmp_path / "suelto.json").write_text('{"ruta": "", "fecha": 1}', encoding="utf-8")
    assert recuperacion.pendientes(tmp_path, NINGUNA) == []


def test_sin_carpeta_no_hay_pendientes(tmp_path):
    assert recuperacion.pendientes(tmp_path / "no-existe", NINGUNA) == []


def test_crea_la_carpeta(tmp_path):
    carpeta = tmp_path / "FuriEdit" / "recuperacion"
    recuperacion.guardar(carpeta, "a1", HTML, None, None)
    assert (carpeta / "a1.html").is_file() and (carpeta / "a1.json").is_file()


def test_ids_distintos():
    ids = {recuperacion.nuevo_id() for _ in range(100)}
    assert len(ids) == 100 and all(len(i) == 12 and i.isalnum() for i in ids)
