"""Shared helpers for the page-mode tests; not a test itself."""
import io
import pathlib
import random
import re
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[1]

POR_DEFECTO = ROOT / "src/furiganar/ui/editor.html"
PX_POR_MM = 96 / 25.4

PAGINAS = [
    ("A4", 210, 297, 15),
    ("A5", 148, 210, 15),
    ("B6 JIS", 128, 182, 12),
]


SENTENCES = [
    "今日は朝から天気がよく、公園まで散歩に出かけた。",
    "駅前の図書館で、友達と一緒に漢字の勉強をした。",
    "電車の窓から見える山と川の景色は、季節ごとに少しずつ変わっていく。",
    "先生から届いた手紙には、春の桜の話が書いてあった。",
    "雨の日は家で料理をして、新聞をゆっくり読むことにしている。",
    "海の近くの町に住んでいたころ、毎朝早く起きて浜辺を歩いた。",
    "小さな店の主人は、いつも静かな声で客に話しかける。",
    "夜になると、通りの灯りが一つずつともり始める。",
    "古い地図を広げて、まだ行ったことのない場所を探してみた。",
    "机の上には、読みかけの本と冷めたお茶が置いてある。",
    "昼過ぎに短い会議があり、来月の予定について話し合った。",
    "祖母の家の庭には、毎年同じ時期に白い花が咲く。",
    "週末は自転車に乗って、隣の町の市場まで行くつもりだ。",
    "長い坂道を上りきると、遠くに海が光って見えた。",
    "子どもたちは校庭で、日が暮れるまでボールを追いかけていた。",
    "新しい言葉を覚えるには、声に出して何度も読むのがいちばんだ。",
    "駅のホームで、次の電車を待ちながら手帳に予定を書き込んだ。",
    "秋の終わりには、山の木々が赤や黄色に色づく。",
    "久しぶりに会った友達は、少しも変わっていなかった。",
    "夕食のあと、家族で小さな音楽会を開いた。",
]

READINGS = {
    "今日": "きょう", "朝": "あさ", "天気": "てんき", "公園": "こうえん", "散歩": "さんぽ",
    "駅前": "えきまえ", "図書館": "としょかん", "友達": "ともだち", "一緒": "いっしょ",
    "漢字": "かんじ", "勉強": "べんきょう", "電車": "でんしゃ", "窓": "まど", "景色": "けしき",
    "季節": "きせつ", "先生": "せんせい", "手紙": "てがみ", "春": "はる", "桜": "さくら",
    "雨": "あめ", "料理": "りょうり", "新聞": "しんぶん", "海": "うみ", "町": "まち",
    "毎朝": "まいあさ", "浜辺": "はまべ", "主人": "しゅじん", "客": "きゃく", "夜": "よる",
    "地図": "ちず", "場所": "ばしょ", "机": "つくえ", "本": "ほん", "会議": "かいぎ",
    "来月": "らいげつ", "予定": "よてい", "祖母": "そぼ", "庭": "にわ", "毎年": "まいとし",
    "時期": "じき", "花": "はな", "週末": "しゅうまつ", "自転車": "じてんしゃ", "市場": "いちば",
    "坂道": "さかみち", "校庭": "こうてい", "言葉": "ことば", "声": "こえ", "手帳": "てちょう",
    "秋": "あき", "木々": "きぎ", "家族": "かぞく", "音楽会": "おんがくかい", "夕食": "ゆうしょく",
}
_WORDS = re.compile("|".join(sorted(map(re.escape, READINGS), key=len, reverse=True)))


def _con_furigana(text):
    return _WORDS.sub(lambda m: f"<ruby>{m[0]}<rt>{READINGS[m[0]]}</rt></ruby>", text)


def _parrafo(azar, minimo, maximo, furigana=False):
    text = "".join(azar.choice(SENTENCES) for _ in range(azar.randint(minimo, maximo)))
    return f"<div>{_con_furigana(text) if furigana else text}</div>"


def _only_paragraphs(azar, n=45):
    return "".join(_parrafo(azar, 2, 5) for _ in range(n))


def _con_titulos(azar):
    partes = []
    for s in range(1, 6):
        partes.append(f'<div class="e-titulo1">第{s}章　季節の便り</div>')
        for t in range(1, 3):
            partes.append(f'<div class="e-titulo2">{s}・{t}　小さな出来事</div>')
            partes += [_parrafo(azar, 2, 5) for _ in range(azar.randint(2, 5))]
        partes.append("<div><br></div>")
    return "".join(partes)


def _with_plain_furigana(azar):
    return "".join(_parrafo(azar, 2, 5, furigana=True) for _ in range(45))


def _parrafos_lengths(azar):
    return "".join(_parrafo(azar, 35, 45) for _ in range(4))


def _con_saltos(azar):
    partes = []
    for s in range(4):
        if s:
            partes.append('<div class="salto"></div>')
        if s % 2:
            partes.append(f'<div class="e-titulo2">第{s}節</div>')
        partes += [_parrafo(azar, 2, 5) for _ in range(azar.randint(8, 20))]
    return "".join(partes)


def _length(azar):
    """Mixed content about 30 A4 pages long: shows whether the drift accumulates."""
    partes = []
    for s in range(1, 13):
        partes.append(f'<div class="e-titulo1">第{s}章</div>')
        partes += [_parrafo(azar, 2, 6, furigana=s % 2 == 0) for _ in range(azar.randint(12, 18))]
        partes.append(_parrafo(azar, 20, 30))
    return "".join(partes)


def texts():
    """{name: html}. The first five define the criterion; "largo" is informative."""
    azar = random.Random(6801)
    return {
        "solo párrafos": _only_paragraphs(azar),
        "con títulos": _con_titulos(azar),
        "con furigana": _with_plain_furigana(azar),
        "párrafos muy largos": _parrafos_lengths(azar),
        "con salto manual": _con_saltos(azar),
        "largo (informativo)": _length(azar),
    }


CRITERIO = list(texts())[:5]


def css_page_mode(ancho_mm, margen_mm):
    util = ancho_mm - 2 * margen_mm
    return f"""
  #editor {{ inline-size: {util}mm !important; padding: 0 !important;
             min-block-size: 0 !important; margin: 0 auto !important; }}
  .salto {{ break-after: page; border-top: 1px dashed #999; }}
  @media print {{ .salto {{ border: 0; height: 0; margin: 0; }} }}
"""


JS_PAGINAS = r"""
([alto, forzar]) => {
  // alto = sheet usable height (without margins) in CSS px. Returns the
  // document's lines ({texto, bloque}) and the index of the first line of each
  // page. With forzar = false it does not touch the DOM (approach B). With
  // forzar = true (fallback plan, ONLY in the copy being printed) it writes
  // each break with break-before: page, splitting the paragraph if the break
  // falls inside it.
  const t0 = performance.now();
  const rango = document.createRange();
  const EPS = 1 / 64;  // Chromium's layout unit

  function rectLetra(nodo, i) {
    rango.setStart(nodo, i);
    rango.setEnd(nodo, i + 1);
    return rango.getBoundingClientRect();
  }
  // Chunks of a text node, one per line: binary search of the last character
  // still on the same line as the first one.
  function trozosDe(nodo, trozos) {
    const n = nodo.length;
    let i = 0;
    while (i < n) {
      const r0 = rectLetra(nodo, i);
      let lo = i, hi = n - 1;
      while (lo < hi) {
        const m = (lo + hi + 1) >> 1;
        if (rectLetra(nodo, m).top < r0.bottom - 1) lo = m; else hi = m - 1;
      }
      rango.setStart(nodo, i);
      rango.setEnd(nodo, lo + 1);
      const r = rango.getBoundingClientRect();
      trozos.push({texto: nodo.data.slice(i, lo + 1), arriba: r.top, abajo: r.bottom, nodo, ini: i});
      i = lo + 1;
    }
  }
  // Lines of a paragraph, with its line-box boundaries: the first starts at
  // the top of the paragraph content, the last ends at the bottom, and between
  // two lines the boundary is halfway between their characters.
  function lineasDe(bloque) {
    const caja = bloque.getBoundingClientRect();
    const est = getComputedStyle(bloque);
    const T = caja.top + parseFloat(est.borderTopWidth) + parseFloat(est.paddingTop);
    const B = caja.bottom - parseFloat(est.borderBottomWidth) - parseFloat(est.paddingBottom);
    const trozos = [];
    const paseo = document.createTreeWalker(bloque, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => n.parentElement.closest("rt, rp")
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
    });
    for (let n; (n = paseo.nextNode());) trozosDe(n, trozos);
    const grupos = [];
    for (const t of trozos) {
      const g = grupos[grupos.length - 1];
      if (g && (t.arriba + t.abajo) / 2 < g.abajo) {
        g.texto += t.texto;
        g.arriba = Math.min(g.arriba, t.arriba);
        g.abajo = Math.max(g.abajo, t.abajo);
      } else {
        grupos.push({...t});
      }
    }
    if (!grupos.length) return [{texto: "", arriba: T, abajo: B}];
    const ls = grupos.map((g, i) => ({
      texto: g.texto, nodo: g.nodo, ini: g.ini,
      arriba: i ? (grupos[i - 1].abajo + g.arriba) / 2 : T,
      abajo: i + 1 < grupos.length ? (g.abajo + grupos[i + 1].arriba) / 2 : B,
    }));
    // Halfway between characters is off by half a pixel. If all lines measure
    // almost the same (the usual case: one font size), the paragraph height is
    // split evenly, which is exact.
    const alto = (B - T) / ls.length;
    if (ls.every((l) => Math.abs(l.abajo - l.arriba - alto) < 2)) {
      ls.forEach((l, i) => { l.arriba = T + i * alto; l.abajo = T + (i + 1) * alto; });
    }
    return ls;
  }

  // All lines, with their paragraph and its orphan and widow rules.
  const lineas = [];
  let forzado = false;
  Array.from(editor.children).forEach((bloque, b) => {
    if (bloque.classList.contains("salto")) { forzado = true; return; }
    const est = getComputedStyle(bloque);
    const ls = lineasDe(bloque);
    ls.forEach((l, i) => lineas.push({
      ...l, bloque: b, i, n: ls.length, forzado: forzado && i === 0,
      margen: i === 0 ? parseFloat(est.marginTop) : 0,
      huerfanas: parseInt(est.orphans) || 1, viudas: parseInt(est.widows) || 1,
    }));
    forzado = false;
  });

  // Page splitting, with Chromium's print rules: after a natural break the
  // page starts at the top of the line box (the margin before the paragraph is
  // lost); on the first page and after a manual break the margin is kept.
  const paginas = [];
  let p0 = null;
  for (let k = 0; k < lineas.length; k++) {
    const l = lineas[k];
    if (p0 === null || l.forzado) {
      p0 = l.arriba - l.margen;
      paginas.push(k);
    } else if (l.abajo - p0 > alto + EPS) {
      const primera = k - l.i;          // first line of this paragraph
      let quedan = l.i;                 // lines of the paragraph that stay
      if (quedan > 0) {
        // As Chromium does: orphans first; widows are only
        // honoured if that does not leave an orphan.
        if (quedan < l.huerfanas) quedan = 0;
        else if (l.n - quedan < l.viudas && l.n - l.viudas >= l.huerfanas) quedan = l.n - l.viudas;
        // If the paragraph started on this same page it cannot be moved whole:
        // it is cut where it does not fit, without rules.
        if (quedan === 0 && paginas[paginas.length - 1] === primera) quedan = l.i;
      }
      k = primera + quedan;
      p0 = lineas[k].arriba;
      paginas.push(k);
    }
  }
  const ms = performance.now() - t0;
  if (forzar) forzarSaltos(lineas, paginas);
  return {
    lineas: lineas.map((l) => ({texto: l.texto, bloque: l.bloque})),
    paginas,
    ms,
  };

  // Fallback plan: each page starts where the calculation says. If the break
  // falls inside a paragraph, the rest of the paragraph moves to another equal
  // <div> (extractContents also splits open formatting tags) without first-line
  // indent; the last line of the first half stays justified if the paragraph
  // was. Orphans and widows were already applied by the calculation: Chromium
  // must not move anything else.
  function forzarSaltos(lineas, paginas) {
    const bloques = Array.from(editor.children);
    const cortes = paginas.slice(1).map((k) => lineas[k]).reverse();  // back to front
    for (const l of cortes) {
      if (l.forzado) continue;  // there is already a manual break
      const bloque = bloques[l.bloque];
      // After a forced break Chromium keeps the top margin; in the calculation
      // (natural break) it was lost: remove it by hand.
      if (l.i === 0 || !l.nodo) {
        bloque.style.breakBefore = "page";
        bloque.style.marginBlockStart = "0";
        continue;
      }
      const r = document.createRange();
      r.setStart(l.nodo, l.ini);
      r.setEndAfter(bloque.lastChild);
      const resto = bloque.cloneNode(false);
      resto.append(r.extractContents());
      resto.style.breakBefore = "page";
      resto.style.marginBlockStart = "0";
      resto.style.textIndent = "0";
      if (getComputedStyle(bloque).textAlign === "justify") bloque.style.textAlignLast = "justify";
      bloque.after(resto);
    }
    const st = document.createElement("style");
    st.textContent = "#editor > * { orphans: 1; widows: 1; }";
    document.head.append(st);
  }
}
"""


_INVISIBLES = {"\u200b", "\ufeff"}


def normalize(text):
    """Comparable text: NFKC (the PDF sometimes gives radicals ⽇ instead of 日) and without spaces or invisible characters (cursor anchors are U+200B)."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if not c.isspace() and c not in _INVISIBLES)


def _same_text(pdf, doc):
    """Equal character by character. Some PDF readers give a block radical U+2E80–U+2EFF (⻑ ⻩) instead of the kanji (長 黄) and NFKC does not convert them: there any character is accepted, because what matters is counting well."""
    return len(pdf) == len(doc) and all(
        a == b or "\u2e80" <= a <= "\u2eff" for a, b in zip(pdf, doc))


def compare(calculo, pdf_page_texts):
    """Compares the calculation against the text of each PDF page."""
    inicios = []
    total = 0
    for line in calculo["lineas"]:
        inicios.append(total)
        total += len(normalize(line["texto"]))
    doc_text = "".join(normalize(l["texto"]) for l in calculo["lineas"])
    paginas_pdf = [normalize(t) for t in pdf_page_texts]
    integro = _same_text("".join(paginas_pdf), doc_text)

    def line_letter(k):
        return inicios[k] if k < len(inicios) else total

    calc = [line_letter(k) for k in calculo["paginas"]]
    real, acum = [], 0
    for t in paginas_pdf:
        real.append(acum)
        acum += len(t)

    def lineas_entre(a, b):
        a, b = min(a, b), max(a, b)
        return sum(1 for k, x in enumerate(inicios)
                   if a <= x < b and normalize(calculo["lineas"][k]["texto"]))

    detalle, desvio = [], 0
    for p in range(max(len(calc), len(real))):
        if p < len(calc) and p < len(real):
            d = lineas_entre(calc[p], real[p])
        else:
            d = lineas_entre(calc[p] if p < len(calc) else real[p], total)
        desvio = max(desvio, d)
        primera = calculo["paginas"][p] if p < len(calc) else None
        detalle.append({
            "pagina": p + 1,
            "calculo": calculo["lineas"][primera]["texto"][:16] if primera is not None else "—",
            "pdf": paginas_pdf[p][:16] if p < len(real) else "—",
            "desvio": d,
        })
    return {
        "paginas_calc": len(calc),
        "paginas_pdf": len(real),
        "desvio_max": desvio,
        "coincide": len(calc) == len(real) and desvio == 0,
        "integro": integro,
        "detalle": detalle,
    }


def criterion(resultados):
    """Criterion: identical pages in 4 of 5 texts and at most one line of deviation."""
    cinco = [resultados[n] for n in CRITERIO]
    return sum(r["coincide"] for r in cinco) >= 4 and max(r["desvio_max"] for r in cinco) <= 1


def table(resultados, titulo):
    filas = [f"### {titulo}", "",
             "| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide |"
             " B con el alto real | Plan de reserva |",
             "|---|---|---|---|---|---|---|"]

    def corto(r):
        if r is None:
            return "—"
        return f"{r['paginas_calc']}/{r['paginas_pdf']} págs., desvío {r['desvio_max']}"

    for name, r in resultados.items():
        extra = "" if r["integro"] else " (texto del PDF incompleto)"
        filas.append(f"| {name} | {r['paginas_calc']} | {r['paginas_pdf']} | "
                     f"{r['desvio_max']} | {'sí' if r['coincide'] else 'no'}{extra} | "
                     f"{corto(r.get('real'))} | {corto(r.get('reserva'))} |")
    return "\n".join(filas)


CUERPO_PAGE = "".join(f"<div>第{i}段落。" + "あいうえおかきくけこ" * 30 + "</div>" for i in range(40))


def pdf_numbers(pdf, margen_pt=45):
    """Per page: (text, x, y) of whatever is in the top and bottom bands."""
    from pypdf import PdfReader
    salida = []
    for p in PdfReader(io.BytesIO(pdf)).pages:
        alto = float(p.mediabox.height)
        trozos = []

        def visita(t, cm, tm, _font, _tam, trozos=trozos):
            if t.strip():
                t = "".join(unicodedata.normalize("NFKC", c) if "\u2f00" <= c <= "\u2fdf" else c
                            for c in t)
                x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
                y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                trozos.append((t.strip(), round(x, 1), round(y, 1)))
        p.extract_text(visitor_text=visita)
        salida.append({
            "abajo": "".join(t for t, _x, y in trozos if y < margen_pt),
            "arriba": "".join(t for t, _x, y in trozos if y > alto - margen_pt),
            "x": [x for _t, x, y in trozos if y < margen_pt or y > alto - margen_pt],
            "ancho": float(p.mediabox.width),
            "primera_y": max((y for _t, _x, y in trozos if margen_pt <= y <= alto - margen_pt),
                             default=None),
            "alto": alto,
        })
    return salida


CASOS_PAGE = [
    ("@bottom-center con counter(page)",
     "@page { @bottom-center { content: counter(page) } }",
     lambda r: [p["abajo"] for p in r[:3]] == ["1", "2", "3"]
     and all(abs(x - p["ancho"] / 2) < 15 for p in r for x in p["x"][:1])),
    ("counter(page, cjk-decimal): 一 二 … 一〇",
     "@page { @bottom-center { content: counter(page, cjk-decimal) } }",
     lambda r: [p["abajo"] for p in r[:3]] == ["一", "二", "三"] and r[9]["abajo"] == "一〇"),
    ("counter(page, japanese-informal): 一 二 … 十 十一",
     "@page { @bottom-center { content: counter(page, japanese-informal) } }",
     lambda r: [p["abajo"] for p in r[:3]] == ["一", "二", "三"]
     and r[9]["abajo"] == "十" and r[10]["abajo"] == "十一"),
    ("@counter-style de ancho completo: １ ２ ３",
     "@counter-style ancho { system: numeric; symbols: '０' '１' '２' '３' '４' '５' '６' '７' '８' '９' }"
     " @page { @bottom-center { content: counter(page, ancho) } }",
     lambda r: [p["abajo"] for p in r[:3]] == ["１", "２", "３"] and r[9]["abajo"] == "１０"),
    ("empezar en N: @page :first { counter-set: page 5 }",
     "@page { @bottom-center { content: counter(page) } } @page :first { counter-set: page 5 }",
     lambda r: [p["abajo"] for p in r[:3]] == ["5", "6", "7"]),
    ("sin número en la portada: @page :first { … content: none }",
     "@page { @bottom-center { content: counter(page) } }"
     " @page :first { @bottom-center { content: none } }",
     lambda r: [p["abajo"] for p in r[:3]] == ["", "2", "3"]),
    ("prefijo y sufijo: «- 1 -»",
     "@page { @bottom-center { content: '- ' counter(page) ' -' } }",
     lambda r: r[0]["abajo"] == "-1-"),
    ("«1 / N» con counter(pages)",
     "@page { @bottom-right { content: counter(page) ' / ' counter(pages) } }",
     lambda r: r[0]["abajo"] == f"1/{len(r)}" and r[0]["x"][0] > r[0]["ancho"] * 0.7),
    ("arriba al centro (@top-center)",
     "@page { @top-center { content: counter(page) } }",
     lambda r: r[0]["arriba"] == "1" and r[0]["abajo"] == ""),
    ("abajo a la izquierda (@bottom-left)",
     "@page { @bottom-left { content: counter(page) } }",
     lambda r: r[0]["abajo"] == "1" and r[0]["x"][0] < r[0]["ancho"] * 0.3),
]


JS_VIEW = """() => {
  // With zoom (page mode) the on-screen boxes are enlarged.
  const c = resultadoPaginas, z = zoomEfectivo(), m0 = medidasHoja();
  const m = {margen: m0.margen * z, util: m0.util * z};
  const hojas = [...document.querySelectorAll('#hojas .hoja')].map((h) => h.getBoundingClientRect());
  const inicio = c.paginas.concat([c.lineas.length]);
  let malas = 0, peor = 0, ejemplo = '';
  for (let k = 0; k < c.paginas.length; k++) {
    const arriba = hojas[k].top + m.margen, abajo = arriba + m.util;
    for (let j = inicio[k]; j < inicio[k + 1]; j++) {
      const l = c.lineas[j];
      if (!l.nodo) continue;
      let r;
      if (l.nodo.nodeName === 'BR') r = l.nodo.getBoundingClientRect();
      else { const g = document.createRange(); g.setStart(l.nodo, l.ini); g.setEnd(l.nodo, l.ini + 1); r = g.getBoundingClientRect(); }
      const fuera = Math.max(arriba - r.top, r.bottom - abajo);
      if (fuera > 0.5) { malas++; if (fuera > peor) { peor = fuera; ejemplo = `hoja ${k + 1}, «${l.texto.slice(0, 8)}»`; } }
    }
  }
  const huecos = hojas.slice(1).map((h, k) => h.top - hojas[k].bottom);
  return {hojas: hojas.length, calculadas: c.p0.length, malas, peor, ejemplo,
          huecos: huecos.every((h) => Math.abs(h - HUECO_HOJAS * z) < 1.01 * z),
          primera: hojas.length ? hojas[0].top + document.scrollingElement.scrollTop : null};
}"""


JS_NUMEROS = """() => {
  // With zoom (page mode) the on-screen boxes are enlarged.
  const z = zoomEfectivo();
  return [...document.querySelectorAll('#numeros .hoja')].map((h) => {
    const n = h.querySelector('.numero'); const caja = h.getBoundingClientRect();
    if (!n) return {texto: '', lado: '', x: null};
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect();
    return {texto: n.textContent, lado: n.classList.contains('abajo') ? 'abajo' : 'arriba',
            x: (r.left - caja.left) / z * 25.4 / 96};
  });
}"""
