// Formato de carácter, estilos de párrafo, resaltados y colores (6i.4, T4): transacciones de ProseMirror en
// lugar de execCommand() y volcarCopia(). Cada herramienta es un paso de deshacer (RF-04) y la palabra con
// furigana entra entera (RNF-05). Mismos nombres, argumentos y respuestas que en el editor viejo.
import type { MarkType, Node as NodoPM } from "@tiptap/pm/model";
import { aplicar, componiendo, ctx } from "./contexto";
import { ID_DATOS, SIN_FORMATO_DIRECTO, claseEstilo, esquema, familiaLimpia, TAMANO, ESPACIADO } from "./esquema";
import { htmlSinImagenes } from "./serializar";
import { imagenSeleccionada } from "./imagen";
import { ampliarARubies } from "./ruby";
import { estadoParrafo, parrafosDeSeleccion, quitarFormatoDeParrafos, type EstadoParrafo } from "./parrafo";

type Booleano = "negrita" | "subrayado" | "bouten" | "tachado" | "tcy";
type ConValor = "fuente" | "tamano" | "espaciado" | "color" | "resaltado";
export type TipoFormato = Booleano | ConValor;

const BOOLEANOS: Booleano[] = ["negrita", "subrayado", "bouten", "tachado", "tcy"];
const ATRIBUTO: Record<ConValor, "v" | "id"> = { fuente: "v", tamano: "v", espaciado: "v", color: "id", resaltado: "id" };
const esBooleano = (t: TipoFormato): t is Booleano => (BOOLEANOS as string[]).includes(t);

/** El valor de un formato con valor, limpio como al abrir un archivo; "" si no vale. */
function valorLimpio(tipo: ConValor, v: unknown): string {
  const s = typeof v === "string" ? v.trim() : "";
  if (tipo === "fuente") return familiaLimpia(s);
  if (tipo === "tamano") return TAMANO.test(s) ? s : "";
  if (tipo === "espaciado") return ESPACIADO.test(s) ? s : "";
  return ID_DATOS.test(s) ? s : "";
}

/** Las letras (nodos de texto) de [from, to) con su posición. */
function textosEn(doc: NodoPM, from: number, to: number): Array<{ n: NodoPM; pos: number }> {
  const out: Array<{ n: NodoPM; pos: number }> = [];
  doc.nodesBetween(from, to, (n, pos) => {
    if (n.isText) out.push({ n, pos });
    return true;
  });
  return out;
}

type Rango = { from: number; to: number };

/** Las letras de todos los rangos, en orden. */
const textosDe = (doc: NodoPM, rangos: Rango[]) => rangos.flatMap((r) => textosEn(doc, r.from, r.to));

const tieneTodo = (doc: NodoPM, rangos: Rango[], tipo: MarkType) => {
  const ts = textosDe(doc, rangos);
  return ts.length > 0 && ts.every(({ n }) => tipo.isInSet(n.marks));
};

/**
 * Los rangos de la selección ampliados a las palabras con furigana: uno por celda elegida en una selección de celdas
 * (sus `from` y `to` abarcan también las celdas de en medio, que no están elegidas) y uno solo en las demás.
 */
function rangosDeSeleccion(): Rango[] {
  const { doc, selection: s } = ctx.view.state;
  return s.ranges
    .map((r) => ampliarARubies(doc, r.$from.pos, r.$to.pos))
    .filter((r) => r.to > r.from)
    .sort((a, b) => a.from - b.from);
}

/** Los rangos de trabajo, o null si no hay selección (o el IME compone). */
function seleccionDeTrabajo(): Rango[] | null {
  if (componiendo()) return null;
  if (ctx.view.state.selection.empty) return null;
  const rangos = rangosDeSeleccion();
  return rangos.length ? rangos : null;
}

/**
 * Aplica varios formatos a la selección en un solo paso de deshacer. cambios: [["negrita", null], ["fuente",
 * '"Yu Mincho"'], …]; null alterna (si toda la selección lo tiene, se quita; si no, se pone a todo), false o ""
 * quitan. Devuelve "ok", "sin-seleccion" o "sin-cambio". La selección se queda donde estaba.
 */
export function formatearVarios(cambios: Array<[TipoFormato, unknown]>): string {
  const rangos = seleccionDeTrabajo();
  if (!rangos) return "sin-seleccion";
  const estado = ctx.view.state;
  const tr = estado.tr;
  for (const [tipo, valor] of cambios) {
    const marca = esquema.marks[tipo];
    if (!marca) continue;
    if (esBooleano(tipo)) {
      const poner = valor === null || valor === undefined ? !tieneTodo(tr.doc, rangos, marca) : !!valor;
      for (const r of rangos) {
        if (poner) tr.addMark(r.from, r.to, marca.create());
        else tr.removeMark(r.from, r.to, marca);
      }
    } else {
      const v = valorLimpio(tipo, valor);
      for (const r of rangos) {
        if (v) tr.addMark(r.from, r.to, marca.create({ [ATRIBUTO[tipo]]: v }));
        else tr.removeMark(r.from, r.to, marca);
      }
    }
  }
  // addMark no cambia las posiciones: la selección (ampliada a las palabras enteras) sigue sobre las mismas letras.
  return aplicar(tr) ? "ok" : "sin-cambio";
}

export function formatear(tipo: TipoFormato, valor?: unknown): string {
  return formatearVarios([[tipo, valor === undefined ? null : valor]]);
}

const MARCAS_DE_FORMATO: TipoFormato[] = [
  "negrita", "subrayado", "bouten", "tachado", "fuente", "tamano", "espaciado", "color", "resaltado", "tcy",
];

/**
 * Quita el formato de la selección y el formato directo de sus párrafos, en un paso de deshacer (el furigana se queda).
 * Sin selección, quita el formato directo del párrafo del cursor. Devuelve "ok", "sin-seleccion" o "sin-cambio".
 */
export function quitarFormato(): string {
  if (componiendo()) return "sin-seleccion";
  const s = ctx.view.state.selection;
  const tr = ctx.view.state.tr;
  if (!s.empty) {
    for (const r of rangosDeSeleccion()) {
      for (const tipo of MARCAS_DE_FORMATO) tr.removeMark(r.from, r.to, esquema.marks[tipo]);
    }
  }
  for (const r of s.ranges) quitarFormatoDeParrafos(tr, r.$from.pos, r.$to.pos);
  if (aplicar(tr)) return "ok";
  return s.empty ? "sin-seleccion" : "sin-cambio";
}

const CIFRAS_TCY = /^[0-9０-９]{2,4}$/;
/** 縦中横: de 2 a 4 cifras seleccionadas en horizontal; si ya lo están, se quita. */
export function cifrasEnHorizontal(): string {
  const est = formatoSeleccion();
  if (componiendo() || !est || !est.seleccion) return "sin-seleccion";
  if (est.tcy) return formatear("tcy", false);
  const doc = ctx.view.state.doc;
  if (!CIFRAS_TCY.test(rangosDeSeleccion().map((r) => doc.textBetween(r.from, r.to)).join(""))) return "no-cifras";
  return formatear("tcy", true);
}

export function colorear(id: string): string {
  const est = formatoSeleccion();
  return formatear("color", est && est.color === id ? "" : id);
}

export function resaltar(id: string): string {
  const est = formatoSeleccion();
  return formatear("resaltado", est && est.resaltado === id ? "" : id);
}

// --- Lo que se ve (para la barra de formato y Actualizar estilo) ---

/** El elemento de la pantalla donde se dibuja la letra que empieza en `pos`. */
function elementoDeLetra(pos: number): HTMLElement | null {
  try {
    // Lado −1: el nodo de texto de la letra aunque acabe ahí (en el borde, domAtPos daría el elemento de fuera, sin
    // el formato de dentro: el espaciado o el tamaño de la última letra salían mal).
    const { node, offset } = ctx.view.domAtPos(pos + 1, -1);
    if (node.nodeType === Node.TEXT_NODE) return node.parentElement;
    const hijo = node.childNodes[offset - 1] || node.childNodes[offset];
    return (hijo && hijo.nodeType === Node.ELEMENT_NODE ? (hijo as HTMLElement) : (node as HTMLElement)) || null;
  } catch {
    return null;
  }
}

function fuenteVisible(el: HTMLElement | null): string {
  if (!el) return "";
  return (getComputedStyle(el).fontFamily.split(",")[0] || "").trim().replace(/^["']|["']$/g, "");
}
function tamanoVisible(el: HTMLElement | null): number {
  if (!el) return 0;
  return Math.round((parseFloat(getComputedStyle(el).fontSize) || 0) * 0.75 * 10) / 10; // px → pt
}
function espaciadoVisible(el: HTMLElement | null): number {
  if (!el) return 0;
  const s = getComputedStyle(el);
  return Math.round(((parseFloat(s.letterSpacing) || 0) / (parseFloat(s.fontSize) || 1)) * 100) / 100;
}
function pesoVisible(el: HTMLElement | null): number {
  return el ? parseInt(getComputedStyle(el).fontWeight, 10) || 400 : 400;
}
function subrayadoVisible(el: HTMLElement | null): boolean {
  for (let e = el; e && e !== document.body; e = e.parentElement) {
    if (getComputedStyle(e).textDecorationLine.includes("underline")) return true;
    if (e === ctx.view.dom) break;
  }
  return false;
}
function boutenVisible(el: HTMLElement | null): boolean {
  if (!el) return false;
  const s = getComputedStyle(el) as CSSStyleDeclaration & { webkitTextEmphasisStyle?: string };
  return (s.webkitTextEmphasisStyle || s.textEmphasisStyle || "none") !== "none";
}

/** El estilo de las líneas de la selección: "normal" por defecto, "" si no es el mismo en todas. */
export function estiloSeleccion(): string {
  const ids = new Set(parrafosDeSeleccion().map(({ n }) => (n.attrs.estilo as string) || "normal"));
  if (!ids.size) return "normal";
  return ids.size === 1 ? [...ids][0] : "";
}

export interface EstadoFormato {
  seleccion: boolean;
  estilo: string;
  negrita: boolean; subrayado: boolean; bouten: boolean; tachado: boolean; tcy: boolean;
  resaltado: string; color: string; fuente: string; tamano: number; espaciado: number | null;
  parrafo: EstadoParrafo;
  /** La imagen seleccionada (su alineación es la que marca la barra), o null. */
  imagen: { ancho: string; alineacion: string } | null;
}

/** El estado de la selección para la barra de formato (como en Word: puesto si lo está en todas las letras). */
export function formatoSeleccion(): EstadoFormato | null {
  const estado = ctx.view.state;
  const s = estado.selection;
  const rangos = s.empty ? [] : rangosDeSeleccion();
  const textos = textosDe(estado.doc, rangos);
  const marcas = s.empty ? [estado.storedMarks || s.$from.marks()] : textos.map(({ n }) => n.marks);
  const out = { seleccion: !s.empty, estilo: estiloSeleccion(), parrafo: estadoParrafo() } as EstadoFormato;
  const imagen = imagenSeleccionada(estado);
  out.imagen = imagen ? { ancho: imagen.node.attrs.ancho, alineacion: imagen.node.attrs.alineacion } : null;
  if (imagen) out.parrafo = { ...out.parrafo, alineacion: imagen.node.attrs.alineacion };
  for (const tipo of BOOLEANOS) out[tipo] = marcas.length > 0 && marcas.every((ms) => esquema.marks[tipo].isInSet(ms) !== undefined);
  const unico = (tipo: "resaltado" | "color") => {
    const vals = new Set(marcas.map((ms) => (esquema.marks[tipo].isInSet(ms)?.attrs.id as string) || ""));
    return vals.size === 1 ? [...vals][0] : "";
  };
  out.resaltado = unico("resaltado");
  out.color = unico("color");
  const extremos = s.empty
    ? [elementoDeLetra(Math.max(s.from - 1, s.$from.start()))]
    : textos.length
      ? [
          elementoDeLetra(Math.max(textos[0].pos, rangos[0].from)),
          elementoDeLetra(Math.min(textos[textos.length - 1].pos + textos[textos.length - 1].n.nodeSize, rangos[rangos.length - 1].to) - 1),
        ]
      : [];
  const fuentes = new Set(extremos.map(fuenteVisible));
  const tamanos = new Set(extremos.map(tamanoVisible));
  const espacios = new Set(extremos.map(espaciadoVisible));
  out.fuente = fuentes.size === 1 ? [...fuentes][0] : "";
  out.tamano = tamanos.size === 1 ? [...tamanos][0] : 0;
  out.espaciado = espacios.size === 1 ? [...espacios][0] : null;
  return out;
}

// --- Estilos de párrafo ---

/**
 * Pone el estilo a las líneas de la selección (o a la del cursor) y les quita el formato directo de párrafo.
 * "normal" quita la clase.
 */
export function aplicarEstilo(id: string): string {
  if (componiendo()) return "sin-seleccion";
  if (id !== "normal" && !ID_DATOS.test(id)) return "sin-cambio";
  const estilo = id === "normal" ? "" : id;
  const tr = ctx.view.state.tr;
  for (const { n, pos } of parrafosDeSeleccion()) {
    const nuevos: Record<string, unknown> = { ...n.attrs, ...SIN_FORMATO_DIRECTO, estilo };
    if (Object.keys(nuevos).some((k) => nuevos[k] !== n.attrs[k])) tr.setNodeMarkup(pos, undefined, nuevos);
  }
  return aplicar(tr) ? "ok" : "sin-cambio";
}

/**
 * Cuántas veces se usa cada id en el texto: los <mark data-r> y los párrafos sombreados (data-s) cuentan para su
 * resaltado, los <span data-c> para su color y los párrafos con clase para su estilo, en el HTML que se guarda (se
 * cuentan los elementos, como en el editor viejo). Los párrafos de las celdas cuentan como los demás.
 */
export function usosDatos(): { resaltados: Record<string, number>; colores: Record<string, number>; estilos: Record<string, number> } {
  const caja = document.createElement("div");
  caja.innerHTML = htmlSinImagenes(ctx.view.state.doc); // las imágenes no usan datos y pesarían megas
  const contar = (selector: string, leer: (el: HTMLElement) => string) => {
    const out: Record<string, number> = {};
    caja.querySelectorAll<HTMLElement>(selector).forEach((el) => {
      const id = leer(el);
      if (id) out[id] = (out[id] || 0) + 1;
    });
    return out;
  };
  const resaltados = contar("mark[data-r]", (el) => el.dataset.r || "");
  // Los párrafos: los de la raíz y los de las celdas de una tabla.
  const parrafos = ":scope > div, :scope > table > tbody > tr > td > div";
  for (const [id, n] of Object.entries(contar(parrafos.replace(/div/g, "div[data-s]"), (el) => el.dataset.s || ""))) {
    resaltados[id] = (resaltados[id] || 0) + n;
  }
  return {
    resaltados,
    colores: contar("span[data-c]", (el) => el.dataset.c || ""),
    estilos: contar(parrafos, (el) => claseEstilo(el)),
  };
}

/**
 * Quita del texto los resaltados (también el sombreado de los párrafos), colores y estilos con esos ids, en un paso de
 * deshacer. Da cuántos quitó.
 */
export function olvidarDatos(resaltados: string[], colores: string[], estilos: string[]): number {
  const usos = usosDatos();
  let n = 0;
  for (const id of resaltados) n += usos.resaltados[id] || 0;
  for (const id of colores) n += usos.colores[id] || 0;
  for (const id of estilos) n += usos.estilos[id] || 0;
  if (!n) return 0;
  const doc = ctx.view.state.doc;
  const tr = ctx.view.state.tr;
  doc.descendants((nodo, pos) => {
    if (nodo.type === esquema.nodes.paragraph) {
      const cambios: Record<string, unknown> = {};
      if (estilos.includes(nodo.attrs.estilo)) cambios.estilo = "";
      if (resaltados.includes(nodo.attrs.sombreado)) cambios.sombreado = "";
      if (Object.keys(cambios).length) tr.setNodeMarkup(pos, undefined, { ...nodo.attrs, ...cambios });
    }
    if (nodo.isText) {
      for (const m of nodo.marks) {
        const quitar =
          (m.type === esquema.marks.resaltado && resaltados.includes(m.attrs.id)) ||
          (m.type === esquema.marks.color && colores.includes(m.attrs.id));
        if (quitar) tr.removeMark(pos, pos + nodo.nodeSize, m);
      }
    }
    return true;
  });
  aplicar(tr);
  return n;
}

/**
 * Lo que la selección tiene distinto de su párrafo (fuente, tamaño, espaciado, negrita, subrayado, puntos de
 * énfasis), para Actualizar estilo. Se mira lo que se ve, venga de una marca o del propio estilo.
 */
export function formatoParaEstilo(): { estilo: string; cambios?: Record<string, unknown> } | null {
  const estado = ctx.view.state;
  const s = estado.selection;
  const estilo = estiloSeleccion();
  if (!estilo) return { estilo: "" };
  if (s.empty) return { estilo, cambios: {} };
  const r = ampliarARubies(estado.doc, s.from, s.to);
  const textos = textosEn(estado.doc, r.from, r.to);
  if (!textos.length) return { estilo, cambios: {} };
  const els = textos.map(({ pos }) => elementoDeLetra(Math.max(pos, r.from)));
  const extremos = [els[0], els[els.length - 1]];
  const unico = <T,>(vs: T[]) => (new Set(vs).size === 1 ? vs[0] : null);
  // El párrafo de la selección (en una celda, el de la celda, no la tabla).
  const bloque = (s.$from.parent.isTextblock ? ctx.view.nodeDOM(s.$from.before()) : null) as HTMLElement | null;
  const visto: Record<string, unknown> = {
    fuente: unico(extremos.map(fuenteVisible)),
    tamano: unico(extremos.map(tamanoVisible)),
    espaciado: unico(extremos.map(espaciadoVisible)),
    negrita: els.every((e) => pesoVisible(e) >= 600),
    subrayado: els.every(subrayadoVisible),
    bouten: els.every(boutenVisible),
  };
  const delParrafo: Record<string, unknown> = {
    fuente: fuenteVisible(bloque),
    tamano: tamanoVisible(bloque),
    espaciado: espaciadoVisible(bloque),
    negrita: pesoVisible(bloque) >= 600,
    subrayado: subrayadoVisible(bloque),
    bouten: boutenVisible(bloque),
  };
  const cambios: Record<string, unknown> = {};
  for (const k of Object.keys(visto)) if (visto[k] !== null && visto[k] !== delParrafo[k]) cambios[k] = visto[k];
  return { estilo, cambios };
}

export function estadoYUsos(): { estado: EstadoFormato | null; usos: ReturnType<typeof usosDatos> } {
  return { estado: formatoSeleccion(), usos: usosDatos() };
}
