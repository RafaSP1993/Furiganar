"""Training of the app's candidate SVM (needs ml/)."""
import gzip
import json
from collections import Counter

import pytest

from furiganar import model
from ml import candidate_model as cm
from ml import candidates as cand
from ml import choose_variant, clean_dataset, knp
from ml.choose_variant import System
from ml.clean import Example


@pytest.fixture
def tiny_data(tmp_path, monkeypatch):
    """Training files with one word, 方, that the kana after it decides."""
    examples = [Example("tatoeba", "u", f"{n}の方{after}", 2, 3, "方", reading, "ほう", (f"D1={after}",))
                for n in range(20) for after, reading in (("が", "ほう"), ("は", "かた"))]
    path = tmp_path / "e.tsv.gz"
    with gzip.open(path, "wt", encoding="utf-8") as file:
        file.write(clean_dataset.COLUMNS)
        file.writelines(clean_dataset.row("train", 0, example) for example in examples)
    counts = tmp_path / "c.json.gz"
    with gzip.open(counts, "wt", encoding="utf-8") as file:
        json.dump({"tatoeba": {"train": {"方": Counter(ほう=20, かた=20)}}}, file)
    read_rows, load_counts = clean_dataset.read_rows, clean_dataset.load_counts
    monkeypatch.setattr(clean_dataset, "read_rows", lambda path=path: read_rows(path))
    monkeypatch.setattr(clean_dataset, "load_counts", lambda path=counts: load_counts(path))
    monkeypatch.setattr(clean_dataset, "EXTRA", {"propias": tmp_path / "no.gz"})
    monkeypatch.setattr(clean_dataset, "DROPPED", tmp_path / "no.txt")
    monkeypatch.setattr(choose_variant, "CHOICE", tmp_path / "choice.json")
    return tmp_path


def test_trains_and_predicts_with_same_functions():
    assert cm.context is model.context and cm.pair_features is model.pair_features
    assert cm.candidates_for is model.candidates_for and cm.OUTPUT == model.MODEL_PATH
    assert cand.canonico is model.canonical


def test_export_writes_a_model_without_the_measured_corpora(tiny_data, monkeypatch):
    pytest.importorskip("sklearn")
    for name in ("read", "read_org"):
        monkeypatch.setattr(knp, name, lambda *args, **kwargs: pytest.fail("se ha leído KWDLC o Wikipedia"))
    output = tiny_data / "model.json"
    write = cm.write
    monkeypatch.setattr(cm, "write", lambda *args: write(*args, path=output))
    choose_variant.save_choice(System("V1"), 0.6)
    choose_variant.export(lambda text: None)
    trained = model.ReadingModel.load(output)
    assert trained.threshold == 0.6
    assert trained.decide("方", "ほう", ("D1=は",)) == "かた" and trained.decide("方", "ほう", ("D1=が",)) == "ほう"
    note = json.loads(output.read_text(encoding="utf-8"))["nota"]
    assert "Tatoeba" in note and "KWDLC" not in note and "Wikipedia" not in note and "propias" not in note


def test_choice_is_saved_and_read_back(tiny_data):
    system = System("V4", 50, 100, 0.3, ("wikinews",))
    choose_variant.save_choice(system, 0.4)
    assert choose_variant.load_choice() == (system, 0.4)
