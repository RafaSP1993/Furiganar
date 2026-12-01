// HTML de hoy ↔ documento de ProseMirror (ADR-23: el archivo no cambia, RNF-07).
//
// Entrada (al abrir, al recibir una lectura de Python y al pegar): el <rt> pasa al atributo de la marca ruby y no
// queda como texto; el texto suelto en la raíz se reparte en párrafos (un <br> corta la línea, como en el editor
// viejo); el <br> final de un párrafo (el de Chromium en las líneas vacías) no es contenido.
// Salida: el mismo marcado de hoy (<ruby>base<rt>lectura</rt></ruby> con el formato por fuera, un solo
// <span style … data-c> para fuente, tamaño, espaciado y color, y <div><br></div> en las líneas vacías).
import { DOMParser as LectorPM, DOMSerializer, Fragment, Slice, type Mark, type Node as NodoPM } from "@tiptap/pm/model";
import { esquema } from "./esquema";

const IGNORAR = ["rt", "rp", "style", "script", "title", "meta", "head"].map((tag) => ({ tag, ignore: true }));
export const lector = new LectorPM(esquema, [...IGNORAR, ...LectorPM.fromSchema(esquema).rules]);
const escritor = DOMSerializer.fromSchema(esquema);

const esBloque = (n: Node): n is HTMLElement => n.nodeName === "DIV" || n.nodeName === "P";

/** El HTML de entrada, listo para el parser: sin anclas viejas, con el texto suelto en párrafos. */
export function prepararEntrada(html: string, enLineas = true): HTMLElement {
  const caja = document.createElement("div");
  caja.innerHTML = html.replaceAll("\u200b", "");
  let linea: HTMLElement | null = null;
  for (const n of Array.from(caja.childNodes)) {
    if (esBloque(n)) {
      linea = null;
      continue;
    }
    // Saltos de línea que solo dan forma al HTML (entre etiquetas): no son texto.
    if (n.nodeType === Node.TEXT_NODE && /^\s*$/.test(n.textContent || "") && /[\r\n]/.test(n.textContent || "")) {
      n.remove();
      continue;
    }
    if (n.nodeType === Node.COMMENT_NODE || !enLineas) continue;
    if (!linea) {
      linea = document.createElement("div");
      caja.insertBefore(linea, n);
    }
    if (n.nodeName === "BR") {
      n.remove();
      linea = null;
      continue;
    }
    linea.appendChild(n);
  }
  // Los saltos de línea que solo dan forma al HTML (el portapapeles de Windows lleva \r\n entre etiquetas), a
  // cualquier profundidad: con pre-wrap serían líneas o espacios de más (RF-05, criterio 4).
  const w = document.createTreeWalker(caja, NodeFilter.SHOW_TEXT);
  const sobran: Node[] = [];
  while (w.nextNode()) {
    const d = (w.currentNode as Text).data;
    if (/^\s*$/.test(d) && /[\r\n]/.test(d)) sobran.push(w.currentNode);
  }
  sobran.forEach((n) => n.parentNode?.removeChild(n));
  caja.querySelectorAll("div, p").forEach((b) => {
    if (b.lastChild && b.lastChild.nodeName === "BR") b.lastChild.remove();
  });
  return caja;
}

/** El documento de un HTML de hoy. */
export function docDeHtml(html: string): NodoPM {
  return normalizarRubies(lector.parse(prepararEntrada(html), { preserveWhitespace: true }));
}

/** Un trozo de HTML (lo que da Python para la selección o una palabra, o lo pegado) como Slice. */
export function sliceDeHtml(html: string): Slice {
  const slice = lector.parseSlice(prepararEntrada(html, false), { preserveWhitespace: true });
  return new Slice(normalizarFragmento(slice.content), slice.openStart, slice.openEnd);
}

/** El HTML del documento, con el marcado de hoy. */
export function htmlDe(doc: NodoPM): string {
  // Un documento vacío (una sola línea vacía y sin estilo) se guarda vacío, como el editor viejo.
  const unico = doc.childCount === 1 ? doc.firstChild! : null;
  if (unico && unico.type.name === "paragraph" && !unico.content.size && !unico.attrs.estilo) return "";
  return htmlDeFragmento(doc.content);
}

export function htmlDeFragmento(fragmento: Fragment): string {
  const caja = document.createElement("div");
  caja.appendChild(escritor.serializeFragment(fragmento));
  pulirSalida(caja);
  return caja.innerHTML;
}

const sinRuby = (marcas: readonly Mark[]) => marcas.filter((m) => m.type !== esquema.marks.ruby);
const rubyDe = (n: NodoPM) => n.marks.find((m) => m.type === esquema.marks.ruby) || null;

/**
 * Una palabra con furigana lleva el mismo formato entero (RF-03, criterio 5): si un HTML viejo o pegado trae
 * formato en parte de la palabra, se extiende a toda (como hacía el editor viejo al dar formato). Así el
 * serializador nunca parte un <ruby> en dos.
 */
export function normalizarRubies(doc: NodoPM): NodoPM {
  return doc.copy(normalizarFragmento(doc.content));
}

function normalizarFragmento(fragmento: Fragment): Fragment {
  if (fragmento.firstChild?.isInline) return normalizarLinea(fragmento);
  const hijos: NodoPM[] = [];
  fragmento.forEach((n) => hijos.push(n.isTextblock ? n.copy(normalizarLinea(n.content)) : n));
  return Fragment.from(hijos);
}

function normalizarLinea(contenido: Fragment): Fragment {
  const nodos: NodoPM[] = [];
  contenido.forEach((n) => nodos.push(n));
  for (let i = 0; i < nodos.length; ) {
    const r = rubyDe(nodos[i]);
    let j = i + 1;
    if (r) while (j < nodos.length && rubyDe(nodos[j])?.eq(r)) j++;
    if (r && j - i > 1) {
      let union: readonly Mark[] = [];
      for (let k = i; k < j; k++) for (const m of sinRuby(nodos[k].marks)) union = m.addToSet(union);
      for (let k = i; k < j; k++) nodos[k] = nodos[k].mark(r.addToSet(union));
    }
    i = j;
  }
  return Fragment.from(nodos);
}

const PROPIEDADES = ["font-family", "font-size", "letter-spacing"];

function pulirSalida(caja: HTMLElement): void {
  // El <rt>, desde el atributo de la marca.
  caja.querySelectorAll("ruby[data-l]").forEach((r) => {
    const rt = document.createElement("rt");
    rt.textContent = r.getAttribute("data-l");
    r.removeAttribute("data-l");
    r.appendChild(rt);
  });
  // Fuente, tamaño, espaciado y color seguidos: un solo <span>, como los que hace hoy la barra de formato.
  for (const span of Array.from(caja.querySelectorAll("span"))) {
    // (no vale isConnected: la caja no está en el documento)
    if (!caja.contains(span) || span.className) continue;
    let hijo = span.firstChild;
    while (span.childNodes.length === 1 && hijo instanceof HTMLElement && hijo.nodeName === "SPAN" && !hijo.className) {
      for (const p of PROPIEDADES) if (hijo.style.getPropertyValue(p)) span.style.setProperty(p, hijo.style.getPropertyValue(p));
      if (hijo.dataset.c) span.dataset.c = hijo.dataset.c;
      while (hijo.firstChild) span.insertBefore(hijo.firstChild, hijo);
      hijo.remove();
      hijo = span.firstChild;
    }
    rehacerEstilo(span);
  }
  // Una línea vacía lleva su <br> (si no, no se ve); un párrafo que acaba en <br>, otro más.
  caja.querySelectorAll(":scope > div:not(.salto)").forEach((d) => {
    if (!d.firstChild || d.lastChild?.nodeName === "BR") d.appendChild(document.createElement("br"));
  });
}

/** El style de un <span> en el orden y la forma de siempre (font-family, font-size, letter-spacing). */
function rehacerEstilo(span: HTMLElement): void {
  if (!span.getAttribute("style")) return;
  const valores = PROPIEDADES.map((p) => [p, span.style.getPropertyValue(p)] as const);
  const c = span.dataset.c;
  span.removeAttribute("style");
  if (c) span.removeAttribute("data-c");
  for (const [p, v] of valores) if (v) span.style.setProperty(p, v);
  if (c) span.dataset.c = c;
}
