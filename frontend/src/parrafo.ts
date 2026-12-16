// Formato directo del párrafo: alineación, sangría, primera línea (字下げ), interlineado, lista, borde y sombreado. Actúa
// sobre los párrafos que toca la selección (o el del cursor), en un paso de deshacer. Manda sobre el estilo; pulsar otra
// vez el botón activo lo quita. La barra marca lo que se ve: el formato directo o, si no hay, el del estilo (leído del
// CSS calculado). La viñeta y el número los pinta el CSS (::marker): no son texto.
import type { Node as NodoPM } from "@tiptap/pm/model";
import { splitBlock } from "@tiptap/pm/commands";
import type { Command, Transaction } from "@tiptap/pm/state";
import { aplicar, componiendo, ctx } from "./contexto";
import { alinearImagen } from "./imagen";
import { ALINEACIONES, BORDES, ID_DATOS, INTERLINEADOS, LISTAS, SANGRIA_MAX, SIN_FORMATO_DIRECTO, esquema } from "./esquema";

export type Resultado = "ok" | "sin-cambio" | "componiendo";

/** Los párrafos de [from, to), con su posición: también los de las celdas de una tabla. */
function parrafosEntre(doc: NodoPM, from: number, to: number, hacer: (n: NodoPM, pos: number) => void): void {
  doc.nodesBetween(from, to, (n, pos) => {
    if (n.type === esquema.nodes.paragraph) hacer(n, pos);
    return !n.isTextblock;
  });
}

/**
 * Los párrafos (sin los saltos) que toca la selección, con su posición; sin selección, el del cursor. Con una selección
 * de celdas, solo los de las celdas elegidas (sus `from` y `to` abarcan también las de en medio).
 */
export function parrafosDeSeleccion(): Array<{ n: NodoPM; pos: number }> {
  const { doc, selection: s } = ctx.view.state;
  const out: Array<{ n: NodoPM; pos: number }> = [];
  for (const r of s.ranges) parrafosEntre(doc, r.$from.pos, r.$to.pos, (n, pos) => out.push({ n, pos }));
  if (!out.length && s.$from.parent.type === esquema.nodes.paragraph) out.push({ n: s.$from.parent, pos: s.$from.before() });
  return out.sort((a, b) => a.pos - b.pos);
}

/** Cambia los atributos de los párrafos de la selección en un paso de deshacer; `nuevos` da los que cambian. */
function cambiar(nuevos: (n: NodoPM, pos: number) => Record<string, unknown>): Resultado {
  if (componiendo()) return "componiendo";
  const tr = ctx.view.state.tr;
  for (const { n, pos } of parrafosDeSeleccion()) {
    const attrs = nuevos(n, pos);
    if (Object.keys(attrs).some((k) => attrs[k] !== n.attrs[k])) tr.setNodeMarkup(pos, undefined, { ...n.attrs, ...attrs });
  }
  return aplicar(tr) ? "ok" : "sin-cambio";
}

/** Quita el formato directo de los párrafos de [from, to) (o del párrafo de `from`) en la transacción. */
export function quitarFormatoDeParrafos(tr: Transaction, from: number, to: number): void {
  const quitar = (n: NodoPM, pos: number) => {
    if (n.type !== esquema.nodes.paragraph) return;
    const sin: Record<string, unknown> = { ...n.attrs, ...SIN_FORMATO_DIRECTO };
    if (Object.keys(sin).some((k) => sin[k] !== n.attrs[k])) tr.setNodeMarkup(pos, undefined, sin);
  };
  let alguno = false;
  parrafosEntre(tr.doc, from, to, (n, pos) => {
    alguno = true;
    quitar(n, pos);
  });
  const $p = tr.doc.resolve(from);
  if (!alguno && $p.parent.type === esquema.nodes.paragraph) quitar($p.parent, $p.before());
}

// --- Lo que se ve ---

function estiloDe(pos: number): CSSStyleDeclaration | null {
  const el = ctx.view.nodeDOM(pos);
  return el instanceof HTMLElement ? getComputedStyle(el) : null;
}

function alineacionVisible(n: NodoPM, pos: number): string {
  if (n.attrs.alineacion) return n.attrs.alineacion as string;
  const a = estiloDe(pos)?.textAlign || "";
  if (a === "center") return "centro";
  if (a === "justify") return "justificado";
  return a === "end" || a === "right" ? "derecha" : "izquierda";
}

function sangriaVisible(n: NodoPM, pos: number): number {
  if (n.attrs.sangria !== null) return n.attrs.sangria as number;
  const s = estiloDe(pos);
  if (!s) return 0;
  const vertical = (s.writingMode || "").startsWith("vertical");
  const px = parseFloat(s.getPropertyValue("margin-inline-start")) || parseFloat(vertical ? s.marginTop : s.marginLeft) || 0;
  const letra = parseFloat(s.fontSize) || 0;
  return letra > 0 ? Math.max(0, Math.min(SANGRIA_MAX, Math.round(px / letra))) : 0;
}

function primeraVisible(n: NodoPM, pos: number): number {
  if (n.attrs.primera !== null) return n.attrs.primera as number;
  return (parseFloat(estiloDe(pos)?.textIndent || "") || 0) > 0 ? 1 : 0;
}

export interface EstadoParrafo {
  /** Lo que se ve: "izquierda", "centro", "derecha", "justificado"; "" si los párrafos difieren. */
  alineacion: string;
  /** Sangría visible en em (de 0 a 10); null si los párrafos difieren. */
  sangria: number | null;
  /** 字下げ visible: 1 o 0; null si los párrafos difieren. */
  primera: number | null;
  /** Interlineado directo ("18"…); "" si es el del estilo; null si los párrafos difieren. */
  interlineado: string | null;
  /** Lista ("disco", "punto", "cifras", "circulo", "kanji"); "" si no hay o si los párrafos difieren. */
  lista: string;
  /** Borde ("caja", "abajo"); "" si no hay o si los párrafos difieren. */
  borde: string;
  /** Sombreado (id de un resaltado); "" si no hay o si los párrafos difieren. */
  sombreado: string;
}

/** El estado del párrafo para la barra (como en Word: marcado si lo está en todos los párrafos). */
export function estadoParrafo(): EstadoParrafo {
  const ps = parrafosDeSeleccion();
  const unico = <T,>(vs: T[], mixto: T): T => (vs.length && vs.every((v) => v === vs[0]) ? vs[0] : mixto);
  return {
    alineacion: unico(ps.map(({ n, pos }) => alineacionVisible(n, pos)), ""),
    sangria: unico<number | null>(ps.map(({ n, pos }) => sangriaVisible(n, pos)), null),
    primera: unico<number | null>(ps.map(({ n, pos }) => primeraVisible(n, pos)), null),
    interlineado: unico<string | null>(ps.map(({ n }) => n.attrs.interlineado as string), null),
    lista: unico(ps.map(({ n }) => n.attrs.lista as string), ""),
    borde: unico(ps.map(({ n }) => n.attrs.borde as string), ""),
    sombreado: unico(ps.map(({ n }) => n.attrs.sombreado as string), ""),
  };
}

// --- Funciones del puente ---

/**
 * Alineación. Si todos los párrafos ya la tienen: con formato directo, se quita (manda el estilo); si viene del estilo,
 * se pone la izquierda (arriba en vertical), como Ctrl+E en Word.
 */
export function alinear(valor: string): Resultado {
  if (!ALINEACIONES.includes(valor)) return "sin-cambio";
  const imagen = alinearImagen(valor); // con una imagen seleccionada, se alinea ella
  if (imagen !== null) return imagen;
  const ps = parrafosDeSeleccion();
  const todos = ps.length > 0 && ps.every(({ n, pos }) => alineacionVisible(n, pos) === valor);
  return cambiar((n) => {
    if (!todos) return { alineacion: valor };
    if (n.attrs.alineacion === valor) return { alineacion: "" };
    return { alineacion: valor === "izquierda" ? n.attrs.alineacion : "izquierda" };
  });
}

/** Aumenta (paso 1) o reduce (paso −1) la sangría en 1 em, de 0 a 10, a partir de la que se ve. */
export function sangrar(paso: number): Resultado {
  const d = paso > 0 ? 1 : -1;
  return cambiar((n, pos) => {
    const actual = sangriaVisible(n, pos);
    const nueva = Math.max(0, Math.min(SANGRIA_MAX, actual + d));
    return nueva === actual ? {} : { sangria: nueva };
  });
}

/** Sangría de primera línea (字下げ) de 1 em: se activa o se desactiva. */
export function primeraLinea(): Resultado {
  const ps = parrafosDeSeleccion();
  const todos = ps.length > 0 && ps.every(({ n, pos }) => primeraVisible(n, pos) === 1);
  return cambiar((n) => {
    if (!todos) return { primera: 1 };
    return { primera: n.attrs.primera === 1 ? null : 0 };
  });
}

/** Interlineado: "18", "20", "23", "25" o "30" (×10); "" vuelve al del estilo. */
export function interlinear(valor: string): Resultado {
  if (valor !== "" && !INTERLINEADOS.includes(valor)) return "sin-cambio";
  return cambiar(() => ({ interlineado: valor }));
}

/** Pone `valor` en el atributo de todos los párrafos; si todos lo tienen ya, lo quita (como los botones de Word). */
function conmutar(atributo: "lista" | "borde" | "sombreado", valor: string): Resultado {
  const ps = parrafosDeSeleccion();
  const todos = ps.length > 0 && ps.every(({ n }) => n.attrs[atributo] === valor);
  return cambiar(() => ({ [atributo]: todos ? "" : valor }));
}

/** Lista de un nivel: "disco" o "punto" (viñetas), "cifras", "circulo" o "kanji" (numeración); "" la quita. */
export function listar(valor: string): Resultado {
  if (valor !== "" && !LISTAS.includes(valor)) return "sin-cambio";
  return conmutar("lista", valor);
}

/** Borde del párrafo: "caja" o "abajo" (línea inferior); "" lo quita. Párrafos seguidos iguales comparten el recuadro. */
export function bordear(valor: string): Resultado {
  if (valor !== "" && !BORDES.includes(valor)) return "sin-cambio";
  return conmutar("borde", valor);
}

/** Sombreado del párrafo con el color de un resaltado (su id); "" lo quita. */
export function sombrear(id: string): Resultado {
  if (id !== "" && !ID_DATOS.test(id)) return "sin-cambio";
  return conmutar("sombreado", id);
}

/**
 * Intro en un elemento de lista vacío, o Retroceso al principio de un elemento: sale de la lista (el párrafo se queda,
 * sin viñeta ni número), como en Word. Mientras el IME compone, no actúa.
 */
function salirDeLista(alPrincipio: boolean): Command {
  return (estado, dispatch, view) => {
    if (view?.composing) return false;
    const { $from, empty } = estado.selection;
    const p = $from.parent;
    if (!empty || p.type !== esquema.nodes.paragraph || !p.attrs.lista) return false;
    if (alPrincipio ? $from.parentOffset !== 0 : p.content.size !== 0) return false;
    if (dispatch) dispatch(estado.tr.setNodeMarkup($from.before(), undefined, { ...p.attrs, lista: "" }).scrollIntoView());
    return true;
  };
}
export const introEnListaVacia: Command = salirDeLista(false);
export const retrocesoEnLista: Command = salirDeLista(true);

/**
 * Intro al final de un párrafo: el nuevo conserva el formato directo del párrafo (con la lista, el borde y el
 * sombreado; como en Word) y su estilo es Normal.
 * En medio del párrafo lo hace `splitBlock`, que ya copia los atributos a las dos mitades.
 */
export const introConFormato: Command = (estado, dispatch, view) => {
  if (view?.composing) return false;
  const { $from, empty } = estado.selection;
  if (!empty || $from.parent.type !== esquema.nodes.paragraph || $from.parentOffset < $from.parent.content.size) return false;
  const attrs = { ...$from.parent.attrs, estilo: "" };
  return splitBlock(
    estado,
    dispatch &&
      ((tr: Transaction) => {
        tr.setNodeMarkup(tr.selection.$from.before(), undefined, attrs);
        dispatch(tr);
      }),
  );
};
