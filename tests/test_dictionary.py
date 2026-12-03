"""Personal dictionary persistence and activation."""

from furiedit import dictionary, readings


def test_save_and_load(tmp_path):
    path = tmp_path / "sub" / "dictionary.json"
    dictionary.save(path, {"美咲": "みさき", " 辛い ": "ツライ", "empty": " "})
    assert dictionary.load(path) == {"美咲": "みさき", "辛い": "つらい"}


def test_load_missing_or_corrupt(tmp_path):
    assert dictionary.load(tmp_path / "missing.json") == {}
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert dictionary.load(tmp_path / "bad.json") == {}
    (tmp_path / "list.json").write_text("[1, 2]", encoding="utf-8")
    assert dictionary.load(tmp_path / "list.json") == {}


def test_activate(monkeypatch):
    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings.PersonalDictionaryService())
    dictionary.activate({"田中": "タナカ"})
    assert readings.personal_dictionary().entries == {"田中": "たなか"}
