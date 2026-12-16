// HTML de hoy ↔ documento de ProseMirror (ADR-23: el archivo no cambia, RNF-07).
//
// Entrada (al abrir, al recibir una lectura de Python y al pegar): el <rt> pasa al atributo de la marca ruby y no
// queda como texto; el texto suelto en la raíz se reparte en párrafos (un <br> corta la línea, como en el editor
// viejo); el <br> final de un párrafo (el de Chromium en las líneas vacías) no es contenido.
// Salida: el mismo marcado de hoy (<ruby>base<rt>lectura</rt></ruby> con el formato por fuera, un solo
// <span style … data-c> para fuente, tamaño, espaciado y color, y <div><br></div> en las líneas vacías).
// La entrada se lee en un documento inerte: nada se carga (una <img> de internet no se pide a la red al pegar ni al
// abrir) y una imagen en data URI no se decodifica. Lo que no va en una celda (otra tabla, una imagen, un salto) se
// aplana antes de leer: así un archivo editado a mano o lo pegado de una web nunca anidan.
import { DOMParser as LectorPM, DOMSerializer, Fragment, Slice, type Mark, type Node as NodoPM } from "@tiptap/pm/model";
import { clasesDeParrafo, esquema, pideParrafoDetras } from "./esquema";

const IGNORAR = ["rt", "rp", "style", "script", "title", "meta", "head", "caption", "colgroup"].map((tag) => ({ tag, ignore: true }));
export const lector = new LectorPM(esquema, [...IGNORAR, ...LectorPM.fromSchema(esquema).rules]);
const escritor = DOMSerializer.fromSchema(esquema);

const esBloque = (n: Node): n is HTMLElement => n.nodeName === "DIV" || n.nodeName === "P" || n.nodeName === "TABLE";

/** Las celdas de una tabla, fila a fila (las filas de thead, tbody y tfoot, en orden). */
function celdasPorFilas(tabla: Element): Element[][] {
  const filas = tabla.querySelectorAll(":scope > tr, :scope > thead > tr, :scope > tbody > tr, :scope > tfoot > tr");
  return Array.from(filas).map((f) => Array.from(f.children).filter((c) => c.nodeName === "TD" || c.nodeName === "TH"));
}

/**
 * Lo que no va en una celda: una tabla dentro de otra pasa a ser sus párrafos, fila a fila (una celda sin bloques es un
 * párrafo; una vacía no deja nada), y la imagen y el salto se quitan. Se hace de dentro afuera.
 */
function aplanarCeldas(caja: HTMLElement): void {
  const doc = caja.ownerDocument;
  for (const tabla of Array.from(caja.querySelectorAll("td table, th table")).reverse()) {
    const nodos: Node[] = [];
    for (const fila of celdasPorFilas(tabla)) {
      for (const celda of fila) {
        if (!celda.textContent && !celda.querySelector("br")) continue;
        if (Array.from(celda.children).some(esBloque)) nodos.push(...Array.from(celda.childNodes));
        else {
          const div = doc.createElement("div");
          div.append(...Array.from(celda.childNodes));
          nodos.push(div);
        }
      }
    }
    tabla.replaceWith(...nodos);
  }
  caja.querySelectorAll("td .imagen, th .imagen, td .salto, th .salto").forEach((e) => e.remove());
}

/** El HTML de entrada, listo para el parser: sin anclas viejas, con el texto suelto en párrafos. */
export function prepararEntrada(html: string, enLineas = true): HTMLElement {
  const inerte = new DOMParser().parseFromString("<!DOCTYPE html><body><div></div></body>", "text/html");
  const caja = inerte.body.firstChild as HTMLElement;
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
      linea = inerte.createElement("div");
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
  aplanarCeldas(caja);
  caja.querySelectorAll("div, p").forEach((b) => {
    if (b.lastChild && b.lastChild.nodeName === "BR") b.lastChild.remove();
  });
  return caja;
}

/** El documento de un HTML de hoy. Si acaba en una imagen o en una tabla, se le añade un párrafo vacío detrás para seguir escribiendo. */
export function docDeHtml(html: string): NodoPM {
  const doc = normalizarRubies(lector.parse(prepararEntrada(html), { preserveWhitespace: true }));
  if (!pideParrafoDetras(doc.lastChild)) return doc;
  return doc.copy(doc.content.addToEnd(esquema.nodes.paragraph.create()));
}

/** Un trozo de HTML (lo que da Python para la selección o una palabra, o lo pegado) como Slice. */
export function sliceDeHtml(html: string): Slice {
  const slice = lector.parseSlice(prepararEntrada(html, false), { preserveWhitespace: true });
  return new Slice(normalizarFragmento(slice.content), slice.openStart, slice.openEnd);
}

/** El HTML del documento, con el marcado de hoy. */
export function htmlDe(doc: NodoPM): string {
  // Un documento vacío (una sola línea vacía, sin estilo ni formato de párrafo) se guarda vacío, como el editor viejo.
  const unico = doc.childCount === 1 ? doc.firstChild! : null;
  const sinFormato = (n: NodoPM) => !clasesDeParrafo(n.attrs) && !n.attrs.sombreado;
  if (unico && unico.type.name === "paragraph" && !unico.content.size && sinFormato(unico)) return "";
  return htmlDeFragmento(doc.content);
}

/** El HTML del documento sin las imágenes (recuento, estadísticas y usos de los datos: no son texto). */
export function htmlSinImagenes(doc: NodoPM): string {
  return htmlDeFragmento(sinImagenes(doc.content));
}

/** El fragmento sin los bloques de imagen. */
export function sinImagenes(fragmento: Fragment): Fragment {
  const hijos: NodoPM[] = [];
  fragmento.forEach((n) => {
    if (n.type !== esquema.nodes.imagen) hijos.push(n);
  });
  return hijos.length === fragmento.childCount ? fragmento : Fragment.from(hijos);
}

/**
 * El contenido de una selección de celdas (`CellSelection.content()`), siempre dentro de una tabla: prosemirror-tables da
 * las filas sueltas salvo que estén elegidas todas las celdas.
 */
export function contenidoDeCeldas(trozo: Slice): Fragment {
  const c = trozo.content;
  return c.firstChild?.type === esquema.nodes.fila ? Fragment.from(esquema.nodes.tabla.create(null, c)) : c;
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

/**
 * Normaliza las palabras con furigana de cada párrafo, también los de las celdas de una tabla, y completa con celdas
 * vacías, por el final, las filas más cortas de una tabla (una tabla de Word con celdas combinadas, de las que no se
 * lee colspan). fixTables (tableEditing) las completaría por el principio.
 */
function normalizarFragmento(fragmento: Fragment): Fragment {
  if (fragmento.firstChild?.isInline) return normalizarLinea(fragmento);
  const hijos: NodoPM[] = [];
  fragmento.forEach((n) => {
    if (n.isTextblock) hijos.push(n.copy(normalizarLinea(n.content)));
    else if (n.isLeaf) hijos.push(n);
    else hijos.push(n.type === esquema.nodes.tabla ? completarFilas(n.copy(normalizarFragmento(n.content))) : n.copy(normalizarFragmento(n.content)));
  });
  return Fragment.from(hijos);
}

function completarFilas(tabla: NodoPM): NodoPM {
  let ancho = 0;
  tabla.forEach((f) => (ancho = Math.max(ancho, f.childCount)));
  const filas: NodoPM[] = [];
  let cambia = false;
  tabla.forEach((f) => {
    if (f.childCount === ancho) return filas.push(f);
    cambia = true;
    const vacias = Array.from({ length: ancho - f.childCount }, () => esquema.nodes.celda.createAndFill()!);
    filas.push(f.copy(f.content.append(Fragment.from(vacias))));
  });
  return cambia ? tabla.copy(Fragment.from(filas)) : tabla;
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
  // Una línea vacía lleva su <br> (si no, no se ve), también en una celda; un párrafo que acaba en <br>, otro más.
  caja.querySelectorAll(":scope > div:not(.salto):not(.imagen), td > div").forEach((d) => {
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
