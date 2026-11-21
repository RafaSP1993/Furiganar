"""Entrena el modelo de lecturas y lo exporta a JSON para la app.

Uso (desde la carpeta ml):
  python modelo.py evaluar    aparta el 20 % de prueba, entrena con el resto, guarda
                              tests/datos/prueba_modelo.tsv y un modelo SOLO de
                              entrenamiento (para comparar con MeCab sin trampas;
                              con las PALABRAS elegidas, o con todas si está vacía)
  python modelo.py exportar   entrena con todos los datos las palabras elegidas
                              (PALABRAS) y escribe el modelo definitivo

El modelo vive en src/furiedit/modelo_lecturas.json; la app lo aplica con
src/furiedit/modelo.py, que también define las características (una sola fuente).
"""
import json
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from sklearn.feature_extraction import DictVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402

from dataset import ejemplos  # noqa: E402
from furiedit.modelo import caracteristicas, nucleo  # noqa: E402
from furiedit.readings import split_okurigana  # noqa: E402

PRUEBA = RAIZ / "tests" / "datos" / "prueba_modelo.tsv"
SALIDA = RAIZ / "src" / "furiedit" / "modelo_lecturas.json"
MIN_EJ = 10  # ejemplos mínimos por lectura
UMBRAL_PESO = 0.05  # pesos más pequeños se descartan (archivo más pequeño, misma exactitud)

# Palabras que se integran en la app: las que ganan a MeCab con claridad en la
# prueba (≥ 4 aciertos más y casi sin pérdidas) y pasan las frases de control.
# Ver ml/INSTRUCCIONES_MODELO.md, «Comparación con MeCab».
PALABRAS = ["何", "一日", "開く", "分", "何時", "側", "方", "種"]


def lectura_kanji(palabra: str, lectura: str) -> str:
    """Lectura de los kanjis de la palabra (開く/あく -> あ): es lo que va en el furigana."""
    return "".join(g for t, g in split_okurigana(palabra, lectura) if g) or lectura


def datos(min_ej: int = MIN_EJ) -> dict[str, list[tuple]]:
    """{palabra: [(frase, inicio, fin, lectura del kanji)]} para las palabras ambiguas."""
    todo = defaultdict(list)
    for hw, r, frase, i, j in ejemplos():
        todo[hw].append((frase, i, j, lectura_kanji(hw, r)))
    out = {}
    for hw, filas in todo.items():
        c = Counter(f[3] for f in filas)
        lecturas = {x for x, v in c.items() if v >= min_ej}
        if len(lecturas) >= 2:
            out[hw] = [f for f in filas if f[3] in lecturas]
    return out


def entrenar(filas):
    vec = DictVectorizer()
    X = vec.fit_transform([dict.fromkeys(caracteristicas(f, i, j), 1) for f, i, j, _ in filas])
    y = [f[3] for f in filas]
    clf = LogisticRegression(max_iter=2000, C=3, class_weight="balanced").fit(X, y)
    return vec, clf


def a_json(vec, clf) -> dict:
    """Pesos de la regresión logística en un formato que la app lee sin scikit-learn."""
    nombres = vec.get_feature_names_out()
    pesos = {}
    for k, nombre in enumerate(nombres):
        w = [round(float(fila[k]), 2) for fila in clf.coef_]
        if max(abs(x) for x in w) >= UMBRAL_PESO:
            pesos[nombre] = w
    return {
        "clases": [str(c) for c in clf.classes_],
        "sesgo": [round(float(b), 3) for b in clf.intercept_],
        "pesos": pesos,
    }


def candidatas(conjunto) -> dict[str, list[str]]:
    """{núcleo: lecturas, de más a menos frecuente} de todas las palabras ambiguas (para F2)."""
    out = defaultdict(Counter)
    for hw, filas in conjunto.items():
        i, j = nucleo(hw, 0, len(hw))
        out[hw[i:j]].update(f[3] for f in filas)
    return {k: [r for r, _ in c.most_common()] for k, c in sorted(out.items())}


def guardar(modelo: dict, conjunto, nota: str) -> None:
    contenido = {"nota": nota, "palabras": modelo, "candidatas": candidatas(conjunto)}
    SALIDA.write_text(
        json.dumps(contenido, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"{SALIDA.name}: {len(modelo)} palabras, {SALIDA.stat().st_size / 1024:.0f} KB")


def evaluar() -> None:
    conjunto = datos()
    modelo, lineas = {}, ["id\tpalabra\tfrase\tinicio\tfin\tlectura\tmodelo"]
    for hw, filas in sorted(conjunto.items()):
        ent, pru = train_test_split(
            filas, test_size=0.2, random_state=0, stratify=[f[3] for f in filas]
        )
        vec, clf = entrenar(ent)
        modelo[hw] = a_json(vec, clf)
        X = vec.transform([dict.fromkeys(caracteristicas(f, i, j), 1) for f, i, j, _ in pru])
        for (frase, i, j, r), p in zip(pru, clf.predict(X)):
            lineas.append(f"{len(lineas)}\t{hw}\t{frase}\t{i}\t{j}\t{r}\t{p}")
    PRUEBA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"{PRUEBA.name}: {len(lineas) - 1} ejemplos de {len(conjunto)} palabras")
    elegidas = {hw: m for hw, m in modelo.items() if hw in PALABRAS} if PALABRAS else modelo
    guardar(elegidas, conjunto, "SOLO ENTRENAMIENTO (80 %): para comparar con MeCab en la prueba")


def exportar() -> None:
    conjunto = datos()
    faltan = [p for p in PALABRAS if p not in conjunto]
    if faltan:
        sys.exit(f"Sin datos para: {faltan}")
    guardar(
        {hw: a_json(*entrenar(conjunto[hw])) for hw in PALABRAS},
        conjunto,
        "Corpus Tanaka (CC BY); ver ml/modelo.py",
    )


if __name__ == "__main__":
    {"evaluar": evaluar, "exportar": exportar}[sys.argv[1] if len(sys.argv) > 1 else "evaluar"]()
