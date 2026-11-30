// Ayudas para las pruebas de Chrome (tests/chrome/): lo que las pruebas viejas leían de las funciones internas
// del editor, con las mismas coordenadas por «letras» (el texto sin las lecturas). No las usa Python.
import { TextSelection } from "@tiptap/pm/state";
import { ctx } from "./contexto";
import { letraDePos, posDeLetra, rangoDeLetras, totalLetras } from "./posiciones";
import { estiloSeleccion, formatearVarios } from "./formato";
import { htmlSeleccion } from "./furigana";
import { textoPlanoDe } from "./pegado";
import { htmlDe } from "./serializar";

const doc = () => ctx.view.state.doc;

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
  /** El estilo de cada párrafo ("" = Normal; "salto" para un salto de página). */
  estilos: () => {
    const out: string[] = [];
    doc().forEach((n) => out.push(n.type.name === "salto" ? "salto" : (n.attrs.estilo as string)));
    return out;
  },
  /** El HTML de la selección (htmlSeleccion del editor viejo; sin selección, selecciona todo). */
  htmlSeleccion,
  /** La selección en letras [a, b) (como seleccionEnLetras). */
  seleccion(): [number, number] {
    const s = ctx.view.state.selection;
    return [letraDePos(doc(), s.from), letraDePos(doc(), s.to)];
  },
};

export type Pruebas = typeof pruebas;

export function instalarPruebas(): void {
  (window as unknown as { pruebas: Pruebas }).pruebas = pruebas;
}
