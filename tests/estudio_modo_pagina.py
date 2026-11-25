"""Estudio de viabilidad del modo página (fase 6h, tarea 1).

¿Coincide el cálculo de saltos de página hecho en pantalla (enfoque B: un
script mide dónde cae cada línea) con las páginas que saca Chromium al
imprimir el PDF? Si coincide, la pantalla puede dibujar las hojas y los números
sin tocar el documento y el PDF saldrá igual. Si no, plan de reserva: la
exportación fuerza los saltos que diga el script.

Carga `editor.html` a pelo en Chrome (sin Qt), igual que las otras pruebas, y
para cada texto de prueba:

1. Pone el editor como estaría en «modo página»: el ancho útil de la hoja en mm,
   sin relleno. Las lecturas se ven, como en pantalla.
2. Calcula los saltos con `JS_PAGINAS` (el script de B).
3. Genera el PDF con `page.pdf()` al mismo tamaño y márgenes, con las lecturas
   ocultas (`visibility: hidden` no cambia la maquetación) para que el texto
   que se extrae de cada página sea solo el de la base.
4. Compara dónde empieza cada página en el PDF con lo que dijo el cálculo y
   mide el desvío en líneas.

Criterio de paso (sección 10.5): las páginas coinciden en 4 de los 5 textos y el
desvío máximo es de una línea.

Además comprueba `@page` con cajas de margen (número de página, formatos,
empezar en N, sin número en la portada, márgenes).

Uso:  python tests/estudio_modo_pagina.py [ruta/editor.html] [--barrido]
      (--barrido: además 15 tamaños y márgenes; tarda unos minutos)
Sale con 0 si se cumple el criterio y todo `@page` funciona, con 1 si no.

Herramientas: Playwright + Chrome y `pypdf` para leer el texto del PDF. Son del
entorno de pruebas, no de la app (no van en pyproject.toml). La parte que sirve
también para el Chromium de PySide6 (textos, script y comparación) no importa
Playwright: la reutiliza `tests/test_paginas_qt.py`.
"""
import io
import pathlib
import random
import re
import sys
import unicodedata

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from furiedit.document import DATOS_POR_DEFECTO, css_de_datos  # noqa: E402

POR_DEFECTO = RAIZ / "src/furiedit/ui/editor.html"
CHROME = "/usr/bin/google-chrome"  # en Windows no existe: se usa el Chrome instalado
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


# ---------------------------------------------------------------------------
# Chrome con Playwright
# ---------------------------------------------------------------------------


def preparar(page, url, html, ancho_mm, margen_mm):
    page.goto(url)
    page.evaluate(
        """([html, css]) => {
            editor.innerHTML = html;
            anclarRubies();
            aplicarCSSDatos(css);
            aplicarTema("claro");
            const st = document.createElement("style");
            st.id = "modo-pagina";
            document.head.append(st);
            editor.blur();
        }""",
        [html, css_de_datos(DATOS_POR_DEFECTO)],
    )
    page.evaluate("(css) => { document.getElementById('modo-pagina').textContent = css; }",
                  css_modo_pagina(ancho_mm, margen_mm))
    page.evaluate("() => document.fonts.ready")


def textos_de_pdf(pdf):
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages]


def pdf_de(page, ancho, alto, margen, **extra):
    m = f"{margen}mm"
    return page.pdf(width=f"{ancho}mm", height=f"{alto}mm",
                    margin={"top": m, "bottom": m, "left": m, "right": m}, **extra)


def alto_real(page, ancho, alto, margen):
    """Alto útil que usa de verdad Chromium al imprimir, en px CSS.

    No es exactamente (alto − 2 × margen) en mm: el tamaño de página se
    redondea por el camino (medido: entre 0,8 y 2,7 px más). Se busca con
    PDFs de prueba: un bloque de x px seguido de otro de 1 px que no se puede
    partir; el mayor x con una sola página da el alto.
    """
    from pypdf import PdfReader

    def una_pagina(x):
        page.set_content(
            f"<body style='margin:0'><div style='height:{x}px'></div>"
            "<div style='height:1px'><span style='display:inline-block;height:1px;"
            "width:1px;vertical-align:top'></span></div></body>")
        return len(PdfReader(io.BytesIO(pdf_de(page, ancho, alto, margen))).pages) == 1

    lo, hi = (alto - 2 * margen) * PX_POR_MM - 10, (alto - 2 * margen) * PX_POR_MM + 10
    while hi - lo > 1 / 64:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if una_pagina(m) else (lo, m)
    return lo + 1


def estudiar(page, url, ancho, alto, margen, real=None):
    """Para cada texto: enfoque B con el alto nominal (el que decide), enfoque B
    con el alto real de Chromium (si se da) y plan de reserva (saltos forzados
    en la copia impresa, calculados con el alto nominal)."""
    resultados = {}
    nominal = (alto - 2 * margen) * PX_POR_MM
    for nombre, html in textos().items():
        preparar(page, url, html, ancho, margen)
        calculo = page.evaluate(JS_PAGINAS, [nominal, False])
        calculo_real = page.evaluate(JS_PAGINAS, [real, False]) if real else None
        # Para el texto: lecturas ocultas (no cambia la maquetación).
        page.evaluate("() => editor.classList.add('sin-furigana')")
        textos_pdf = textos_de_pdf(pdf_de(page, ancho, alto, margen))
        r = comparar(calculo, textos_pdf)
        r["ms"] = calculo["ms"]
        if calculo_real:
            r["real"] = comparar(calculo_real, textos_pdf)
        # Comprobación: con las lecturas visibles salen las mismas páginas.
        page.evaluate("() => editor.classList.remove('sin-furigana')")
        r["mismas_paginas_con_lecturas"] = len(textos_de_pdf(pdf_de(page, ancho, alto, margen))) == len(textos_pdf)
        # Plan de reserva: la página es desechable, así que se fuerza aquí mismo.
        preparar(page, url, html, ancho, margen)
        forzado = page.evaluate(JS_PAGINAS, [nominal, True])
        page.evaluate("() => editor.classList.add('sin-furigana')")
        r["reserva"] = comparar(forzado, textos_de_pdf(pdf_de(page, ancho, alto, margen)))
        resultados[nombre] = r
    return resultados


# ---------------------------------------------------------------------------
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


def probar_page(nav):
    """Cada caso en un PDF A4 con 15 mm de margen. Devuelve [(nombre, ok, detalle)]."""
    salida = []
    page = nav.new_page()

    def pdf(css, **extra):
        page.set_content(
            "<html lang='ja'><style>body { margin: 0; font: 20px/2.3 'Noto Serif CJK JP', serif }"
            f" @page {{ size: 210mm 297mm; margin: 15mm }} {css}</style><body>{CUERPO_PAGE}</body></html>")
        return numeros_de_pdf(page.pdf(**extra))

    for nombre, css, ok in CASOS_PAGE:
        r = pdf(css, prefer_css_page_size=True)
        salida.append((nombre, bool(ok(r)), " · ".join(p["abajo"] or p["arriba"] or "∅" for p in r[:3])
                       + f" … {r[9]['abajo'] or r[9]['arriba']} ({len(r)} págs.)"))

    # Márgenes: la exportación de la app da los suyos (QPageLayout, 15 mm) y el
    # CSS podría pedir otros. Aquí, page.pdf() con 15 mm y @page con 30 mm.
    css30 = "@page { margin: 30mm; @bottom-center { content: counter(page) } }"
    r = pdf(css30, width="210mm", height="297mm",
            margin={"top": "15mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})
    arriba_mm = (r[0]["alto"] - r[0]["primera_y"]) / 72 * 25.4
    salida.append(("márgenes: manda @page (30 mm) sobre los de page.pdf() (15 mm)",
                   arriba_mm > 30, f"primera línea a {arriba_mm:.0f} mm del borde superior"))
    page.close()
    return salida


# ---------------------------------------------------------------------------


# Barrido opcional (--barrido): más tamaños y márgenes, para ver cuánto
# depende el enfoque B de la suerte con el redondeo del alto de la página.
BARRIDO = [(n, a, h, m) for n, a, h in [("A4", 210, 297), ("A5", 148, 210), ("A6", 105, 148),
                                        ("B5 JIS", 182, 257), ("B6 JIS", 128, 182)]
           for m in (12, 15, 20)]


def main(ruta, barrido=False):
    from playwright.sync_api import sync_playwright

    url = pathlib.Path(ruta).resolve().as_uri()
    informe = []
    with sync_playwright() as p:
        chrome = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {"channel": "chrome"}
        nav = p.chromium.launch(**chrome)
        print(f"Editor: {url}\nChrome {nav.version}\n")
        informe.append(f"Chrome {nav.version} (Playwright, sin Qt)\n")
        page = nav.new_page(viewport={"width": 1100, "height": 800})
        sonda = nav.new_page()

        pasa = True
        for i, (nombre, ancho, alto, margen) in enumerate(PAGINAS):
            real = alto_real(sonda, ancho, alto, margen)
            nominal = (alto - 2 * margen) * PX_POR_MM
            res = estudiar(page, url, ancho, alto, margen, real)
            titulo = (f"{nombre} ({ancho} × {alto} mm, márgenes de {margen} mm): alto útil nominal "
                      f"{nominal:.2f} px, real de Chromium {real:.2f} px")
            t = tabla(res, titulo)
            print(t, "\n")
            informe.append(t + "\n")
            for n, r in res.items():
                if not r["coincide"]:
                    print(f"  {n}: " + "; ".join(
                        f"p{d['pagina']} calc «{d['calculo']}» pdf «{d['pdf']}» ({d['desvio']})"
                        for d in r["detalle"] if d["desvio"])[:400])
                if not r["mismas_paginas_con_lecturas"]:
                    print(f"  {n}: con las lecturas visibles el PDF tiene otro número de páginas")
            ok = criterio(res)
            reserva = all(r["reserva"]["coincide"] for r in res.values())
            ms = res["largo (informativo)"]["ms"]
            paginas = res["largo (informativo)"]["paginas_calc"]
            linea = (f"Criterio del enfoque B (4 de 5 iguales y desvío ≤ 1 línea) en {nombre}: "
                     f"{'CUMPLE' if ok else 'NO CUMPLE'}. Plan de reserva: "
                     f"{'todas las páginas iguales' if reserva else 'HAY DIFERENCIAS'}. "
                     f"Cálculo del texto largo ({paginas} págs.): {ms:.0f} ms.")
            print(linea, "\n")
            informe.append(linea + "\n")
            if i == 0:
                pasa = ok

        if barrido:
            filas = ["### Barrido de tamaños y márgenes (cinco textos)", "",
                     "| Página | Margen | Alto nominal / real (px) | Enfoque B: textos iguales, desvío máx. |"
                     " Plan de reserva |", "|---|---|---|---|---|"]
            for nombre, ancho, alto, margen in BARRIDO:
                real = alto_real(sonda, ancho, alto, margen)
                res = {n: r for n, r in estudiar(page, url, ancho, alto, margen).items() if n in CRITERIO}
                iguales = sum(r["coincide"] for r in res.values())
                desvio = max(r["desvio_max"] for r in res.values())
                reserva = sum(r["reserva"]["coincide"] for r in res.values())
                filas.append(f"| {nombre} | {margen} mm | {(alto - 2 * margen) * PX_POR_MM:.2f} / {real:.2f} | "
                             f"{iguales} de 5, {desvio} | {reserva} de 5 iguales |")
                print(filas[-1])
            informe.append("\n".join(filas) + "\n")

        print("== @page y cajas de margen ==")
        informe.append("### @page y cajas de margen\n")
        for nombre, ok, detalle in probar_page(nav):
            print(("  OK    " if ok else "  FALLO ") + nombre + f" — {detalle}")
            informe.append(f"- {'OK' if ok else 'FALLO'}: {nombre} — {detalle}")
            pasa = pasa and ok
        nav.close()

    salida = RAIZ / "tests/datos/paginas_chrome.md"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text("\n".join(informe) + "\n", encoding="utf-8")
    print(f"\nResultado escrito en {salida}")
    return 0 if pasa else 1


if __name__ == "__main__":
    argumentos = [a for a in sys.argv[1:] if a != "--barrido"]
    sys.exit(main(argumentos[0] if argumentos else POR_DEFECTO, "--barrido" in sys.argv))
