// Tablas: los nodos tabla, fila y celda (esquema.ts) con prosemirror-tables (`tablaEditable`, al final de los plugins,
// sin columnResizing). Aquí van insertar y editar una tabla, y las teclas en una tabla y junto a ella. Una celda solo
// lleva párrafos: una tabla, una imagen o un salto no van dentro (insertarlos avisa; al pegar se aplanan, pegado.ts).
import { GapCursor } from "@tiptap/pm/gapcursor";
import { keymap } from "@tiptap/pm/keymap";
import { type Command, type EditorState, Plugin, Selection, TextSelection, type Transaction } from "@tiptap/pm/state";
import {
  addColumnAfter, addColumnBefore, addRowAfter, addRowBefore, CellSelection, deleteColumn, deleteRow, goToNextCell,
  isInTable, nextCell, selectedRect, tableEditing,
} from "@tiptap/pm/tables";
import type { EditorView } from "@tiptap/pm/view";
import { aplicar, componiendo, ctx, enTabla } from "./contexto";
import { ACCIONES_TABLA, COLUMNAS_MAX, FILAS_MAX, esquema } from "./esquema";
import { ponerBloque } from "./imagen";

const entre1Y = (n: unknown, max: number) => Number.isInteger(n) && (n as number) >= 1 && (n as number) <= max;
const esTabla = (n: { type: unknown } | null | undefined) => !!n && n.type === esquema.nodes.tabla;

/**
 * Inserta una tabla de `filas` × `columnas` en el cursor, en un paso de deshacer. Como una imagen (ponerBloque): parte el
 * párrafo, no deja uno vacío delante y sí uno detrás; con selección, la sustituye; con el gapcursor, va ahí, y con una
 * imagen seleccionada, detrás de ella. Cada celda lleva un párrafo vacío y el cursor queda en la primera.
 * Devuelve "ok", "componiendo", "no-valida" (de 1 a 50 filas y de 1 a 10 columnas) o "en-tabla" (el cursor está en una
 * celda: una tabla no va dentro de otra).
 */
export function insertarTabla(filas: number, columnas: number): string {
  if (componiendo()) return "componiendo";
  if (!entre1Y(filas, FILAS_MAX) || !entre1Y(columnas, COLUMNAS_MAX)) return "no-valida";
  if (enTabla()) return "en-tabla";
  const { tabla, fila, celda, paragraph } = esquema.nodes;
  const unaFila = () => fila.create(null, Array.from({ length: columnas }, () => celda.create(null, paragraph.create())));
  const nueva = tabla.create(null, Array.from({ length: filas }, unaFila));
  const puesto = ponerBloque(ctx.view.state, nueva, true);
  if (!puesto) return "no-valida";
  // tabla, fila, celda y párrafo: el texto de la primera celda empieza cuatro posiciones después de la tabla.
  puesto.tr.setSelection(TextSelection.create(puesto.tr.doc, puesto.ini + 4));
  aplicar(puesto.tr.scrollIntoView());
  return "ok";
}

/** Borra la tabla del cursor; el cursor queda al principio del párrafo de detrás. */
const borrarTabla: Command = (estado, dispatch) => {
  const $c = estado.selection.$from;
  let d = $c.depth;
  while (d > 0 && !esTabla($c.node(d))) d--;
  if (!d) return false;
  if (dispatch) {
    const ini = $c.before(d);
    const tr = estado.tr.delete(ini, $c.after(d));
    const $ini = tr.doc.resolve(ini);
    tr.setSelection($ini.nodeAfter?.type === esquema.nodes.paragraph ? TextSelection.create(tr.doc, ini + 1) : Selection.near($ini, 1));
    dispatch(tr.scrollIntoView());
  }
  return true;
};

const ORDENES: Record<string, Command> = {
  "fila-antes": addRowBefore,
  "fila-despues": addRowAfter,
  "columna-antes": addColumnBefore,
  "columna-despues": addColumnAfter,
  "borrar-fila": deleteRow,
  "borrar-columna": deleteColumn,
  "borrar-tabla": borrarTabla,
};

/**
 * «Editar tabla» (las siete acciones de `ACCIONES_TABLA`) en la tabla del cursor, en un paso de deshacer. Borrar la única
 * fila o la única columna borra la tabla (prosemirror-tables no lo hace). Una tabla no pasa de 10 columnas.
 * Devuelve "ok", "sin-tabla", "componiendo" o "no-valida" (una acción que no existe o la 11.ª columna).
 */
export function editarTabla(accion: string): string {
  if (componiendo()) return "componiendo";
  if (!ACCIONES_TABLA.includes(accion)) return "no-valida";
  const estado = ctx.view.state;
  if (!(estado.selection instanceof CellSelection) && !isInTable(estado)) return "sin-tabla";
  const rect = selectedRect(estado);
  if (accion.startsWith("columna-") && rect.map.width >= COLUMNAS_MAX) return "no-valida";
  const todas = (accion === "borrar-fila" && rect.top === 0 && rect.bottom === rect.map.height) ||
    (accion === "borrar-columna" && rect.left === 0 && rect.right === rect.map.width);
  const hechas: Transaction[] = [];
  (todas ? borrarTabla : ORDENES[accion])(estado, (tr) => hechas.push(tr));
  return hechas.length && aplicar(hechas[0].scrollIntoView()) ? "ok" : "sin-tabla";
}

// --- Teclas ---

const enVertical = (view: EditorView) => view.dom.classList.contains("vertical");

/**
 * Tab: a la celda siguiente, con su contenido elegido (lo que se escribe lo sustituye, como en Word). En la última celda
 * añade una fila y pasa a su primera celda; la fila nueva es su propio paso de deshacer (closeHistory, con `aplicar`):
 * si no, Ctrl+Z quitaría a la vez la fila y lo escrito justo antes con el IME. Fuera de una tabla no hace nada.
 */
const tab: Command = (estado, dispatch, view) => {
  if (view?.composing || !isInTable(estado)) return false;
  if (goToNextCell(1)(estado, dispatch)) return true;
  if (!dispatch) return true;
  const rect = selectedRect(estado);
  const hechas: Transaction[] = [];
  addRowAfter(estado, (tr) => hechas.push(tr));
  if (!hechas.length) return true;
  const tr = hechas[0];
  const tabla = tr.doc.nodeAt(rect.tableStart - 1)!;
  let fila = rect.tableStart;
  for (let i = 0; i < tabla.childCount - 1; i++) fila += tabla.child(i).nodeSize;
  // fila, celda y párrafo: el texto de la primera celda de la fila nueva.
  tr.setSelection(TextSelection.create(tr.doc, fila + 3));
  aplicar(tr.scrollIntoView());
  return true;
};

/** Mayús+Tab: a la celda anterior. En la primera celda no hace nada, pero la tecla no saca el foco del editor. */
const tabAtras: Command = (estado, dispatch, view) => {
  if (view?.composing || !isInTable(estado)) return false;
  goToNextCell(-1)(estado, dispatch);
  return true;
};

/**
 * La celda del cursor si está en su borde en el sentido `dir` (1: hacia el final; -1: hacia el principio): en su último
 * (o primer) párrafo y con `borde()` diciendo que no hay más texto en esa dirección. Como `atEndOfCell` de
 * prosemirror-tables, con el borde medido a nuestro modo.
 */
function celdaEnElBorde(estado: EditorState, dir: number, borde: () => boolean): number | null {
  const s = estado.selection;
  if (!(s instanceof TextSelection) || !s.empty) return null;
  const { $head } = s;
  for (let d = $head.depth - 1; d >= 0; d--) {
    const padre = $head.node(d);
    const i = dir < 0 ? $head.index(d) : $head.indexAfter(d);
    if (i !== (dir < 0 ? 0 : padre.childCount)) return null;
    if (padre.type.spec.tableRole === "cell") return borde() ? $head.before(d) : null;
  }
  return null;
}

/**
 * En vertical, si el cursor está en la primera columna de su párrafo (lado "derecha") o en la última ("izquierda"): no
 * hay texto (sin contar las lecturas) más allá en ese lado.
 */
function sinMasColumnas(view: EditorView, lado: "izquierda" | "derecha"): boolean {
  const { $head } = view.state.selection;
  const c = view.coordsAtPos($head.pos);
  const parrafo = view.nodeDOM($head.before());
  if (!(parrafo instanceof HTMLElement)) return true;
  const caminante = document.createTreeWalker(parrafo, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => ((n.parentElement?.closest("rt") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT)),
  });
  const rango = document.createRange();
  for (let n = caminante.nextNode(); n; n = caminante.nextNode()) {
    rango.selectNodeContents(n);
    for (const caja of Array.from(rango.getClientRects())) {
      if (caja.width < 1 || caja.height < 1) continue;
      const centro = (caja.left + caja.right) / 2;
      if (lado === "izquierda" ? centro < c.left - 1 : centro > c.right + 1) return false;
    }
  }
  return true;
}

/**
 * Las flechas en vertical, en el borde de una celda (prosemirror-tables las piensa en horizontal; en vertical las de
 * `tablaEditable` no actúan). Las filas van de derecha a izquierda y las celdas de cada fila, de arriba abajo:
 * ↓ y ↑, al final o al principio del texto de la celda, van a la celda siguiente o a la anterior (en el orden del
 * documento); ← y →, en la última o la primera columna, van a la fila siguiente o a la anterior (`nextCell`).
 */
const flechaVertical = (tecla: "ArrowDown" | "ArrowUp" | "ArrowLeft" | "ArrowRight"): Command => (estado, dispatch, view) => {
  if (!view || !enVertical(view) || view.composing) return false;
  const enLinea = tecla === "ArrowDown" || tecla === "ArrowUp";
  const dir = tecla === "ArrowDown" || tecla === "ArrowLeft" ? 1 : -1;
  const { $head } = estado.selection;
  const borde = enLinea
    ? () => (dir > 0 ? $head.parentOffset === $head.parent.content.size : $head.parentOffset === 0)
    : () => sinMasColumnas(view, dir > 0 ? "izquierda" : "derecha");
  const celda = celdaEnElBorde(estado, dir, borde);
  if (celda === null) return false;
  let destino: Selection;
  if (enLinea) destino = Selection.near(estado.doc.resolve(estado.selection.head + dir), dir);
  else {
    const $celda = estado.doc.resolve(celda);
    const $sig = nextCell($celda, "vert", dir);
    if ($sig) destino = Selection.near($sig, 1);
    else destino = Selection.near(estado.doc.resolve(dir < 0 ? $celda.before(-1) : $celda.after(-1)), dir);
  }
  if (dispatch) dispatch(estado.tr.setSelection(destino).scrollIntoView());
  return true;
};

/**
 * Retroceso al principio del párrafo de detrás de una tabla (dir -1) y Supr al final del de delante (dir 1): nunca borran
 * celdas. Llevan el cursor al final de la última celda o al principio de la primera y, si el párrafo está vacío, lo
 * quitan, salvo que sea el último del documento o esté entre dos tablas. Con el gapcursor junto a una tabla, solo llevan
 * el cursor a ella. Retroceso en un elemento de lista deja antes quitar la viñeta (retrocesoEnLista).
 */
const juntoALaTabla = (dir: -1 | 1): Command => (estado, dispatch, view) => {
  if (view?.composing) return false;
  const s = estado.selection;
  const doc = estado.doc;
  if (s instanceof GapCursor) {
    if (!esTabla(dir < 0 ? s.$head.nodeBefore : s.$head.nodeAfter)) return false;
    if (dispatch) dispatch(estado.tr.setSelection(Selection.near(doc.resolve(s.head + dir), dir)).scrollIntoView());
    return true;
  }
  if (!(s instanceof TextSelection) || !s.empty || s.$head.depth !== 1) return false;
  const $h = s.$head;
  const parrafo = $h.parent;
  if ((dir < 0 ? $h.parentOffset !== 0 : $h.parentOffset !== parrafo.content.size) || (dir < 0 && parrafo.attrs.lista)) return false;
  const i = $h.index(0);
  const vecino = (k: number) => (k >= 0 && k < doc.childCount ? doc.child(k) : null);
  if (!esTabla(vecino(i + dir))) return false;
  if (!dispatch) return true;
  const ini = $h.before(), fin = $h.after();
  const quitar = !parrafo.content.size && i !== doc.childCount - 1 && !esTabla(vecino(i - dir));
  const tr = estado.tr;
  if (quitar) tr.delete(ini, fin);
  const dentro = dir < 0 ? ini - 1 : (quitar ? ini : fin) + 1;
  tr.setSelection(Selection.near(tr.doc.resolve(dentro), dir));
  dispatch(tr.scrollIntoView());
  return true;
};

/**
 * Las teclas de las tablas, delante de las del editor (pluginsTeclas): Tab, Mayús+Tab, las flechas en vertical, y
 * Retroceso y Supr junto a una tabla. Ninguna actúa con el IME componiendo. Tab con el IME componiendo dentro de una
 * tabla: ProseMirror no ve la tecla y el foco saldría del editor, así que se anula aquí (con un IME real las teclas que
 * procesa el IME llegan como Process, 229, y no se tocan).
 */
export const pluginsTabla = [
  new Plugin({
    props: {
      handleDOMEvents: {
        keydown(view, e) {
          if (e.key !== "Tab" || e.keyCode === 229 || !(view.composing || e.isComposing) || !enTabla(view.state)) return false;
          e.preventDefault();
          return true;
        },
      },
    },
  }),
  keymap({
    Tab: tab,
    "Shift-Tab": tabAtras,
    ArrowDown: flechaVertical("ArrowDown"),
    ArrowUp: flechaVertical("ArrowUp"),
    ArrowLeft: flechaVertical("ArrowLeft"),
    ArrowRight: flechaVertical("ArrowRight"),
    Backspace: juntoALaTabla(-1),
    Delete: juntoALaTabla(1),
  }),
];

/**
 * El plugin `tableEditing` de prosemirror-tables (selección de celdas, fixTables, flechas en horizontal), con sus flechas
 * apagadas en vertical, donde mandan las de `pluginsTabla` y, lejos del borde de una celda, las de Chromium. Va el último
 * de los plugins: el pegado propio (pegado.ts) va antes que el suyo.
 */
export function tablaEditable(): Plugin {
  const original = tableEditing();
  const teclas = original.spec.props!.handleKeyDown!;
  return new Plugin({
    ...original.spec,
    props: {
      ...original.spec.props,
      handleKeyDown(view, e) {
        if (enVertical(view) && e.key.startsWith("Arrow")) return false;
        return teclas.call(this, view, e);
      },
    },
  });
}
