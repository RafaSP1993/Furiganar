// Copiar y pegar (6i.4, T8; RF-05). Pegar: el HTML del portapapeles pasa por el parser del esquema (lo que no puede
// poner la barra se queda solo con su texto), en lugar del htmlLimpio() del editor viejo. Copiar: el texto plano sin
// lecturas y el HTML con el <ruby> entero, el mismo marcado que se guarda. Con tablas: lo pegado en una tabla se aplana
// (una celda solo lleva párrafos) y una tabla pegada fuera entra entera, entre dos párrafos.
import { Fragment, type Node as NodoPM, Slice } from "@tiptap/pm/model";
import { Plugin, Selection, TextSelection } from "@tiptap/pm/state";
import { CellSelection, deleteCellSelection } from "@tiptap/pm/tables";
import type { EditorView } from "@tiptap/pm/view";
import { aplicar, enTabla, pedir } from "./contexto";
import { esquema } from "./esquema";
import { ampliarARubies } from "./ruby";
import { contenidoDeCeldas, htmlDeFragmento, sliceDeHtml } from "./serializar";

const { tabla, fila, paragraph, br } = esquema.nodes;

/** El texto de un párrafo: sus <br> son saltos de línea, o `enBr` (un espacio, en una celda). */
function lineaDe(bloque: NodoPM, enBr = "\n"): string {
  let s = "";
  bloque.forEach((n) => (s += n.isText ? n.text : n.type === br ? enBr : ""));
  return s;
}

/** Una fila en texto plano: las celdas separadas con tabulador; dentro de una celda, párrafos y <br> con un espacio. */
function lineaDeFila(f: NodoPM): string {
  const celdas: string[] = [];
  f.forEach((c) => {
    const partes: string[] = [];
    c.forEach((p) => partes.push(lineaDe(p, " ")));
    celdas.push(partes.join(" "));
  });
  return celdas.join("\t");
}

/**
 * El texto plano de un fragmento: una línea por párrafo (y por <br>), sin lecturas; el salto de página y la imagen no
 * son texto. Una tabla da una línea por fila (lineaDeFila), también las filas sueltas de una selección de celdas.
 */
export function textoPlanoDe(fragmento: Fragment): string {
  const lineas: string[] = [];
  let suelto = "";
  fragmento.forEach((n) => {
    if (n.isTextblock) lineas.push(lineaDe(n));
    else if (n.type === tabla) n.forEach((f) => lineas.push(lineaDeFila(f)));
    else if (n.type === fila) lineas.push(lineaDeFila(n));
    else if (n.isInline) suelto += n.isText ? n.text : n.type === br ? "\n" : "";
  });
  return suelto + lineas.join("\n");
}

/**
 * Lo que va en una celda: las tablas pasan a ser los párrafos de sus celdas, fila a fila, y las imágenes y los saltos se
 * quitan. Un lado abierto dentro de una tabla queda abierto en su párrafo.
 */
export function aplanarParaCelda(trozo: Slice): Slice {
  if (trozo.content.firstChild?.isInline) return trozo;
  const hijos: NodoPM[] = [];
  trozo.content.forEach((n) => {
    if (n.type === paragraph) hijos.push(n);
    else if (n.type === tabla) n.forEach((f) => f.forEach((c) => c.forEach((p) => hijos.push(p))));
  });
  if (!hijos.length) return Slice.empty;
  // El lado abierto: un párrafo abierto, o el que estaba abierto dentro de la tabla (tabla, fila, celda y párrafo).
  const abierto = (n: NodoPM | null, prof: number) => (n?.type === paragraph ? prof >= 1 : n?.type === tabla && prof >= 4);
  const ini = abierto(trozo.content.firstChild, trozo.openStart) ? 1 : 0;
  const fin = abierto(trozo.content.lastChild, trozo.openEnd) ? 1 : 0;
  return new Slice(Fragment.from(hijos), ini, fin);
}

/** Un trozo que empieza o acaba en una tabla, cerrado por ese lado: la tabla entra entera. */
function tablaCerrada(trozo: Slice): Slice {
  const ini = trozo.content.firstChild?.type === tabla ? 0 : trozo.openStart;
  const fin = trozo.content.lastChild?.type === tabla ? 0 : trozo.openEnd;
  return ini === trozo.openStart && fin === trozo.openEnd ? trozo : new Slice(trozo.content, ini, fin);
}

/** El contenido de [from, to) para el portapapeles: dentro de un solo párrafo, sin el párrafo (como antes). */
export function contenidoDe(doc: NodoPM, from: number, to: number): Fragment {
  const trozo = doc.slice(from, to);
  return trozo.openStart > 0 && trozo.content.childCount === 1 && trozo.content.firstChild!.isTextblock
    ? trozo.content.firstChild!.content
    : trozo.content;
}

/** Windows envuelve lo copiado: <html><body><!--StartFragment-->…<!--EndFragment-->. */
export function fragmentoDeWindows(html: string): string {
  const ini = html.indexOf("<!--StartFragment-->"), fin = html.indexOf("<!--EndFragment-->");
  return ini !== -1 && fin > ini ? html.slice(ini + "<!--StartFragment-->".length, fin) : html;
}

/**
 * Copiar y cortar una selección de celdas: el HTML lleva una tabla con esas celdas y el texto plano, una línea por
 * fila. Cortar vacía las celdas (deleteCellSelection), no las borra.
 */
function copiarCeldas(view: EditorView, s: CellSelection, e: ClipboardEvent, cortar: boolean): boolean {
  const trozo = contenidoDeCeldas(s.content());
  e.preventDefault();
  e.clipboardData!.setData("text/html", htmlDeFragmento(trozo));
  e.clipboardData!.setData("text/plain", textoPlanoDe(trozo));
  if (cortar) deleteCellSelection(view.state, (tr) => aplicar(tr.scrollIntoView()));
  return true;
}

function copiar(view: EditorView, e: ClipboardEvent, cortar: boolean): boolean {
  const s = view.state.selection;
  if (s.empty || !e.clipboardData) return false;
  if (s instanceof CellSelection) return copiarCeldas(view, s, e, cortar);
  const r = ampliarARubies(view.state.doc, s.from, s.to);
  const contenido = contenidoDe(view.state.doc, r.from, r.to);
  e.preventDefault();
  e.clipboardData.setData("text/html", htmlDeFragmento(contenido));
  e.clipboardData.setData("text/plain", textoPlanoDe(contenido));
  if (cortar) aplicar(view.state.tr.deleteRange(r.from, r.to).scrollIntoView());
  return true;
}

/**
 * Pega un HTML en la selección (ampliada a las palabras con furigana), en un paso de deshacer. En una tabla, lo pegado
 * se aplana (aplanarParaCelda); fuera, una tabla al principio o al final de lo pegado entra cerrada por ese lado, entre
 * dos párrafos, y sin dejar un párrafo vacío delante (como al insertar una imagen).
 */
export function pegarHtml(view: EditorView, html: string): void {
  const s = view.state.selection;
  const r = ampliarARubies(view.state.doc, s.from, s.to);
  // Cada palabra con furigana pegada lleva un id nuevo (lo da el parser): no se funde con una igual de al lado.
  const leido: Slice = sliceDeHtml(html);
  const trozo = enTabla(view.state) ? aplanarParaCelda(leido) : tablaCerrada(leido);
  const $fin = view.state.doc.resolve(r.to);
  const attrsFinal = $fin.parent.type === esquema.nodes.paragraph ? $fin.parent.attrs : null;
  const tr = view.state.tr.replaceRange(r.from, r.to, trozo);
  if (trozo.content.firstChild?.type === tabla && !trozo.openStart) {
    // El trozo de párrafo que queda delante de la tabla, si está vacío, sobra.
    const $ini = tr.doc.resolve(tr.mapping.map(r.from, -1));
    const antes = $ini.depth === 1 && !$ini.parent.content.size && $ini.node(0).maybeChild($ini.index(0) + 1);
    if (antes && antes.type === tabla) tr.delete($ini.before(), $ini.after());
  }
  const fin = tr.mapping.map(r.to, 1);
  // Como en Word: con varios párrafos, el último pegado se une a la cola del párrafo de destino y se queda con su
  // estilo y su formato de párrafo (ProseMirror le dejaría los del HTML pegado).
  const varios = trozo.content.childCount > 1 && !!trozo.content.firstChild?.isTextblock;
  const $nuevo = tr.doc.resolve(fin);
  if (varios && attrsFinal && $nuevo.parent.type === esquema.nodes.paragraph) {
    const actuales = $nuevo.parent.attrs;
    if (Object.keys(attrsFinal).some((k) => attrsFinal[k] !== actuales[k])) tr.setNodeMarkup($nuevo.before(), undefined, attrsFinal);
  }
  const $cursor = tr.doc.resolve(fin);
  tr.setSelection($cursor.parent.inlineContent ? TextSelection.create(tr.doc, fin) : Selection.near($cursor, 1)).scrollIntoView();
  aplicar(tr);
}

/**
 * Si lo que se pega es una imagen (una captura, una imagen copiada del navegador): el portapapeles no trae texto y
 * trae un archivo de imagen o un HTML con una <img> que no es un bloque de imagen de la app. Si trae texto, se pega el
 * texto: Word pone también una imagen del trozo copiado.
 */
export function esPegarImagen(datos: DataTransfer | null, html: string): boolean {
  if (!datos || (datos.getData("text/plain") || "").trim()) return false;
  if (/class="?imagen\b/.test(html)) return false;
  const archivo = Array.from(datos.items || []).some((i) => i.kind === "file" && i.type.startsWith("image/"));
  return archivo || /<img\b/i.test(html);
}

export const pluginPegado = new Plugin({
  props: {
    handlePaste(view, e) {
      if (view.composing) return true;
      const html = fragmentoDeWindows(e.clipboardData?.getData("text/html") || "");
      if (esPegarImagen(e.clipboardData, html)) {
        // La imagen la lee Python del portapapeles, la reduce y llama a insertarImagen.
        e.preventDefault();
        pedir("imagen");
        return true;
      }
      if (!html.trim()) return false; // texto plano: lo pega ProseMirror (una línea por párrafo)
      e.preventDefault();
      pegarHtml(view, html);
      return true;
    },
    clipboardTextSerializer: (trozo) => textoPlanoDe(trozo.content),
    handleDOMEvents: {
      copy: (view, e) => copiar(view, e as ClipboardEvent, false),
      cut: (view, e) => copiar(view, e as ClipboardEvent, true),
    },
  },
});
