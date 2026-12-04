"""Linear SVM over candidates: train and export the app's reading model."""
import gzip
import json
import sys
import time
from array import array
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeAlias

from furiganar.model import MODEL_PATH as OUTPUT
from furiganar.model import candidates_for, context, pair_features
from ml import benchmark
from ml import candidates as cand

ML = Path(__file__).resolve().parent
ROOT = ML.parent

FEATURES_PATH = cand.DATA / "caracteristicas_mecab.tsv.gz"
COMPARISON_PATH = cand.DATA / "modelo_candidatas_svm.json"
MODEL_TYPE = "svm-candidatas"
CORPUS = ("tanaka", "kwdlc", "wikipedia")
MINIMUM = 1
THRESHOLD = 0.5
PRUNE = 0.05
C_SVM = 0.1
MAX_BYTES = 2_000_000
NOTE = ("SVM lineal de candidatas: LinearSVC(C=0,1), train + dev de Tanaka (CC BY), KWDLC y el corpus "
        "anotado de Wikipedia (CC BY-SA 4.0) de ku-nlp, sin Aozora; mínimo 1, umbral 0,5, poda 0,05. Ver "
        "ml/candidate_model.py")

DISCARDED: Counter[str] = Counter()


def false_label(corpus: str, chunk: str, sentence: str, end: int) -> bool:
    """Tanaka gives every word the reading of its dictionary form. For 来る, the only kanji verb whose stem changes when conjugated (カ変), that reading is wrong outside 来る/来れ: 来た and 来て are き, 来ない is こ."""
    return corpus == "tanaka" and chunk == "来" and sentence[end:end + 1] not in ("る", "れ")


CORP, PART, SENTENCE, START, END, CHUNK, REF, MECAB, CTX = range(9)
Row: TypeAlias = tuple[Any, ...]


def context_features(row: Row) -> tuple[str, ...]:
    return context(row[SENTENCE], row[START], row[END], *row[CTX])


def read_rows(path: Path = FEATURES_PATH) -> list[Row]:
    shared: dict[str, str]
    out, shared = [], {}
    fields = ("pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula", "numero_delante",
              "sigue_suru")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        column = {name: i for i, name in enumerate(header)}
        for line in f:
            values = [shared.setdefault(x, x) for x in line.rstrip("\n").split("\t")]
            if false_label(values[column["corpus"]], values[column["trozo"]], values[column["frase"]],
                           int(values[column["fin"]])):
                DISCARDED["características: tanaka 来 (tag_name de la forma de diccionario)"] += 1
                continue
            out.append((values[column["corpus"]], values[column["parte"]], values[column["frase"]],
                        int(values[column["inicio"]]), int(values[column["fin"]]), values[column["trozo"]],
                        values[column["lectura"]], values[column["lectura_mecab"]],
                        tuple(values[column[c]] for c in fields)))
    return out


def count(rows: list[Row]) -> dict[tuple[str, str], dict[str, Counter[str]]]:
    """{(corpus, part): {chunk: Counter(reading)}}: Tanaka and Aozora from the examples file (no cap), KWDLC and Wikipedia from the rows (which have no cap)."""
    partition = {(corpus_name, origin): part for corpus_name, origin, _, part, _ in benchmark.load_partition()}
    aozora_leaks = {sentence for corpus_name, _, sentence in benchmark.load_leaks() if corpus_name == "aozora"}
    out: dict[tuple[str, str], dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    for example in cand.read_examples():
        corpus_name = example["corpus"]
        part = partition.get((corpus_name, example["origen"]))
        if false_label(corpus_name, example["trozo"], example["frase"], example["fin"]):
            DISCARDED["léxico: tanaka 来 (tag_name de la forma de diccionario)"] += 1
            continue
        if part in ("train", "dev") and not (corpus_name == "aozora" and example["frase"] in aozora_leaks):
            out[(corpus_name, part)][example["trozo"]][example["lectura"]] += 1
    for row in rows:
        if row[CORP] in ("kwdlc", "wikipedia"):
            out[(row[CORP], row[PART])][row[CHUNK]][row[REF]] += 1
    return out


def lexicon(counts: dict[tuple[str, str], dict[str, Counter[str]]], corpus: tuple[str, ...], parts: tuple[str, ...],
            minimum: int) -> dict[str, dict[str, int]]:
    """{chunk: {reading: examples}}: chunks with >= 2 readings of at least `minimum` examples (only those readings)."""
    total: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for corpus_name in corpus:
        for part in parts:
            for chunk, readings in counts.get((corpus_name, part), {}).items():
                total[chunk].update(readings)
    out = {}
    for chunk, readings in total.items():
        kept = {reading: n for reading, n in readings.most_common() if n >= minimum}
        if len(kept) >= 2:
            out[chunk] = kept
    return out


def train(rows: list[Row], lex: dict[str, dict[str, int]]) -> tuple[dict[str, float], dict[str, int]]:
    """Weights {feature: weight} of the linear SVM over (chunk, candidate) pairs, plus a summary."""
    import numpy as np
    from scipy.sparse import csr_matrix
    from sklearn.svm import LinearSVC

    feature_ids: dict[str, int]
    feature_ids, indices, indptr, labels = {}, array("i"), [0], []
    used = missing_reference = 0
    for row in rows:
        readings = lex.get(row[CHUNK])
        candidates = candidates_for(readings, row[MECAB])
        if len(candidates) < 2:
            continue
        if row[REF] not in candidates:
            missing_reference += 1
            continue
        used += 1
        context_values = context_features(row)
        for candidate in candidates:
            pair = pair_features(row[CHUNK], candidate, row[MECAB], readings, context_values)  # type: ignore[arg-type]
            for feature in set(pair):
                indices.append(feature_ids.setdefault(feature, len(feature_ids)))
            indptr.append(len(indices))
            labels.append(int(candidate == row[REF]))
    matrix = csr_matrix((np.ones(len(indices)), np.frombuffer(indices, dtype=np.int32), np.array(indptr)),
                        shape=(len(labels), len(feature_ids)))
    del indices, indptr
    model = LinearSVC(C=C_SVM, dual=True, max_iter=5000, random_state=0).fit(matrix, labels)
    weights = {feature: float(weight) for feature, weight in zip(feature_ids, model.coef_[0])}
    return weights, {"filas": used, "sin referencia entre las candidatas": missing_reference, "pares": len(labels),
                     "rasgos": len(feature_ids)}


def prune(weights: dict[str, float], cutoff: float = PRUNE) -> dict[str, float]:
    return {feature: round(weight, 2) for feature, weight in weights.items() if abs(weight) >= cutoff}


def write(lex: dict[str, dict[str, int]], weights: dict[str, float], path: Path = OUTPUT, note: str = NOTE) -> int:
    """Write the app's JSON and return its size in bytes (fails if it is over MAX_BYTES)."""
    data = {"tipo": MODEL_TYPE, "nota": note, "umbral": THRESHOLD, "lexico": lex, "pesos": weights}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    size = len(text.encode("utf-8"))
    if size > MAX_BYTES:
        sys.exit(f"{path.name}: {size} bytes, más de {MAX_BYTES}; no se escribe")
    Path(path).write_text(text, encoding="utf-8")
    return size


def export(path: Path = OUTPUT, log: Callable[[str], None] = print) -> dict[str, int]:
    """Retrain the configured model on train + dev and write the app's JSON."""
    t0 = time.time()
    log("leyendo las características y contando el léxico…")
    rows = read_rows()
    counts = count(rows)
    lex = lexicon(counts, CORPUS, ("train", "dev"), MINIMUM)
    log(f"   {len(rows)} filas, {len(lex)} trozos ({time.time() - t0:.0f} s); entrenando…")
    weights, summary = train([row for row in rows if row[CORP] in CORPUS], lex)
    pruned = prune(weights)
    size = write(lex, pruned, path)
    out = {"bytes": size, "trozos": len(lex), "rasgos": len(pruned), "segundos": round(time.time() - t0), **summary}
    log(f"   {path.name}: {size / 1024:.0f} KB · {out}")
    if DISCARDED:
        log("   etiquetas descartadas: " + " · ".join(f"{k}: {v}" for k, v in DISCARDED.items()))
    return out


def convert(source: Path = COMPARISON_PATH, path: Path = OUTPUT,
            log: Callable[[str], None] = print) -> dict[str, int]:
    """Convert the comparison JSON to the app's format, without retraining (same weights)."""
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    expected = {"tipo": "svm", "variante": "sin Aozora", "minimo": MINIMUM, "umbral": THRESHOLD, "poda": str(PRUNE)}
    mismatch = {key: data.get(key) for key, value in expected.items() if data.get(key) != value}
    if mismatch:
        sys.exit(f"{source.name} no es el modelo elegido: {mismatch} (se esperaba {expected})")
    size = write(data["lexico"], data["pesos"], path)
    out = {"bytes": size, "trozos": len(data["lexico"]), "rasgos": len(data["pesos"])}
    log(f"{path.name}: {size / 1024:.0f} KB · {out}")
    return out


if __name__ == "__main__":
    commands: dict[str, Callable[..., dict[str, int]]] = {"convert": convert, "train": export}
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in commands:
        sys.exit("Uso: python -m ml.candidate_model convert | train")
    commands[command]()
