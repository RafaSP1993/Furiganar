// El salto de página (Fase 6g; en la 6i.4, el nodo `salto`). Ctrl+Intro parte el párrafo del cursor y pone el
// salto en medio, en un paso de deshacer. Retroceso al principio del párrafo de después (o Supr al final del de
// antes) lo borra: lo hace ProseMirror (joinBackward / joinForward borran un bloque atómico vecino).
import type { Node as NodoPM } from "@tiptap/pm/model";
import { TextSelection } from "@tiptap/pm/state";
import { aplicar, componiendo, ctx, enTabla } from "./contexto";
import { esquema } from "./esquema";
import { ampliarARubies, palabraEn } from "./ruby";

const tieneLetras = (n: NodoPM) => n.textContent.length > 0;

/**
 * Inserta un salto de página en el cursor (con selección, la sustituye). En una celda no se pone: un salto no va en una
 * tabla. Devuelve "ok", "sin-cursor" o "en-tabla".
 */
export function insertarSalto(): string {
  if (componiendo()) return "sin-cursor";
  if (enTabla()) return "en-tabla";
  const estado = ctx.view.state;
  const tr = estado.tr;
  const s = estado.selection;
  if (!s.empty) {
    const r = ampliarARubies(estado.doc, s.from, s.to); // nunca se parte una palabra con furigana
    tr.setSelection(TextSelection.create(tr.doc, r.from, r.to)).deleteSelection();
  } else {
    const p = palabraEn(estado.doc, s.from); // el cursor dentro de una palabra con furigana: detrás de ella
    if (p) tr.setSelection(TextSelection.create(tr.doc, p.fin));
  }
  const $p = tr.selection.$from;
  if ($p.parent.type !== esquema.nodes.paragraph) return "sin-cursor";
  const par = $p.parent;
  const izq = par.cut(0, $p.parentOffset);
  let der = par.cut($p.parentOffset);
  if (!tieneLetras(der)) der = esquema.nodes.paragraph.create({ estilo: "" });
  const nodos: NodoPM[] = [];
  if (tieneLetras(izq)) nodos.push(izq);
  nodos.push(esquema.nodes.salto.create(), der);
  const ini = $p.before();
  tr.replaceWith(ini, $p.after(), nodos);
  const cursor = ini + (tieneLetras(izq) ? izq.nodeSize : 0) + 1 + 1;
  tr.setSelection(TextSelection.create(tr.doc, cursor)).scrollIntoView();
  aplicar(tr);
  return "ok";
}
