"""Benchmark of MeCab alone against MeCab + model for Add furigana."""
import bisect
import gzip
import math
import os
import random
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import zip_longest
from pathlib import Path

import benchmark_common as common
import pytest

from furiganar.html_utils import HtmlElement, is_element, parse_document, tag_name
from ml import benchmark, knp
from ml import candidates as cand

ROOT = Path(__file__).resolve().parent.parent

reading_at = common.reading_at

DATA = common.DATA
REPORT_PATH = benchmark.BANCO / "informe_comparacion.md"
FEATURES_PATH = cand.DATA / "caracteristicas_mecab.tsv.gz"
NOTICIA = DATA / "texto_auditoria_noticia.md"
PARRAFOS_WEB = {1: 13, 2: 21, 3: 14, 4: 28}
TOPE_AOZORA = 50
MAX_LIST = 50
CORPUS_TEST = {"kwdlc": "KWDLC test", "wikipedia": "Wikipedia test"}
CUATRO = ("web1", "web2", "web3", "web4", "noticia", "control")
EXPECTED_REFERENCE = {
    "capa 3": (706, 72.9, 77.8, 34, (49, 15), 0.745),
    "capa 4": (3047, 96.5, 97.0, 18, (22, 4), 0.937),
    "páginas y noticia": (1979, 97.8, 98.1, 7, (7, 0), 0.964),
    "control": (1068, 94.0, 95.0, 11, (15, 4), 0.931),
    "KWDLC test": (12966, 96.5, 97.2, 91, None, 0.935),
    "Wikipedia test": (4341, 97.0, 98.0, 41, None, 0.950),
    "todo": (21060, 95.8, 96.7, 184, None, 0.926),
}
COLUMNAS = ("corpus", "origen", "parte", "pliegue", "frase", "inicio", "fin", "trozo", "lectura", "lectura_mecab",
            "palabra", "base", "pos1", "pos2", "ant_pos1", "ant_pos2", "sig_pos1", "sig_pos2", "ant_particula",
            "numero_delante", "sigue_suru")
_DIGITS = re.compile(r"[0-9０-９]+")


@dataclass
class Case:
    """A word (or group of words) measured with both systems: a = MeCab alone, b = MeCab + model."""
    source: str
    text: str
    start: int
    end: int
    expected: list
    a: str
    b: str
    ba: bool
    bb: bool
    candidate: bool

    @property
    def word(self) -> str:
        return self.text[self.start:self.end]

    def context(self, margin: int = 12) -> str:
        t, i, f = self.text, self.start, self.end
        return f"{t[max(0, i - margin):i]}【{t[i:f]}】{t[f:f + margin]}".replace("|", "｜").strip()

    @property
    def effect(self) -> str:
        if self.bb and not self.ba:
            return "gana"
        if self.ba and not self.bb:
            return "pierde"
        return "las dos bien" if self.ba else "las dos mal"


def mcnemar(wins: int, losses: int) -> float:
    """Exact McNemar p (two-tailed binomial with p = 1/2) over the cases where only one system is right."""
    n = wins + losses
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2 ** n)


def counts(cases) -> dict:
    c = Counter()
    for x in cases:
        c["n"] += 1
        c["a"] += x.ba
        c["b"] += x.bb
        c[x.effect] += 1
        c["cambia"] += x.a != x.b
    c = dict(c)
    c["p"] = mcnemar(c.get("gana", 0), c.get("pierde", 0))
    return c


def f1_macro(cases, system: str = "b") -> float | None:
    """Macro F1 over the words with candidates."""
    tp, fp, fn = Counter(), Counter(), Counter()
    for x in cases:
        if not x.candidate:
            continue
        out, ok = (x.a, x.ba) if system == "a" else (x.b, x.bb)
        if ok:
            tp[(x.word, out)] += 1
        else:
            fn[(x.word, x.expected[0])] += 1
            fp[(x.word, out)] += 1
    classes = set(tp) | set(fn)
    if not classes:
        return None
    return sum(2 * tp[c] / (2 * tp[c] + fp[c] + fn[c]) for c in classes) / len(classes)


def _segments(text: str):
    """(MeCab alone, MeCab + model): segments of a paragraph through Add furigana."""
    return common.app_segments(text, False), common.app_segments(text, True)


def _ambiguous(lexicon) -> set:
    return cand.ambiguous(lexicon, benchmark.MINIMUM)


def pairs(text, words, sa, sb):
    """[(start, end, expected, MeCab alone, MeCab + model)] with the same units for both systems."""
    da = {(i, f): (e, o) for i, f, e, o in common.compare(text, words, sa)}
    db = {(i, f): (e, o) for i, f, e, o in common.compare(text, words, sb)}
    spans = set(da) | set(db)
    spans = {s for s in spans if not any(t != s and t[0] <= s[0] and s[1] <= t[1] for t in spans)}
    out = []
    for i, f in sorted(spans):
        e = (da.get((i, f)) or db.get((i, f)))[0]
        oa = da[(i, f)][1] if (i, f) in da else reading_at(text, i, f, lambda _: sa)
        ob = db[(i, f)][1] if (i, f) in db else reading_at(text, i, f, lambda _: sb)
        out.append((i, f, e, oa, ob))
    return out


def editor_paragraphs(path: Path):
    """Each non-empty text piece of <div id="editor">: it is cut at every <div>, </div> and <br>."""
    paragraphs, others, current = [], Counter(), []

    def close():
        text = "".join(current).strip()
        if text:
            paragraphs.append(text)
        current.clear()

    def walk(el: HtmlElement, in_rt: bool) -> None:
        if not is_element(el):
            return
        tag = tag_name(el)
        if tag in ("div", "br"):
            close()
        elif tag not in ("ruby", "rt", "rp"):
            others[tag] += 1
        in_rt = in_rt or tag == "rt"
        if el.text and not in_rt:
            current.append(el.text)
        for child in el:
            walk(child, in_rt)
            if child.tail and not in_rt:
                current.append(child.tail)
        if tag == "div":
            close()

    editor = parse_document(path.read_text(encoding="utf-8")).get_element_by_id("editor", None)
    if editor is None:
        return paragraphs, others
    if editor.text:
        current.append(editor.text)
    for child in editor:
        walk(child, False)
        if child.tail:
            current.append(child.tail)
    close()
    return paragraphs, others


def annotation_errors(name: str, texts: dict) -> list[str]:
    """The checks of test_texts_de_control_bien_anotados, as a list of problems."""
    out = []
    for key, ps in texts.items():
        for p in ps:
            if re.search("[｜《》]", p.text):
                out.append(f"{name} · {key}: anotación mal cerrada en «{p.text[:40]}…»")
            covered = set()
            for w in p.words:
                base = p.text[w.start:w.end]
                if not (w.end > w.start and common.ES_KANJI.search(base)):
                    out.append(f"{name} · {key}: anotación sin kanji «{base}»")
                if not all(common.READING.fullmatch(x) for x in w.readings):
                    out.append(f"{name} · {key}: lectura no válida {w.readings} en «{base}»")
                covered.update(range(w.start, w.end))
            missing = [ch for i, ch in enumerate(p.text) if common.ES_KANJI.match(ch) and i not in covered]
            if missing:
                out.append(f"{name} · {key}: kanji sin lectura {missing} en «{p.text[:40]}…»")
    return out


def check_pages():
    """({n: (annotated paragraphs, inner tags)}, problems, warnings)."""
    pages, problems, warnings = {}, [], []
    for n, expected_count in PARRAFOS_WEB.items():
        md, html = DATA / f"pegado_web_{n}_anotado.md", DATA / f"pegado_web_{n}.html"
        if not (md.exists() and html.exists()):
            problems.append(f"web{n}: falta {md.name if not md.exists() else html.name}")
            continue
        texts = cand.read_texts(md)
        problems += annotation_errors(md.name, texts)
        ps = [p for v in texts.values() for p in v]
        html_paragraphs, others = editor_paragraphs(html)
        if len(ps) != expected_count or len(html_paragraphs) != expected_count:
            problems.append(f"web{n}: {len(ps)} párrafos anotados y {len(html_paragraphs)} en el HTML (se esperaban "
                            f"{expected_count})")
        for k, (p, h) in enumerate(zip_longest(ps, html_paragraphs), 1):
            a = p.text if p else ""
            h = h or ""
            if a == h:
                continue
            if a.strip() == h.strip():
                warnings.append(f"web{n}, párrafo {k}: solo cambian los espacios de los bordes")
                continue
            d = next((i for i, (x, y) in enumerate(zip(a, h)) if x != y), min(len(a), len(h)))
            problems.append(f"web{n}, párrafo {k}: distinto en la posición {d}: anotado «…{a[max(0, d - 10):d + 15]}…»"
                            f" / HTML «…{h[max(0, d - 10):d + 15]}…»")
        pages[n] = (ps, others)
    return pages, problems, warnings


def _layer3_ok(text, i, f, expected, out) -> bool:
    """OK when it matches; with digits in front without furigana (10分: the digits carry no reading), it is enough that the counter's reading ends a valid reading (じゅっぷん ← 10 + ぷん)."""
    if out in expected:
        return True
    m = _DIGITS.match(text[i:f])
    if m and out.startswith(m.group()) and len(out) > len(m.group()):
        rest = out[len(m.group()):]
        return any(e.endswith(rest) and len(e) > len(rest) for e in expected)
    return False


def measure_layer3(ambiguous):
    rows, errors = common.read_external()
    cases, not_comparable = [], []
    for row in rows:
        text, i, f = row["frase"], row["inicio"], row["fin"]
        sa, sb = _segments(text)
        e = row["lecturas"].split("|")
        oa, ob = reading_at(text, i, f, lambda _: sa), reading_at(text, i, f, lambda _: sb)
        case = Case("capa 3", text, i, f, e, oa, ob, _layer3_ok(text, i, f, e, oa), _layer3_ok(text, i, f, e, ob),
                    row["palabra"] in ambiguous)
        (not_comparable if oa.startswith("?") or ob.startswith("?") else cases).append(case)
    return cases, not_comparable, errors


def measure_texts(source: str, paragraphs, ambiguous, defects=None, key=None, failures=None):
    """Cases from some annotated paragraphs. With defects, the ones not in the list go to failures (per system)."""
    cases, occurrences = [], [Counter(), Counter()]
    for p in paragraphs:
        sa, sb = _segments(p.text)
        for i, f, e, oa, ob in pairs(p.text, p.words, sa, sb):
            cases.append(Case(source, p.text, i, f, e, oa, ob, oa in e, ob in e, cand.canonico(p.text[i:f]) in ambiguous))
        if defects is not None:
            for k, segs in enumerate((sa, sb)):
                for i, f, e, o in common.compare(p.text, p.words, segs):
                    word = p.text[i:f]
                    occurrences[k][word] += 1
                    if o not in e and (key, word, occurrences[k][word]) not in defects:
                        failures[k].append(Case(f"{key} #{occurrences[k][word]}", p.text, i, f, e, o, o,
                                                False, False, False))
    return cases


def measure_corpus(corpus: str, ambiguous):
    """Cases from the test part of a KNP corpus (per-chunk comparison; "?" = not comparable)."""
    cases, not_comparable, sentences = [], [], 0
    for part, doc, sid, sentence, ts, _ in knp.read(corpus, splits=("test",)):
        if not ts:
            continue
        sentences += 1
        words = [common.Word(i, j, list(dict.fromkeys(cand.normalize(x) or x for x in r.split("/"))))
                 for i, j, t, r, num in ts]
        sa, sb = _segments(sentence)
        for i, f, e, oa, ob in pairs(sentence, words, sa, sb):
            case = Case(CORPUS_TEST[corpus], sentence, i, f, e, oa, ob, oa in e, ob in e,
                        cand.canonico(sentence[i:f]) in ambiguous)
            (not_comparable if oa.startswith("?") or ob.startswith("?") else cases).append(case)
    return cases, not_comparable, sentences


def _feature_rows(lexicon):
    """(rows, summary): (corpus, origin, part, fold, sentence, start, end, chunk, reading) of train and dev."""
    partition = {(c, u): (p, pl) for c, u, _, p, pl in benchmark.load_partition()}
    aozora_leaks = {f for c, _, f in benchmark.load_leaks() if c == "aozora"}
    summary = Counter()
    rows, reserves, seen = [], defaultdict(list), Counter()
    rng = random.Random(benchmark.SEED)
    for r in cand.read_examples():
        c = r["corpus"]
        part, fold = partition.get((c, r["origen"]), ("", ""))
        if part not in ("train", "dev") or (c == "aozora" and r["frase"] in aozora_leaks):
            continue
        row = (c, r["origen"], part, fold, r["frase"], r["inicio"], r["fin"], r["trozo"], r["lectura"])
        if c != "aozora":
            rows.append(row)
            continue
        key = (part, r["trozo"], r["lectura"])
        seen[key] += 1
        if len(reserves[key]) < TOPE_AOZORA:
            reserves[key].append(row)
        else:
            k = rng.randrange(seen[key])
            if k < TOPE_AOZORA:
                reserves[key][k] = row
    summary["aozora: ejemplos de train y dev"] = sum(seen.values())
    for key in sorted(reserves):
        rows += reserves[key]
    extra, from_knp = defaultdict(set), []
    for corpus, path in knp.ZIPS.items():
        if not path.exists():
            continue
        for _, doc, _, sentence, ts, _ in knp.read(corpus, path, splits=("train", "dev")):
            part, fold = partition.get((corpus, doc), ("", ""))
            if part not in ("train", "dev"):
                continue
            for i, j, t, r, num in ts:
                if "/" in r:
                    continue
                reading = cand.normalize(r) or r
                if num:
                    matches = [x for x in lexicon.get(num + t, {}) if x.endswith(reading) and len(x) > len(reading)]
                    k = i
                    while k > 0 and sentence[k - 1] in knp._NUMERIC:
                        k -= 1
                    if len(matches) == 1 and k < i:
                        t, reading, i = num + t, matches[0], k
                extra[t].add(reading)
                from_knp.append((corpus, doc, part, fold, sentence, i, j, t, reading))
    rows += [x for x in from_knp if len(set(lexicon.get(x[7], {})) | extra[x[7]]) >= 2]
    return rows, summary


def _token_at(starts, ends, pos):
    k = bisect.bisect_right(starts, pos) - 1
    return k if k >= 0 and pos < ends[k] else None


def write_features(lexicon, path: Path = FEATURES_PATH) -> dict:
    """Write the MeCab features of train and dev (a compressed TSV) and return their summary."""
    from furiganar import readings

    t0 = time.time()
    rows, summary = _feature_rows(lexicon)
    print(f"   características: {len(rows)} filas que analizar ({time.time() - t0:.0f} s)", flush=True)
    per_sentence = defaultdict(list)
    for x in rows:
        per_sentence[x[4]].append(x)
    original, cache = readings.tokens, {}
    readings.tokens = lambda t: cache[t] if t in cache else original(t)
    per_corpus, mecab_equal, chunks = Counter(), Counter(), set()
    try:
        with gzip.open(path, "wt", encoding="utf-8", newline="\n") as out:
            out.write("\t".join(COLUMNAS) + "\n")
            for n, (sentence, group) in enumerate(per_sentence.items(), 1):
                cache.clear()
                tokens = cache[sentence] = original(sentence)
                segs = readings.add_furigana(sentence, use_model=False)
                starts = [tk.start for tk in tokens]
                ends = [tk.start + len(tk.text) for tk in tokens]
                for corpus, origin, part, fold, _, i, j, t, reading in group:
                    k0, k1 = _token_at(starts, ends, i), _token_at(starts, ends, j - 1)
                    token = tokens[k0] if k0 is not None else None
                    prev = tokens[k0 - 1] if k0 else None
                    nxt = tokens[k1 + 1] if k1 is not None and k1 + 1 < len(tokens) else None
                    kp = _token_at(starts, ends, i - 1) if i > 0 else None
                    number = i > 0 and (sentence[i - 1] in "0123456789０１２３４５６７８９"
                                        or (kp is not None and kp != k0 and tokens[kp].pos2 == "数詞"))
                    mecab = reading_at(sentence, i, j, lambda _: segs)
                    values = (corpus, origin, part, fold, sentence.replace("\t", " "), i, j, t, reading, mecab,
                              token.text if token else "", token.base if token else "", token.type if token else "",
                              token.pos2 if token else "", prev.type if prev else "BOS", prev.pos2 if prev else "",
                              nxt.type if nxt else "EOS", nxt.pos2 if nxt else "",
                              int(bool(prev) and prev.type == "助詞"), int(number),
                              int(bool(nxt) and nxt.base in ("する", "為る")))
                    out.write("\t".join(map(str, values)) + "\n")
                    per_corpus[(corpus, part)] += 1
                    mecab_equal[(corpus, part)] += mecab == reading
                    chunks.add(t)
                if n % 50000 == 0:
                    print(f"   {n} de {len(per_sentence)} frases ({time.time() - t0:.0f} s)", flush=True)
    finally:
        readings.tokens = original
    return {"filas": dict(per_corpus), "mecab igual": dict(mecab_equal), "trozos": len(chunks),
            "frases": len(per_sentence), "bytes": path.stat().st_size, "segundos": time.time() - t0, **summary}


def _pct(a, n):
    return f"{a} ({a / n:.1%})" if n else "—"


def _p(p):
    return f"{p:.3g}" if p >= 0.001 else f"{p:.1e}"


def _row(name, cases, not_comparable=()):
    c, k = counts(cases), counts([x for x in cases if x.candidate])
    n, nk = c.get("n", 0), k.get("n", 0)
    return (f"| {name} | {n} | {len(not_comparable)} | {_pct(c.get('a', 0), n)} | {_pct(c.get('b', 0), n)} | "
            f"{c.get('gana', 0)} | {c.get('pierde', 0)} | {c.get('las dos bien', 0)} | {c.get('las dos mal', 0)} | "
            f"{_p(c['p'])} | {nk} | {_pct(k.get('a', 0), nk)} | {_pct(k.get('b', 0), nk)} | {k.get('gana', 0)} | "
            f"{k.get('pierde', 0)} | {_p(k['p'])} |")


def _line(x: Case) -> str:
    return (f"- {x.effect}: **{x.word}** esperada {'|'.join(x.expected)} · MeCab {x.a} · modelo {x.b}"
            f"{' · con candidatas' if x.candidate else ''} — {x.context()}")


def grouped(layers) -> dict:
    """The layers with the same names as the reference figures (`EXPECTED_REFERENCE`)."""
    out = {"capa 3": layers.get("capa 3", []), "capa 4": [x for k in CUATRO for x in layers.get(k, [])],
           "páginas y noticia": [x for k in CUATRO[:5] for x in layers.get(k, [])], "control": layers.get("control", [])}
    for k in CORPUS_TEST.values():
        if k in layers:
            out[k] = layers[k]
    out["todo"] = out["capa 3"] + out["capa 4"] + [x for k in CORPUS_TEST.values() for x in layers.get(k, [])]
    return out


def _f1(v):
    return "—" if v is None else f"{v:.3f}"


def report_section(layers, failures) -> list[str]:
    """Per layer, the macro F1 and the figures against the reference measurements."""
    agr = grouped(layers)
    L = ["## Por capa", "",
         "Hace falta: en la capa 3 y en la capa 4 entera, gana > pierde con p < 0,05; y 0 fallos nuevos en el control.",
         "", "| Punto | Gana / pierde | p | Cumple |", "|---|---|---|---|"]
    for k in ("capa 3", "capa 4"):
        c = counts(agr[k])
        ok = c.get("gana", 0) > c.get("pierde", 0) and c["p"] < 0.05
        L.append(f"| {k} | {c.get('gana', 0)} / {c.get('pierde', 0)} | {_p(c['p'])} | {'✔' if ok else '✘'} |")
    L += [f"| control: fallos nuevos | {len(failures[1])} | — | {'✔' if not failures[1] else '✘'} |", ""]
    L += ["## F1 macro (palabras con candidatas)", "",
          "Media del acierto de cada lectura de cada palabra (de 0 a 1): una lectura rara (一日 = ついたち) pesa lo mismo "
          "que una frecuente (一日 = いちにち). Si el % de aciertos sube pero el F1 macro baja, el modelo gana con las "
          "lecturas frecuentes a costa de las raras.", "",
          "| Capa | MeCab solo | MeCab + modelo |", "|---|---|---|"]
    for k, v in agr.items():
        L.append(f"| {k} | {_f1(f1_macro(v, 'a'))} | {_f1(f1_macro(v, 'b'))} |")
    L += ["", "## Frente a la comparación de referencia (SVM lineal de candidatas)", "",
          "Cada celda: **referencia / ahora**. La app tiene que dar lo mismo que midió la comparación; "
          "«igual» = mismas palabras, misma mejora neta (y mismos gana / pierde donde se conocen) y el mismo % con un "
          "decimal. Si algo no es igual, la lista de casos de abajo dice cuáles cambian.", "",
          "| Capa | Palabras | MeCab solo | MeCab + modelo | Gana − pierde | Gana / pierde | F1 macro | ¿Igual? |",
          "|---|---|---|---|---|---|---|---|"]
    for k, (n, pa, pb, net_diff, wins_losses, f1) in EXPECTED_REFERENCE.items():
        if k not in agr:
            L.append(f"| {k} | {n} / — | | | | | | no está |")
            continue
        c = counts(agr[k])
        m = c.get("n", 0)
        ya = round(100 * c.get("a", 0) / m, 1) if m else None
        yb = round(100 * c.get("b", 0) / m, 1) if m else None
        ynet, ygp = c.get("gana", 0) - c.get("pierde", 0), (c.get("gana", 0), c.get("pierde", 0))
        yf1 = f1_macro(agr[k], "b")
        equal = m == n and ynet == net_diff and (wins_losses is None or ygp == wins_losses) and ya == pa and yb == pb
        L.append(f"| {k} | {n} / {m} | {pa} / {ya} | {pb} / {yb} | {net_diff:+d} / {ynet:+d} | "
                 f"{'—' if wins_losses is None else f'{wins_losses[0]}/{wins_losses[1]}'} / {ygp[0]}/{ygp[1]} | "
                 f"{f1:.3f} / {_f1(yf1)} | "
                 f"{'sí' if equal else '**no**'} |")
    return L + [""]


def report(layers, not_comparable, problems, warnings, others, failures, extra, features=None) -> str:
    L = ["# Banco de pruebas: MeCab solo frente a MeCab + modelo", "",
         f"Generado por `tests/test_mecab_vs_model.py` el {date.today().isoformat()} ({extra['segundos']:.0f} s "
         "hasta el informe). No se versiona (lleva frases de los corpus y de la prensa). **MeCab solo** = "
         "`add_furigana(use_model=False)`; **MeCab + modelo** = la app: SVM lineal de candidatas (umbral "
         f"{extra['umbral']}, {extra['trozos']} trozos en su léxico); los dos por `render.furiganize_html`. «Con "
         f"candidatas»: el trozo tiene dos o más lecturas con ≥ {benchmark.MINIMUM} ejemplos cada una en el léxico de "
         "candidatas. McNemar exacto, dos colas, sobre gana/pierde.", ""]
    L += ["## Formato y textos de la capa 4", ""]
    L += [f"- Problemas: **{len(problems)}**" + (" (el test falla al final)." if problems else ".")]
    L += [f"  - {x}" for x in problems]
    L += [f"- Avisos: {len(warnings)}"] + [f"  - {x}" for x in warnings]
    L += ["- Etiquetas dentro del editor (el texto se mide sin ellas, como el control): "
          + ("; ".join(f"web{n}: " + (", ".join(f"<{t}> {c}" for t, c in o.most_common()) or "ninguna")
                       for n, o in others.items()) or "—"), ""]
    if extra.get("capa3 errores"):
        L += [f"- externo.tsv: {len(extra['capa3 errores'])} errores de lectura: {extra['capa3 errores'][:5]}", ""]

    order = ["capa 3", "web1", "web2", "web3", "web4", "noticia", "control"]
    all4 = [x for k in ("web1", "web2", "web3", "web4") for x in layers.get(k, [])]
    total = [x for k in order for x in layers.get(k, [])]
    corpora = [x for k in CORPUS_TEST.values() for x in layers.get(k, [])]
    L += ["## Resumen", "",
          "Columnas: unidades medidas · no comparables (fuera de la cuenta) · aciertos de cada sistema · gana (solo "
          "acierta MeCab + modelo) · pierde (solo acierta MeCab) · las dos bien · las dos mal · p de McNemar; y lo "
          "mismo solo con las palabras con candidatas.", "",
          "| Capa | Palabras | No comp. | MeCab solo | MeCab + modelo | Gana | Pierde | Dos bien | Dos mal | p | "
          "Con cand. | MeCab solo | MeCab + modelo | Gana | Pierde | p |",
          "|---|" + "---|" * 15]
    for k in order[:5]:
        if k in layers:
            L.append(_row(k, layers[k], not_comparable.get(k, ())))
    L.append(_row("**capa 4: las cuatro páginas**", all4))
    for k in order[5:]:
        if k in layers:
            L.append(_row(k, layers[k]))
    L.append(_row("**capa 4 entera (páginas, noticia y control)**", [x for k in CUATRO for x in layers.get(k, [])]))
    L.append(_row("**total capas 3 y 4 (con noticia y control)**", total, not_comparable.get("capa 3", ())))
    for k in CORPUS_TEST.values():
        if k in layers:
            L.append(_row(k + f" ({extra.get(k + ' frases', 0)} frases)", layers[k], not_comparable.get(k, ())))
    if corpora:
        L.append(_row("**KWDLC + Wikipedia test**", corpora,
                      [x for k in CORPUS_TEST.values() for x in not_comparable.get(k, ())]))
        L.append(_row("**todo**", total + corpora, [x for v in not_comparable.values() for x in v]))
    L += [""] + [f"- {k}: no está (se salta)." for k in CORPUS_TEST.values() if k not in layers] + [""]
    L += report_section(layers, failures)

    L += ["## Fallos nuevos del control", "",
          "Lecturas de los textos de control distintas de la referencia que no están en `textos_control_defectos.tsv` "
          "(como `test_ninguna_lectura_falla_salvo_los_defectos_conocidos`).", ""]
    for k, name in enumerate(("MeCab solo", "MeCab + modelo")):
        L += [f"**{name}: {len(failures[k])}**", ""] + [
            f"- {x.source}: **{x.word}** esperada {'|'.join(x.expected)} · sale {x.a} — {x.context()}"
            for x in failures[k]] + [""]

    L += ["## Casos en que los dos sistemas no coinciden", ""]
    for k in order:
        if k not in layers:
            continue
        diff = [x for x in layers[k] if x.a != x.b]
        L += [f"### {k} ({len(diff)})", ""] + [_line(x) for x in diff] + [""]
    for k in CORPUS_TEST.values():
        if k not in layers:
            continue
        diff = [x for x in layers[k] if x.a != x.b]
        by_word = defaultdict(Counter)
        for x in diff:
            by_word[x.word][x.effect] += 1
        L += [f"### {k} ({len(diff)}; los {min(MAX_LIST, len(diff))} primeros)", ""] + [_line(x) for x in diff[:MAX_LIST]]
        L += ["", f"**Por palabra ({len(by_word)}):** " + " · ".join(
            f"{p} {sum(c.values())} (" + ", ".join(f"{e} {n}" for e, n in c.most_common()) + ")"
            for p, c in sorted(by_word.items(), key=lambda x: -sum(x[1].values()))), ""]

    L += ["## No comparables", "",
          "La app pone una lectura que abarca texto sin anotar (capa 3: más que la palabra marcada; KWDLC y Wikipedia: "
          "por ejemplo la cifra de 1日, que JUMAN no anota). No cuentan en ninguno de los dos sistemas.", ""]
    for k, v in not_comparable.items():
        L += [f"**{k}: {len(v)}**" + (" (los 20 primeros)" if len(v) > 20 else ""), ""] + [
            f"- **{x.word}** esperada {'|'.join(x.expected)} · MeCab {x.a} · modelo {x.b} — {x.context()}"
            for x in v[:20]] + [""]

    L += ["## Características de MeCab (para retrain el modelo)", ""]
    if features is None:
        L += ["No se escriben: hace falta `FURIGANAR_FEATURES_PATH=1` (o se escriben después de este informe y, si no "
              "aparecen aquí, algo falló al writelas)."]
    elif "error" in features:
        L += [f"No se escribieron: {features['error']}"]
    else:
        L += [f"- Archivo: `ml/datos/{FEATURES_PATH.name}` ({features['bytes'] / 1e6:.1f} MB), {features['segundos']:.0f} s; "
              f"columnas: {', '.join(COLUMNAS)}.",
              f"- Rows: **{sum(features['filas'].values())}** de {features['frases']} frases; trozos distintos: "
              f"{features['trozos']}. Aozora: tope de {TOPE_AOZORA} por (parte, trozo, lectura), semilla {benchmark.SEED} "
              f"({features.get('aozora: ejemplos de train y dev', 0)} ejemplos de train y dev antes del tope).", "",
              "| Corpus | Parte | Rows | Lectura de MeCab = referencia |", "|---|---|---|---|"]
        for (c, p), n in sorted(features["filas"].items()):
            L.append(f"| {c} | {p} | {n} | {_pct(features['mecab igual'][(c, p)], n)} |")
    return "\n".join(L) + "\n"


@pytest.mark.mecab
@pytest.mark.slow
@pytest.mark.data
@pytest.mark.skipif(not cand.LEXICON_PATH.exists(), reason="falta ml/datos/candidatas_lexico.json.gz")
def test_comparison_report():
    """Both systems on layers 3 and 4, the control set and the KWDLC and Wikipedia test parts."""
    pytest.importorskip("fugashi")
    from furiganar import model

    t0 = time.time()
    lexicon = cand.load_lexicon(cand.LEXICON_PATH)
    ambiguous = _ambiguous(lexicon)
    m = model.load()
    layers, not_comparable, failures = {}, {}, ([], [])
    extra = {"umbral": m.threshold if m else "— (sin modelo)", "trozos": len(m.lexicon) if m else 0}

    print("1/6 formato…", flush=True)
    pages, problems, warnings = check_pages()
    news = cand.read_texts(NOTICIA) if NOTICIA.exists() else {}
    problems += annotation_errors(NOTICIA.name, news) if news else [f"falta {NOTICIA.name}"]
    control_texts = common.texts()
    problems += annotation_errors("textos de control", control_texts)

    print("2/6 capa 3…", flush=True)
    layers["capa 3"], not_comparable["capa 3"], extra["capa3 errores"] = measure_layer3(ambiguous)

    print("3/6 capa 4 y control…", flush=True)
    for n, (ps, _) in pages.items():
        layers[f"web{n}"] = measure_texts(f"web{n}", ps, ambiguous)
    layers["noticia"] = measure_texts("noticia", [p for v in news.values() for p in v], ambiguous)
    defects = common.defects()
    layers["control"] = [x for key, ps in control_texts.items()
                         for x in measure_texts(key, ps, ambiguous, defects, key, failures)]

    print("4/6 test de KWDLC y Wikipedia…", flush=True)
    for corpus, name in CORPUS_TEST.items():
        if knp.ZIPS[corpus].exists():
            layers[name], not_comparable[name], extra[name + " frases"] = measure_corpus(corpus, ambiguous)

    print("5/6 informe…", flush=True)
    extra["segundos"] = time.time() - t0
    others = {n: o for n, (_, o) in pages.items()}
    benchmark.BANCO.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report(layers, not_comparable, problems, warnings, others, failures, extra), encoding="utf-8")
    print(f"   escrito {REPORT_PATH}", flush=True)

    features = None
    if os.environ.get("FURIGANAR_FEATURES_PATH") == "1":
        print("6/6 características de MeCab (para retrain)…", flush=True)
        if not cand.EXAMPLES_PATH.exists() or not benchmark.PARTICION.exists():
            features = {"error": "faltan candidatas_ejemplos.tsv.gz o la partición congelada"}
        else:
            features = write_features(lexicon)
        REPORT_PATH.write_text(report(layers, not_comparable, problems, warnings, others, failures, extra, features),
                               encoding="utf-8")
        print(f"   escrito {FEATURES_PATH} y rehecho {REPORT_PATH.name} ({time.time() - t0:.0f} s)", flush=True)
    else:
        print("6/6 características: no (FURIGANAR_FEATURES_PATH=1 para writelas)", flush=True)

    assert not problems, f"{len(problems)} problemas de formato o de texto (ver {REPORT_PATH.name}): {problems[:3]}"
    assert features is None or "error" not in features, features.get("error")


# --- Counters after kanji numbers -------------------------------------------------------------

KANJI_COUNTERS_TITLE = "## Contadores con números en kanji"
_KANJI_NUMBER = re.compile(r"(?<![0-9０-９〇一二三四五六七八九十百千万億兆.．,，])[一二三四五六七八九十百千]+")


@dataclass
class KanjiCounter:
    """A kanji number (canonical form, 1 to 9999) followed by a counter, with its reference reading.

    scope = "contador": the reference reading covers the counter (JUMAN leaves numbers without reading);
    scope = "palabra": JUMAN gives number and counter as one word, and the reference covers both.
    """
    source: str
    sentence: str
    start: int
    number_end: int
    end: int
    expected: list
    scope: str
    mecab: str
    split: bool

    @property
    def word(self) -> str:
        return self.sentence[self.start:self.end]

    @property
    def counter(self) -> str:
        return self.sentence[self.number_end]


def _mecab_pieces(sentence: str, start: int, number_end: int, end: int, tokens) -> tuple[str, bool]:
    """(MeCab pieces over the case, as 二十/数詞 四/数詞 日/助数詞; whether MeCab cuts number and counter apart)."""
    inside = [tk for tk in tokens if tk.start < end and tk.start + len(tk.text) > start]
    pieces = " ".join(f"{tk.text}/{tk.pos2 or tk.type}" for tk in inside)
    number = [tk for tk in inside if tk.start < number_end]
    split = (bool(number) and number[0].start == start and number[-1].start + len(number[-1].text) == number_end
             and all(tk.pos2 == "数詞" for tk in number))
    return pieces, split


def kanji_counter_cases(corpus: str) -> tuple[list[KanjiCounter], Counter]:
    """Kanji number + counter of `COUNTERS` in the test part of a KNP corpus, with their reference readings."""
    from furiganar import readings

    numbers = readings.KANJI_NUMBERS
    found, skipped = [], Counter()
    for _part, _doc, _sid, sentence, ts, _ in knp.read(corpus, splits=("test",)):
        matches = [m for m in _KANJI_NUMBER.finditer(sentence)
                   if m.group() in numbers and sentence[m.end():m.end() + 1] in readings.COUNTERS]
        if not matches:
            continue
        by_start = {i: (j, r, num) for i, j, t, r, num in ts}
        tokens = readings.tokens(sentence)
        for m in matches:
            start, number_end = m.start(), m.end()
            if start in by_start and by_start[start][0] > number_end:
                scope, (end, r, _num) = "palabra", by_start[start]
            elif number_end in by_start and by_start[number_end][2] and m.group().endswith(by_start[number_end][2]):
                scope, (end, r, _num) = "contador", by_start[number_end]
            else:
                skipped[sentence[number_end]] += 1
                continue
            if not r.replace("/", ""):
                skipped[sentence[number_end]] += 1
                continue
            expected = list(dict.fromkeys(cand.normalize(x) or x for x in r.split("/")))
            pieces, split = _mecab_pieces(sentence, start, number_end, end, tokens)
            found.append(KanjiCounter(CORPUS_TEST[corpus], sentence, start, number_end, end, expected, scope,
                                      pieces, split))
    return found, skipped


def kanji_counter_ok(case: KanjiCounter, reading: str) -> bool:
    """With the whole word as reference, the reading must be one of them; with the counter only, it must end with
    the counter's reading and have something in front for the number (二十四日: にじゅうよっか ends with か)."""
    if case.scope == "palabra":
        return reading in case.expected
    return any(reading.endswith(e) and len(reading) > len(e) for e in case.expected)


def measure_kanji_counters(found: list[KanjiCounter], analyze_a, analyze_b):
    """[(case, Case)] and the not comparable ones: a and b are two "Add furigana" paths (sentence -> segments)."""
    cache: dict = {}

    def segments(analyze, sentence):
        key = (id(analyze), sentence)
        if key not in cache:
            cache[key] = analyze(sentence)
        return cache[key]

    cases, not_comparable = [], []
    for k in found:
        oa = reading_at(k.sentence, k.start, k.end, lambda s: segments(analyze_a, s))
        ob = reading_at(k.sentence, k.start, k.end, lambda s: segments(analyze_b, s))
        case = Case(k.source, k.sentence, k.start, k.end, k.expected, oa, ob,
                    kanji_counter_ok(k, oa), kanji_counter_ok(k, ob), False)
        (not_comparable if oa.startswith("?") or ob.startswith("?") else cases).append((k, case))
    return cases, not_comparable


def _kanji_line(k: KanjiCounter, x: Case, labels) -> str:
    out = f"**{x.word}** esperada {'|'.join(x.expected)} ({k.scope}) · {labels[0]} {x.a}"
    if labels[0] != labels[1]:
        out += f" · {labels[1]} {x.b}"
    return f"- {out} · MeCab {k.mecab} — {x.context()}"


def kanji_counter_section(cases, not_comparable, skipped, labels=("v1", "v1")) -> list[str]:
    """The report section: per MeCab cut and reference scope, both systems; then the lists to review."""
    compare = labels[0] != labels[1]
    L = [KANJI_COUNTERS_TITLE, "",
         f"Generado el {date.today().isoformat()}. Partición de prueba de KWDLC y Wikipedia: números en kanji de 1 a 9999 "
         "en forma canónica seguidos de un contador de `COUNTERS`. Referencia «contador»: JUMAN no anota la lectura "
         "del número, así que se pide que la lectura de número + contador acabe en la del contador; referencia "
         "«palabra»: JUMAN da número y contador juntos y la lectura tiene que coincidir entera. «Cortado»: MeCab da "
         "el número en trozos 数詞 y el contador aparte (la regla nueva solo actúa ahí).", "",
         f"- Casos: **{len(cases)}**; no comparables (un ruby cruza el borde del caso): {len(not_comparable)}; sin "
         f"referencia utilizable: {sum(skipped.values())}"
         + (f" ({', '.join(f'{c} {n}' for c, n in skipped.most_common())})" if skipped else "") + ".", ""]
    head = "| Corte de MeCab | Referencia | Casos | " + (f"{labels[0]} | {labels[1]} | Gana | Pierde | p |"
                                                       if compare else f"{labels[0]} acierta |")
    L += [head, "|---|---|---|" + ("---|" * (5 if compare else 1))]
    groups = defaultdict(list)
    for k, x in cases:
        groups[("cortado" if k.split else "una palabra u otro", k.scope)].append(x)
    for key in sorted(groups) + [("**todo**", "")]:
        xs = [x for _, x in cases] if key[0] == "**todo**" else groups[key]
        c = counts(xs)
        n = c.get("n", 0)
        row = f"| {key[0]} | {key[1]} | {n} | {_pct(c.get('a', 0), n)} |"
        if compare:
            row += f" {_pct(c.get('b', 0), n)} | {c.get('gana', 0)} | {c.get('pierde', 0)} | {_p(c['p'])} |"
        L.append(row)
    by_counter = defaultdict(list)
    for k, x in cases:
        by_counter[k.counter].append(x)
    L += ["", "**Por contador** (casos, aciertos de " + labels[0] + "): " + " · ".join(
        f"{c} {len(xs)} ({sum(x.ba for x in xs)})" for c, xs in sorted(by_counter.items(), key=lambda i: -len(i[1])))]
    if compare:
        changed = [(k, x) for k, x in cases if x.a != x.b]
        L += ["", f"### Casos en que cambia la lectura ({len(changed)})", ""]
        L += [f"- {x.effect}: " + _kanji_line(k, x, labels)[2:] for k, x in changed]
    wrong = [(k, x) for k, x in cases if not x.ba]
    L += ["", f"### Fallos de {labels[0]} ({len(wrong)})", ""] + [_kanji_line(k, x, labels) for k, x in wrong]
    risky = [(k, x) for k, x in cases if k.split and k.scope == "palabra"]
    L += ["", f"### Cortados por MeCab con número y contador juntos en la referencia ({len(risky)})", "",
          "La regla nueva actúa en ellos aunque JUMAN los dé como una sola palabra: aquí aparecería un caso como "
          "十分な時間 cortado en 十 + 分.", ""] + [_kanji_line(k, x, labels) for k, x in risky]
    L += ["", f"### No comparables ({len(not_comparable)})", ""] + [_kanji_line(k, x, labels)
                                                                  for k, x in not_comparable[:MAX_LIST]]
    return L + [""]


def write_section(lines: list[str], path: Path = REPORT_PATH) -> None:
    """Replace (or add) the counters section at the end of the comparison report."""
    old = path.read_text(encoding="utf-8") if path.exists() else "# Banco de pruebas: MeCab solo frente a MeCab + modelo\n"
    old = old.split("\n" + KANJI_COUNTERS_TITLE + "\n")[0].rstrip("\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(old + "\n\n" + "\n".join(lines), encoding="utf-8")


@pytest.mark.mecab
@pytest.mark.slow
@pytest.mark.data
@pytest.mark.skipif(not any(p.exists() for p in knp.ZIPS.values()), reason="faltan ml/datos/kwdlc.zip y wikipedia.zip")
def test_kanji_counters_on_corpus(monkeypatch):
    """Kanji number + counter in the KWDLC and Wikipedia test parts: the counter rule with kanji numbers loses no case
    against the app without it (v1)."""
    pytest.importorskip("fugashi")
    from furiganar import readings

    found, skipped = [], Counter()
    for corpus in CORPUS_TEST:
        if knp.ZIPS[corpus].exists():
            f, s = kanji_counter_cases(corpus)
            found += f
            skipped += s
    sentences = list(dict.fromkeys(k.sentence for k in found))
    with monkeypatch.context() as m:
        m.setattr(readings, "_kanji_counter", lambda *args: (0, ""))
        v1 = {s: common.app_segments(s, True) for s in sentences}
    new = {s: common.app_segments(s, True) for s in sentences}
    cases, not_comparable = measure_kanji_counters(found, v1.__getitem__, new.__getitem__)
    lines = kanji_counter_section(cases, not_comparable, skipped, ("v1", "regla nueva"))
    write_section(lines)
    summary = next(i for i, x in enumerate(lines) if x.startswith("**Por contador**"))
    print("\n" + "\n".join(lines[:summary + 1]), flush=True)
    print(f"   escrito en {REPORT_PATH}", flush=True)
    assert found, "no hay ningún número en kanji seguido de un contador en la partición de prueba"
    lost = [x for _, x in cases if x.effect == "pierde"]
    assert not lost, f"la regla nueva pierde {len(lost)} casos frente a la v1 (ver {REPORT_PATH.name}): " + "; ".join(
        f"{x.word} {x.a} → {x.b}" for x in lost[:5])
