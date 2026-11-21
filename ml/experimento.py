"""Experimento 1: clase mayoritaria vs regresión logística vs random forest (validación cruzada 5 pliegues).

Uso (desde la carpeta ml):  python experimento.py
"""
import warnings; warnings.filterwarnings("ignore")
from collections import Counter
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import accuracy_score, f1_score
from dataset import conjunto

datos = conjunto()
print(f"{len(datos)} palabras ambiguas, {sum(len(v) for v in datos.values())} ejemplos\n")
print(f"{'palabra':8}{'n':>6}  {'mayoritaria':>11} {'LR acc':>7} {'LR F1m':>7} {'RF acc':>7} {'RF F1m':>7}   lecturas")
tot = Counter()
for hw, filas in sorted(datos.items(), key=lambda kv: -len(kv[1])):
    X = DictVectorizer().fit_transform([x for x, _ in filas]); y = np.array([r for _, r in filas])
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    may = Counter(y).most_common(1)[0][0]
    p_may = np.full(len(y), may)
    p_lr = cross_val_predict(LogisticRegression(max_iter=2000, C=3, class_weight="balanced"), X, y, cv=cv)
    p_rf = cross_val_predict(RandomForestClassifier(300, class_weight="balanced", random_state=0, n_jobs=-1), X, y, cv=cv)
    a = [accuracy_score(y, p) for p in (p_may, p_lr, p_rf)]
    fm = [f1_score(y, p, average="macro") for p in (p_may, p_lr, p_rf)]
    for k, nombre in enumerate(("may", "lr", "rf")):
        tot[nombre + "_ok"] += int(round(a[k] * len(y))); tot[nombre + "_f1"] += fm[k]
    tot["n"] += len(y); tot["w"] += 1
    print(f"{hw:8}{len(y):>6}  {a[0]:>11.3f} {a[1]:>7.3f} {fm[1]:>7.3f} {a[2]:>7.3f} {fm[2]:>7.3f}   {dict(Counter(y).most_common())}")
print(f"\nGLOBAL  exactitud: mayoritaria {tot['may_ok']/tot['n']:.3f} | LR {tot['lr_ok']/tot['n']:.3f} | RF {tot['rf_ok']/tot['n']:.3f}")
print(f"        F1 macro medio por palabra: mayoritaria {tot['may_f1']/tot['w']:.3f} | LR {tot['lr_f1']/tot['w']:.3f} | RF {tot['rf_f1']/tot['w']:.3f}")
