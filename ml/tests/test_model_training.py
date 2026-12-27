"""Training and reference checks of the app's candidate SVM (need ml/)."""
import gzip
from pathlib import Path

import pytest

from furiganar import model

ROOT = Path(__file__).resolve().parents[2]
DATA_ML = ROOT / "ml" / "datos"
COMPARISON_PATH = DATA_ML / "modelo_candidatas_svm.json"
FEATURES_PATH = DATA_ML / "caracteristicas_mecab.tsv.gz"
SAMPLE_PATH = 20_000
COLUMNS = ("pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula", "numero_delante",
           "sigue_suru")


def test_trains_and_predicts_with_same_functions():
    """ml/candidate_model.py trains with the same functions the app uses to predict."""
    pytest.importorskip("ml.candidate_model")
    from ml import candidate_model as cm
    from ml import candidates as cand

    assert cm.context is model.context and cm.pair_features is model.pair_features
    assert cm.candidates_for is model.candidates_for and cm.OUTPUT == model.MODEL_PATH
    assert cand.canonico is model.canonical


@pytest.mark.data
@pytest.mark.skipif(not COMPARISON_PATH.exists(), reason=f"falta ml/datos/{COMPARISON_PATH.name}")
def test_matches_comparison_model():
    """Same model as the reference figures: same lexicon and threshold; with the features present, same decisions on a fixed dev sample (the first SAMPLE_PATH rows of Tanaka, KWDLC and Wikipedia)."""
    app = model.load()
    measured = model.ReadingModel.load(COMPARISON_PATH)
    assert app.lexicon == measured.lexicon and app.threshold == measured.threshold
    differing_weights = (sum(app.weights.get(r) != w for r, w in measured.weights.items())
                         + len(set(app.weights) - set(measured.weights)))
    if not FEATURES_PATH.exists():
        assert differing_weights == 0, f"{differing_weights} pesos distintos y no hay características para comparar"
        return
    n, mismatches, examples = 0, 0, []
    with gzip.open(FEATURES_PATH, "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        idx = {c: x for x, c in enumerate(header)}
        for line in f:
            row = line.rstrip("\n").split("\t")
            if row[idx["parte"]] != "dev" or row[idx["corpus"]] == "aozora" or row[idx["trozo"]] not in app.lexicon:
                continue
            context_features = model.context(
                row[idx["frase"]], int(row[idx["inicio"]]), int(row[idx["fin"]]), *(row[idx[c]] for c in COLUMNS))
            a = app.decide(row[idx["trozo"]], row[idx["lectura_mecab"]], context_features)
            b = measured.decide(row[idx["trozo"]], row[idx["lectura_mecab"]], context_features)
            n += 1
            if a != b:
                mismatches += 1
                examples.append((row[idx["trozo"]], row[idx["lectura_mecab"]], a, b))
            if n >= SAMPLE_PATH:
                break
    print(f"\n{n} decisiones de dev; {mismatches} distintas del modelo de la comparación "
          f"({differing_weights} pesos distintos). Ejemplos: {examples[:10]}")
    assert n > 0 and mismatches == 0, examples[:10]
