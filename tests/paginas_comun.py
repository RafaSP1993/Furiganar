"""Lo que comparten las pruebas del modo página: no es un test (H-15, 6i.2 F3.5).

Los textos de prueba, el CSS del editor en modo página, el script del enfoque B
(`JS_PAGINAS`), la comparación con el PDF (`comparar`, `criterio`, `tabla`), lo
que se mira en la pantalla (`JS_VISTA`, `JS_NUMEROS`) y `@page` con sus casos
(`CUERPO_PAGE`, `numeros_de_pdf`, `CASOS_PAGE`). Python puro: sin Playwright ni
Qt. Lo usan `estudio_modo_pagina.py` y `chrome/prueba_modo_pagina.py` (Chrome) y
`test_modo_pagina_qt.py` y `test_pantalla_igual_al_pdf_qt.py` (Qt). Antes vivía
en `estudio_modo_pagina.py` (y `JS_VISTA` y `JS_NUMEROS`, en
`prueba_modo_pagina.py`), y las pruebas se importaban entre sí.
"""
import io
import pathlib
import random
import re
import unicodedata

RAIZ = pathlib.Path(__file__).resolve().parents[1]

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
PX_POR_MM = 96 / 25.4

# Tamaños de página probados: (nombre, ancho mm, alto mm, margen mm). El primero
# es el de la exportación actual (A4 con 15 mm) y es el que decide el criterio;
# los otros dos son para ver si el resultado depende del tamaño.
PAGINAS = [
    ("A4", 210, 297, 15),
    ("A5", 148, 210, 15),
    ("B6 JIS", 128, 182, 12),
]

# ---------------------------------------------------------------------------
# Textos de prueba. Frases propias, repartidas con una semilla fija para que el
# resultado sea siempre el mismo.
# ---------------------------------------------------------------------------

FRASES = [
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

LECTURAS = {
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
_PALABRAS = re.compile("|".join(sorted(map(re.escape, LECTURAS), key=len, reverse=True)))


def _con_furigana(texto):
    return _PALABRAS.sub(lambda m: f"<ruby>{m[0]}<rt>{LECTURAS[m[0]]}</rt></ruby>", texto)


def _parrafo(azar, minimo, maximo, furigana=False):
    texto = "".join(azar.choice(FRASES) for _ in range(azar.randint(minimo, maximo)))
    return f"<div>{_con_furigana(texto) if furigana else texto}</div>"


def _solo_parrafos(azar, n=45):
    return "".join(_parrafo(azar, 2, 5) for _ in range(n))


def _con_titulos(azar):
    partes = []
    for s in range(1, 6):
        partes.append(f'<div class="e-titulo1">第{s}章　季節の便り</div>')
        for t in range(1, 3):
            partes.append(f'<div class="e-titulo2">{s}・{t}　小さな出来事</div>')
            partes += [_parrafo(azar, 2, 5) for _ in range(azar.randint(2, 5))]
        partes.append("<div><br></div>")  # párrafo vacío entre capítulos
    return "".join(partes)


def _con_furigana_texto(azar):
    return "".join(_parrafo(azar, 2, 5, furigana=True) for _ in range(45))


def _parrafos_largos(azar):
    return "".join(_parrafo(azar, 35, 45) for _ in range(4))


def _con_saltos(azar):
    partes = []
    for s in range(4):
        if s:
            partes.append('<div class="salto"></div>')
        if s % 2:  # un título justo después del salto: su margen se conserva
            partes.append(f'<div class="e-titulo2">第{s}節</div>')
        partes += [_parrafo(azar, 2, 5) for _ in range(azar.randint(8, 20))]
    return "".join(partes)


def _largo(azar):
    """Texto de unas 30 páginas A4 con todo mezclado: para ver si el desvío se acumula."""
    partes = []
    for s in range(1, 13):
        partes.append(f'<div class="e-titulo1">第{s}章</div>')
        partes += [_parrafo(azar, 2, 6, furigana=s % 2 == 0) for _ in range(azar.randint(12, 18))]
        partes.append(_parrafo(azar, 20, 30))
    return "".join(partes)


def textos():
    """{nombre: html}. Los cinco primeros deciden el criterio; «largo» es informativo."""
    azar = random.Random(6801)
    return {
        "solo párrafos": _solo_parrafos(azar),
        "con títulos": _con_titulos(azar),
        "con furigana": _con_furigana_texto(azar),
        "párrafos muy largos": _parrafos_largos(azar),
        "con salto manual": _con_saltos(azar),
        "largo (informativo)": _largo(azar),
    }


CRITERIO = list(textos())[:5]

# ---------------------------------------------------------------------------
# Lo que se añade a la página para la prueba: el editor con el ancho útil de la
# hoja (modo página) y el salto de página manual de la fase 6g.
# ---------------------------------------------------------------------------


def css_modo_pagina(ancho_mm, margen_mm):
    util = ancho_mm - 2 * margen_mm
    return f"""
  #editor {{ inline-size: {util}mm !important; padding: 0 !important;
             min-block-size: 0 !important; margin: 0 auto !important; }}
  .salto {{ break-after: page; border-top: 1px dashed #999; }}
  @media print {{ .salto {{ border: 0; height: 0; margin: 0; }} }}
"""


# ---------------------------------------------------------------------------
# El script de B: calcula dónde empieza cada página midiendo las líneas.
# ---------------------------------------------------------------------------

JS_PAGINAS = r"""
([alto, forzar]) => {
  // alto = alto útil de la hoja (sin márgenes) en px CSS. Devuelve las líneas
  // del documento ({texto, bloque}) y el índice de la primera línea de cada
  // página. Con forzar = false no toca el DOM (enfoque B). Con forzar = true
  // (plan de reserva, SOLO en la copia que se imprime) deja escrito cada salto
  // con break-before: page, partiendo el párrafo si el salto cae dentro.
  const t0 = performance.now();
  const rango = document.createRange();
  const EPS = 1 / 64;  // unidad de maquetación de Chromium

  function rectLetra(nodo, i) {
    rango.setStart(nodo, i);
    rango.setEnd(nodo, i + 1);
    return rango.getBoundingClientRect();
  }
  // Trozos de un nodo de texto, uno por línea: búsqueda binaria de la última
  // letra que sigue en la misma línea que la primera.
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
  // Líneas de un párrafo, con los límites de su caja de línea: la primera
  // empieza arriba del contenido del párrafo, la última acaba abajo, y entre
  // dos líneas el límite está a medio camino entre sus letras.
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
    // El medio camino entre letras falla por medio píxel. Si todas las líneas
    // miden casi lo mismo (lo normal: un tamaño de letra), se reparte el alto
    // del párrafo a partes iguales, que es exacto.
    const alto = (B - T) / ls.length;
    if (ls.every((l) => Math.abs(l.abajo - l.arriba - alto) < 2)) {
      ls.forEach((l, i) => { l.arriba = T + i * alto; l.abajo = T + (i + 1) * alto; });
    }
    return ls;
  }

  // Todas las líneas, con su párrafo y las reglas de huérfanas y viudas de él.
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

  // Reparto en páginas, con las reglas de Chromium al imprimir: tras un salto
  // natural la página empieza arriba de la caja de línea (el margen de antes
  // del párrafo se pierde); en la primera página y tras un salto manual el
  // margen se conserva.
  const paginas = [];
  let p0 = null;
  for (let k = 0; k < lineas.length; k++) {
    const l = lineas[k];
    if (p0 === null || l.forzado) {
      p0 = l.arriba - l.margen;
      paginas.push(k);
    } else if (l.abajo - p0 > alto + EPS) {
      const primera = k - l.i;          // primera línea de este párrafo
      let quedan = l.i;                 // líneas del párrafo que se quedan
      if (quedan > 0) {
        // Como hace Chromium (medido en la 6h.1): primero las huérfanas; las
        // viudas solo se respetan si al hacerlo no queda una huérfana.
        if (quedan < l.huerfanas) quedan = 0;
        else if (l.n - quedan < l.viudas && l.n - l.viudas >= l.huerfanas) quedan = l.n - l.viudas;
        // Si el párrafo empezó en esta misma página no se puede mover entero:
        // entonces se corta donde no cabe, sin reglas.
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

  // Plan de reserva: cada página empieza donde dice el cálculo. Si el salto
  // cae dentro de un párrafo, el resto del párrafo pasa a otro <div> igual
  // (extractContents parte también las etiquetas de formato abiertas) sin
  // sangría de primera línea; la última línea de la primera mitad sigue
  // justificada si el párrafo lo estaba. Las huérfanas y viudas ya las ha
  // aplicado el cálculo: Chromium no debe mover nada más.
  function forzarSaltos(lineas, paginas) {
    const bloques = Array.from(editor.children);
    const cortes = paginas.slice(1).map((k) => lineas[k]).reverse();  // de atrás adelante
    for (const l of cortes) {
      if (l.forzado) continue;  // ya hay un salto manual
      const bloque = bloques[l.bloque];
      // Tras un salto forzado Chromium conserva el margen de arriba; en el
      // cálculo (salto natural) se perdía: se quita a mano.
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

# ---------------------------------------------------------------------------
# Comparación (Python puro: la usa también la prueba con Qt).
# ---------------------------------------------------------------------------

_INVISIBLES = {"\u200b", "\ufeff"}


def normaliza(texto):
    """Texto comparable: NFKC (el PDF da a veces radicales ⽇ en vez de 日) y sin
    espacios ni caracteres invisibles (las anclas del cursor son U+200B)."""
    texto = unicodedata.normalize("NFKC", texto)
    return "".join(c for c in texto if not c.isspace() and c not in _INVISIBLES)


def _mismo_texto(pdf, doc):
    """Igual letra a letra. Algunos lectores de PDF dan un radical del bloque
    U+2E80–U+2EFF (⻑ ⻩) en vez del kanji (長 黄) y NFKC no los convierte: ahí
    vale cualquier letra, porque lo que importa es contar bien."""
    return len(pdf) == len(doc) and all(
        a == b or "\u2e80" <= a <= "\u2eff" for a, b in zip(pdf, doc))


def comparar(calculo, textos_pdf):
    """Compara el cálculo con el texto de cada página del PDF.

    `calculo` es lo que devuelve JS_PAGINAS; `textos_pdf`, el texto de cada
    página del PDF (sin lecturas). El inicio de cada página se mide en letras
    desde el principio del documento; el desvío es el número de líneas no
    vacías que hay entre el inicio calculado y el real.
    """
    inicios = []  # letra (normalizada) en la que empieza cada línea
    total = 0
    for linea in calculo["lineas"]:
        inicios.append(total)
        total += len(normaliza(linea["texto"]))
    texto_doc = "".join(normaliza(l["texto"]) for l in calculo["lineas"])
    paginas_pdf = [normaliza(t) for t in textos_pdf]
    integro = _mismo_texto("".join(paginas_pdf), texto_doc)

    def letra_de_linea(k):
        return inicios[k] if k < len(inicios) else total

    calc = [letra_de_linea(k) for k in calculo["paginas"]]
    real, acum = [], 0
    for t in paginas_pdf:
        real.append(acum)
        acum += len(t)

    def lineas_entre(a, b):
        a, b = min(a, b), max(a, b)
        return sum(1 for k, x in enumerate(inicios)
                   if a <= x < b and normaliza(calculo["lineas"][k]["texto"]))

    detalle, desvio = [], 0
    for p in range(max(len(calc), len(real))):
        if p < len(calc) and p < len(real):
            d = lineas_entre(calc[p], real[p])
        else:  # página de más o de menos: se cuenta lo que queda hasta el final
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


def criterio(resultados):
    """Sección 10.5: páginas iguales en 4 de 5 textos y desvío máximo de una línea."""
    cinco = [resultados[n] for n in CRITERIO]
    return sum(r["coincide"] for r in cinco) >= 4 and max(r["desvio_max"] for r in cinco) <= 1


def tabla(resultados, titulo):
    filas = [f"### {titulo}", "",
             "| Texto | Páginas calculadas | Páginas del PDF | Desvío máximo (líneas) | Coincide |"
             " B con el alto real | Plan de reserva |",
             "|---|---|---|---|---|---|---|"]

    def corto(r):
        if r is None:
            return "—"
        return f"{r['paginas_calc']}/{r['paginas_pdf']} págs., desvío {r['desvio_max']}"

    for nombre, r in resultados.items():
        extra = "" if r["integro"] else " (texto del PDF incompleto)"
        filas.append(f"| {nombre} | {r['paginas_calc']} | {r['paginas_pdf']} | "
                     f"{r['desvio_max']} | {'sí' if r['coincide'] else 'no'}{extra} | "
                     f"{corto(r.get('real'))} | {corto(r.get('reserva'))} |")
    return "\n".join(filas)


# @page y cajas de margen
# ---------------------------------------------------------------------------

CUERPO_PAGE = "".join(f"<div>第{i}段落。" + "あいうえおかきくけこ" * 30 + "</div>" for i in range(40))


def numeros_de_pdf(pdf, margen_pt=45):
    """Por página: (texto, x, y) de lo que hay en las franjas de arriba y abajo."""
    from pypdf import PdfReader
    salida = []
    for p in PdfReader(io.BytesIO(pdf)).pages:
        alto = float(p.mediabox.height)
        trozos = []

        def visita(t, cm, tm, _fuente, _tam, trozos=trozos):
            if t.strip():
                # Radicales Kangxi (⼀) → kanji (一), sin tocar las cifras de ancho completo.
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


# (nombre, CSS de @page, comprobación sobre la lista de números_de_pdf)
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


# ---------------------------------------------------------------------------
# Lo que se mira en la pantalla del modo página (antes, en prueba_modo_pagina.py).
# ---------------------------------------------------------------------------

# Lo que se ve: ¿cae cada línea en la caja de texto de su hoja? ¿Están las hojas
# separadas por el hueco? (Cada línea se mide por su primera letra, o su <br>.)
JS_VISTA = """() => {
  // Con zoom (modo página) las cajas de la pantalla están ampliadas.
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


# Lo que se ve de cada número de la pantalla: texto, lado y dónde empieza (mm
# desde el borde izquierdo de la hoja), como numeros_de_pdf lo saca del PDF.
JS_NUMEROS = """() => {
  const z = zoomEfectivo();
  return [...document.querySelectorAll('#hojas .hoja')].map((h) => {
    const n = h.querySelector('.numero'); const caja = h.getBoundingClientRect();
    if (!n) return {texto: '', lado: '', x: null};
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect();
    return {texto: n.textContent, lado: n.classList.contains('abajo') ? 'abajo' : 'arriba',
            x: (r.left - caja.left) / z * 25.4 / 96};
  });
}"""
