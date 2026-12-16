// Las decoraciones de la vista (6i.4, T7): el análisis gramatical (RF-36) y las marcas de formato (RF-38). Nada
// entra en el documento ni en el historial. El análisis se pinta con CSS.highlights (ADR-07, como el editor viejo):
// no toca el DOM de ProseMirror, no parte los <ruby> y el <rt> no se colorea (los rangos son solo del texto).
import type { Node as NodoPM } from "@tiptap/pm/model";
import type { Transaction } from "@tiptap/pm/state";
import { ctx } from "./contexto";
import { esquema } from "./esquema";
import { textosDelDoc } from "./posiciones";

type Tramo = [number, number, string]; // [desde, hasta, categoría], en posiciones de ProseMirror

export function analisisDisponible(): boolean {
  return typeof CSS !== "undefined" && !!CSS.highlights && typeof Highlight === "function";
}

/**
 * El texto visible (sin lecturas), dónde empieza cada línea (salvo la primera) y la versión del texto. Cada párrafo
 * empieza línea, también los de las celdas de una tabla (si no, MeCab leería el texto de dos celdas seguidas como una
 * sola frase), y un <br> también corta. Las letras son las mismas que las de posiciones.ts.
 */
export function datosAnalisis(): { texto: string; cortes: number[]; version: number } {
  const partes: string[] = [];
  const cortes: number[] = [];
  let cuenta = 0;
  ctx.view.state.doc.descendants((bloque) => {
    if (!bloque.isTextblock) return true;
    let nuevaLinea = true;
    bloque.forEach((n) => {
      if (n.type === esquema.nodes.br) nuevaLinea = true;
      if (!n.isText) return;
      if (cuenta > 0 && nuevaLinea) cortes.push(cuenta);
      nuevaLinea = false;
      partes.push(n.text!);
      cuenta += n.text!.length;
    });
    return false;
  });
  return { texto: partes.join(""), cortes, version: ctx.cambios };
}

/** Las letras [ini, fin) de cada tramo pasadas a posiciones, recorriendo el documento una sola vez. */
function aPosiciones(doc: NodoPM, tramos: Array<[number, number, string]>): Tramo[] {
  const textos = textosDelDoc(doc);
  const total = textos.length ? textos[textos.length - 1].letra + textos[textos.length - 1].largo : 0;
  const orden = tramos
    .filter(([a, b]) => a >= 0 && b <= total && b > a)
    .sort((x, y) => x[0] - y[0]);
  const out: Tramo[] = [];
  let k = 0;
  // Cada tramo se parte por nodos de texto: así cada trozo es un rango dentro de un solo nodo del DOM.
  for (const [a, b, cat] of orden) {
    while (k < textos.length && textos[k].letra + textos[k].largo <= a) k++;
    for (let j = k; j < textos.length && textos[j].letra < b; j++) {
      const t = textos[j];
      const desde = Math.max(a, t.letra), hasta = Math.min(b, t.letra + t.largo);
      if (hasta > desde) out.push([t.pos + desde - t.letra, t.pos + hasta - t.letra, cat]);
    }
  }
  return out;
}

const resaltados = new Map<string, Highlight>(); // categoría -> Highlight
let tramosPintados: Tramo[] = [];
let categoriasVisibles: string[] | null = null; // null = todas
let temporizador = 0;

/**
 * El rango del DOM de [desde, hasta), que está dentro de un solo nodo de texto de ProseMirror (aPosiciones los parte
 * así): ese nodo es un solo nodo de texto en la pantalla, así que basta con dónde cae su primera letra. Se pide el punto
 * del DOM pegado al contenido de detrás (domAtPos con lado 1) y, si cae entre etiquetas (delante de un <ruby> o de otra
 * marca), se baja hasta el primer nodo de texto. Pedir el punto de detrás de la primera letra fallaba cuando esa letra
 * es la última de su nodo de texto: un kanji solo con furigana (私, 食) o una partícula delante de un <ruby> (は).
 */
export function rangoDOM(desde: number, hasta: number): Range | null {
  try {
    let { node, offset } = ctx.view.domAtPos(desde, 1);
    while (node.nodeType !== Node.TEXT_NODE) {
      const hijo: Node | undefined = node.childNodes[offset];
      if (!hijo) return null;
      node = hijo;
      offset = 0;
    }
    const fin = offset + (hasta - desde);
    if (fin > (node as Text).length) return null;
    const r = document.createRange();
    r.setStart(node, offset);
    r.setEnd(node, fin);
    return r;
  } catch {
    return null;
  }
}

function pintarTramos(): void {
  if (!analisisDisponible()) return;
  quitarResaltados();
  const doc = ctx.view.state.doc;
  for (const [a, b, cat] of tramosPintados) {
    if (b > doc.content.size) continue;
    // Un rango por nodo de texto (tras dar formato, una palabra puede haber quedado partida en varios).
    doc.nodesBetween(a, b, (n, pos) => {
      if (!n.isText) return true;
      const r = rangoDOM(Math.max(a, pos), Math.min(b, pos + n.nodeSize));
      if (r) {
        if (!resaltados.has(cat)) resaltados.set(cat, new Highlight());
        resaltados.get(cat)!.add(r);
      }
      return false;
    });
  }
  aplicarVisibles();
}

function aplicarVisibles(): void {
  for (const [cat, h] of resaltados) {
    if (!categoriasVisibles || categoriasVisibles.includes(cat)) CSS.highlights.set("g-" + cat, h);
    else CSS.highlights.delete("g-" + cat);
  }
}

function quitarResaltados(): void {
  if (!analisisDisponible()) return;
  for (const cat of resaltados.keys()) CSS.highlights.delete("g-" + cat);
  resaltados.clear();
}

/** Pinta los tramos [inicio, fin, categoría] (en letras) de Python; si el texto cambió desde datosAnalisis, false. */
export function pintarAnalisis(version: number, tramos: Array<[number, number, string]>): boolean {
  if (version !== ctx.cambios) return false;
  tramosPintados = aPosiciones(ctx.view.state.doc, tramos);
  pintarTramos();
  return true;
}

export function borrarAnalisis(): void {
  tramosPintados = [];
  quitarResaltados();
}

export function mostrarCategorias(lista: string[] | null): void {
  categoriasVisibles = lista;
  aplicarVisibles();
}

export function modoAnalisis(modo: string): void {
  document.documentElement.classList.toggle("analisis-subrayado", modo === "subrayado");
}

function hojaDeEstilo(id: string): HTMLStyleElement {
  let el = document.getElementById(id) as HTMLStyleElement | null;
  if (!el) {
    el = document.createElement("style");
    el.id = id;
    document.head.appendChild(el);
  }
  return el;
}

export function aplicarCSSAnalisis(css: string): void {
  hojaDeEstilo("furiganar-analisis-css").textContent = css;
}

/**
 * Tras cada transacción que cambia el documento: los tramos siguen al texto (mapping) y se repintan, porque
 * ProseMirror puede haber cambiado los nodos de texto. Con muchos tramos, al escribir se repinta un momento
 * después (RNF-02); tras una herramienta, enseguida.
 */
export function seguirAnalisis(tr: Transaction): void {
  if (!tr.docChanged || !tramosPintados.length) return;
  tramosPintados = tramosPintados
    // Como los Range vivos del editor viejo: lo escrito justo delante de una palabra entra en su tramo (el principio
    // se queda atrás) y lo escrito justo detrás no (el final también).
    .map(([a, b, cat]): Tramo => [tr.mapping.map(a, -1), tr.mapping.map(b, -1), cat])
    .filter(([a, b]) => b > a);
  clearTimeout(temporizador);
  if (tr.getMeta("herramienta") || tramosPintados.length < 3000) queueMicrotask(pintarTramos);
  else temporizador = window.setTimeout(pintarTramos, 150);
}

// --- Marcas de formato (¶ al final de cada párrafo, también en las celdas, y el espacio de ancho completo), Ctrl+Mayús+8 ---

let marcasVisibles = false;
let marcasPedidas = 0;

export function mostrarMarcas(visibles: boolean): number {
  marcasVisibles = !!visibles;
  return pintarMarcas();
}

/** Pide repintar las marcas en el siguiente fotograma (tras escribir, cambiar la vista, el tamaño…). */
export function pedirMarcas(): void {
  if (!marcasVisibles || marcasPedidas) return;
  marcasPedidas = requestAnimationFrame(() => {
    marcasPedidas = 0;
    pintarMarcas();
  });
}

/** Dónde acaba un párrafo: el rectángulo de su última letra (o de su <br> si está vacío). */
export function finDeLinea(dom: HTMLElement): { rect: DOMRect; vacia: boolean; el: Element } | null {
  const w = document.createTreeWalker(dom, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement?.closest("rt") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  let ultimo: Text | null = null;
  while (w.nextNode()) if ((w.currentNode as Text).length) ultimo = w.currentNode as Text;
  if (ultimo) {
    const r = document.createRange();
    r.setStart(ultimo, ultimo.length - 1);
    r.setEnd(ultimo, ultimo.length);
    const rects = r.getClientRects();
    const rect = rects[rects.length - 1];
    return rect ? { rect, vacia: false, el: ultimo.parentElement as Element } : null;
  }
  const br = dom.querySelector("br");
  return br ? { rect: br.getBoundingClientRect(), vacia: true, el: dom } : null;
}

function pintarMarcas(): number {
  const raiz = document.documentElement.classList;
  raiz.add("sin-zoom"); // se colocan en px del documento (zoom del modo página)
  try {
    return pintarMarcasSinZoom();
  } finally {
    raiz.remove("sin-zoom");
  }
}

/**
 * Los párrafos de la pantalla que llevan ¶: los hijos de #editor y, en una tabla, cada párrafo de cada celda. El salto,
 * la imagen y el gapcursor no son líneas de texto.
 */
function lineasDeTexto(): HTMLElement[] {
  const out: HTMLElement[] = [];
  for (const hijo of Array.from(ctx.view.dom.children) as HTMLElement[]) {
    if (hijo.nodeName === "TABLE") out.push(...Array.from(hijo.querySelectorAll<HTMLElement>(":scope > tbody > tr > td > div")));
    else if (!["salto", "imagen", "ProseMirror-gapcursor"].some((c) => hijo.classList.contains(c))) out.push(hijo);
  }
  return out;
}

function pintarMarcasSinZoom(): number {
  const capa = document.getElementById("marcas") as HTMLElement;
  capa.replaceChildren();
  const hay = analisisDisponible();
  if (hay) CSS.highlights.delete("marca-espacio");
  if (!marcasVisibles) return 0;
  if (hay) {
    const h = new Highlight();
    const w = document.createTreeWalker(ctx.view.dom, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      const n = w.currentNode as Text;
      if (n.parentElement?.closest("rt")) continue;
      for (let k = n.data.indexOf("　"); k !== -1; k = n.data.indexOf("　", k + 1)) {
        const r = document.createRange();
        r.setStart(n, k);
        r.setEnd(n, k + 1);
        h.add(r);
      }
    }
    CSS.highlights.set("marca-espacio", h);
  }
  const origen = capa.getBoundingClientRect();
  const vertical = ctx.view.dom.classList.contains("vertical");
  const marcas = document.createDocumentFragment();
  for (const linea of lineasDeTexto()) {
    const fin = finDeLinea(linea);
    if (!fin) continue;
    const { rect } = fin;
    const tamano = parseFloat(getComputedStyle(fin.el).fontSize) || 16;
    const m = document.createElement("span");
    m.textContent = "¶";
    m.style.fontSize = tamano + "px";
    if (vertical) {
      m.style.left = rect.left - origen.left + "px";
      m.style.width = Math.max(rect.width, tamano) + "px";
      m.style.textAlign = "center";
      m.style.lineHeight = "1";
      m.style.top = (fin.vacia ? rect.top : rect.bottom) - origen.top + "px";
    } else {
      m.style.left = (fin.vacia ? rect.left : rect.right) - origen.left + 1 + "px";
      m.style.top = rect.top - origen.top + "px";
      m.style.lineHeight = rect.height + "px";
    }
    marcas.appendChild(m);
  }
  capa.appendChild(marcas);
  return capa.childElementCount;
}

window.addEventListener("resize", pedirMarcas);
document.fonts?.addEventListener("loadingdone", pedirMarcas);
