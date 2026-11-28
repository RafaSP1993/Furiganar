"""Banco de pruebas: MeCab solo frente a MeCab + modelo por Añadir furigana (RF-11, criterio 5; 6i, tarea 6; 6i.1).

Un solo test, una sola ejecución, en el PC (necesita MeCab). No cambia la app: mide los dos sistemas tal como son
(`add_furigana` con `usar_modelo=False` y con `usar_modelo=True`, por `render.furiganize_html`, con el diccionario
personal vacío), palabra a palabra sobre los mismos textos. Plan de la 6i, §5.1 («Parte 5»). Desde la 6i.1, «MeCab +
modelo» es la app con el SVM lineal de candidatas (ADR-16): el informe compara sus cifras con las que midió la
comparación de la 6i (tienen que salir iguales; si no, se explica cada diferencia) y añade el F1 macro.

Pasos (el informe se escribe antes de las características, para que sirva aunque algo falle después):

1. **Formato** (como `test_textos_de_control_bien_anotados`): anotaciones bien cerradas y todo kanji con lectura en
   las cuatro páginas anotadas (`pegado_web_N_anotado.md`), la noticia y el control; y el texto de cada página igual
   al de su `pegado_web_N.html` (párrafos = cada trozo de texto no vacío de `<div id="editor">`, en orden: se corta
   en cada `<div>`, `</div>` y `<br>`; 13, 21, 14 y 28). Si algo no cuadra se apunta, se mide igual y el test falla
   al final.
2. **Capa 3** (`banco/externo.tsv`): cada frase entera por Añadir furigana; se mide la palabra marcada.
3. **Capa 4**: las cuatro páginas, la noticia y el conjunto de control; cada palabra con kanji (la comparación de
   `test_conjunto_de_control._comparar`: si la app pone una lectura sobre varias palabras de la referencia, se
   compara el grupo).
4. **Cifra aparte**: la parte `test` de KWDLC y Wikipedia, frase a frase, con la comparación por trozo de la parte 2
   (ruby igual, ruby que parte el trozo: se unen las lecturas; ruby sobre varios trozos: se comparan unidas; ruby que
   abarca texto sin anotar: «no comparable») y los trozos con dos lecturas válidas, que valen las dos.
5. **Informe** `tests/datos/banco/informe_comparacion.md` (no se versiona: lleva frases de los corpus y de la prensa).
6. **Solo con `FURIEDIT_CARACTERISTICAS=1`** (para reentrenar el modelo; tarda): las características de MeCab en
   `ml/datos/caracteristicas_mecab.tsv.gz` (no se versiona): las partes `train` y `dev` de los cuatro corpus (partición
   congelada), por cada trozo con dos o más lecturas en el léxico. Aozora, con un tope de TOPE_AOZORA ejemplos por
   (parte, trozo, lectura), al azar con semilla fija. La «lectura de MeCab» es la de la app sin modelo.

«Con candidatas» = el trozo (con el número en kanji, ADR-14) tiene dos o más lecturas con ≥ 10 ejemplos cada una
en el léxico de la tarea 12 (los «puntos de decisión» de la parte 2). McNemar exacto (binomial, dos colas).

Uso:  pytest tests/test_comparacion_mecab_y_modelo.py -v -s
"""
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

import pytest
import test_banco_prueba_externa as externo
import test_conjunto_de_control as control

from furiedit.html_utils import HtmlElement, es_elemento, etiqueta, parsear_documento
from ml import banco, knp
from ml import candidatas as cand

RAIZ = Path(__file__).resolve().parent.parent

lectura_en = control.lectura_en

DATOS = control.DATOS
INFORME = banco.BANCO / "informe_comparacion.md"
CARACTERISTICAS = cand.DATOS / "caracteristicas_mecab.tsv.gz"
NOTICIA = DATOS / "texto_auditoria_noticia.md"
PARRAFOS_WEB = {1: 13, 2: 21, 3: 14, 4: 28}  # párrafos de cada pegado_web_N.html (parte 4)
TOPE_AOZORA = 50  # ejemplos de Aozora por (parte, trozo, lectura) en las características
MAX_LISTA = 50  # casos en que no coinciden que se listan en KWDLC y Wikipedia
CORPUS_TEST = {"kwdlc": "KWDLC test", "wikipedia": "Wikipedia test"}
CUATRO = ("web1", "web2", "web3", "web4", "noticia", "control")  # la capa 4 entera
# Lo que midió la comparación de la 6i para el SVM lineal de candidatas (`informe_tarea8.md`, 2026-11-23):
# {capa: (palabras, % MeCab solo, % SVM, gana − pierde, (gana, pierde) o None, F1 macro del SVM)}.
ESPERADO_6I = {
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
_CIFRAS = re.compile(r"[0-9０-９]+")


# ---------------------------------------------------------------- casos y cuentas


@dataclass
class Caso:
    """Una palabra (o grupo de palabras) medida con los dos sistemas: a = MeCab solo, b = MeCab + modelo."""
    fuente: str
    texto: str
    ini: int
    fin: int
    esperadas: list
    a: str
    b: str
    ba: bool
    bb: bool
    candidata: bool

    @property
    def palabra(self) -> str:
        return self.texto[self.ini:self.fin]

    def contexto(self, margen: int = 12) -> str:
        t, i, f = self.texto, self.ini, self.fin
        return f"{t[max(0, i - margen):i]}【{t[i:f]}】{t[f:f + margen]}".replace("|", "｜").strip()

    @property
    def efecto(self) -> str:
        if self.bb and not self.ba:
            return "gana"
        if self.ba and not self.bb:
            return "pierde"
        return "las dos bien" if self.ba else "las dos mal"


def mcnemar(gana: int, pierde: int) -> float:
    """p de McNemar exacto (binomial con p = 1/2, dos colas) sobre los casos en que solo acierta uno."""
    n = gana + pierde
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(gana, pierde) + 1)) / 2 ** n)


def cuentas(casos) -> dict:
    c = Counter()
    for x in casos:
        c["n"] += 1
        c["a"] += x.ba
        c["b"] += x.bb
        c[x.efecto] += 1
        c["cambia"] += x.a != x.b
    c = dict(c)
    c["p"] = mcnemar(c.get("gana", 0), c.get("pierde", 0))
    return c


def f1_macro(casos, sistema: str = "b") -> float | None:
    """F1 macro en las palabras con candidatas (pedido por el usuario, 2026-11-23): media del F1 de cada (palabra,
    lectura) de la referencia, de modo que una lectura rara pesa lo mismo que una frecuente. Con dos lecturas válidas,
    la elegida cuenta como la de referencia si es una de ellas. sistema: "a" (MeCab solo) o "b" (MeCab + modelo)."""
    tp, fp, fn = Counter(), Counter(), Counter()
    for x in casos:
        if not x.candidata:
            continue
        sale, bien = (x.a, x.ba) if sistema == "a" else (x.b, x.bb)
        if bien:
            tp[(x.palabra, sale)] += 1
        else:
            fn[(x.palabra, x.esperadas[0])] += 1
            fp[(x.palabra, sale)] += 1
    clases = set(tp) | set(fn)
    if not clases:
        return None
    return sum(2 * tp[c] / (2 * tp[c] + fp[c] + fn[c]) for c in clases) / len(clases)


def _segs(texto: str):
    """(MeCab solo, MeCab + modelo): segmentos de un párrafo por Añadir furigana."""
    return control._app(texto, False), control._app(texto, True)


def _amb(lexico) -> set:
    return cand.ambiguos(lexico, banco.MINIMO)


def pares(texto, palabras, sa, sb):
    """[(ini, fin, esperadas, MeCab solo, MeCab + modelo)] con las mismas unidades para los dos sistemas.

    Cada sistema se compara como en el control (`_comparar`); si uno compara un grupo de palabras y el otro palabra a
    palabra, manda el grupo, y la lectura del otro sistema sobre ese tramo sale de `lectura_en`.
    """
    da = {(i, f): (e, o) for i, f, e, o in control._comparar(texto, palabras, sa)}
    db = {(i, f): (e, o) for i, f, e, o in control._comparar(texto, palabras, sb)}
    tramos = set(da) | set(db)
    tramos = {s for s in tramos if not any(t != s and t[0] <= s[0] and s[1] <= t[1] for t in tramos)}
    out = []
    for i, f in sorted(tramos):
        e = (da.get((i, f)) or db.get((i, f)))[0]
        oa = da[(i, f)][1] if (i, f) in da else lectura_en(texto, i, f, lambda _: sa)
        ob = db[(i, f)][1] if (i, f) in db else lectura_en(texto, i, f, lambda _: sb)
        out.append((i, f, e, oa, ob))
    return out


# ---------------------------------------------------------------- formato (paso 1)


def parrafos_editor(ruta: Path):
    """Cada trozo de texto no vacío de <div id="editor">: se corta en cada <div>, </div> y <br>.

    Cuenta también las etiquetas de dentro que no son div, br ni ruby (el texto se mide sin ellas). El texto de
    <rt> no cuenta. Con lxml desde la Fase 2 (antes, un HTMLParser que heredaba de banco._Editor): mismas reglas.
    """
    parrafos, otras, actual = [], Counter(), []

    def cerrar():
        texto = "".join(actual).strip()
        if texto:
            parrafos.append(texto)
        actual.clear()

    def recorrer(el: HtmlElement, en_rt: bool) -> None:
        if not es_elemento(el):  # comentarios
            return
        tag = etiqueta(el)
        if tag in ("div", "br"):
            cerrar()
        elif tag not in ("ruby", "rt", "rp"):
            otras[tag] += 1
        en_rt = en_rt or tag == "rt"
        if el.text and not en_rt:
            actual.append(el.text)
        for hijo in el:
            recorrer(hijo, en_rt)
            if hijo.tail and not en_rt:
                actual.append(hijo.tail)
        if tag == "div":
            cerrar()

    editor = parsear_documento(ruta.read_text(encoding="utf-8")).get_element_by_id("editor", None)
    if editor is None:
        return parrafos, otras
    if editor.text:
        actual.append(editor.text)
    for hijo in editor:
        recorrer(hijo, False)
        if hijo.tail:
            actual.append(hijo.tail)
    cerrar()  # el </div> del propio editor
    return parrafos, otras


def errores_anotacion(nombre: str, textos: dict) -> list[str]:
    """Las comprobaciones de test_textos_de_control_bien_anotados, como lista de problemas."""
    out = []
    for clave, ps in textos.items():
        for p in ps:
            if re.search("[｜《》]", p.texto):
                out.append(f"{nombre} · {clave}: anotación mal cerrada en «{p.texto[:40]}…»")
            cubierto = set()
            for w in p.palabras:
                base = p.texto[w.ini:w.fin]
                if not (w.fin > w.ini and control._ES_KANJI.search(base)):
                    out.append(f"{nombre} · {clave}: anotación sin kanji «{base}»")
                if not all(control._LECTURA.fullmatch(x) for x in w.lecturas):
                    out.append(f"{nombre} · {clave}: lectura no válida {w.lecturas} en «{base}»")
                cubierto.update(range(w.ini, w.fin))
            sin = [c for i, c in enumerate(p.texto) if control._ES_KANJI.match(c) and i not in cubierto]
            if sin:
                out.append(f"{nombre} · {clave}: kanji sin lectura {sin} en «{p.texto[:40]}…»")
    return out


def comprobar_paginas():
    """({n: (párrafos anotados, etiquetas de dentro)}, problemas, avisos)."""
    paginas, problemas, avisos = {}, [], []
    for n, esperados in PARRAFOS_WEB.items():
        md, html = DATOS / f"pegado_web_{n}_anotado.md", DATOS / f"pegado_web_{n}.html"
        if not (md.exists() and html.exists()):
            problemas.append(f"web{n}: falta {md.name if not md.exists() else html.name}")
            continue
        textos = cand.leer_textos(md)
        problemas += errores_anotacion(md.name, textos)
        ps = [p for v in textos.values() for p in v]
        del_html, otras = parrafos_editor(html)
        if len(ps) != esperados or len(del_html) != esperados:
            problemas.append(f"web{n}: {len(ps)} párrafos anotados y {len(del_html)} en el HTML (se esperaban "
                             f"{esperados})")
        for k, (p, h) in enumerate(zip_longest(ps, del_html), 1):
            a = p.texto if p else ""
            h = h or ""
            if a == h:
                continue
            if a.strip() == h.strip():
                avisos.append(f"web{n}, párrafo {k}: solo cambian los espacios de los bordes")
                continue
            d = next((i for i, (x, y) in enumerate(zip(a, h)) if x != y), min(len(a), len(h)))
            problemas.append(f"web{n}, párrafo {k}: distinto en la posición {d}: anotado «…{a[max(0, d - 10):d + 15]}…»"
                             f" / HTML «…{h[max(0, d - 10):d + 15]}…»")
        paginas[n] = (ps, otras)
    return paginas, problemas, avisos


# ---------------------------------------------------------------- medidas (pasos 2 a 4)


def _capa3_bien(texto, i, f, esperadas, o) -> bool:
    """Bien si coincide; con cifras delante sin furigana (10分: la cifra no lleva lectura, RF-10), basta con que la
    lectura del contador termine una lectura válida (じゅっぷん ← 10 + ぷん)."""
    if o in esperadas:
        return True
    m = _CIFRAS.match(texto[i:f])
    if m and o.startswith(m.group()) and len(o) > len(m.group()):
        resto = o[len(m.group()):]
        return any(e.endswith(resto) and len(e) > len(resto) for e in esperadas)
    return False


def medir_capa3(amb):
    filas, errores = externo.leer()
    casos, no_comp = [], []
    for fila in filas:
        texto, i, f = fila["frase"], fila["inicio"], fila["fin"]
        sa, sb = _segs(texto)
        e = fila["lecturas"].split("|")
        oa, ob = lectura_en(texto, i, f, lambda _: sa), lectura_en(texto, i, f, lambda _: sb)
        caso = Caso("capa 3", texto, i, f, e, oa, ob, _capa3_bien(texto, i, f, e, oa), _capa3_bien(texto, i, f, e, ob),
                    fila["palabra"] in amb)
        (no_comp if oa.startswith("?") or ob.startswith("?") else casos).append(caso)
    return casos, no_comp, errores


def medir_textos(fuente: str, parrafos, amb, defectos=None, clave=None, fallos=None):
    """Casos de unos párrafos anotados. Con defectos, apunta en fallos los que no están en la lista (por sistema)."""
    casos, apariciones = [], [Counter(), Counter()]
    for p in parrafos:
        sa, sb = _segs(p.texto)
        for i, f, e, oa, ob in pares(p.texto, p.palabras, sa, sb):
            casos.append(Caso(fuente, p.texto, i, f, e, oa, ob, oa in e, ob in e, cand.canonico(p.texto[i:f]) in amb))
        if defectos is not None:  # como test_ninguna_lectura_falla_salvo_los_defectos_conocidos, para cada sistema
            for k, segs in enumerate((sa, sb)):
                for i, f, e, o in control._comparar(p.texto, p.palabras, segs):
                    palabra = p.texto[i:f]
                    apariciones[k][palabra] += 1
                    if o not in e and (clave, palabra, apariciones[k][palabra]) not in defectos:
                        fallos[k].append(Caso(f"{clave} #{apariciones[k][palabra]}", p.texto, i, f, e, o, o,
                                              False, False, False))
    return casos


def medir_corpus(corpus: str, amb):
    """Casos de la parte test de un corpus KNP (comparación por trozo; «?» = no comparable)."""
    casos, no_comp, frases = [], [], 0
    for parte, doc, sid, frase, ts, _ in knp.leer(corpus, partes=("test",)):
        if not ts:
            continue
        frases += 1
        palabras = [control.Palabra(i, j, list(dict.fromkeys(cand.normalizar(x) or x for x in r.split("/"))))
                    for i, j, t, r, num in ts]
        sa, sb = _segs(frase)
        for i, f, e, oa, ob in pares(frase, palabras, sa, sb):
            caso = Caso(CORPUS_TEST[corpus], frase, i, f, e, oa, ob, oa in e, ob in e, cand.canonico(frase[i:f]) in amb)
            (no_comp if oa.startswith("?") or ob.startswith("?") else casos).append(caso)
    return casos, no_comp, frases


# ---------------------------------------------------------------- características para la tarea 8 (paso 6)


def _filas_caracteristicas(lexico):
    """(filas, resumen): (corpus, origen, parte, pliegue, frase, inicio, fin, trozo, lectura) de train y dev."""
    particion = {(c, u): (p, pl) for c, u, _, p, pl in banco.cargar_particion()}
    fugas_aozora = {f for c, _, f in banco.cargar_fugas() if c == "aozora"}
    resumen = Counter()
    filas, reservas, vistos = [], defaultdict(list), Counter()
    azar = random.Random(banco.SEMILLA)
    # Tanaka y Aozora: los ejemplos de la tarea 12 (trozos con dos o más lecturas en su léxico).
    for r in cand.leer_ejemplos():
        c = r["corpus"]
        parte, pliegue = particion.get((c, r["origen"]), ("", ""))
        if parte not in ("train", "dev") or (c == "aozora" and r["frase"] in fugas_aozora):
            continue
        fila = (c, r["origen"], parte, pliegue, r["frase"], r["inicio"], r["fin"], r["trozo"], r["lectura"])
        if c != "aozora":
            filas.append(fila)
            continue
        clave = (parte, r["trozo"], r["lectura"])  # muestreo de reserva con tope por (parte, trozo, lectura)
        vistos[clave] += 1
        if len(reservas[clave]) < TOPE_AOZORA:
            reservas[clave].append(fila)
        else:
            k = azar.randrange(vistos[clave])
            if k < TOPE_AOZORA:
                reservas[clave][k] = fila
    resumen["aozora: ejemplos de train y dev"] = sum(vistos.values())
    for clave in sorted(reservas):
        filas += reservas[clave]
    # KWDLC y Wikipedia: trozos con dos o más lecturas en el léxico de la tarea 12 más sus train y dev.
    extra, de_knp = defaultdict(set), []
    for corpus, ruta in knp.ZIPS.items():
        if not ruta.exists():
            continue
        for _, doc, _, frase, ts, _ in knp.leer(corpus, ruta, partes=("train", "dev")):
            parte, pliegue = particion.get((corpus, doc), ("", ""))
            if parte not in ("train", "dev"):
                continue
            for i, j, t, r, num in ts:
                if "/" in r:  # dos lecturas válidas: no se entrena (parte 2)
                    continue
                lec = cand.normalizar(r) or r
                if num:  # 一 + 人 (ひと + り) -> 一人/ひとり, como candidatas.construir (ADR-14)
                    vistas = [x for x in lexico.get(num + t, {}) if x.endswith(lec) and len(x) > len(lec)]
                    k = i
                    while k > 0 and frase[k - 1] in knp._NUMERICOS:
                        k -= 1
                    if len(vistas) == 1 and k < i:
                        t, lec, i = num + t, vistas[0], k
                extra[t].add(lec)
                de_knp.append((corpus, doc, parte, pliegue, frase, i, j, t, lec))
    filas += [x for x in de_knp if len(set(lexico.get(x[7], {})) | extra[x[7]]) >= 2]
    return filas, resumen


def _token_en(inicios, finales, pos):
    k = bisect.bisect_right(inicios, pos) - 1
    return k if k >= 0 and pos < finales[k] else None


def escribir_caracteristicas(lexico, ruta: Path = CARACTERISTICAS) -> dict:
    """Escribe las características de MeCab de train y dev (un TSV comprimido) y devuelve su resumen."""
    from furiedit import readings

    t0 = time.time()
    filas, resumen = _filas_caracteristicas(lexico)
    print(f"   características: {len(filas)} filas que analizar ({time.time() - t0:.0f} s)", flush=True)
    por_frase = defaultdict(list)
    for x in filas:
        por_frase[x[4]].append(x)
    original, cache = readings.tokens, {}
    readings.tokens = lambda t: cache[t] if t in cache else original(t)  # un solo MeCab por frase
    por_corpus, mecab_igual, trozos = Counter(), Counter(), set()
    try:
        with gzip.open(ruta, "wt", encoding="utf-8", newline="\n") as out:
            out.write("\t".join(COLUMNAS) + "\n")
            for n, (frase, grupo) in enumerate(por_frase.items(), 1):
                cache.clear()
                toks = cache[frase] = original(frase)
                segs = readings.add_furigana(frase, usar_modelo=False)
                inicios = [tk.inicio for tk in toks]
                finales = [tk.inicio + len(tk.texto) for tk in toks]
                for corpus, origen, parte, pliegue, _, i, j, t, lec in grupo:
                    k0, k1 = _token_en(inicios, finales, i), _token_en(inicios, finales, j - 1)
                    pal = toks[k0] if k0 is not None else None
                    ant = toks[k0 - 1] if k0 else None
                    sig = toks[k1 + 1] if k1 is not None and k1 + 1 < len(toks) else None
                    kp = _token_en(inicios, finales, i - 1) if i > 0 else None
                    numero = i > 0 and (frase[i - 1] in "0123456789０１２３４５６７８９"
                                        or (kp is not None and kp != k0 and toks[kp].pos2 == "数詞"))
                    mecab = lectura_en(frase, i, j, lambda _: segs)
                    valores = (corpus, origen, parte, pliegue, frase.replace("\t", " "), i, j, t, lec, mecab,
                               pal.texto if pal else "", pal.base if pal else "", pal.tipo if pal else "",
                               pal.pos2 if pal else "", ant.tipo if ant else "BOS", ant.pos2 if ant else "",
                               sig.tipo if sig else "EOS", sig.pos2 if sig else "",
                               int(bool(ant) and ant.tipo == "助詞"), int(numero),
                               int(bool(sig) and sig.base in ("する", "為る")))
                    out.write("\t".join(map(str, valores)) + "\n")
                    por_corpus[(corpus, parte)] += 1
                    mecab_igual[(corpus, parte)] += mecab == lec
                    trozos.add(t)
                if n % 50000 == 0:
                    print(f"   {n} de {len(por_frase)} frases ({time.time() - t0:.0f} s)", flush=True)
    finally:
        readings.tokens = original
    return {"filas": dict(por_corpus), "mecab igual": dict(mecab_igual), "trozos": len(trozos),
            "frases": len(por_frase), "bytes": ruta.stat().st_size, "segundos": time.time() - t0, **resumen}


# ---------------------------------------------------------------- informe


def _pct(a, n):
    return f"{a} ({a / n:.1%})" if n else "—"


def _p(p):
    return f"{p:.3g}" if p >= 0.001 else f"{p:.1e}"


def _fila(nombre, casos, no_comp=()):
    c, k = cuentas(casos), cuentas([x for x in casos if x.candidata])
    n, nk = c.get("n", 0), k.get("n", 0)
    return (f"| {nombre} | {n} | {len(no_comp)} | {_pct(c.get('a', 0), n)} | {_pct(c.get('b', 0), n)} | "
            f"{c.get('gana', 0)} | {c.get('pierde', 0)} | {c.get('las dos bien', 0)} | {c.get('las dos mal', 0)} | "
            f"{_p(c['p'])} | {nk} | {_pct(k.get('a', 0), nk)} | {_pct(k.get('b', 0), nk)} | {k.get('gana', 0)} | "
            f"{k.get('pierde', 0)} | {_p(k['p'])} |")


def _linea(x: Caso) -> str:
    return (f"- {x.efecto}: **{x.palabra}** esperada {'|'.join(x.esperadas)} · MeCab {x.a} · modelo {x.b}"
            f"{' · con candidatas' if x.candidata else ''} — {x.contexto()}")


def agrupadas(capas) -> dict:
    """Las capas con los mismos nombres que la comparación de la 6i (`ESPERADO_6I`)."""
    out = {"capa 3": capas.get("capa 3", []), "capa 4": [x for k in CUATRO for x in capas.get(k, [])],
           "páginas y noticia": [x for k in CUATRO[:5] for x in capas.get(k, [])], "control": capas.get("control", [])}
    for k in CORPUS_TEST.values():
        if k in capas:
            out[k] = capas[k]
    out["todo"] = out["capa 3"] + out["capa 4"] + [x for k in CORPUS_TEST.values() for x in capas.get(k, [])]
    return out


def _f1(v):
    return "—" if v is None else f"{v:.3f}"


def seccion_6i(capas, fallos) -> list[str]:
    """El criterio 5 por capa, el F1 macro y las cifras frente a las de la comparación de la 6i."""
    agr = agrupadas(capas)
    L = ["## RF-11, criterio 5, por capa", "",
         "Hace falta: en la capa 3 y en la capa 4 entera, gana > pierde con p < 0,05; y 0 fallos nuevos en el control.",
         "", "| Punto | Gana / pierde | p | Cumple |", "|---|---|---|---|"]
    for k in ("capa 3", "capa 4"):
        c = cuentas(agr[k])
        ok = c.get("gana", 0) > c.get("pierde", 0) and c["p"] < 0.05
        L.append(f"| {k} | {c.get('gana', 0)} / {c.get('pierde', 0)} | {_p(c['p'])} | {'✔' if ok else '✘'} |")
    L += [f"| control: fallos nuevos | {len(fallos[1])} | — | {'✔' if not fallos[1] else '✘'} |", ""]
    L += ["## F1 macro (palabras con candidatas)", "",
          "Media del acierto de cada lectura de cada palabra (de 0 a 1): una lectura rara (一日 = ついたち) pesa lo mismo "
          "que una frecuente (一日 = いちにち). Si el % de aciertos sube pero el F1 macro baja, el modelo gana con las "
          "lecturas frecuentes a costa de las raras.", "",
          "| Capa | MeCab solo | MeCab + modelo |", "|---|---|---|"]
    for k, v in agr.items():
        L.append(f"| {k} | {_f1(f1_macro(v, 'a'))} | {_f1(f1_macro(v, 'b'))} |")
    L += ["", "## Frente a la comparación de la 6i (SVM lineal de candidatas)", "",
          "Cada celda: **6i / ahora**. La app tiene que dar lo mismo que midió la comparación (`informe_tarea8.md`); "
          "«igual» = mismas palabras, misma mejora neta (y mismos gana / pierde donde se conocen) y el mismo % con un "
          "decimal. Si algo no es igual, la lista de casos de abajo dice cuáles cambian.", "",
          "| Capa | Palabras | MeCab solo | MeCab + modelo | Gana − pierde | Gana / pierde | F1 macro | ¿Igual? |",
          "|---|---|---|---|---|---|---|---|"]
    for k, (n, pa, pb, neta, gp, f1) in ESPERADO_6I.items():
        if k not in agr:
            L.append(f"| {k} | {n} / — | | | | | | no está |")
            continue
        c = cuentas(agr[k])
        m = c.get("n", 0)
        ya = round(100 * c.get("a", 0) / m, 1) if m else None
        yb = round(100 * c.get("b", 0) / m, 1) if m else None
        yneta, ygp = c.get("gana", 0) - c.get("pierde", 0), (c.get("gana", 0), c.get("pierde", 0))
        yf1 = f1_macro(agr[k], "b")
        igual = m == n and yneta == neta and (gp is None or ygp == gp) and ya == pa and yb == pb
        L.append(f"| {k} | {n} / {m} | {pa} / {ya} | {pb} / {yb} | {neta:+d} / {yneta:+d} | "
                 f"{'—' if gp is None else f'{gp[0]}/{gp[1]}'} / {ygp[0]}/{ygp[1]} | {f1:.3f} / {_f1(yf1)} | "
                 f"{'sí' if igual else '**no**'} |")
    return L + [""]


def informe(capas, no_comp, problemas, avisos, otras, fallos, extra, carac=None) -> str:
    L = ["# Banco de pruebas: MeCab solo frente a MeCab + modelo (6i, tarea 6; 6i.1)", "",
         f"Generado por `tests/test_comparacion_mecab_y_modelo.py` el {date.today().isoformat()} ({extra['segundos']:.0f} s "
         "hasta el informe). No se versiona (lleva frases de los corpus y de la prensa). **MeCab solo** = "
         "`add_furigana(usar_modelo=False)`; **MeCab + modelo** = la app: SVM lineal de candidatas (ADR-16; umbral "
         f"{extra['umbral']}, {extra['trozos']} trozos en su léxico); los dos por `render.furiganize_html`, con el "
         "diccionario personal vacío. «Con "
         f"candidatas»: el trozo tiene dos o más lecturas con ≥ {banco.MINIMO} ejemplos cada una en el léxico de la "
         "tarea 12. McNemar exacto, dos colas, sobre gana/pierde.", ""]
    L += ["## Formato y textos de la capa 4", ""]
    L += [f"- Problemas: **{len(problemas)}**" + (" (el test falla al final)." if problemas else ".")]
    L += [f"  - {x}" for x in problemas]
    L += [f"- Avisos: {len(avisos)}"] + [f"  - {x}" for x in avisos]
    L += ["- Etiquetas dentro del editor (el texto se mide sin ellas, como el control): "
          + ("; ".join(f"web{n}: " + (", ".join(f"<{t}> {c}" for t, c in o.most_common()) or "ninguna")
                       for n, o in otras.items()) or "—"), ""]
    if extra.get("capa3 errores"):
        L += [f"- externo.tsv: {len(extra['capa3 errores'])} errores de lectura: {extra['capa3 errores'][:5]}", ""]

    orden = ["capa 3", "web1", "web2", "web3", "web4", "noticia", "control"]
    tot4 = [x for k in ("web1", "web2", "web3", "web4") for x in capas.get(k, [])]
    tot = [x for k in orden for x in capas.get(k, [])]
    corp = [x for k in CORPUS_TEST.values() for x in capas.get(k, [])]
    L += ["## Resumen", "",
          "Columnas: unidades medidas · no comparables (fuera de la cuenta) · aciertos de cada sistema · gana (solo "
          "acierta MeCab + modelo) · pierde (solo acierta MeCab) · las dos bien · las dos mal · p de McNemar; y lo "
          "mismo solo con las palabras con candidatas.", "",
          "| Capa | Palabras | No comp. | MeCab solo | MeCab + modelo | Gana | Pierde | Dos bien | Dos mal | p | "
          "Con cand. | MeCab solo | MeCab + modelo | Gana | Pierde | p |",
          "|---|" + "---|" * 15]
    for k in orden[:5]:
        if k in capas:
            L.append(_fila(k, capas[k], no_comp.get(k, ())))
    L.append(_fila("**capa 4: las cuatro páginas**", tot4))
    for k in orden[5:]:
        if k in capas:
            L.append(_fila(k, capas[k]))
    L.append(_fila("**capa 4 entera (páginas, noticia y control)**", [x for k in CUATRO for x in capas.get(k, [])]))
    L.append(_fila("**total capas 3 y 4 (con noticia y control)**", tot, no_comp.get("capa 3", ())))
    for k in CORPUS_TEST.values():
        if k in capas:
            L.append(_fila(k + f" ({extra.get(k + ' frases', 0)} frases)", capas[k], no_comp.get(k, ())))
    if corp:
        L.append(_fila("**KWDLC + Wikipedia test**", corp,
                       [x for k in CORPUS_TEST.values() for x in no_comp.get(k, ())]))
        L.append(_fila("**todo**", tot + corp, [x for v in no_comp.values() for x in v]))
    L += [""] + [f"- {k}: no está (se salta)." for k in CORPUS_TEST.values() if k not in capas] + [""]
    L += seccion_6i(capas, fallos)

    L += ["## Fallos nuevos del control", "",
          "Lecturas de los textos de control distintas de la referencia que no están en `textos_control_defectos.tsv` "
          "(como `test_ninguna_lectura_falla_salvo_los_defectos_conocidos`).", ""]
    for k, nombre in enumerate(("MeCab solo", "MeCab + modelo")):
        L += [f"**{nombre}: {len(fallos[k])}**", ""] + [
            f"- {x.fuente}: **{x.palabra}** esperada {'|'.join(x.esperadas)} · sale {x.a} — {x.contexto()}"
            for x in fallos[k]] + [""]

    L += ["## Casos en que los dos sistemas no coinciden", ""]
    for k in orden:
        if k not in capas:
            continue
        dif = [x for x in capas[k] if x.a != x.b]
        L += [f"### {k} ({len(dif)})", ""] + [_linea(x) for x in dif] + [""]
    for k in CORPUS_TEST.values():
        if k not in capas:
            continue
        dif = [x for x in capas[k] if x.a != x.b]
        por = defaultdict(Counter)
        for x in dif:
            por[x.palabra][x.efecto] += 1
        L += [f"### {k} ({len(dif)}; los {min(MAX_LISTA, len(dif))} primeros)", ""] + [_linea(x) for x in dif[:MAX_LISTA]]
        L += ["", f"**Por palabra ({len(por)}):** " + " · ".join(
            f"{p} {sum(c.values())} (" + ", ".join(f"{e} {n}" for e, n in c.most_common()) + ")"
            for p, c in sorted(por.items(), key=lambda x: -sum(x[1].values()))), ""]

    L += ["## No comparables", "",
          "La app pone una lectura que abarca texto sin anotar (capa 3: más que la palabra marcada; KWDLC y Wikipedia: "
          "por ejemplo la cifra de 1日, que JUMAN no anota). No cuentan en ninguno de los dos sistemas.", ""]
    for k, v in no_comp.items():
        L += [f"**{k}: {len(v)}**" + (" (los 20 primeros)" if len(v) > 20 else ""), ""] + [
            f"- **{x.palabra}** esperada {'|'.join(x.esperadas)} · MeCab {x.a} · modelo {x.b} — {x.contexto()}"
            for x in v[:20]] + [""]

    L += ["## Características de MeCab (para reentrenar el modelo)", ""]
    if carac is None:
        L += ["No se escriben: hace falta `FURIEDIT_CARACTERISTICAS=1` (o se escriben después de este informe y, si no "
              "aparecen aquí, algo falló al escribirlas)."]
    elif "error" in carac:
        L += [f"No se escribieron: {carac['error']}"]
    else:
        L += [f"- Archivo: `ml/datos/{CARACTERISTICAS.name}` ({carac['bytes'] / 1e6:.1f} MB), {carac['segundos']:.0f} s; "
              f"columnas: {', '.join(COLUMNAS)}.",
              f"- Filas: **{sum(carac['filas'].values())}** de {carac['frases']} frases; trozos distintos: "
              f"{carac['trozos']}. Aozora: tope de {TOPE_AOZORA} por (parte, trozo, lectura), semilla {banco.SEMILLA} "
              f"({carac.get('aozora: ejemplos de train y dev', 0)} ejemplos de train y dev antes del tope).", "",
              "| Corpus | Parte | Filas | Lectura de MeCab = referencia |", "|---|---|---|---|"]
        for (c, p), n in sorted(carac["filas"].items()):
            L.append(f"| {c} | {p} | {n} | {_pct(carac['mecab igual'][(c, p)], n)} |")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- el test


@pytest.mark.mecab
@pytest.mark.lento
@pytest.mark.datos
@pytest.mark.skipif(not cand.LEXICO.exists(), reason="falta ml/datos/candidatas_lexico.json.gz (tarea 12)")
def test_informe_de_la_comparacion(monkeypatch):
    """RF-11, criterio 5: los dos sistemas en las capas 3 y 4, el control y el test de KWDLC y Wikipedia."""
    pytest.importorskip("fugashi")
    from furiedit import modelo, readings

    monkeypatch.setattr(readings._default_analyzer, "_dictionary", readings.PersonalDictionaryService())  # el diccionario del usuario no cuenta
    t0 = time.time()
    lexico = cand.cargar_lexico(cand.LEXICO)
    amb = _amb(lexico)
    m = modelo.cargar()
    capas, no_comp, fallos = {}, {}, ([], [])
    extra = {"umbral": m.umbral if m else "— (sin modelo)", "trozos": len(m.lexico) if m else 0}

    print("1/6 formato…", flush=True)
    paginas, problemas, avisos = comprobar_paginas()
    noticia = cand.leer_textos(NOTICIA) if NOTICIA.exists() else {}
    problemas += errores_anotacion(NOTICIA.name, noticia) if noticia else [f"falta {NOTICIA.name}"]
    textos_control = control.textos()
    problemas += errores_anotacion("textos de control", textos_control)

    print("2/6 capa 3…", flush=True)
    capas["capa 3"], no_comp["capa 3"], extra["capa3 errores"] = medir_capa3(amb)

    print("3/6 capa 4 y control…", flush=True)
    for n, (ps, _) in paginas.items():
        capas[f"web{n}"] = medir_textos(f"web{n}", ps, amb)
    capas["noticia"] = medir_textos("noticia", [p for v in noticia.values() for p in v], amb)
    defectos = control.defectos()
    capas["control"] = [x for clave, ps in textos_control.items()
                        for x in medir_textos(clave, ps, amb, defectos, clave, fallos)]

    print("4/6 test de KWDLC y Wikipedia…", flush=True)
    for corpus, nombre in CORPUS_TEST.items():
        if knp.ZIPS[corpus].exists():
            capas[nombre], no_comp[nombre], extra[nombre + " frases"] = medir_corpus(corpus, amb)

    print("5/6 informe…", flush=True)
    extra["segundos"] = time.time() - t0
    otras = {n: o for n, (_, o) in paginas.items()}
    banco.BANCO.mkdir(parents=True, exist_ok=True)
    INFORME.write_text(informe(capas, no_comp, problemas, avisos, otras, fallos, extra), encoding="utf-8")
    print(f"   escrito {INFORME}", flush=True)

    carac = None
    if os.environ.get("FURIEDIT_CARACTERISTICAS") == "1":
        print("6/6 características de MeCab (para reentrenar)…", flush=True)
        if not cand.EJEMPLOS.exists() or not banco.PARTICION.exists():
            carac = {"error": "faltan candidatas_ejemplos.tsv.gz o la partición congelada"}
        else:
            carac = escribir_caracteristicas(lexico)
        INFORME.write_text(informe(capas, no_comp, problemas, avisos, otras, fallos, extra, carac), encoding="utf-8")
        print(f"   escrito {CARACTERISTICAS} y rehecho {INFORME.name} ({time.time() - t0:.0f} s)", flush=True)
    else:
        print("6/6 características: no (FURIEDIT_CARACTERISTICAS=1 para escribirlas)", flush=True)

    assert not problemas, f"{len(problemas)} problemas de formato o de texto (ver {INFORME.name}): {problemas[:3]}"
    assert carac is None or "error" not in carac, carac.get("error")
