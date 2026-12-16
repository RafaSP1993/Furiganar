// Buscar y reemplazar (RF-29; 6i.4, T10). Las coincidencias se buscan en el texto que se lee (sin lecturas), en
// «letras» (posiciones.ts), y con las opciones «Ignorar ancho completo/medio» e «Ignorar hiragana/katakana» (las
// tablas las hace Python: conversion.tablas_busqueda). Como en el editor viejo, el texto de todo el documento va
// seguido (sin separar los párrafos) y cada letra se normaliza por separado, así se sabe de qué letra viene cada
// carácter normalizado (ｶﾞ son dos letras y ガ, una que da dos). Una coincidencia no cruza de una celda a otra ni de
// una tabla a lo de detrás (los cortes de textoDelDoc).
//
// Una coincidencia que toca una palabra con furigana se selecciona con la palabra entera (RF-03); al reemplazar, las
// palabras que toca pierden la lectura (ya no correspondería) y lo nuevo es texto con el formato de lo que había.
// Reemplazar y Reemplazar todo son un paso de deshacer cada uno.
import type { Node as NodoPM } from "@tiptap/pm/model";
import { TextSelection, type Transaction } from "@tiptap/pm/state";
import { aplicar, componiendo, ctx } from "./contexto";
import { esquema } from "./esquema";
import { letraDePos, posDeLetra, rangoDeLetras, totalLetras } from "./posiciones";
import { ampliarARubies, rubyDe, tramoDeRuby } from "./ruby";

export interface Opciones {
  ancho?: boolean;
  kana?: boolean;
}
export interface Tablas {
  ancho: Record<string, string>;
  kana: Record<string, string>;
}

let TABLAS: Tablas = { ancho: {}, kana: {} };

/** Las tablas de Python, al cargar el editor ({ancho: {letra: texto}, kana: {letra: letra}}). */
export function tablasBusqueda(tablas: Tablas): void {
  TABLAS = { ancho: tablas?.ancho || {}, kana: tablas?.kana || {} };
}

function normalizarLetra(c: string, op: Opciones, t: Tablas): string {
  let s = op.ancho ? (t.ancho[c] ?? c) : c;
  if (op.kana) {
    let k = "";
    for (const x of s) k += t.kana[x] ?? x;
    s = k;
  }
  return s;
}

/** El texto normalizado letra a letra con las tablas cargadas (las pruebas lo comparan con Python). */
export function normalizarTexto(texto: string, op: Opciones): string {
  let out = "";
  for (const c of texto) out += normalizarLetra(c, op || {}, TABLAS);
  return out;
}

const MARCA_SONORA = /[゙゚]/;

/**
 * Las apariciones de `texto` en `todo` (una letra por unidad de UTF-16, como las letras del editor): [{a, b}], las
 * letras [a, b). Con la búsqueda normalizada, una coincidencia tiene que empezar y acabar en el borde de una letra y
 * no dejar fuera su marca de sonoro: buscando か no se encuentra el principio de が (か + ゙), ni カ en ｶﾞ.
 */
export function coincidenciasEnTexto(
  todo: string, texto: string, op?: Opciones | null, tablas: Tablas = TABLAS, cortes: readonly number[] = [],
): Array<{ a: number; b: number }> {
  if (!texto) return [];
  let hay = todo;
  let origen: number[] | null = null; // origen[j]: la letra de la que sale el carácter j de `hay`
  if (op && (op.ancho || op.kana)) {
    const partes: string[] = [];
    origen = [];
    for (let i = 0; i < todo.length; i++) {
      const s = normalizarLetra(todo[i], op, tablas);
      partes.push(s);
      for (let j = 0; j < s.length; j++) origen.push(i);
    }
    hay = partes.join("");
    let t = "";
    for (const c of texto) t += normalizarLetra(c, op, tablas);
    texto = t;
  }
  const out: Array<{ a: number; b: number }> = [];
  for (let i = hay.indexOf(texto); i !== -1; ) {
    const a = i, b = i + texto.length - 1; // primer y último carácter de `hay`
    const entera = !origen ||
      ((a === 0 || origen[a - 1] !== origen[a]) &&
        (b === hay.length - 1 || origen[b + 1] !== origen[b]) &&
        !MARCA_SONORA.test(hay[b + 1] || ""));
    const desde = origen ? origen[a] : a, hasta = (origen ? origen[b] : b) + 1;
    // Una coincidencia que cruza un corte (de una celda a otra, o de una tabla a lo de detrás) no vale; se sigue
    // buscando desde la letra siguiente, no detrás de ella, para no perder otra que empiece dentro.
    if (!entera || cortes.some((c) => c > desde && c < hasta)) {
      i = hay.indexOf(texto, i + 1);
      continue;
    }
    out.push({ a: desde, b: hasta });
    i = hay.indexOf(texto, i + texto.length);
  }
  return out;
}

/**
 * El texto de todo el documento, letra a letra (sin lecturas, sin separar párrafos ni líneas), y los cortes: la letra
 * donde empieza cada celda y la de detrás de cada tabla. Una coincidencia no cruza un corte.
 */
export function textoDelDoc(doc: NodoPM): { texto: string; cortes: number[] } {
  const partes: string[] = [];
  const cortes: number[] = [];
  let cuenta = 0;
  const recorrer = (padre: NodoPM) =>
    padre.forEach((n) => {
      if (n.isText) {
        partes.push(n.text!);
        cuenta += n.text!.length;
        return;
      }
      const rol = n.type.spec.tableRole;
      if (rol === "cell") cortes.push(cuenta);
      recorrer(n);
      if (rol === "table") cortes.push(cuenta);
    });
  recorrer(doc);
  return { texto: partes.join(""), cortes };
}

interface Coincidencia {
  a: number; // letras
  b: number;
  from: number; // posiciones, sin ampliar
  to: number;
  desde: number; // ampliadas a las palabras con furigana enteras
  hasta: number;
}

function coincidencias(doc: NodoPM, texto: string, op?: Opciones | null): Coincidencia[] {
  const { texto: todo, cortes } = textoDelDoc(doc);
  return coincidenciasEnTexto(todo, texto, op, TABLAS, cortes).map(({ a, b }) => {
    const r = rangoDeLetras(doc, a, b)!;
    const amp = ampliarARubies(doc, r.from, r.to);
    return { a, b, from: r.from, to: r.to, desde: amp.from, hasta: amp.to };
  });
}

function seleccionar(tr: Transaction, desde: number, hasta: number): Transaction {
  return tr.setSelection(TextSelection.create(tr.doc, desde, hasta)).scrollIntoView();
}

/**
 * Selecciona la siguiente (o la anterior) aparición desde la selección actual; al llegar al final, vuelve al
 * principio. Devuelve {total, indice} (indice desde 1; 0 si no hay ninguna).
 */
export function buscar(texto: string, haciaAtras = false, op?: Opciones | null): { total: number; indice: number } {
  const estado = ctx.view.state;
  const cs = coincidencias(estado.doc, texto, op);
  if (!cs.length) return { total: 0, indice: 0 };
  const s = estado.selection;
  // La coincidencia ya seleccionada no cuenta (si no, no se avanzaría).
  const esActual = (c: Coincidencia) => !s.empty && c.desde === s.from && c.hasta === s.to;
  let i: number;
  if (haciaAtras) {
    const previas = cs.filter((c) => c.hasta <= s.from && !esActual(c));
    i = previas.length ? cs.indexOf(previas[previas.length - 1]) : cs.length - 1;
  } else {
    const j = cs.findIndex((c) => c.desde >= s.to && !esActual(c));
    i = j === -1 ? 0 : j;
  }
  ctx.view.dispatch(seleccionar(estado.tr, cs[i].desde, cs[i].hasta));
  pintarSinFoco(cs[i].desde, cs[i].hasta);
  return { total: cs.length, indice: i + 1 };
}

/**
 * Con el diálogo de buscar delante, el editor no tiene el foco y ProseMirror no pone la selección en la página:
 * se pone a mano (como el editor viejo), para que se vea la coincidencia. Al volver el foco, ProseMirror la rehace.
 */
function pintarSinFoco(desde: number, hasta: number): void {
  if (ctx.view.hasFocus()) return;
  try {
    const a = ctx.view.domAtPos(desde), b = ctx.view.domAtPos(hasta);
    const r = document.createRange();
    r.setStart(a.node, a.offset);
    r.setEnd(b.node, b.offset);
    const sel = window.getSelection();
    sel?.removeAllRanges();
    sel?.addRange(r);
  } catch {
    // fuera de la vista: no se pinta
  }
}

/**
 * En la transacción, sustituye las coincidencias dadas (en el documento de partida) por `nuevo`. Primero, las palabras
 * con furigana que tocan pierden la lectura (quitar una marca no mueve las posiciones); luego, de atrás adelante, cada
 * coincidencia se borra párrafo a párrafo (si cruza párrafos, no los une, como el deleteContents de antes) y `nuevo`
 * entra donde empezaba, con el formato de lo que había.
 */
function reemplazarEn(tr: Transaction, cs: Coincidencia[], nuevo: string): void {
  const RUBY = esquema.marks.ruby;
  for (const c of cs) {
    tr.doc.nodesBetween(c.from, c.to, (n, pos) => {
      const m = n.isText ? rubyDe(n) : null;
      if (m) {
        const t = tramoDeRuby(tr.doc, Math.max(pos, c.from));
        if (t) tr.removeMark(t.ini, t.fin, RUBY);
      }
      return true;
    });
  }
  for (let j = cs.length - 1; j >= 0; j--) {
    const c = cs[j];
    const marcas = tr.doc.resolve(c.from).marksAcross(tr.doc.resolve(c.to)) || [];
    // Los trozos de cada párrafo, de atrás adelante.
    const trozos: Array<[number, number]> = [];
    tr.doc.nodesBetween(c.from, c.to, (n, pos) => {
      if (!n.isTextblock) return true;
      const ini = Math.max(c.from, pos + 1), fin = Math.min(c.to, pos + n.nodeSize - 1);
      if (fin > ini) trozos.push([ini, fin]);
      return false;
    });
    for (let k = trozos.length - 1; k >= 0; k--) tr.delete(trozos[k][0], trozos[k][1]);
    if (nuevo) tr.insert(c.from, esquema.text(nuevo, marcas.filter((m) => m.type !== RUBY)));
  }
}

/** Reemplaza la aparición seleccionada (si lo está) y pasa a la siguiente. */
export function reemplazar(texto: string, nuevo: string, op?: Opciones | null): { total: number; indice: number } {
  if (componiendo()) return { total: 0, indice: 0 };
  const estado = ctx.view.state;
  const s = estado.selection;
  const cs = coincidencias(estado.doc, texto, op);
  const k = s.empty ? -1 : cs.findIndex((c) => c.desde === s.from && c.hasta === s.to);
  if (k !== -1) {
    const tr = estado.tr;
    reemplazarEn(tr, [cs[k]], nuevo || "");
    // Tras lo nuevo (como cursorEnLetra: al final del nodo de texto de antes si la letra empieza otro).
    const pos = posDeLetra(tr.doc, cs[k].a + (nuevo || "").length, true);
    tr.setSelection(TextSelection.create(tr.doc, pos));
    aplicar(tr);
  }
  return buscar(texto, false, op);
}

/** Reemplaza todas las apariciones en un solo paso de deshacer. Devuelve cuántas. */
export function reemplazarTodo(texto: string, nuevo: string, op?: Opciones | null): number {
  if (componiendo()) return 0;
  const estado = ctx.view.state;
  const cs = coincidencias(estado.doc, texto, op);
  if (!cs.length) return 0;
  const antes = letraDePos(estado.doc, estado.selection.from);
  const tr = estado.tr;
  reemplazarEn(tr, cs, nuevo || "");
  const pos = posDeLetra(tr.doc, Math.min(antes, totalLetras(tr.doc)), true);
  tr.setSelection(TextSelection.create(tr.doc, pos));
  aplicar(tr);
  return cs.length;
}
