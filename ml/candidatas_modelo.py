"""SVM lineal de candidatas: entrenar y exportar el modelo de lecturas de la app (RF-11; ADR-16; fase 6i.1).

El modelo se eligió en la 6i (tarea 8, comparación de cinco sistemas; `claude/AUDITORIA_MODELO.md` C.3) y no se vuelve
a elegir: **sin Aozora** (Tanaka, KWDLC y Wikipedia), **mínimo 1** ejemplo por lectura, **umbral 0,5**, **poda**
|peso| ≥ 0,05, `LinearSVC(C=0,1, dual=True)`, entrenado con `train` + `dev` de la partición congelada.

Para cada trozo de kanji que deja MeCab, las candidatas son las lecturas del trozo en el léxico más la de MeCab; cada par
(trozo, candidata) es una fila (1 si la candidata es la de referencia). La predicción (rasgos, puntuación, frenos y
`Modelo.decidir`) está en `src/furiedit/modelo.py` y se importa de allí: **una sola fuente** para entrenar y predecir.
scikit-learn, numpy y scipy solo aquí.

Datos (no se versionan, en `ml/datos/`):
- `caracteristicas_mecab.tsv.gz` (6i, tarea 6, parte 5): filas de `train` y `dev` con la lectura de referencia, la de
  MeCab y las características de MeCab de las vecinas (se rehace con `FURIEDIT_CARACTERISTICAS=1 pytest
  tests/test_comparacion_mecab_y_modelo.py`);
- `candidatas_ejemplos.tsv.gz` (6i, tarea 12): para contar el léxico de Tanaka.

Escribe `src/furiedit/modelo_lecturas.json` ({tipo, nota, umbral, lexico, pesos}, compacto, ≤ 2 MB; se versiona).

Uso (desde la raíz del repositorio):
  python -m ml.candidatas_modelo convertir   pasa al formato de la app el modelo que midió la comparación de la 6i
                                             (ml/datos/modelo_candidatas_svm.json), sin reentrenar
  python -m ml.candidatas_modelo entrenar    reentrena con la configuración elegida (scikit-learn y los datos de
                                             ml/datos/) y escribe el JSON de la app
"""
import gzip
import json
import sys
import time
from array import array
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeAlias

from furiedit.modelo import RUTA as SALIDA
from furiedit.modelo import candidatas_de, contexto, rasgos_par
from ml import banco
from ml import candidatas as cand

ML = Path(__file__).resolve().parent
RAIZ = ML.parent

CARACTERISTICAS = cand.DATOS / "caracteristicas_mecab.tsv.gz"
COMPARACION = cand.DATOS / "modelo_candidatas_svm.json"  # el JSON que midió la comparación de la 6i
TIPO = "svm-candidatas"
CORPUS = ("tanaka", "kwdlc", "wikipedia")  # sin Aozora
MINIMO = 1  # ejemplos por lectura en el léxico
UMBRAL = 0.5
PODA = 0.05  # |peso| mínimo que se guarda
C_SVM = 0.1
TOPE_BYTES = 2_000_000  # RF-11, criterio 3
NOTA = ("SVM lineal de candidatas (ADR-16): LinearSVC(C=0,1), train + dev de Tanaka (CC BY), KWDLC y el corpus "
        "anotado de Wikipedia (CC BY-SA 4.0) de ku-nlp, sin Aozora; mínimo 1, umbral 0,5, poda 0,05. Ver "
        "ml/candidatas_modelo.py")

DESCARTES: Counter[str] = Counter()  # filas que no se usan por una etiqueta falsa


def etiqueta_falsa(corpus: str, trozo: str, frase: str, fin: int) -> bool:
    """Tanaka da a cada palabra la lectura de su forma de diccionario. En 来る, el único verbo con kanji cuya raíz
    cambia al conjugarse (カ変), eso es falso fuera de 来る/来れ: 来た y 来て son き, 来ない es こ."""
    return corpus == "tanaka" and trozo == "来" and frase[fin:fin + 1] not in ("る", "れ")


# Fila: (corpus, parte, frase, inicio, fin, trozo, referencia, mecab, campos de MeCab); el contexto se calcula al
# vuelo con ctx(fila), para no guardar millones de cadenas.
CORP, PARTE, FRASE, INI, FIN, TROZO, REF, MECAB, CTX = range(9)
# Any a propósito: se indexa con las constantes de arriba (ints en tiempo de ejecución), y mypy no puede
# saber qué tipo sale de cada posición; el orden de los campos es el de la línea de arriba. Solo anotación (T7b).
Fila: TypeAlias = tuple[Any, ...]


def ctx(f: Fila) -> tuple[str, ...]:
    return contexto(f[FRASE], f[INI], f[FIN], *f[CTX])


# ---------------------------------------------------------------- datos


def leer_filas(ruta: Path = CARACTERISTICAS) -> list[Fila]:
    comunes: dict[str, str]
    out, comunes = [], {}
    campos = ("pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula", "numero_delante",
              "sigue_suru")
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        cab = f.readline().rstrip("\n").split("\t")
        k = {n: x for x, n in enumerate(cab)}
        for linea in f:
            v = [comunes.setdefault(x, x) for x in linea.rstrip("\n").split("\t")]  # cadenas repetidas, compartidas
            if etiqueta_falsa(v[k["corpus"]], v[k["trozo"]], v[k["frase"]], int(v[k["fin"]])):
                DESCARTES["características: tanaka 来 (etiqueta de la forma de diccionario)"] += 1
                continue
            out.append((v[k["corpus"]], v[k["parte"]], v[k["frase"]], int(v[k["inicio"]]), int(v[k["fin"]]),
                        v[k["trozo"]], v[k["lectura"]], v[k["lectura_mecab"]], tuple(v[k[c]] for c in campos)))
    return out


def contar(filas: list[Fila]) -> dict[tuple[str, str], dict[str, Counter[str]]]:
    """{(corpus, parte): {trozo: Counter(lectura)}}: Tanaka y Aozora de los ejemplos de la tarea 12 (sin tope),
    KWDLC y Wikipedia de las filas (que no tienen tope)."""
    particion = {(c, u): p for c, u, _, p, _ in banco.cargar_particion()}
    fugas_aozora = {f for c, _, f in banco.cargar_fugas() if c == "aozora"}
    out: dict[tuple[str, str], dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    for r in cand.leer_ejemplos():
        c = r["corpus"]
        parte = particion.get((c, r["origen"]))
        if etiqueta_falsa(c, r["trozo"], r["frase"], r["fin"]):
            DESCARTES["léxico: tanaka 来 (etiqueta de la forma de diccionario)"] += 1
            continue
        if parte in ("train", "dev") and not (c == "aozora" and r["frase"] in fugas_aozora):
            out[(c, parte)][r["trozo"]][r["lectura"]] += 1
    for f in filas:
        if f[CORP] in ("kwdlc", "wikipedia"):
            out[(f[CORP], f[PARTE])][f[TROZO]][f[REF]] += 1
    return out


def lexico(cuentas: dict[tuple[str, str], dict[str, Counter[str]]], corpus: tuple[str, ...], partes: tuple[str, ...],
           minimo: int) -> dict[str, dict[str, int]]:
    """{trozo: {lectura: ejemplos}}: trozos con ≥ 2 lecturas de ≥ minimo ejemplos (solo esas lecturas)."""
    total: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for c in corpus:
        for p in partes:
            for t, lec in cuentas.get((c, p), {}).items():
                total[t].update(lec)
    out = {}
    for t, lec in total.items():
        buenas = {r: n for r, n in lec.most_common() if n >= minimo}
        if len(buenas) >= 2:
            out[t] = buenas
    return out


# ---------------------------------------------------------------- entrenar y exportar


def entrenar(filas: list[Fila], lex: dict[str, dict[str, int]]) -> tuple[dict[str, float], dict[str, int]]:
    """Pesos {rasgo: peso} del SVM lineal sobre pares (trozo, candidata), y un resumen."""
    import numpy as np
    from scipy.sparse import csr_matrix
    from sklearn.svm import LinearSVC

    vocab: dict[str, int]
    vocab, indices, indptr, y = {}, array("i"), [0], []
    usadas = sin_ref = 0
    for f in filas:
        lec = lex.get(f[TROZO])
        cands = candidatas_de(lec, f[MECAB])
        if len(cands) < 2:
            continue
        if f[REF] not in cands:
            sin_ref += 1
            continue
        usadas += 1
        contexto_f = ctx(f)
        for c in cands:
            for r in set(rasgos_par(f[TROZO], c, f[MECAB], lec, contexto_f)):  # type: ignore[arg-type]  # lec no es None: hay ≥ 2 candidatas
                indices.append(vocab.setdefault(r, len(vocab)))
            indptr.append(len(indices))
            y.append(int(c == f[REF]))
    X = csr_matrix((np.ones(len(indices)), np.frombuffer(indices, dtype=np.int32), np.array(indptr)),
                   shape=(len(y), len(vocab)))
    del indices, indptr
    # random_state fijo para que reentrenar dé siempre lo mismo (en la 6i no estaba fijado).
    clf = LinearSVC(C=C_SVM, dual=True, max_iter=5000, random_state=0).fit(X, y)
    pesos = {r: float(w) for r, w in zip(vocab, clf.coef_[0])}
    return pesos, {"filas": usadas, "sin referencia entre las candidatas": sin_ref, "pares": len(y),
                   "rasgos": len(vocab)}


def podar(pesos: dict[str, float], poda: float = PODA) -> dict[str, float]:
    return {r: round(w, 2) for r, w in pesos.items() if abs(w) >= poda}


def escribir(lex: dict[str, dict[str, int]], pesos: dict[str, float], ruta: Path = SALIDA, nota: str = NOTA) -> int:
    """Escribe el JSON de la app y devuelve su tamaño en bytes (falla si pasa de TOPE_BYTES)."""
    datos = {"tipo": TIPO, "nota": nota, "umbral": UMBRAL, "lexico": lex, "pesos": pesos}
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    tamano = len(texto.encode("utf-8"))
    if tamano > TOPE_BYTES:
        sys.exit(f"{ruta.name}: {tamano} bytes, más de {TOPE_BYTES} (RF-11, criterio 3); no se escribe")
    Path(ruta).write_text(texto, encoding="utf-8")
    return tamano


def exportar(ruta: Path = SALIDA, log: Callable[[str], None] = print) -> dict[str, int]:
    """Reentrena con train + dev la configuración elegida y escribe el JSON de la app."""
    t0 = time.time()
    log("leyendo las características y contando el léxico…")
    filas = leer_filas()
    cuentas = contar(filas)
    lex = lexico(cuentas, CORPUS, ("train", "dev"), MINIMO)
    log(f"   {len(filas)} filas, {len(lex)} trozos ({time.time() - t0:.0f} s); entrenando…")
    pesos, resumen = entrenar([f for f in filas if f[CORP] in CORPUS], lex)
    pp = podar(pesos)
    tamano = escribir(lex, pp, ruta)
    out = {"bytes": tamano, "trozos": len(lex), "rasgos": len(pp), "segundos": round(time.time() - t0), **resumen}
    log(f"   {ruta.name}: {tamano / 1024:.0f} KB · {out}")
    if DESCARTES:
        log("   etiquetas descartadas: " + " · ".join(f"{k}: {v}" for k, v in DESCARTES.items()))
    return out


def convertir(origen: Path = COMPARACION, ruta: Path = SALIDA, log: Callable[[str], None] = print) -> dict[str, int]:
    """Pasa al formato de la app el JSON que midió la comparación de la 6i, sin reentrenar (mismos pesos)."""
    datos = json.loads(Path(origen).read_text(encoding="utf-8"))
    esperado = {"tipo": "svm", "variante": "sin Aozora", "minimo": MINIMO, "umbral": UMBRAL, "poda": str(PODA)}
    distinto = {k: datos.get(k) for k, v in esperado.items() if datos.get(k) != v}
    if distinto:
        sys.exit(f"{origen.name} no es el modelo elegido: {distinto} (se esperaba {esperado})")
    tamano = escribir(datos["lexico"], datos["pesos"], ruta)
    out = {"bytes": tamano, "trozos": len(datos["lexico"]), "rasgos": len(datos["pesos"])}
    log(f"{ruta.name}: {tamano / 1024:.0f} KB · {out}")
    return out


if __name__ == "__main__":
    ordenes: dict[str, Callable[..., dict[str, int]]] = {"convertir": convertir, "entrenar": exportar}
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden not in ordenes:
        sys.exit("Uso: python -m ml.candidatas_modelo convertir | entrenar")
    ordenes[orden]()
