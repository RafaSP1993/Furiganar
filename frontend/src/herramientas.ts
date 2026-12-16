// Lo que queda del editor (6i.4, T10): la vista vertical (RF-30), el tipo de carácter (RF-25), los símbolos (RF-31)
// y el panel de navegación (RF-37). Cada herramienta que cambia el documento es un paso de deshacer (aplicar).
import type { Node as NodoPM } from "@tiptap/pm/model";
import { TextSelection } from "@tiptap/pm/state";
import { CellSelection } from "@tiptap/pm/tables";
import { pedirMarcas } from "./analisis";
import { aplicar, componiendo, ctx, ponerClase } from "./contexto";
import { esquema as esq } from "./esquema";
import { letraDePos, rangoDeLetras } from "./posiciones";
import { reajustarModoPagina } from "./paginas";
import { ampliarARubies, rubyDe } from "./ruby";

const doc = () => ctx.view.state.doc;

// --- Vista: texto vertical (Fase 5) ---

/** Vertical (true) u horizontal. El modo página es solo horizontal (6h): en vertical se ve continuo. */
export function aplicarVista(vertical: boolean): void {
  document.documentElement.classList.toggle("vertical", !!vertical);
  ponerClase("vertical", !!vertical); // las flechas de furigana.ts miran esta clase de #editor
  pedirMarcas();
  reajustarModoPagina();
}

// --- Tipo de carácter (文字種変換, Fase 6f) ---
// Python convierte (conversion.py) y aquí solo se cambia el texto, en dos pasos: textosParaConvertir() da los trozos
// de texto de la selección y aplicarConversion(nuevos) los sustituye en un paso de deshacer. Las palabras con furigana
// no se tocan (ni la base ni la lectura): se saltan y Python avisa de cuántas eran.

interface TramoTexto {
  from: number;
  to: number;
  texto: string;
}
let conversionPendiente: {
  ini: number;
  fin: number;
  version: number;
  tramos: TramoTexto[];
  /** Con una selección de celdas: sus celdas de anclaje y de cabeza, para volver a elegirlas. */
  celdas: { anchor: number; head: number } | null;
} | null = null;

/** Los trozos de texto de [from, to): letras seguidas del mismo nodo de texto, fuera de las palabras con furigana. */
export function tramosDeTexto(from: number, to: number): TramoTexto[] {
  const out: TramoTexto[] = [];
  doc().nodesBetween(from, to, (n, pos) => {
    if (!n.isText) return true;
    if (rubyDe(n)) return false;
    const a = Math.max(from, pos), b = Math.min(to, pos + n.nodeSize);
    if (b > a) out.push({ from: a, to: b, texto: n.text!.slice(a - pos, b - pos) });
    return false;
  });
  return out;
}

/**
 * Los trozos de texto de la selección para que Python los convierta. Con una selección de celdas, solo los de las celdas
 * elegidas (sus `from` y `to` abarcan también las de en medio).
 */
export function textosParaConvertir(): { textos: string[]; rubies: number } | null {
  conversionPendiente = null;
  const s = ctx.view.state.selection;
  if (componiendo() || s.empty) return null;
  const rangos = s.ranges.map((r) => ampliarARubies(doc(), r.$from.pos, r.$to.pos)).sort((a, b) => a.from - b.from);
  const ini = letraDePos(doc(), rangos[0].from), fin = letraDePos(doc(), rangos[rangos.length - 1].to);
  if (fin <= ini) return null;
  const tramos = rangos.flatMap((r) => tramosDeTexto(r.from, r.to));
  const ids = new Set<string>();
  for (const r of rangos) {
    doc().nodesBetween(r.from, r.to, (n) => {
      const m = n.isText ? rubyDe(n) : null;
      if (m) ids.add(m.attrs.id as string);
      return true;
    });
  }
  const celdas = s instanceof CellSelection ? { anchor: s.$anchorCell.pos, head: s.$headCell.pos } : null;
  conversionPendiente = { ini, fin, version: ctx.cambios, tramos, celdas };
  return { textos: tramos.map((t) => t.texto), rubies: ids.size };
}

/**
 * nuevos: el texto convertido de cada trozo, en el mismo orden. Devuelve "ok", "sin-cambio" o "cambiado" (el
 * documento cambió entre los dos pasos). Lo nuevo conserva el formato del trozo; la selección vuelve con el largo
 * nuevo (ｶﾞ, dos letras, pasa a ガ, una).
 */
export function aplicarConversion(nuevos: string[]): "ok" | "sin-cambio" | "cambiado" {
  const p = conversionPendiente;
  conversionPendiente = null;
  if (!p || p.version !== ctx.cambios || componiendo() || !Array.isArray(nuevos) || nuevos.length !== p.tramos.length) return "cambiado";
  const tr = ctx.view.state.tr;
  let diferencia = 0, algo = false;
  // De atrás adelante: así no se mueven las posiciones de los trozos de delante.
  for (let j = p.tramos.length - 1; j >= 0; j--) {
    const t = p.tramos[j];
    if (nuevos[j] === t.texto) continue;
    const marcas = tr.doc.resolve(t.from).marksAcross(tr.doc.resolve(t.to)) || [];
    if (nuevos[j]) tr.replaceWith(t.from, t.to, esq.text(nuevos[j], marcas));
    else tr.delete(t.from, t.to);
    diferencia += nuevos[j].length - t.texto.length;
    algo = true;
  }
  if (!algo) return "sin-cambio";
  if (p.celdas) {
    tr.setSelection(CellSelection.create(tr.doc, tr.mapping.map(p.celdas.anchor), tr.mapping.map(p.celdas.head)));
  } else {
    const vuelta = rangoDeLetras(tr.doc, p.ini, p.fin + diferencia);
    if (vuelta) tr.setSelection(TextSelection.create(tr.doc, vuelta.from, vuelta.to));
  }
  aplicar(tr.scrollIntoView());
  return "ok";
}

// --- Símbolos (menú Insertar, Fase 6f) ---
// Un símbolo suelto se escribe como si se tecleara (dentro del formato donde esté el cursor). Una pareja (「」, 『』…)
// sin selección se escribe entera con el cursor en medio; con selección, la envuelve (la palabra con furigana entra
// entera). Siempre un paso de deshacer.

export function insertarSimbolo(abre: string, cierra?: string | null): "ok" | "componiendo" {
  if (componiendo()) return "componiendo";
  const v = ctx.view;
  v.focus();
  const s = v.state.selection;
  const tr = v.state.tr;
  if (cierra && !s.empty) {
    const r = ampliarARubies(v.state.doc, s.from, s.to);
    // Primero el de cierre: así no se mueve el punto de apertura. Sin la marca ruby (no es inclusiva).
    tr.insertText(cierra, r.to);
    tr.insertText(abre, r.from);
    tr.setSelection(TextSelection.create(tr.doc, r.from + abre.length, r.to + abre.length));
  } else {
    tr.insertText(abre + (cierra || ""));
    if (cierra) tr.setSelection(TextSelection.create(tr.doc, tr.selection.from - cierra.length));
  }
  aplicar(tr.scrollIntoView());
  return "ok";
}

// --- Panel de navegación (Fase 6g) ---
// Los títulos del documento (estilos Título 1 y Título 2), con su número de línea (cada bloque de la raíz es una
// línea, también el salto de página) para saltar a ellos.

const NIVELES: Record<string, number> = { titulo1: 1, titulo2: 2 };

/** El texto de un título para el panel: sin lecturas, en una línea y corto (el espacio de ancho completo se queda). */
function textoDeTitulo(n: NodoPM): string {
  let t = "";
  n.forEach((h) => {
    if (h.isText) t += h.text;
    else if (h.type === esq.nodes.br) t += "\n";
  });
  return t.replace(/[ \t\r\n ]+/g, " ").trim().slice(0, 80);
}

export function esquema(): Array<{ nivel: number; texto: string; linea: number }> {
  const out: Array<{ nivel: number; texto: string; linea: number }> = [];
  doc().forEach((n, _pos, i) => {
    const nivel = n.type === esq.nodes.paragraph ? NIVELES[n.attrs.estilo as string] : 0;
    if (!nivel) return;
    const texto = textoDeTitulo(n);
    if (texto) out.push({ nivel, texto, linea: i });
  });
  return out;
}

/**
 * Lleva el cursor al principio del título de la línea i y lo enseña arriba. Si el documento ha cambiado y en la
 * línea i ya no está ese título, lo busca por su texto. Devuelve false si no lo encuentra.
 */
export function irATitulo(i: number, texto: string): boolean {
  const d = doc();
  const posiciones: number[] = [];
  d.forEach((_n, pos) => posiciones.push(pos));
  const esEse = (k: number) => {
    if (k < 0 || k >= d.childCount) return false;
    const n = d.child(k);
    return n.type === esq.nodes.paragraph && !!NIVELES[n.attrs.estilo as string] && textoDeTitulo(n) === texto;
  };
  let k = esEse(i) ? i : -1;
  if (k < 0) for (let j = 0; j < d.childCount && k < 0; j++) if (esEse(j)) k = j;
  if (k < 0) return false;
  const v = ctx.view;
  v.focus();
  v.dispatch(v.state.tr.setSelection(TextSelection.create(d, posiciones[k] + 1)));
  (v.nodeDOM(posiciones[k]) as HTMLElement | null)?.scrollIntoView({ block: "start", inline: "nearest" });
  return true;
}
