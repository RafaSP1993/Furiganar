// Enlaces: la marca «enlace» (<a href>). Se ponen, editan y quitan en un paso de deshacer; una palabra con furigana
// entra entera. El editor nunca navega: un clic pone el cursor y Ctrl+clic pide a Python que abra la dirección (aviso
// «abrir»); Ctrl+K le pide el diálogo (aviso «enlace»).
import type { Mark, Node as NodoPM } from "@tiptap/pm/model";
import { Plugin, TextSelection } from "@tiptap/pm/state";
import { aplicar, componiendo, ctx, pedir } from "./contexto";
import { enlaceValido, esquema } from "./esquema";
import { ampliarARubies, palabraEn } from "./ruby";

/** Lo que Python necesita para el diálogo: el texto, la dirección y si hay selección (y de varios párrafos). */
export interface InfoEnlace {
  texto: string;
  href: string;
  seleccion: boolean;
  varios: boolean;
}

const marcaEnlace = (n: NodoPM | null | undefined): Mark | null =>
  n ? esquema.marks.enlace.isInSet(n.marks) || null : null;

/** El tramo del enlace junto a `pos` (el de la letra de después o, si no, el de la de antes), o null. */
function enlaceEn(doc: NodoPM, pos: number): { from: number; to: number; marca: Mark } | null {
  const $p = doc.resolve(pos);
  const marca = marcaEnlace($p.nodeAfter) || marcaEnlace($p.nodeBefore);
  if (!marca) return null;
  const inicio = $p.start();
  let from = -1, to = -1;
  let res: { from: number; to: number; marca: Mark } | null = null;
  $p.parent.forEach((n, offset) => {
    if (res) return;
    const a = inicio + offset;
    if (marcaEnlace(n)?.eq(marca)) {
      if (from < 0) from = a;
      to = a + n.nodeSize;
    } else if (from >= 0) {
      if (pos >= from && pos <= to) res = { from, to, marca };
      from = -1;
    }
  });
  if (!res && from >= 0 && pos >= from && pos <= to) res = { from, to, marca };
  return res;
}

/** El tramo sobre el que actúan las herramientas: la selección (ampliada a las palabras enteras) o el enlace del cursor. */
function tramo(): { from: number; to: number; seleccion: boolean } | null {
  const { doc, selection } = ctx.view.state;
  if (!selection.empty) return { ...ampliarARubies(doc, selection.from, selection.to), seleccion: true };
  const e = enlaceEn(doc, selection.from);
  return e ? { from: e.from, to: e.to, seleccion: false } : null;
}

const variosParrafos = (doc: NodoPM, from: number, to: number) => !doc.resolve(from).sameParent(doc.resolve(to));

/** El enlace de la selección o del cursor: su texto (sin lecturas), su dirección ("" si no hay o difieren). */
export function infoEnlace(): InfoEnlace {
  const doc = ctx.view.state.doc;
  const r = tramo();
  if (!r) return { texto: "", href: "", seleccion: false, varios: false };
  const hrefs = new Set<string>();
  doc.nodesBetween(r.from, r.to, (n) => {
    if (n.isText) hrefs.add(marcaEnlace(n)?.attrs.href || "");
  });
  return {
    texto: doc.textBetween(r.from, r.to, "\n"),
    href: hrefs.size === 1 ? [...hrefs][0] : "",
    seleccion: r.seleccion,
    varios: variosParrafos(doc, r.from, r.to),
  };
}

/**
 * Pone un enlace, en un paso de deshacer:
 * - sobre la selección o el enlace del cursor, con el mismo texto (o vacío), envuelve el texto y conserva su formato y
 *   su furigana; con otro texto, lo cambia por el nuevo, con el formato de la primera letra y sin furigana;
 * - sin selección y fuera de un enlace, inserta el texto (o la dirección, si no hay texto) en el cursor.
 * Devuelve "ok", "no-valida", "componiendo" o "sin-cambio".
 */
export function ponerEnlace(texto: string, href: string): string {
  if (componiendo()) return "componiendo";
  if (!enlaceValido(href)) return "no-valida";
  texto = texto.replace(/[\r\n]+/g, " ");
  const estado = ctx.view.state;
  const { doc } = estado;
  const tipo = esquema.marks.enlace;
  const marca = tipo.create({ href });
  const sinRubyNiEnlace = (marcas: readonly Mark[]) =>
    marcas.filter((m) => m.type !== esquema.marks.ruby && m.type !== tipo);
  const tr = estado.tr;
  const r = tramo();
  if (r) {
    const actual = doc.textBetween(r.from, r.to, "\n");
    if (!texto || texto === actual || variosParrafos(doc, r.from, r.to)) {
      tr.removeMark(r.from, r.to, tipo).addMark(r.from, r.to, marca);
      tr.setSelection(r.seleccion ? TextSelection.create(tr.doc, r.from, r.to) : TextSelection.create(tr.doc, r.to));
    } else {
      const primera = doc.resolve(r.from).nodeAfter;
      tr.replaceWith(r.from, r.to, esquema.text(texto, marca.addToSet(sinRubyNiEnlace(primera ? primera.marks : []))));
      tr.setSelection(TextSelection.create(tr.doc, r.from + texto.length));
    }
  } else {
    const nuevo = texto || href;
    // Nunca dentro de una palabra con furigana: detrás de ella.
    const pos = palabraEn(doc, estado.selection.from)?.fin ?? estado.selection.from;
    const marcas = sinRubyNiEnlace(estado.storedMarks || doc.resolve(pos).marks());
    tr.insert(pos, esquema.text(nuevo, marca.addToSet(marcas)));
    tr.setSelection(TextSelection.create(tr.doc, pos + nuevo.length));
  }
  return aplicar(tr.scrollIntoView()) ? "ok" : "sin-cambio";
}

/** Quita el enlace de la selección o el del cursor, en un paso de deshacer. Devuelve "ok", "sin-enlace" o "componiendo". */
export function quitarEnlace(): string {
  if (componiendo()) return "componiendo";
  const r = tramo();
  const tipo = esquema.marks.enlace;
  if (!r || !ctx.view.state.doc.rangeHasMark(r.from, r.to, tipo)) return "sin-enlace";
  return aplicar(ctx.view.state.tr.removeMark(r.from, r.to, tipo)) ? "ok" : "sin-enlace";
}

/** El <a> del editor donde cae un clic (el objetivo puede ser un texto), o null. */
function enlaceDe(view: { dom: HTMLElement }, objetivo: EventTarget | null): HTMLElement | null {
  const nodo = objetivo as Node | null;
  const el = nodo && nodo.nodeType === Node.TEXT_NODE ? nodo.parentElement : (nodo as Element | null);
  const a = el?.closest?.("a");
  return a && view.dom.contains(a) ? (a as HTMLElement) : null;
}

/**
 * Un clic en un enlace no navega (solo pone el cursor). Ctrl+clic pone el cursor en el enlace y pide a Python que lo
 * abra; no deja que ProseMirror seleccione el párrafo entero, que es lo que hace Ctrl+clic. Con el IME componiendo, no
 * hace nada.
 */
export const pluginEnlaces = new Plugin({
  props: {
    handleClick(view, pos, evento) {
      if (!(evento.ctrlKey || evento.metaKey) || !enlaceDe(view, evento.target)) return false;
      if (view.composing) return true; // mientras el IME compone, nada (y que ProseMirror no seleccione el párrafo)
      view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, pos)));
      pedir("abrir");
      return true;
    },
    handleDOMEvents: {
      click(view, evento) {
        if (enlaceDe(view, evento.target)) evento.preventDefault();
        return false;
      },
    },
  },
});
