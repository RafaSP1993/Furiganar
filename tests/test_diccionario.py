from furiedit import diccionario, readings


def test_guardar_y_cargar(tmp_path):
    ruta = tmp_path / "sub" / "diccionario.json"
    diccionario.guardar(ruta, {"美咲": "みさき", " 辛い ": "ツライ", "vacía": " "})
    assert diccionario.cargar(ruta) == {"美咲": "みさき", "辛い": "つらい"}


def test_cargar_sin_archivo_o_dañado(tmp_path):
    assert diccionario.cargar(tmp_path / "no.json") == {}
    (tmp_path / "mal.json").write_text("{no es json", encoding="utf-8")
    assert diccionario.cargar(tmp_path / "mal.json") == {}
    (tmp_path / "lista.json").write_text("[1, 2]", encoding="utf-8")
    assert diccionario.cargar(tmp_path / "lista.json") == {}


def test_activar(monkeypatch):
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings.PersonalDictionaryService())
    diccionario.activar({"田中": "タナカ"})
    assert readings.diccionario_personal().entradas == {"田中": "たなか"}
