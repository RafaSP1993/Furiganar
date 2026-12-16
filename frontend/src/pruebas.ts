// Ayudas para las pruebas de Chrome (tests/chrome/): lo que las pruebas viejas leían de las funciones internas
// del editor, con las mismas coordenadas por «letras» (el texto sin las lecturas). No las usa Python.
import { redo, undo } from "@tiptap/pm/history";
import { GapCursor } from "@tiptap/pm/gapcursor";
import { NodeSelection, Selection, TextSelection } from "@tiptap/pm/state";
import { CellSelection } from "@tiptap/pm/tables";
import { avisarCambio, ctx, pedir } from "./contexto";
import { letraDePos, posDeLetra, rangoDeLetras, totalLetras } from "./posiciones";
import { finDeLinea } from "./analisis";
import { estiloSeleccion, formatearVarios } from "./formato";
import * as pag from "./paginas";
import { normalizarTexto } from "./busqueda";
import { apuntarRango, htmlSeleccion } from "./furigana";
import { textoPlanoDe } from "./pegado";
import { htmlDe, htmlSinImagenes } from "./serializar";

const doc = () => ctx.view.state.doc;

/** El modo página (T9): lo que las pruebas viejas leían de las variables internas del editor. */
export const paginas = {
  /** El último reparto (resultadoPaginas): lineas, paginas, p0, unidades, ms, partes… */
  get resultado() {
    return pag.resultado();
  },
  /** Si hay un recálculo pendiente (temporizadorPaginas o fotogramaPaginas). */
  get pendiente() {
    return pag.pendiente();
  },
  /** Cuántas veces se han olvidado todas las líneas medidas. */
  get invalidaciones() {
    return pag.cuantasInvalidaciones();
  },
  /** Los selectores de las reglas de <style id="franjas"> (estiloFranjas.sheet.cssRules). */
  reglas: pag.selectoresReglas,
  /** paginar(): recalcula ya; paginar(null): sin mover la vista. */
  paginar: (ancla?: null) => pag.paginar(ancla),
  invalidarPaginas: pag.invalidarPaginas,
  pagina: pag.pagina,
  medidasHoja: pag.medidasHoja,
  zoomEfectivo: pag.zoomEfectivo,
  trozosDe: pag.trozosDe,
  finDeLinea,
  HUECO_HOJAS: pag.HUECO_HOJAS,
};

export const pruebas = {
  get cambios() {
    return ctx.cambios;
  },
  get componiendo() {
    return ctx.view.composing;
  },
  /** El HTML del documento (como htmlDocumento). */
  html: () => htmlDe(doc()),
  /** El texto que se lee, sin las lecturas. */
  visible: () => doc().textContent,
  letras: () => totalLetras(doc()),
  /** El texto plano de todo el documento (como textoPlano(editor)): una línea por párrafo, sin lecturas. */
  textoPlano: () => textoPlanoDe(doc().content),
  /** Selecciona las letras [a, b) (como seleccionar(rangoLetras(editor, a, b))). */
  elegir(a: number, b: number): boolean {
    const r = rangoDeLetras(doc(), a, b);
    if (!r) return false;
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), r.from, r.to)));
    ctx.view.focus();
    return true;
  },
  /** El cursor delante de la letra n (como cursorEnLetra). */
  ponerCursor(n: number): void {
    const pos = posDeLetra(doc(), n);
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), pos)));
    ctx.view.focus();
  },
  /** En qué letra está el cursor; null si hay una selección. */
  cursor(): number | null {
    const s = ctx.view.state.selection;
    return s.empty ? letraDePos(doc(), s.head) : null;
  },
  /** Varios formatos en un paso de deshacer (la función interna del editor viejo). */
  formatearVarios,
  /** El estilo de párrafo de la selección (estiloSeleccion del editor viejo). */
  estiloSeleccion,
  /** El estilo de cada párrafo ("" = Normal; "salto" para un salto de página e "imagen" para una imagen). */
  estilos: () => {
    const out: string[] = [];
    doc().forEach((n) => out.push(n.type.name === "paragraph" ? (n.attrs.estilo as string) : n.type.name));
    return out;
  },
  /** El HTML de la selección (htmlSeleccion del editor viejo; sin selección, selecciona todo). */
  htmlSeleccion,
  /** La selección en letras [a, b) (como seleccionEnLetras). */
  seleccion(): [number, number] {
    const s = ctx.view.state.selection;
    return [letraDePos(doc(), s.from), letraDePos(doc(), s.to)];
  },
  /** La letra que hay antes de un punto del DOM (nodo, offset), p. ej. el principio de una línea medida. */
  letraDeDom: (nodo: Node, offset: number): number => letraDePos(doc(), ctx.view.posAtDOM(nodo, offset)),
  /** El cursor en un punto del DOM (nodo, offset), como un Range colapsado de antes (sirve para las líneas vacías). */
  cursorEnDom(nodo: Node, offset: number): void {
    const pos = ctx.view.posAtDOM(nodo, offset);
    ctx.view.dispatch(ctx.view.state.tr.setSelection(Selection.near(doc().resolve(pos))));
    ctx.view.focus();
  },
  /** El cursor al principio (o al final) de la línea i: el bloque i de la raíz (como cursorEnBordeDeLinea). */
  cursorEnLinea(i: number, alFinal = false): boolean {
    const d = doc();
    if (i < 0 || i >= d.childCount) return false;
    let pos = 0;
    for (let k = 0; k < i; k++) pos += d.child(k).nodeSize;
    const destino = alFinal ? pos + d.child(i).nodeSize - 1 : pos + 1;
    ctx.view.dispatch(ctx.view.state.tr.setSelection(Selection.near(d.resolve(destino), alFinal ? -1 : 1)));
    ctx.view.focus();
    return true;
  },
  /** Ctrl+Z y Ctrl+Y del historial de ProseMirror (el execCommand('undo') de antes ya no sirve). */
  deshacer: (): boolean => undo(ctx.view.state, ctx.view.dispatch),
  rehacer: (): boolean => redo(ctx.view.state, ctx.view.dispatch),
  /** Una tecla como la vería el editor (sus atajos), p. ej. tecla("Enter", "Enter"): para Qt, donde no hay teclado. */
  tecla(key: string, code = key, ctrl = false, shift = false): boolean {
    const e = new KeyboardEvent("keydown", { key, code, ctrlKey: ctrl, shiftKey: shift, bubbles: true, cancelable: true });
    return !!ctx.view.someProp("handleKeyDown", (f: (v: unknown, e: KeyboardEvent) => boolean) => f(ctx.view, e));
  },
  /** Los avisos a Python, como los mandaba el editor viejo (pedir y avisarCambio). */
  pedir: (tipo: "f2" | "sel" | "pag" | "marcas" | "enlace" | "abrir" | "imagen" | "propImagen") => pedir(tipo),
  /** Qué selección hay: "texto", "imagen" (una imagen seleccionada), "hueco" (el gapcursor), "celdas" u "otra". */
  tipoSeleccion(): string {
    const s = ctx.view.state.selection;
    if (s instanceof GapCursor) return "hueco";
    if (s instanceof CellSelection) return "celdas";
    if (s instanceof NodeSelection) return s.node.type.name === "imagen" ? "imagen" : "otra";
    return s instanceof TextSelection && s.$head.parent.inlineContent ? "texto" : "otra";
  },
  /** Selecciona el bloque i de la raíz (una imagen) o pone el gapcursor delante de él. */
  seleccionarBloque(i: number, hueco = false): boolean {
    const d = doc();
    if (i < 0 || i > d.childCount) return false;
    let pos = 0;
    for (let k = 0; k < i; k++) pos += d.child(k).nodeSize;
    const sel = hueco ? new GapCursor(d.resolve(pos)) : NodeSelection.create(d, pos);
    ctx.view.dispatch(ctx.view.state.tr.setSelection(sel));
    ctx.view.focus();
    return true;
  },
  /** El texto de cada tabla del documento: tablas → filas → celdas, con los párrafos de una celda unidos con «|». */
  tablas(): string[][][] {
    const out: string[][][] = [];
    doc().forEach((t) => {
      if (t.type.name !== "tabla") return;
      const filas: string[][] = [];
      t.forEach((f) => {
        const celdas: string[] = [];
        f.forEach((c) => {
          const parrafos: string[] = [];
          c.forEach((p) => parrafos.push(p.textContent));
          celdas.push(parrafos.join("|"));
        });
        filas.push(celdas);
      });
      out.push(filas);
    });
    return out;
  },
  /**
   * El cursor al principio (o al final) del texto de una celda: tabla t, fila f y celda c (desde 0). Sirve en el borde de
   * dos celdas, donde ponerCursor(n) da el principio de la siguiente.
   */
  cursorEnCelda(t: number, f: number, c: number, alFinal = false): boolean {
    let pos = 0, i = 0, hecho = false;
    doc().forEach((n, desde) => {
      if (hecho || n.type.name !== "tabla" || i++ !== t || f >= n.childCount || c >= n.child(f).childCount) return;
      pos = desde + 1;
      for (let k = 0; k < f; k++) pos += n.child(k).nodeSize;
      pos += 1;
      for (let k = 0; k < c; k++) pos += n.child(f).child(k).nodeSize;
      pos += alFinal ? n.child(f).child(c).nodeSize - 2 : 2;
      hecho = true;
    });
    if (!hecho) return false;
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), pos)));
    ctx.view.focus();
    return true;
  },
  /** Qué celda tiene el cursor: [tabla, fila, celda], o null fuera de una tabla. */
  celdaDelCursor(): [number, number, number] | null {
    const $h = ctx.view.state.selection.$head;
    let d = $h.depth;
    while (d > 0 && $h.node(d).type.name !== "celda") d--;
    if (!d) return null;
    let t = 0;
    for (let k = 0; k < $h.index(0); k++) if (doc().child(k).type.name === "tabla") t++;
    return [t, $h.index(d - 2), $h.index(d - 1)];
  },
  /** El HTML del documento sin imágenes (lo que van a ver el recuento y las estadísticas). */
  htmlSinImagenes: () => htmlSinImagenes(doc()),
  avisarCambio: () => avisarCambio(),
  /** Apunta las letras [a, b) como texto pendiente de furigana (apuntarRango del editor viejo) y avisa «furi». */
  apuntar(a: number, b: number, kana = ""): void {
    const r = rangoDeLetras(doc(), a, b);
    if (r) apuntarRango(r.from, r.to, kana);
  },
  /** La normalización de la búsqueda (normalizarTexto del editor viejo). */
  normalizarTexto,
  paginas,
};

export type Pruebas = typeof pruebas;

export function instalarPruebas(): void {
  const w = window as unknown as Record<string, unknown>;
  w.pruebas = pruebas;
  // Lo que leen los scripts compartidos de tests/paginas_comun.py (JS_VISTA y JS_NUMEROS, también en Qt) con los
  // nombres del editor viejo; el elemento #editor ya está en window como «editor».
  Object.defineProperty(w, "resultadoPaginas", { get: pag.resultado, configurable: true });
  w.zoomEfectivo = pag.zoomEfectivo;
  w.medidasHoja = pag.medidasHoja;
  w.HUECO_HOJAS = pag.HUECO_HOJAS;
}
