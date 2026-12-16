// Imágenes: un bloque atómico (`imagen` en esquema.ts) con la imagen dentro del HTML como data URI. Python la lee, la
// reduce y llama a insertarImagen; aquí van los comandos y lo que hace falta para escribir junto a ella. Detrás de una
// imagen siempre hay un párrafo; delante de una imagen sin párrafo (principio, tras otra imagen o un salto) se escribe
// con el gapcursor de ProseMirror.
import { GapCursor } from "@tiptap/pm/gapcursor";
import { keymap } from "@tiptap/pm/keymap";
import type { Node as NodoPM } from "@tiptap/pm/model";
import { type Command, type EditorState, NodeSelection, Plugin, type Selection, TextSelection, type Transaction } from "@tiptap/pm/state";
import { aplicar, componiendo, ctx, enTabla, pedir } from "./contexto";
import { ALINEACIONES_IMAGEN, ALT_MAX, ANCHOS, SRC_IMAGEN, esquema, pideParrafoDetras } from "./esquema";
import { ampliarARubies, palabraEn } from "./ruby";

const tieneLetras = (n: NodoPM) => n.textContent.length > 0;
const esImagen = (n: NodoPM | null | undefined): n is NodoPM => !!n && n.type === esquema.nodes.imagen;

/** La imagen seleccionada (con un clic o con las flechas), o null. */
export function imagenSeleccionada(estado: EditorState = ctx.view.state): NodeSelection | null {
  const s = estado.selection;
  return s instanceof NodeSelection && esImagen(s.node) ? s : null;
}

/**
 * Pone un bloque (una imagen o una tabla) en el cursor, como el salto de página: parte el párrafo (nunca una palabra con
 * furigana), no deja un párrafo vacío delante y sí uno detrás. Con selección, la sustituye; con el gapcursor o una
 * imagen seleccionada, va ahí o detrás de ella, y entonces solo lleva un párrafo detrás si `parrafoDetras` (si no, el
 * cursor irá al gapcursor). Devuelve la transacción, sin aplicar, y dónde empieza el bloque; o null si no hay sitio.
 */
export function ponerBloque(estado: EditorState, bloque: NodoPM, parrafoDetras: boolean): { tr: Transaction; ini: number } | null {
  const tr = estado.tr;
  const s = estado.selection;
  let entreBloques: number | null = null;
  if (s instanceof GapCursor) entreBloques = s.head;
  else if (s instanceof NodeSelection) entreBloques = s.to;
  else if (!s.empty) {
    const r = ampliarARubies(estado.doc, s.from, s.to);
    tr.setSelection(TextSelection.create(tr.doc, r.from, r.to)).deleteSelection();
  } else {
    const p = palabraEn(estado.doc, s.from);
    if (p) tr.setSelection(TextSelection.create(tr.doc, p.fin));
  }
  if (entreBloques !== null) {
    tr.insert(entreBloques, bloque);
    const despues = entreBloques + bloque.nodeSize;
    if (parrafoDetras && tr.doc.resolve(despues).nodeAfter?.type !== esquema.nodes.paragraph) {
      tr.insert(despues, esquema.nodes.paragraph.create());
    }
    return { tr, ini: entreBloques };
  }
  const $p = tr.selection.$from;
  if ($p.parent.type !== esquema.nodes.paragraph) return null;
  const par = $p.parent;
  const izq = par.cut(0, $p.parentOffset);
  let der = par.cut($p.parentOffset);
  if (!tieneLetras(der)) der = esquema.nodes.paragraph.create({ estilo: "" });
  const nodos: NodoPM[] = [];
  if (tieneLetras(izq)) nodos.push(izq);
  nodos.push(bloque, der);
  const ini = $p.before();
  tr.replaceWith(ini, $p.after(), nodos);
  return { tr, ini: ini + (tieneLetras(izq) ? izq.nodeSize : 0) };
}

/**
 * Inserta una imagen en el cursor, en un paso de deshacer (ponerBloque), y el cursor queda al principio del párrafo de
 * detrás (o en el gapcursor, si detrás hay otra imagen). En una celda no se pone (una imagen no va en una tabla).
 * Devuelve "ok", "componiendo", "no-valida" o "en-tabla".
 */
export function insertarImagen(src: string, alt = "", ancho = "100"): string {
  if (componiendo()) return "componiendo";
  if (!SRC_IMAGEN.test(src)) return "no-valida";
  if (enTabla()) return "en-tabla";
  const imagen = esquema.nodes.imagen.create({
    src,
    alt: String(alt).slice(0, ALT_MAX),
    ancho: ANCHOS.includes(ancho) ? ancho : "100",
  });
  const puesto = ponerBloque(ctx.view.state, imagen, false);
  if (!puesto) return "no-valida";
  const { tr, ini } = puesto;
  const despues = ini + imagen.nodeSize;
  const sig = tr.doc.resolve(despues).nodeAfter;
  if (sig && sig.type === esquema.nodes.paragraph) tr.setSelection(TextSelection.create(tr.doc, despues + 1));
  else tr.setSelection(new GapCursor(tr.doc.resolve(despues)));
  aplicar(tr.scrollIntoView());
  return "ok";
}

/** Ancho, alineación y texto alternativo de la imagen seleccionada, o null si no hay ninguna. */
export function infoImagen(): { ancho: string; alineacion: string; alt: string } | null {
  const s = imagenSeleccionada();
  if (!s) return null;
  const { ancho, alineacion, alt } = s.node.attrs;
  return { ancho, alineacion, alt };
}

/** Cambia la imagen seleccionada en un paso de deshacer. Devuelve "ok", "sin-imagen" o "componiendo". */
export function ponerImagen(ancho: string, alineacion: string, alt: string): string {
  if (componiendo()) return "componiendo";
  const s = imagenSeleccionada();
  if (!s) return "sin-imagen";
  const attrs = {
    ...s.node.attrs,
    ancho: ANCHOS.includes(ancho) ? ancho : s.node.attrs.ancho,
    alineacion: ALINEACIONES_IMAGEN.includes(alineacion) ? alineacion : s.node.attrs.alineacion,
    alt: String(alt ?? "").slice(0, ALT_MAX),
  };
  const tr = ctx.view.state.tr.setNodeMarkup(s.from, undefined, attrs);
  tr.setSelection(NodeSelection.create(tr.doc, s.from));
  aplicar(tr);
  return "ok";
}

/**
 * Alinea la imagen seleccionada (los botones y Ctrl+L, Ctrl+E y Ctrl+R). Pulsar la alineación que ya tiene la deja
 * centrada, que es la de por defecto; justificado no hace nada. Devuelve null si no hay una imagen seleccionada, para que
 * se alineen los párrafos como siempre.
 */
export function alinearImagen(alineacion: string): "ok" | "sin-cambio" | "componiendo" | null {
  const s = imagenSeleccionada();
  if (!s) return null;
  if (!ALINEACIONES_IMAGEN.includes(alineacion)) return "sin-cambio";
  const nueva = alineacion === s.node.attrs.alineacion ? "centro" : alineacion;
  if (nueva === s.node.attrs.alineacion) return "sin-cambio";
  const r = ponerImagen(s.node.attrs.ancho, nueva, s.node.attrs.alt);
  return r === "componiendo" ? "componiendo" : "ok";
}

/** El cursor justo detrás de la imagen: el principio del párrafo siguiente o, si detrás hay otra imagen, el gapcursor. */
function detrasDe(estado: EditorState, s: NodeSelection): Selection {
  const $despues = estado.doc.resolve(s.to);
  const sig = $despues.nodeAfter;
  return sig && sig.type === esquema.nodes.paragraph
    ? TextSelection.create(estado.doc, s.to + 1)
    : new GapCursor($despues);
}

/**
 * Junto a las imágenes:
 * - el documento acaba siempre en un párrafo, para poder seguir escribiendo detrás de la última imagen o tabla;
 * - un clic en la imagen la selecciona siempre (con el editor sin foco, Chromium dejaría el cursor entre el párrafo y la
 *   imagen, en una posición que no es de texto, y el IME escribiría la palabra dos veces);
 * - con la imagen seleccionada, lo que se escribe, también con el IME, va justo detrás de ella y no la borra (con el
 *   IME, Chromium escribiría la palabra dos veces);
 * - un doble clic pide a Python el diálogo de la imagen.
 */
export const pluginImagenes = new Plugin({
  appendTransaction(_trs, _antes, estado) {
    if (!pideParrafoDetras(estado.doc.lastChild)) return null;
    return estado.tr.insert(estado.doc.content.size, esquema.nodes.paragraph.create());
  },
  props: {
    handleDOMEvents: {
      mousedown(view, e) {
        const bloque = e.button === 0 ? (e.target as Element).closest?.(".imagen") : null;
        if (!bloque || !view.dom.contains(bloque)) return false;
        const pos = view.posAtDOM(bloque, 0);
        const $p = view.state.doc.resolve(pos);
        const desde = esImagen($p.nodeAfter) ? pos : $p.before();
        if (!esImagen(view.state.doc.nodeAt(desde))) return false;
        e.preventDefault();
        view.focus();
        if (!imagenSeleccionada(view.state) || view.state.selection.from !== desde) {
          view.dispatch(view.state.tr.setSelection(NodeSelection.create(view.state.doc, desde)));
        }
        if (e.detail === 2) pedir("propImagen");
        return true;
      },
      compositionstart(view) {
        const s = imagenSeleccionada(view.state);
        if (s) view.dispatch(view.state.tr.setSelection(detrasDe(view.state, s)));
        return false;
      },
    },
    handleTextInput(view, _desde, _hasta, texto) {
      const s = imagenSeleccionada(view.state);
      if (!s) return false;
      const tr = view.state.tr.setSelection(detrasDe(view.state, s));
      tr.insertText(texto);
      view.dispatch(tr.scrollIntoView());
      return true;
    },
  },
});

/** Con el gapcursor junto a una imagen, Retroceso borra la de delante y Supr la de detrás, como desde el texto. */
const borrarJuntoAlHueco = (lado: -1 | 1): Command => (estado, dispatch) => {
  const s = estado.selection;
  if (!(s instanceof GapCursor)) return false;
  const nodo = lado < 0 ? s.$head.nodeBefore : s.$head.nodeAfter;
  if (!esImagen(nodo)) return false;
  const desde = lado < 0 ? s.head - nodo.nodeSize : s.head;
  if (dispatch) dispatch(estado.tr.delete(desde, desde + nodo.nodeSize).scrollIntoView());
  return true;
};

export const tecladoImagenes = keymap({ Backspace: borrarJuntoAlHueco(-1), Delete: borrarJuntoAlHueco(1) });
