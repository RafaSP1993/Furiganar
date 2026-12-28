"""Experimento: ¿ayuda al modelo saber el tipo completo de la palabra? No escribe el modelo de la app."""
import sys, time
from collections import Counter, defaultdict
from pathlib import Path
from ml import candidate_model as cm, choose_variant as v, clean_corpora as c, clean_dataset as d, clean_partition as p, knp
from ml.clean import Cleaner
from ml.clean_corpora import Sentence
from furiganar import model, readings
from furiganar.model import ReadingModel

LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 10**9
LOG = open(Path(__file__).with_name("tipo.log"), "w", encoding="utf-8")
t0 = time.time()
an = readings.ReadingAnalyzer()
def say(*a):
    text = f"[{time.time()-t0:.0f}s] " + " ".join(map(str, a))
    LOG.write(text + "\n"); LOG.flush()
last = [None, None]
def types(s, i, j):
    if last[0] != s:
        t = an.tokens(s)
        last[:] = [s, ([x.start for x in t], [x.start + len(x.text) for x in t], [f"{x.type}|{x.pos2}|{x.pos3}" for x in t])]
    st, en, ty = last[1]
    a, b = model._token_at(st, en, i), model._token_at(st, en, j - 1)
    f = lambda k: ty[k] if 0 <= k < len(ty) else ""
    return f(a) if a is not None else "", f(a - 1) if a else "BOS", f(b + 1) if b is not None else "EOS"
system, threshold = v.load_choice() if v.CHOICE.exists() else (v.System("V2", 0, 1000, .3, (), "nada", .1), .4)
say(system, threshold)
def data(review):
    lex = v.lexicon(d.training_counts(review), system.sources, ("train", "dev"), system.minimum)
    rows = []
    for r in d.training_rows(review):
        if len(rows) >= LIMIT: break
        if r[0] in system.sources and r[1] in ("train", "dev") and r[6] in lex and int(r[2]) < system.caps.get(r[0], 100):
            rows.append((r[6], r[7], r[8], tuple(r[9].split("\x1f")), system.weight if r[0] == "aozora" else 1., types(r[3], int(r[4]), int(r[5]))))
    say("datos", review, "ejemplos", len(rows), "palabras", len(lex))
    return lex, rows
app = ReadingModel.load()
cl = Cleaner(v.usual_spelling()); parts = p.load(); sets = defaultdict(list)
for s in c.read_tatoeba():
    if parts.get(s.unit) == "test":
        for e in cl.clean(s):
            if e.chunk in app.lexicon: sets["Tatoeba test"].append((e.chunk, e.mecab, e.context, {e.reading}, types(s.text, e.start, e.end)))
for corpus in knp.ZIPS:
    for split in ("train", "dev"):
        for _, doc, _, text, chunks, _ in knp.read(corpus, splits=(split,)):
            ex, pt = defaultdict(set), {}
            for a, b, _, rs, _ in chunks:
                if {text[a:b], model.canonical(text[a:b])} & app.lexicon.keys():
                    for r in rs.split("/"):
                        for e in cl.clean(Sentence(corpus, doc, text, [(a, b, r)])): ex[e.start].add(e.reading); pt[e.start] = e
            for k, e in pt.items():
                if e.chunk in app.lexicon: sets["KWDLC+Wiki " + split].append((e.chunk, e.mecab, e.context, ex[k], types(text, e.start, e.end)))
say({k: len(x) for k, x in sets.items()})
def ctx(x, t, mode):
    if mode == "sin tipo": return tuple(f for f in x if not f.startswith("pos="))
    if mode == "hoy": return x
    return x + (f"tipo={t[0]}",) + ((f"ant3={t[1]}", f"sig3={t[2]}") if mode == "palabra+vecinas" else ())
S = [("大分", s, "おおいた") for s in "大分トリニータと第１８節。/大分に１点返された。/大分の堅守を崩せなかった。/大分へ旅行に行く。/大分で生まれた。/大分から来ました。/大分県に住む。/大分市の人口。/大分は暑い。/大分も雨だ。/大分が勝った。/福岡と大分を回る。".split("/")]
S += [("大分", s, "だいぶ") for s in "大分良くなった。/大分前のことだ。/大分疲れているようだ。/大分遅れて着いた。/体調は大分いい。/大分にぎやかになった。".split("/")]
S += [("米", s, "べい") for s in "米アカデミー賞作品。/米大統領が来日した。/米メディアが報じた。/米政府は発表した。/米アップル社。".split("/")] + [("米", s, "こめ") for s in ("米を食べる。", "米の値段が上がる。")]
MK = {"オオイタ": "おおいた", "ダイブ": "だいぶ", "ベイ": "べい"}
res = {}
def rule(ch, t): return "地名" in t[0] or (ch == "米" and t[2].startswith("名詞"))
def report(name, m, mode, rules):
    for sn, cs in sets.items():
        f = b = 0; w = Counter(); oks = []
        for ch, mk, x, exp, t in cs:
            o = mk if rules and rule(ch, t) else m.decide(ch, mk, ctx(x, t, mode))
            ok = o in exp; f += ok and mk not in exp; b += mk in exp and not ok; oks.append(ok)
            if ch in ("大分", "米"): w[ch + (" bien" if ok else " mal")] += 1
        res[name, sn] = oks
        say(f"{name} | {sn} | arregla {f} estropea {b} neto {f-b} | {dict(w)}")
    good, bad = Counter(), []
    for wd, s, e in S:
        i = s.index(wd); ts = an.tokens(s); g = next(t for t in ts if t.start <= i < t.start + len(t.text)); mk = MK[g.reading]; ty = types(s, i, i + len(wd))
        o = mk if rules and rule(wd, ty) else m.decide(wd, mk, ctx(model.mecab_context(ts, s, i, i + len(wd)), ty, mode))
        good[wd] += o == e
        if o != e: bad.append(s[:7] + ">" + o)
    say(f"{name} | frases 大分 {good['大分']}/18 米 {good['米']}/7 |", bad)
report("APP", app, "hoy", False); report("APP + reglas", app, "hoy", True)
def run(tag, lex, rows, mode):
    w, _ = cm.fit([(a, b, m, ctx(x, t, mode), wt) for a, b, m, x, wt, t in rows], lex, system.c)
    cut = cm.cutoff_that_fits(lex, w); pr = cm.prune(w, cut)
    say(tag, "poda", cut, "bytes", cm.size_of(lex, pr), "pesos", len(pr))
    m = ReadingModel({"tipo": cm.MODEL_TYPE, "nota": "", "umbral": threshold, "lexico": lex, "pesos": pr})
    report(tag, m, mode, False); report(tag + " + reglas", m, mode, True)
lex, rows = data(system.review)
for mode in ("hoy", "palabra", "palabra+vecinas", "sin tipo"): run(mode, lex, rows, mode)
if system.review != "nada":
    del rows; lex, rows = data("nada"); run("hoy, sin filtro de Mistral", lex, rows, "hoy")
for (n, sn), ok in res.items():
    for bn in ("APP", "APP + reglas"):
        b = res[bn, sn]
        say(f"{n} | {sn} | contra {bn}: gana {sum(x and not y for x, y in zip(ok, b))} pierde {sum(y and not x for x, y in zip(ok, b))} p={v.mcnemar(ok, b):.3f}")
say("FIN")
