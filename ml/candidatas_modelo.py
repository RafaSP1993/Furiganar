"""Modelo de candidatas (fase 6i, tarea 8; RF-11; plan §5.3; ADR-13).

Un solo juego de pesos para todas las palabras. Para cada trozo de kanji que deja MeCab, las **candidatas** son las
lecturas del trozo en el léxico (con el número en kanji, ADR-14) más la de MeCab. Cada par (trozo, candidata) recibe
una puntuación (regresión logística sobre pares: 1 si la candidata es la de referencia); gana la de más puntos y, si
no es la de MeCab y su probabilidad (softmax entre las candidatas) llega al umbral, cambia la lectura. MeCab decide
primero y el modelo corrige.

Sin lista de palabras: decide en todo trozo con dos o más lecturas en el léxico con al menos `minimo` ejemplos cada
una. El mínimo, el umbral, los corpus de entrenamiento (los cuatro o sin Aozora) y la poda de los pesos se eligen en
`dev` con una rejilla simple: la mayor ganancia neta (gana − pierde frente a MeCab solo) en el `dev` de texto moderno
(Tanaka, KWDLC y Wikipedia) con el JSON ≤ 1 MB. El modelo final se entrena con `train` + `dev`.

Datos (ya escritos, no necesita MeCab para entrenar):
- `ml/datos/caracteristicas_mecab.tsv.gz` (tarea 6, parte 5): filas de `train` y `dev` con la lectura de referencia,
  la de MeCab y las características de MeCab de las vecinas;
- `ml/datos/candidatas_ejemplos.tsv.gz` (tarea 12): para contar el léxico de Tanaka y Aozora sin el tope de Aozora
  (solo `train` y `dev` de la partición congelada, sin fugas).

scikit-learn y numpy solo aquí (entrenar). `Modelo` (predecir) es Python puro: lo que irá a la app si se integra.

Uso (desde la raíz):  lo llama tests/test_rf11_modelo_candidatas.py, que escribe el informe.
"""
import gzip
import json
import math
import re
import sys
import time
from array import array
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ML = Path(__file__).resolve().parent
RAIZ = ML.parent
for _p in (str(ML), str(RAIZ / "src")):
    if _p not in sys.path:
        sys.path.append(_p)

import banco  # noqa: E402
import candidatas as cand  # noqa: E402
from furiedit.modelo import caracteristicas  # noqa: E402

CARACTERISTICAS = cand.DATOS / "caracteristicas_mecab.tsv.gz"
TIPOS = {"logistica": "Regresión logística de candidatas", "svm": "SVM lineal de candidatas",
         "bayes": "Naive Bayes de candidatas"}
C_SVM = 0.1
ALFA = 1.0  # suavizado de Naive Bayes


def ruta_modelo(tipo: str = "logistica") -> Path:
    return cand.DATOS / ("modelo_candidatas.json" if tipo == "logistica" else f"modelo_candidatas_{tipo}.json")


SALIDA = ruta_modelo()
CORPUS = ("tanaka", "aozora", "kwdlc", "wikipedia")
MODERNOS = ("tanaka", "kwdlc", "wikipedia")  # el dev que elige
VARIANTES = {"los cuatro": CORPUS, "sin Aozora": MODERNOS}
MINIMOS = (1, 5, 10)
UMBRALES = tuple(round(0.5 + 0.05 * k, 2) for k in range(10))  # 0,50 … 0,95
PODAS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5)  # |peso| mínimo que se guarda
TOPE_BYTES = 3_000_000  # tope de la comparación (decisión del usuario, 2026-11-23); en la app, RF-11 pide ≤ 1 MB y
# se conseguirá con un formato más compacto al integrar
C = 1.0
_HIRA = re.compile(r"[ぁ-ゖ]+")
_DIGITOS = "0123456789０１２３４５６７８９"

DESCARTES = Counter()  # filas que no se usan por una etiqueta falsa (se cuentan en el informe)


def etiqueta_falsa(corpus: str, trozo: str, frase: str, fin: int) -> bool:
    """Tanaka da a cada palabra la lectura de su forma de diccionario. En 来る, el único verbo con kanji cuya raíz
    cambia al conjugarse (カ変), eso es falso fuera de 来る/来れ: 来た y 来て son き, 来ない es こ (plan §5.1, revisión de
    etiquetas: se corrige el dato y se dice)."""
    return corpus == "tanaka" and trozo == "来" and frase[fin:fin + 1] not in ("る", "れ")


# Fila: (corpus, parte, frase, inicio, fin, trozo, referencia, mecab, campos de MeCab); el contexto se calcula al
# vuelo con ctx(fila), para no guardar millones de cadenas.
CORP, PARTE, FRASE, INI, FIN, TROZO, REF, MECAB, CTX = range(9)


# ---------------------------------------------------------------- contexto (igual en los datos y en la app)


def contexto(frase: str, i: int, j: int, pos1, pos2, ant1, ant2, sig1, sig2, particula, numero, suru) -> tuple:
    """Rasgos de contexto de un trozo: caracteres alrededor (los de hoy, sin la forma) y MeCab de las vecinas."""
    return tuple(caracteristicas(frase, i, j)[1:]) + (
        f"pos={pos1}|{pos2}", f"ant={ant1}|{ant2}", f"sig={sig1}|{sig2}", f"part={particula}", f"num={numero}",
        f"suru={suru}")


def ctx(f) -> tuple:
    return contexto(f[FRASE], f[INI], f[FIN], *f[CTX])


def _token_en(inicios, finales, pos):
    k = bisect_right(inicios, pos) - 1
    return k if k >= 0 and pos < finales[k] else None


def contexto_mecab(toks, frase: str, i: int, j: int) -> tuple:
    """El contexto de frase[i:j] a partir de los tokens de MeCab de la frase (readings.tokens), como en los datos."""
    inicios = [tk.inicio for tk in toks]
    finales = [tk.inicio + len(tk.texto) for tk in toks]
    k0, k1 = _token_en(inicios, finales, i), _token_en(inicios, finales, j - 1)
    pal = toks[k0] if k0 is not None else None
    ant = toks[k0 - 1] if k0 else None
    sig = toks[k1 + 1] if k1 is not None and k1 + 1 < len(toks) else None
    kp = _token_en(inicios, finales, i - 1) if i > 0 else None
    numero = i > 0 and (frase[i - 1] in _DIGITOS or (kp is not None and kp != k0 and toks[kp].pos2 == "数詞"))
    return contexto(frase, i, j, pal.tipo if pal else "", pal.pos2 if pal else "", ant.tipo if ant else "BOS",
                    ant.pos2 if ant else "", sig.tipo if sig else "EOS", sig.pos2 if sig else "",
                    int(bool(ant) and ant.tipo == "助詞"), int(numero),
                    int(bool(sig) and sig.base in ("する", "為る")))


# ---------------------------------------------------------------- pares (una sola fuente para entrenar y predecir)


def frenado(tipo: str, parte: str, preferidas) -> bool:
    """Frenos de la app (RF-11, criterio 2, y RF-09): no actúa en sufijos ni prefijos, ni en un trozo que contiene una
    palabra de LECTURAS_PREFERIDAS (la tabla manda sobre el modelo: 日本, 西日本 → にほん)."""
    return tipo in ("接尾辞", "接頭辞") or any(p in parte for p in preferidas)


def candidatas_de(lec: dict | None, mecab: str) -> list[str]:
    """Lecturas candidatas: las del léxico más la de MeCab; [] si no hay nada que decidir."""
    if not lec or not _HIRA.fullmatch(mecab or ""):
        return []
    return list(lec) + ([mecab] if mecab not in lec else [])


def rasgos_par(trozo: str, c: str, mecab: str, lec: dict, ctx) -> list[str]:
    n, tope = lec.get(c, 0), max(lec.values())
    rel = max(-3.0, round(2 * (math.log10(n + 1) - math.log10(tope + 1))) / 2)
    out = [f"c={c}", f"tc={trozo}|{c}", f"rel={rel}"]
    if n == tope:
        out.append("top")
    if c == mecab:
        out.append("m")
        out += ["m|" + x for x in ctx]
    out += [x + "|" + c for x in ctx]
    return out


def puntuar(pesos: dict, trozo, cands, mecab, lec, ctx) -> tuple[str, float]:
    """(mejor candidata, su probabilidad entre las candidatas)."""
    puntos = [sum(pesos.get(r, 0.0) for r in set(rasgos_par(trozo, c, mecab, lec, ctx))) for c in cands]
    tope = max(puntos)
    exps = [math.exp(p - tope) for p in puntos]
    k = exps.index(1.0)
    return cands[k], 1.0 / sum(exps)


class Modelo:
    """El modelo exportado (Python puro): lo que usaría la app."""

    def __init__(self, datos: dict):
        self.lexico, self.pesos, self.umbral = datos["lexico"], datos["pesos"], datos["umbral"]

    @classmethod
    def cargar(cls, ruta: Path = SALIDA) -> "Modelo":
        return cls(json.loads(Path(ruta).read_text(encoding="utf-8")))

    def decidir(self, trozo: str, mecab: str, ctx) -> str:
        """La lectura final del trozo: la de MeCab salvo que el modelo esté seguro de otra."""
        lec = self.lexico.get(trozo)
        cands = candidatas_de(lec, mecab)
        if len(cands) < 2:
            return mecab
        mejor, p = puntuar(self.pesos, trozo, cands, mecab, lec, ctx)
        return mejor if mejor != mecab and p >= self.umbral else mecab


# ---------------------------------------------------------------- datos


def leer_filas(ruta: Path = CARACTERISTICAS) -> list[tuple]:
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


def contar(filas) -> dict:
    """{(corpus, parte): {trozo: Counter(lectura)}}: Tanaka y Aozora de los ejemplos de la tarea 12 (sin tope),
    KWDLC y Wikipedia de las filas (que no tienen tope)."""
    particion = {(c, u): p for c, u, _, p, _ in banco.cargar_particion()}
    fugas_aozora = {f for c, _, f in banco.cargar_fugas() if c == "aozora"}
    out = defaultdict(lambda: defaultdict(Counter))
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


def lexico(cuentas, corpus, partes, minimo: int) -> dict:
    """{trozo: {lectura: ejemplos}}: trozos con ≥ 2 lecturas de ≥ minimo ejemplos (solo esas lecturas)."""
    total = defaultdict(Counter)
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


# ---------------------------------------------------------------- entrenar


def entrenar_bayes(filas, lex: dict) -> tuple[dict, dict]:
    """Naive Bayes escrito como pesos lineales (la misma puntuación y el mismo softmax que los otros modelos):
    puntos(c) = log P(c | trozo) + Σ log P(x | c) sobre los rasgos de contexto x. No usa la lectura de MeCab.

    Se guarda relativo al caso «nunca visto» para que una candidata sin datos (la de MeCab) puntúe 0 y no haga falta
    enumerarla: c= lleva L·log(αV / (n_c + αV)) y x|c lleva log((n + α) / α)."""
    n_c, n_xc, valores = Counter(), Counter(), set()
    usadas, largo = 0, 0
    for f in filas:
        lec = lex.get(f[TROZO])
        cands = candidatas_de(lec, f[MECAB])
        if len(cands) < 2 or f[REF] not in cands:
            continue
        usadas += 1
        c, contexto_f = f[REF], ctx(f)
        largo = len(contexto_f)
        n_c[c] += 1
        for x in contexto_f:
            n_xc[(x, c)] += 1
            valores.add(x)
    v = len(valores)
    pesos = {"c=" + c: largo * math.log(ALFA * v / (n + ALFA * v)) for c, n in n_c.items()}
    pesos.update({f"{x}|{c}": math.log((n + ALFA) / ALFA) for (x, c), n in n_xc.items()})
    for t, lecs in lex.items():
        for c, n in lecs.items():
            pesos[f"tc={t}|{c}"] = math.log(n + 1)
    return pesos, {"filas": usadas, "sin referencia entre las candidatas": 0, "pares": usadas, "rasgos": len(pesos)}


def entrenar(filas, lex: dict, tipo: str = "logistica") -> tuple[dict, dict]:
    """Pesos {rasgo: peso} del modelo sobre pares (trozo, candidata), y un resumen."""
    if tipo == "bayes":
        return entrenar_bayes(filas, lex)
    import numpy as np
    from scipy.sparse import csr_matrix
    from sklearn.linear_model import LogisticRegression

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
            for r in set(rasgos_par(f[TROZO], c, f[MECAB], lec, contexto_f)):
                indices.append(vocab.setdefault(r, len(vocab)))
            indptr.append(len(indices))
            y.append(int(c == f[REF]))
    X = csr_matrix((np.ones(len(indices)), np.frombuffer(indices, dtype=np.int32), np.array(indptr)),
                   shape=(len(y), len(vocab)))
    del indices, indptr
    if tipo == "svm":
        from sklearn.svm import LinearSVC
        clf = LinearSVC(C=C_SVM, dual=True, max_iter=5000).fit(X, y)
    else:
        clf = LogisticRegression(C=C, solver="liblinear", max_iter=300).fit(X, y)
    pesos = {r: float(w) for r, w in zip(vocab, clf.coef_[0])}
    del X, clf
    return pesos, {"filas": usadas, "sin referencia entre las candidatas": sin_ref, "pares": len(y),
                   "rasgos": len(vocab)}


def podar(pesos: dict, poda: float) -> dict:
    return {r: round(w, 2) for r, w in pesos.items() if abs(w) >= poda}


def tamano(lex: dict, pesos: dict) -> int:
    return len(json.dumps({"lexico": lex, "pesos": pesos}, ensure_ascii=False, separators=(",", ":")).encode())


def ajustar(lex: dict, pesos: dict) -> tuple[str | None, dict | None]:
    """(poda, pesos podados) con léxico + pesos ≤ TOPE_BYTES: la poda fija más pequeña que basta; si ninguna basta
    (Naive Bayes: sus pesos son logaritmos de recuentos), los pesos de mayor |peso| que quepan. (None, None) si ni el
    léxico solo cabe."""
    if tamano(lex, {}) > TOPE_BYTES:
        return None, None
    for p in PODAS:
        pp = podar(pesos, p)
        if tamano(lex, pp) <= TOPE_BYTES:
            return str(p), pp
    orden = sorted(pesos, key=lambda r: -abs(pesos[r]))
    bajo, alto = 0, len(orden)
    while bajo < alto:  # el mayor k que cabe
        k = (bajo + alto + 1) // 2
        if tamano(lex, {r: round(pesos[r], 2) for r in orden[:k]}) <= TOPE_BYTES:
            bajo = k
        else:
            alto = k - 1
    return f"los {bajo} mayores", {r: round(pesos[r], 2) for r in orden[:bajo]}


def decisiones(pesos, filas, lex) -> list[tuple]:
    """(corpus, trozo, referencia, mecab, mejor, probabilidad) de cada fila en que el modelo puede decidir."""
    out = []
    for f in filas:
        lec = lex.get(f[TROZO])
        cands = candidatas_de(lec, f[MECAB])
        if len(cands) >= 2:
            mejor, p = puntuar(pesos, f[TROZO], cands, f[MECAB], lec, ctx(f))
            out.append((f[CORP], f[TROZO], f[REF], f[MECAB], mejor, p))
    return out


def balance(decs, umbral, corpus=MODERNOS) -> Counter:
    c = Counter()
    for corp, _, ref, mecab, mejor, p in decs:
        if corp not in corpus:
            continue
        final = mejor if mejor != mecab and p >= umbral else mecab
        c["decisiones"] += 1
        c["cambia"] += final != mecab
        c["gana"] += final == ref and mecab != ref
        c["pierde"] += mecab == ref and final != ref
    c["neta"] = c["gana"] - c["pierde"]
    return c


def rejilla(filas, cuentas, log=print, tipo: str = "logistica") -> dict:
    """Entrena con train cada variante y elige en dev (mínimo, umbral, poda) con el JSON ≤ TOPE_BYTES."""
    train = [f for f in filas if f[PARTE] == "train"]
    dev = [f for f in filas if f[PARTE] == "dev"]
    tabla, mejor = [], None
    for nombre, corpus in VARIANTES.items():
        t0 = time.time()
        lex1 = lexico(cuentas, corpus, ("train",), 1)
        pesos, resumen = entrenar([f for f in train if f[CORP] in corpus], lex1, tipo)
        log(f"   {TIPOS[tipo]}, {nombre}: entrenado en {time.time() - t0:.0f} s ({resumen})")
        for minimo in MINIMOS:
            lex = lexico(cuentas, corpus, ("train",), minimo)
            poda, pp = ajustar(lex, pesos)
            fila = {"variante": nombre, "minimo": minimo, "trozos": len(lex), "poda": poda, "resumen": resumen}
            if poda is None:
                fila["bytes"] = tamano(lex, {})
                tabla.append(fila)
                continue
            fila["bytes"] = tamano(lex, pp)
            fila["rasgos"] = len(pp)
            decs = decisiones(pp, dev, lex)
            fila["por umbral"] = {u: balance(decs, u) for u in UMBRALES}
            fila["aozora"] = {u: balance(decs, u, ("aozora",)) for u in UMBRALES}
            u = max(UMBRALES, key=lambda u: (fila["por umbral"][u]["neta"], u))
            fila["umbral"] = u
            tabla.append(fila)
            clave = (fila["por umbral"][u]["neta"], -fila["bytes"])
            if mejor is None or clave > mejor[0]:
                mejor = (clave, fila, decs)
    elegido = mejor[1]
    por_trozo = defaultdict(Counter)
    for corp, t, ref, mecab, m, p in mejor[2]:
        if corp in MODERNOS:
            final = m if m != mecab and p >= elegido["umbral"] else mecab
            por_trozo[t]["gana"] += final == ref and mecab != ref
            por_trozo[t]["pierde"] += mecab == ref and final != ref
    return {"tabla": tabla, "elegido": elegido, "por trozo": por_trozo}


def exportar(filas, cuentas, elegido, ruta: Path | None = None, log=print, tipo: str = "logistica") -> dict:
    """Entrena con train + dev la configuración elegida y escribe el JSON (poda más fuerte si no cabe)."""
    ruta = ruta or ruta_modelo(tipo)
    corpus = VARIANTES[elegido["variante"]]
    t0 = time.time()
    lex1 = lexico(cuentas, corpus, ("train", "dev"), 1)
    pesos, resumen = entrenar([f for f in filas if f[CORP] in corpus], lex1, tipo)
    lex = lexico(cuentas, corpus, ("train", "dev"), elegido["minimo"])
    poda, pp = ajustar(lex, pesos)
    datos = {"tipo": tipo, "nota": f"{TIPOS[tipo]} (6i, tarea 8): Tanaka (CC BY), Aozora de NDL Lab, KWDLC y Wikipedia "
                     "(CC BY-SA 4.0) de ku-nlp; ver ml/candidatas_modelo.py",
             "variante": elegido["variante"], "minimo": elegido["minimo"], "umbral": elegido["umbral"], "poda": poda,
             "lexico": lex, "pesos": pp}
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"   {ruta.name}: {ruta.stat().st_size / 1024:.0f} KB ({time.time() - t0:.0f} s)")
    return {"bytes": ruta.stat().st_size, "poda": poda, "trozos": len(lex), "rasgos": len(datos["pesos"]),
            "segundos": time.time() - t0, **resumen}
