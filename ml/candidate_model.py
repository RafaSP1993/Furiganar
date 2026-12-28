"""Linear SVM over candidates: fit the weights and write the app's reading model."""
import json
from array import array
from collections.abc import Iterable
from pathlib import Path
from typing import TypeAlias

from furiganar.model import MODEL_PATH as OUTPUT
from furiganar.model import candidates_for, context, pair_features

MODEL_TYPE = "svm-candidatas"
THRESHOLD = 0.5
PRUNE = 0.03
C_SVM = 0.1

# Chunk, reading, MeCab's reading, context features and weight.
Labelled: TypeAlias = tuple[str, str, str, tuple[str, ...], float]

__all__ = ["OUTPUT", "candidates_for", "context", "fit", "pair_features", "prune", "write"]


def fit(examples: Iterable[Labelled], lex: dict[str, dict[str, int]], c: float = C_SVM
        ) -> tuple[dict[str, float], dict[str, int]]:
    """Return the weights ``{feature: weight}`` of the linear SVM over (chunk, candidate) pairs, and a summary."""
    import numpy as np
    from scipy.sparse import csr_matrix
    from sklearn.svm import LinearSVC

    feature_ids: dict[str, int] = {}
    indices, indptr, labels, sample_weights = array("i"), [0], [], []
    used = missing_reference = 0
    for chunk, reading, mecab, context_values, weight in examples:
        readings = lex.get(chunk)
        candidates = candidates_for(readings, mecab)
        if readings is None or len(candidates) < 2:
            continue
        if reading not in candidates:
            missing_reference += 1
            continue
        used += 1
        for candidate in candidates:
            for feature in set(pair_features(chunk, candidate, mecab, readings, context_values)):
                indices.append(feature_ids.setdefault(feature, len(feature_ids)))
            indptr.append(len(indices))
            labels.append(int(candidate == reading))
            sample_weights.append(weight)
    matrix = csr_matrix((np.ones(len(indices)), np.frombuffer(indices, dtype=np.int32), np.array(indptr)),
                        shape=(len(labels), len(feature_ids)))
    del indices, indptr
    model = LinearSVC(C=c, dual=True, max_iter=5000, random_state=0).fit(
        matrix, labels, sample_weight=np.array(sample_weights))
    weights = {feature: float(weight) for feature, weight in zip(feature_ids, model.coef_[0])}
    return weights, {"filas": used, "sin referencia entre las candidatas": missing_reference, "pares": len(labels),
                     "rasgos": len(feature_ids)}


def prune(weights: dict[str, float], cutoff: float = PRUNE) -> dict[str, float]:
    return {feature: round(weight, 2) for feature, weight in weights.items() if abs(weight) >= cutoff}


def write(lex: dict[str, dict[str, int]], weights: dict[str, float], note: str, threshold: float = THRESHOLD,
          path: Path = OUTPUT) -> int:
    """Write the app's JSON and return its size in bytes."""
    data = {"tipo": MODEL_TYPE, "nota": note, "umbral": threshold, "lexico": lex, "pesos": weights}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    size = len(text.encode("utf-8"))
    Path(path).write_text(text, encoding="utf-8", newline="\n")
    return size
