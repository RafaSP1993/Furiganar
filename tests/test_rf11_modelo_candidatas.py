"""Tarea 8: ¿qué modelo de lecturas es mejor? (RF-11, criterio 5; 6i; plan §5.3).

Un solo test, una sola ejecución, en el PC (necesita MeCab y scikit-learn). **No cambia la app:** cada modelo nuevo
entra en la comparación sustituyendo `readings._con_modelo` con monkeypatch.

Cinco sistemas, por Añadir furigana, palabra a palabra, en las mismas capas que `test_rf11_banco_comparacion`:
- **MeCab solo** (la app sin modelo);
- **Regresión logística por palabra** (la app de hoy: 8 palabras, umbral 0,8; ADR-05);
- tres modelos **de candidatas** (sin lista de palabras; `ml/candidatas_modelo.py`), con las mismas candidatas, los
  mismos rasgos y la misma rejilla en `dev`: **regresión logística**, **SVM lineal** y **Naive Bayes**.

Escribe dos informes (no se versionan): `tests/datos/banco/informe_tarea8.md`, corto y para leer, y
`informe_tarea8_detalle.md`, con la rejilla y todos los casos. Con `FURIEDIT_REUSAR_MODELO=1` no entrena y usa los JSON
y las rejillas que ya haya en `ml/datos/`.

Uso:  pytest tests/test_rf11_modelo_candidatas.py -v -s
"""
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.append(str(RAIZ / "ml"))
import banco  # noqa: E402
import candidatas as cand  # noqa: E402
import candidatas_modelo as cm  # noqa: E402
import knp  # noqa: E402
import test_rf11_banco_comparacion as comp  # noqa: E402
import test_rf11_conjunto_de_control as control  # noqa: E402

INFORME = banco.BANCO / "informe_tarea8.md"
DETALLE = banco.BANCO / "informe_tarea8_detalle.md"
CUATRO = ("web1", "web2", "web3", "web4", "noticia", "control")
SISTEMAS = {"mecab": "MeCab solo", "actual": "Reg. logística por palabra (actual)", **cm.TIPOS}
CORTO = {"mecab": "MeCab solo", "actual": "RL por palabra (actual)", "logistica": "RL de candidatas",
         "svm": "SVM lineal", "bayes": "Naive Bayes"}
_n = banco._n


def _rejilla(tipo):
    return cand.DATOS / f"modelo_candidatas_rejilla_{tipo}.md"


# ---------------------------------------------------------------- los modelos dentro de la app (sin tocar src/)


def con_candidatas(modelo: cm.Modelo, estad: Counter):
    """Sustituto de readings._con_modelo: frenos de sufijo, prefijo y preferencias (cm.frenado); decide en cada trozo
    de kanji."""
    from furiedit import readings

    cache = {}

    def _con_modelo(tok, partes, text, desplazamiento):
        if tok.tipo in readings._SIN_MODELO:
            return partes
        preferidas = readings.LECTURAS_PREFERIDAS
        toks = cache.get(text)
        if toks is None:
            toks = cache[text] = readings.tokens(text)
        pos, out = desplazamiento + tok.inicio, []
        for t, r in partes:
            if r and not cm.frenado(tok.tipo, t, preferidas):
                t0 = time.perf_counter()
                trozo = cand.canonico(t)
                if trozo in modelo.lexico:
                    nueva = modelo.decidir(trozo, r, cm.contexto_mecab(toks, text, pos, pos + len(t)))
                    estad["decisiones"] += 1
                    estad["cambios"] += nueva != r
                    r = nueva
                estad["segundos"] += time.perf_counter() - t0
            out.append((t, r))
            pos += len(t)
        return out

    return _con_modelo


def medir(amb, paginas, noticia, textos_control):
    """({capa: [Caso]} con a = MeCab solo y b = el sistema medido, {capa: no comparables}, fallos nuevos del control)."""
    capas, no_comp, fallos = {}, {}, ([], [])
    capas["capa 3"], no_comp["capa 3"], _ = comp.medir_capa3(amb)
    for n, (ps, _) in paginas.items():
        capas[f"web{n}"] = comp.medir_textos(f"web{n}", ps, amb)
    capas["noticia"] = comp.medir_textos("noticia", [p for v in noticia.values() for p in v], amb)
    defectos = control.defectos()
    capas["control"] = [x for clave, ps in textos_control.items()
                        for x in comp.medir_textos(clave, ps, amb, defectos, clave, fallos)]
    for corpus, nombre in comp.CORPUS_TEST.items():
        if knp.ZIPS[corpus].exists():
            capas[nombre], no_comp[nombre], _ = comp.medir_corpus(corpus, amb)
    capas["páginas y noticia"] = [x for k in ("web1", "web2", "web3", "web4", "noticia") for x in capas.get(k, [])]
    capas["capa 4"] = [x for k in CUATRO for x in capas.get(k, [])]
    capas["todo"] = [x for k in ("capa 3", "capa 4", "KWDLC test", "Wikipedia test") for x in capas.get(k, [])]
    return capas, no_comp, fallos[1]


# ---------------------------------------------------------------- informe corto


FILAS = (("capa 3", "Capa 3: frases sueltas con palabras difíciles"), ("capa 4", "**Capa 4: textos enteros**"),
         ("páginas y noticia", "· de ella, las 4 páginas web y la noticia"), ("control", "· de ella, los textos de control"),
         ("KWDLC test", "KWDLC (frases de web)"), ("Wikipedia test", "Wikipedia (frases)"), ("todo", "**Todo**"))


def _acierto(casos, sistema):
    c = comp.cuentas(casos)
    n = c.get("n", 0)
    return f"{100 * c.get('a' if sistema == 'mecab' else 'b', 0) / n:.1f} %" if n else "—"


def f1_macro(casos, sistema) -> float | None:
    """F1 macro en las palabras con candidatas: media del F1 de cada (palabra, lectura) de la referencia, de modo que
    una lectura rara pesa lo mismo que una frecuente. Con dos lecturas válidas, la elegida cuenta como la de referencia
    si es una de ellas."""
    tp, fp, fn = Counter(), Counter(), Counter()
    for x in casos:
        if not x.candidata:
            continue
        sale, bien = (x.a, x.ba) if sistema == "mecab" else (x.b, x.bb)
        if bien:
            tp[(x.palabra, sale)] += 1
        else:
            fn[(x.palabra, x.esperadas[0])] += 1
            fp[(x.palabra, sale)] += 1
    clases = set(tp) | set(fn)
    if not clases:
        return None
    return sum(2 * tp[c] / (2 * tp[c] + fp[c] + fn[c]) for c in clases) / len(clases)


def _f1(casos, sistema):
    v = f1_macro(casos, sistema)
    return "—" if v is None else f"{v:.3f}"


def _mejora(casos):
    c = comp.cuentas(casos)
    neta = c.get("gana", 0) - c.get("pierde", 0)
    marca = " ✔" if neta > 0 and c["p"] < 0.05 else ""
    return f"{neta:+d} (p {comp._p(c['p'])}){marca}"


def criterio(capas, fallos, bytes_, ms):
    """{punto: (cumple, texto)} del criterio 5 leído por capa, con las dos lecturas del control."""
    out = {}
    for k in ("capa 3", "capa 4"):
        c = comp.cuentas(capas[k])
        out[k] = (c.get("gana", 0) > c.get("pierde", 0) and c["p"] < 0.05,
                  f"{c.get('gana', 0)}/{c.get('pierde', 0)}")
    c = comp.cuentas(capas["control"])
    out["control estricto"] = (not fallos, f"{len(fallos)} nuevos")
    out["control no empeora"] = (not (c.get("pierde", 0) > c.get("gana", 0) and c["p"] < 0.05),
                                 f"{c.get('gana', 0)}/{c.get('pierde', 0)}")
    out["tamaño"] = (bytes_ is None or bytes_ <= 1_000_000, "—" if bytes_ is None else f"{bytes_ / 1024:.0f} KB")
    out["tiempo"] = (ms is None or ms <= 1.0, "—" if ms is None else f"{ms:.3f} ms")
    return out


def informe_corto(medidas, extra, segundos) -> str:
    nuevos = [s for s in cm.TIPOS if s in medidas]
    crit = {s: criterio(medidas[s][0], medidas[s][2], extra[s]["bytes"], extra[s]["ms"]) for s in ["actual"] + nuevos}
    # el tamaño no bloquea: la comparación usa un tope de 3 MB y el formato compacto se hace al integrar
    entra = {s: all(v[0] for k, v in crit[s].items() if k not in ("control no empeora", "tamaño")) for s in crit}
    entra2 = {s: all(v[0] for k, v in crit[s].items() if k not in ("control estricto", "tamaño")) for s in crit}
    mejor = max(nuevos, key=lambda s: comp.cuentas(medidas[s][0]["todo"]).get("b", 0))
    cm_ = comp.cuentas(medidas[mejor][0]["capa 4"])
    L = ["# ¿Qué modelo de lecturas es mejor? (6i, tarea 8)", "",
         f"{date.today().isoformat()} · `tests/test_rf11_modelo_candidatas.py` ({segundos / 60:.0f} min) · el detalle "
         f"está en `{DETALLE.name}`.", "",
         "## En pocas palabras", "",
         f"- **El mejor es {SISTEMAS[mejor]}.** En los textos enteros (capa 4) pasa de "
         f"{_acierto(medidas[mejor][0]['capa 4'], 'mecab')} (MeCab solo) a {_acierto(medidas[mejor][0]['capa 4'], 'b')}: "
         f"arregla {cm_.get('gana', 0)} palabras y estropea {cm_.get('pierde', 0)}.",
         "- **Con la regla actual** (cero fallos nuevos en el control) entra en la app: "
         + (", ".join(SISTEMAS[s] for s in nuevos if entra[s]) or "**ninguno**") + ".",
         "- **Con la opción 2** (el control no empeora de forma significativa) entraría: "
         + (", ".join(SISTEMAS[s] for s in nuevos if entra2[s]) or "ninguno") + ".", "",
         "## Cómo se mide", "",
         "- Cada sistema pone el furigana como la app (Añadir furigana) y se compara con la lectura correcta.",
         "- **Capa 3:** 706 frases sueltas escritas para palabras con varias lecturas; se mira la palabra difícil.",
         "- **Capa 4:** textos enteros (4 páginas web pegadas, una noticia y los textos de control); se mira cada "
         "palabra con kanji. Es la que más se parece al uso real.",
         "- **KWDLC y Wikipedia:** ~2.700 frases de web y enciclopedia que ningún modelo vio al entrenar.",
         "- **+N (p):** palabras arregladas menos estropeadas frente a MeCab solo. Si p < 0,05 (✔), la mejora no es "
         "casualidad.", "",
         "## Los candidatos", "",
         "| Nombre | Qué hace |", "|---|---|",
         "| MeCab solo | El analizador de la app, sin modelo: la línea base |",
         "| RL por palabra (actual) | Lo que hay hoy: una regresión logística para cada una de 8 palabras fijas |",
         "| RL de candidatas | Una sola regresión logística para todas las palabras ambiguas: puntúa cada lectura posible "
         "con el contexto y los datos de MeCab de las palabras vecinas |",
         "| SVM lineal | Lo mismo con una máquina de vectores de soporte (como KyTea, de la Universidad de Kioto) |",
         "| Naive Bayes | Lo mismo con probabilidades simples: lo frecuente que es cada lectura y su contexto (no sabe "
         "qué dice MeCab) |", "",
         "## Aciertos", "",
         "| Capa | Palabras | " + " | ".join(CORTO[s] for s in ["mecab", "actual"] + nuevos) + " |",
         "|---|---|" + "---|" * (2 + len(nuevos))]
    base = medidas["actual"][0]
    for k, nombre in FILAS:
        if k in base:
            L.append(f"| {nombre} | {_n(len(base[k]))} | {_acierto(base[k], 'mecab')} | " + " | ".join(
                _acierto(medidas[s][0][k], "b") for s in ["actual"] + nuevos) + " |")
    L += ["", "## Mejora frente a MeCab solo", "",
          "| Capa | " + " | ".join(CORTO[s] for s in ["actual"] + nuevos) + " |", "|---|" + "---|" * (1 + len(nuevos))]
    for k, nombre in FILAS:
        if k in base:
            L.append(f"| {nombre} | " + " | ".join(_mejora(medidas[s][0][k]) for s in ["actual"] + nuevos) + " |")
    L += ["", "## F1 macro (palabras con candidatas)", "",
          "Media del acierto de cada lectura de cada palabra (de 0 a 1): una lectura rara (一日 = ついたち) pesa lo mismo "
          "que una frecuente (一日 = いちにち). Si un modelo sube el % de aciertos pero baja el F1 macro, está ganando con "
          "las lecturas frecuentes a costa de las raras.", "",
          "| Capa | " + " | ".join(CORTO[s] for s in ["mecab", "actual"] + nuevos) + " |",
          "|---|" + "---|" * (2 + len(nuevos))]
    for k, nombre in FILAS:
        if k in base:
            L.append(f"| {nombre} | {_f1(base[k], 'mecab')} | " + " | ".join(
                _f1(medidas[s][0][k], "b") for s in ["actual"] + nuevos) + " |")
    L += ["", "## ¿Puede entrar en la app? (RF-11, criterio 5)", "",
          "Hace falta: mejora con p < 0,05 en la capa 3 y en la capa 4, cero fallos nuevos en el control y ≤ 1 ms por "
          "palabra. La columna «opción 2» cambia lo del control por «no empeora de forma significativa». **El tamaño es "
          "informativo:** esta comparación deja hasta 3 MB y el formato compacto (≤ 1 MB, RF-11) se hace al integrar.", "",
          "| Modelo | Capa 3 (gana/pierde) | Capa 4 (gana/pierde) | Control: fallos nuevos | Control: gana/pierde | "
          "Tamaño | Tiempo | Entra | Entra con la opción 2 |", "|---|---|---|---|---|---|---|---|---|"]
    for s in ["actual"] + nuevos:
        c = crit[s]
        f = lambda k: f"{'✔' if c[k][0] else '✘'} {c[k][1]}"  # noqa: E731
        L.append(f"| {CORTO[s]} | {f('capa 3')} | {f('capa 4')} | {f('control estricto')} | "
                 f"{f('control no empeora')} | {f('tamaño')} | {f('tiempo')} | {'**sí**' if entra[s] else 'no'} | "
                 f"{'**sí**' if entra2[s] else 'no'} |")
    L += ["", "La RL por palabra es la que ya está en la app: sus fallos del control son los conocidos (0 nuevos).", "",
          f"## {SISTEMAS[mejor]}: ejemplos", ""]
    dif = [x for k in ("capa 3", "capa 4") for x in medidas[mejor][0][k] if x.a != x.b]
    for efecto, titulo in (("gana", "Arregla"), ("pierde", "Estropea")):
        casos = [x for x in dif if x.efecto == efecto]
        L.append(f"**{titulo} ({len(casos)} en las capas 3 y 4), por ejemplo:** " + " · ".join(
            f"{x.palabra} {x.a}→{x.b} ({x.contexto(6)})" for x in casos[:10]))
        L.append("")
    if medidas[mejor][2]:
        L.append("**Fallos nuevos del control:** " + " · ".join(
            f"{x.palabra}: sale {x.a}, es {'|'.join(x.esperadas)} ({x.contexto(6)})" for x in medidas[mejor][2]))
    return "\n".join(L) + "\n"


def informe_detalle(medidas, rejillas, extra) -> str:
    L = ["# Tarea 8: detalle (rejillas y casos)", ""]
    for s, md in rejillas.items():
        L += [f"# {SISTEMAS[s]}", "", md, "",
              f"Tiempo: {extra[s]['ms']:.3f} ms por decisión ({extra[s]['decisiones']} decisiones, {extra[s]['cambios']} "
              "lecturas cambiadas).", ""]
    for s in ["actual"] + [t for t in cm.TIPOS if t in medidas]:
        capas, no_comp, fallos = medidas[s]
        L += [f"# Casos en que {SISTEMAS[s]} no coincide con MeCab solo", ""]
        L += [f"**Fallos nuevos del control ({len(fallos)}):** " + " · ".join(
            f"{x.palabra}: {x.a} ({x.contexto(8)})" for x in fallos), ""]
        for k in ("capa 3", "web1", "web2", "web3", "web4", "noticia", "control", "KWDLC test", "Wikipedia test"):
            if k not in capas:
                continue
            dif = [x for x in capas[k] if x.a != x.b]
            corpus = k in comp.CORPUS_TEST.values()
            L += [f"## {k} ({len(dif)}{'; los 50 primeros' if corpus and len(dif) > 50 else ''})", ""]
            L += [comp._linea(x) for x in (dif[:comp.MAX_LISTA] if corpus else dif)]
            if corpus:
                por = defaultdict(Counter)
                for x in dif:
                    por[x.palabra][x.efecto] += 1
                L += ["", "**Por palabra:** " + " · ".join(
                    f"{p} {sum(c.values())} (" + ", ".join(f"{e} {n}" for e, n in c.most_common()) + ")"
                    for p, c in sorted(por.items(), key=lambda y: -sum(y[1].values())))]
            L.append("")
    return "\n".join(L) + "\n"


def rejilla_md(r, export) -> str:
    L = ["| Corpus | Mínimo | Trozos | KB | Poda | Umbral | Gana | Pierde | Neta | Aozora dev: gana / pierde |",
         "|---|" + "---|" * 9]
    for f in r["tabla"]:
        if f.get("poda") is None:
            L.append(f"| {f['variante']} | {f['minimo']} | {_n(f['trozos'])} | {f['bytes'] / 1024:.0f} | no cabe | — "
                     "| — | — | — | — |")
            continue
        b, a = f["por umbral"][f["umbral"]], f["aozora"][f["umbral"]]
        L.append(f"| {f['variante']} | {f['minimo']} | {_n(f['trozos'])} | {f['bytes'] / 1024:.0f} | {f['poda']} | "
                 f"{f['umbral']} | {_n(b['gana'])} | {_n(b['pierde'])} | **{b['neta']}** | {a['gana']} / {a['pierde']} |")
    e = r["elegido"]
    L += ["", f"**Elegido en `dev`:** {e['variante']}, mínimo {e['minimo']}, umbral {e['umbral']}. **Modelo final** "
          f"(`train` + `dev`): {export['bytes'] / 1024:.0f} KB, poda {export['poda']}, {_n(export['trozos'])} trozos, "
          f"{_n(export['rasgos'])} rasgos, {export['segundos']:.0f} s.", "",
          "Etiquetas descartadas: " + (" · ".join(f"{k}: {_n(v)}" for k, v in cm.DESCARTES.items()) or "ninguna") + ".",
          "", "**Los trozos que más ganan y pierden en `dev`:** " + " · ".join(
              f"{t} +{c['gana']}/−{c['pierde']}" for t, c in sorted(
                  r["por trozo"].items(), key=lambda x: -(x[1]["gana"] + x[1]["pierde"]))[:30])]
    return "\n".join(L)


# ---------------------------------------------------------------- el test


_FALTA = [r for r in (cm.CARACTERISTICAS, cand.EJEMPLOS, cand.LEXICO, banco.PARTICION) if not r.exists()]


@pytest.mark.skipif(bool(_FALTA), reason=f"faltan {', '.join(r.name for r in _FALTA)}")
def test_rf11_modelo_candidatas(monkeypatch):
    """RF-11, criterio 5: los tres modelos de candidatas frente a MeCab solo y al actual. Escribe los dos informes."""
    pytest.importorskip("fugashi")
    from furiedit import readings

    monkeypatch.setattr(readings, "personal", {})
    t0 = time.time()
    log = lambda s: print(s, flush=True)  # noqa: E731

    rejillas = {}
    if os.environ.get("FURIEDIT_REUSAR_MODELO") == "1":  # cada modelo ya entrenado se reutiliza; se entrena el resto
        rejillas = {s: _rejilla(s).read_text(encoding="utf-8") for s in cm.TIPOS
                    if cm.ruta_modelo(s).exists() and _rejilla(s).exists()}
        log(f"1/3 se reutilizan: {', '.join(rejillas) or 'ninguno'}")
    faltan = [s for s in cm.TIPOS if s not in rejillas]
    if faltan:
        pytest.importorskip("sklearn")
        log(f"1/3 entrenamiento de {', '.join(faltan)}: leyendo las características y contando el léxico…")
        filas = cm.leer_filas()
        cuentas = cm.contar(filas)
        log(f"   {len(filas)} filas ({time.time() - t0:.0f} s)")
        for s in faltan:
            log(f"   {cm.TIPOS[s]}: rejilla en dev…")
            r = cm.rejilla(filas, cuentas, log, s)
            export = cm.exportar(filas, cuentas, r["elegido"], log=log, tipo=s)
            rejillas[s] = rejilla_md(r, export)
            _rejilla(s).write_text(rejillas[s], encoding="utf-8")
        del filas, cuentas

    log("2/3 comparación…")
    amb = comp._amb(cand.cargar_lexico(cand.LEXICO))
    paginas, problemas, _ = comp.comprobar_paginas()
    noticia = cand.leer_textos(comp.NOTICIA) if comp.NOTICIA.exists() else {}
    textos_control = control.textos()
    medidas = {"actual": medir(amb, paginas, noticia, textos_control)}
    extra = {"actual": {"bytes": None, "ms": None}}
    original = readings._con_modelo
    for s in cm.TIPOS:
        estad = Counter()
        monkeypatch.setattr(readings, "_con_modelo", con_candidatas(cm.Modelo.cargar(cm.ruta_modelo(s)), estad))
        medidas[s] = medir(amb, paginas, noticia, textos_control)
        extra[s] = {"bytes": cm.ruta_modelo(s).stat().st_size, "decisiones": estad["decisiones"],
                    "cambios": estad["cambios"], "ms": 1000 * estad["segundos"] / max(estad["decisiones"], 1)}
        log(f"   {cm.TIPOS[s]}: medido ({time.time() - t0:.0f} s)")
    monkeypatch.setattr(readings, "_con_modelo", original)

    log("3/3 informes…")
    INFORME.write_text(informe_corto(medidas, extra, time.time() - t0), encoding="utf-8")
    DETALLE.write_text(informe_detalle(medidas, rejillas, extra), encoding="utf-8")
    log(f"   escritos {INFORME.name} y {DETALLE.name} ({time.time() - t0:.0f} s)")
    assert not problemas, problemas[:3]
