// El modo página (RF-40 a RF-42; ADR-08 y ADR-09), en un módulo aparte del editor (6i.4, T9). La misma técnica que el
// editor viejo (Fase 6h, enfoque B): se mide dónde cae cada línea y se reparten en hojas con las reglas de Chromium al
// imprimir (huérfanas y viudas), así el PDF sale con las mismas páginas. El alto útil es el NOMINAL, desde los mm:
//   alto útil = (297 − 2 × 15) × 96 / 25,4 = 1009,13 px
// (en el Chromium de PySide6 coincide con el PDF; tras actualizar PySide6 hay que repetir las pruebas de RNF-06).
//
// Cómo se ve sin tocar el documento ni el DOM de ProseMirror:
// - Las hojas, sus sombras y los números van en una capa detrás (#hojas), fuera de #editor.
// - El hueco entre hojas lo abren reglas CSS generadas en <style id="franjas" media="screen"> (al imprimir no
//   existen): relleno arriba del párrafo si la hoja empieza con él; si empieza dentro de un párrafo, una «franja»
//   (un ::before flotante del ancho del texto cuya forma, shape-outside, es solo una franja). Como van en una hoja de
//   estilo, ProseMirror no las borra al redibujar un párrafo.
// - Las reglas se cambian una a una (CSSOM) y solo las que cambian (reescribir la hoja entera rehace el estilo de todo
//   el documento: ≈ 65 ms con 130 páginas; una regla, ≈ 0,5 ms).
// - Se atan al párrafo por su posición: :nth-child si está antes del cursor, :nth-last-child si está en él o detrás.
//   Así Intro, pegar o borrar párrafos donde está el cursor no las mueve de párrafo.
//
// Cómo se mide con las reglas puestas: las líneas de cada párrafo se guardan en coordenadas del propio párrafo y sin
// empujes (cacheLineas); de un párrafo que no ha cambiado basta su caja, y lo que empujan sus reglas se resta. Un
// párrafo que ha cambiado (lo dice un MutationObserver, como en el editor viejo) pierde antes sus reglas y se mide de
// nuevo. Se recalcula PAUSA_PAGINAS después del último cambio, nunca mientras el IME compone, y la vista no se mueve.
//
// Las funciones puras (repartir, agruparLineas, planDeEmpujes, reglaFranjas y la numeración) las prueba Vitest.
import { Selection } from "@tiptap/pm/state";
import { pedirMarcas } from "./analisis";
import { ctx, pedir } from "./contexto";
import { htmlDeLaSeleccion } from "./furigana";
import { htmlDe } from "./serializar";

export const PX_POR_MM = 96 / 25.4;
export const HUECO_HOJAS = 24; // = --hueco-hojas del CSS
export const PAUSA_PAGINAS = 300; // ms tras el último cambio
export const EPS_PAGINA = 1 / 64; // unidad de maquetación de Chromium

// --- Lógica pura ---

export interface Pagina {
  anchoMm: number;
  altoMm: number;
  margenMm: number;
}

export interface Medidas {
  alto: number;
  margen: number;
  util: number;
}

export function medidasDe(p: Pagina): Medidas {
  return {
    alto: p.altoMm * PX_POR_MM,
    margen: p.margenMm * PX_POR_MM,
    util: (p.altoMm - 2 * p.margenMm) * PX_POR_MM, // el alto nominal (arriba)
  };
}

/** Un trozo de texto medido: una línea de un nodo de texto (o un <br>), en px de la ventana. */
export interface Trozo {
  texto: string;
  arriba: number;
  abajo: number;
  nodo: Node | null;
  ini: number;
}

/** Una línea de una unidad, de a a b, en coordenadas de la unidad (0 = arriba de su contenido). */
export interface LineaLocal {
  a: number;
  b: number;
  texto: string;
  nodo: Node | null;
  ini: number;
}

/**
 * Las líneas de una unidad entre T y B (arriba y abajo de su contenido), a partir de sus trozos (6h.1): los trozos de
 * una misma línea se juntan; entre dos líneas el límite va a medio camino, y si todas miden casi lo mismo se reparte
 * el alto a partes iguales, que es exacto (a medio camino falla por medio píxel).
 */
export function agruparLineas(trozos: readonly Trozo[], T: number, B: number): LineaLocal[] {
  const grupos: Trozo[] = [];
  for (const t of trozos) {
    const g = grupos[grupos.length - 1];
    if (g && (t.arriba + t.abajo) / 2 < g.abajo) {
      g.texto += t.texto;
      g.arriba = Math.min(g.arriba, t.arriba);
      g.abajo = Math.max(g.abajo, t.abajo);
    } else {
      grupos.push({ ...t });
    }
  }
  if (!grupos.length) return B - T > 0.5 ? [{ a: 0, b: B - T, texto: "", nodo: null, ini: 0 }] : [];
  const ls = grupos.map((g, i) => ({
    texto: g.texto,
    nodo: g.nodo,
    ini: g.ini,
    a: (i ? (grupos[i - 1].abajo + g.arriba) / 2 : T) - T,
    b: (i + 1 < grupos.length ? (g.abajo + grupos[i + 1].arriba) / 2 : B) - T,
  }));
  const alto = (B - T) / ls.length;
  if (ls.every((l) => Math.abs(l.b - l.a - alto) < 2)) {
    ls.forEach((l, i) => {
      l.a = i * alto;
      l.b = (i + 1) * alto;
    });
  }
  return ls;
}

/** Una línea del documento, en px desde arriba del editor y sin empujes. */
export interface Linea {
  texto: string;
  nodo: Node | null;
  ini: number;
  /** La unidad (párrafo o texto suelto) a la que pertenece y su índice dentro de ella, de n. */
  bloque: number;
  i: number;
  n: number;
  arriba: number;
  abajo: number;
  /** La primera línea tras un salto de página manual. */
  forzado: boolean;
  /** El margen de arriba del párrafo (solo en su primera línea). */
  margen: number;
  huerfanas: number;
  viudas: number;
}

export type LineaReparto = Pick<Linea, "i" | "n" | "arriba" | "abajo" | "forzado" | "margen" | "huerfanas" | "viudas">;

/**
 * El reparto en páginas (6h.1, reglas de §10.5): paginas = índice de la primera línea de cada hoja y p0 = dónde
 * empieza su texto. Tras un salto natural la hoja empieza arriba de la caja de línea (se pierde el margen de antes
 * del párrafo); en la primera hoja y tras un salto manual se conserva. Huérfanas primero; las viudas, solo si no
 * dejan una huérfana. Un documento sin líneas tiene una hoja.
 */
export function repartir(lineas: readonly LineaReparto[], alto: number): { paginas: number[]; p0: number[] } {
  const paginas: number[] = [], p0: number[] = [];
  let inicio: number | null = null;
  for (let k = 0; k < lineas.length; k++) {
    const l = lineas[k];
    if (inicio === null || l.forzado) {
      inicio = l.arriba - l.margen;
      paginas.push(k);
      p0.push(inicio);
    } else if (l.abajo - inicio > alto + EPS_PAGINA) {
      const primera = k - l.i;
      let quedan = l.i;
      if (quedan > 0) {
        if (quedan < l.huerfanas) quedan = 0;
        else if (l.n - quedan < l.viudas && l.n - l.viudas >= l.huerfanas) quedan = l.n - l.viudas;
        if (quedan === 0 && paginas[paginas.length - 1] === primera) quedan = l.i;
      }
      k = primera + quedan;
      inicio = lineas[k].arriba;
      paginas.push(k);
      p0.push(inicio);
    }
  }
  if (!p0.length) p0.push(0);
  return { paginas, p0 };
}

/** Lo que pide una unidad: relleno arriba (si una hoja empieza con ella) y franjas (si empieza dentro). */
export interface Quiere {
  relleno: number | null;
  empujeRelleno: number;
  franjas: Array<{ y: number; alto: number }>;
}

/** Lo que necesita el plan de cada unidad: si es un párrafo (o texto suelto), arriba (T) y su relleno propio. */
export interface UnidadPlan {
  esParrafo: boolean;
  T: number;
  relleno: number;
}

/**
 * Las reglas que abren el hueco entre hojas. Hoja k: su texto empieza en p0[k] (sin empujes) y debe quedar k hojas y
 * k huecos por debajo del de la primera; lo que falta es lo que se empuja la línea que la empieza. Una línea empujada
 * por una franja cae en el píxel entero siguiente al final de la franja (medido en Chromium), así que la franja acaba
 * en un píxel entero; el redondeo (menos de 1 px) lo absorbe el hueco y no se acumula. Clave del mapa: el índice de la
 * unidad, o −1 para el texto suelto (sus franjas van todas en #editor::before).
 */
export function planDeEmpujes(
  lineas: readonly Pick<Linea, "bloque" | "i" | "arriba">[],
  paginas: readonly number[],
  p0: readonly number[],
  unidades: readonly UnidadPlan[],
  hoja: Medidas,
): { quiere: Map<number, Quiere>; acumulado: number[] } {
  const quiere = new Map<number, Quiere>();
  const acumulado = [0]; // empuje total hasta la hoja k (incluida)
  for (let k = 1; k < p0.length; k++) {
    const objetivo = p0[0] + k * (hoja.alto + HUECO_HOJAS);
    let empuje = Math.max(0, objetivo - (p0[k] + acumulado[k - 1]));
    const l = lineas[paginas[k]];
    const u = unidades[l.bloque];
    const clave = u.esParrafo ? l.bloque : -1;
    if (!quiere.has(clave)) quiere.set(clave, { relleno: null, empujeRelleno: 0, franjas: [] });
    const q = quiere.get(clave)!;
    if (u.esParrafo && l.i === 0) {
      // Hoja que empieza con un párrafo: relleno arriba.
      q.relleno = u.relleno + empuje;
      q.empujeRelleno = empuje;
    } else {
      // El ::before de un párrafo empieza arriba de su contenido y lo mueven las franjas de antes del mismo párrafo;
      // el de #editor (texto suelto), arriba del editor, y lo mueven todos los empujes de antes.
      const y = u.esParrafo ? l.arriba - u.T + q.franjas.reduce((s, f) => s + f.alto, 0) : l.arriba + acumulado[k - 1];
      empuje = Math.ceil(y + empuje - 1e-6) - y;
      q.franjas.push({ y, alto: empuje });
    }
    acumulado.push(acumulado[k - 1] + empuje);
  }
  return { quiere, acumulado };
}

/**
 * Un ::before flotante del ancho del texto cuya forma son solo las franjas (cada una de y a y + alto). La franja
 * empieza medio píxel por debajo de la línea que empieza hoja: la de antes no la toca y esa sí, y baja entera hasta
 * debajo. Sin pointer-events: un clic en el hueco va a la línea más cercana.
 */
export function reglaFranjas(lista: ReadonlyArray<{ y: number; alto: number }>): string {
  const px = (v: number) => v.toFixed(3) + "px";
  const puntos: string[] = [];
  for (const f of lista) {
    puntos.push(`0 ${px(f.y + 0.5)}`, `100% ${px(f.y + 0.5)}`, `100% ${px(f.y + f.alto)}`, `0 ${px(f.y + f.alto)}`);
  }
  const ultima = lista[lista.length - 1];
  return (
    `content: ""; float: left; inline-size: 100%; block-size: ${px(ultima.y + ultima.alto)}; ` +
    `pointer-events: none; shape-outside: polygon(${puntos.join(", ")});`
  );
}

/** La clave de lo que pide una unidad: si es la misma que ya tiene, no se toca (cambiarla obliga a maquetar). */
export function claveReglas(q: Quiere): string {
  const fmt = (v: number) => v.toFixed(3);
  return (q.relleno === null ? "" : fmt(q.relleno)) + "|" + q.franjas.map((f) => fmt(f.y) + "+" + fmt(f.alto)).join(",");
}

// --- Numeración (RF-41): la clave numeracion de los datos del documento ---
// Python la pasa ya normalizada (document.normalizar) con configurarNumeracion. posicion: abajo-centro,
// abajo-derecha, abajo-izquierda, arriba-centro o arriba-derecha; formato: arabe (1), ancho (１) o kanji (一, como
// japanese-informal); inicio: el número de la primera hoja; primera: si la primera hoja lleva número; prefijo y
// sufijo: texto alrededor; total: añade « / » y el número de hojas, como counter(pages) en el PDF.

export interface Numeracion {
  activa: boolean;
  posicion: string;
  formato: string;
  inicio: number;
  primera: boolean;
  prefijo: string;
  sufijo: string;
  total: boolean;
}

export const NUMERACION_INICIAL: Numeracion = {
  activa: false, posicion: "abajo-centro", formato: "arabe", inicio: 1, primera: true, prefijo: "", sufijo: "", total: false,
};

/** Como counter(page, japanese-informal): 一 … 十 十一 … 百 … 千 (sin 一 delante de 十, 百 y 千), hasta 9999. */
export function numeroKanji(v: number): string {
  if (v <= 0 || v > 9999) return String(v);
  const D = "〇一二三四五六七八九";
  let s = "";
  for (const [valor, signo] of [[1000, "千"], [100, "百"], [10, "十"]] as const) {
    const c = Math.floor(v / valor) % 10;
    if (c) s += (c > 1 ? D[c] : "") + signo;
  }
  return s + (v % 10 ? D[v % 10] : "");
}

export function numeroConFormato(v: number, formato: string): string {
  if (formato === "ancho") return String(v).replace(/[0-9]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 0xfee0));
  if (formato === "kanji") return numeroKanji(v);
  return String(v);
}

/** El texto del número de la hoja k (desde 0) de un documento de total hojas: lo mismo que document.texto_numero. */
export function textoNumeroPagina(k: number, total: number, n: Numeracion): string {
  if (!n.activa || (k === 0 && !n.primera)) return "";
  let texto = numeroConFormato(n.inicio + k, n.formato);
  if (n.total) texto += " / " + numeroConFormato(total, n.formato);
  return n.prefijo + texto + n.sufijo;
}

// --- Estado del modo página ---

let PAGINA: Pagina = { anchoMm: 210, altoMm: 297, margenMm: 15 }; // hasta que llegue la de Python
let paginaDePython: Record<string, unknown> = { ...PAGINA }; // tal como llegó (con altoUtilPx…), para las pruebas
let NUMERACION: Numeracion = { ...NUMERACION_INICIAL };

interface Bordes {
  relleno: number;
  bordeArriba: number;
  abajo: number;
}
interface DatosParrafo {
  alto: number;
  lineas: LineaLocal[];
  margen: number;
  margenAbajo: number;
  huerfanas: number;
  viudas: number;
  bordes: Bordes;
}
interface Unidad {
  el: HTMLElement | null;
  nodos: Node[];
  empujado: number;
  T: number;
  B: number;
  relleno: number;
  bordeArriba: number;
  abajo: number;
  datos: DatosParrafo | null;
}
interface Regla {
  base: string;
  clave: string;
  selectores: string[];
  empujeRelleno: number;
  empujeFranjas: number;
}

/** El último reparto: lo leen la barra de estado, Ir a página y las pruebas. */
export interface Calculo {
  lineas: Linea[];
  paginas: number[];
  p0: number[];
  unidades: Unidad[];
  desde: number;
  medidos: number;
  ms: number;
  partes?: Record<string, number>;
  partesDibujar?: Record<string, number>;
  acumulado?: number[];
  [otra: string]: unknown;
}

const BLOQUES = new Set(["DIV", "P"]);
let modoPaginaPedido = false; // lo que dice el menú
let modoPaginaActivo = false; // lo que se ve (en vertical, nunca)
let cacheLineas = new WeakMap<Element, DatosParrafo>(); // párrafo → sus líneas medidas, sin empujes
let reglasPagina = new Map<HTMLElement, Regla>(); // párrafo (o editor) → sus reglas
let resultadoPaginas: Calculo | null = null;
let paginasAvisadas = 0; // las hojas que sabe Python (aviso «pag», RF-42)
let temporizadorPaginas = 0;
let fotogramaPaginas = 0;
let invalidaciones = 0; // cuántas veces se ha olvidado todo (para las pruebas)
let zoomPagina = 1;
let estiloFranjas: HTMLStyleElement | null = null;

const editor = (): HTMLElement => ctx.view.dom as HTMLElement;
const capaHojas = (): HTMLElement => document.getElementById("hojas") as HTMLElement;
const hojaFranjas = (): CSSStyleSheet => estiloFranjas!.sheet as CSSStyleSheet;
const esSalto = (n: Node | null): boolean =>
  !!n && n.nodeType === Node.ELEMENT_NODE && n.nodeName === "DIV" && (n as Element).classList.contains("salto");

export const medidasHoja = (): Medidas => medidasDe(PAGINA);
/** La página tal como la dio Python (pagina.para_editor): la variable PAGINA del editor viejo. */
export const pagina = (): Record<string, unknown> => paginaDePython;
export const zoomEfectivo = (): number => (modoPaginaActivo ? zoomPagina : 1);
export const resultado = (): Calculo | null => resultadoPaginas;
/** Si hay un recálculo pendiente (para Ir a página y las pruebas). */
export const pendiente = (): boolean => !!(temporizadorPaginas || fotogramaPaginas);
export const cuantasInvalidaciones = (): number => invalidaciones;
/** Los selectores de las reglas puestas (para las pruebas). */
export const selectoresReglas = (): string[] =>
  estiloFranjas ? Array.from(hojaFranjas().cssRules).map((r) => (r as CSSStyleRule).selectorText) : [];

/** Lo que el modo página necesita del documento: el <style> de las franjas y los avisos de cambio. Una vez. */
export function iniciarPaginas(): void {
  estiloFranjas = document.createElement("style");
  estiloFranjas.id = "franjas";
  estiloFranjas.media = "screen";
  document.head.appendChild(estiloFranjas);
  // Qué párrafos han cambiado. Solo cuenta lo que mueve las líneas: el texto, los nodos y las clases o estilos.
  new MutationObserver((registros) => {
    if (!modoPaginaActivo) return;
    const ed = editor();
    for (const r of registros) {
      if (r.target === ed) continue; // párrafos que entran o salen: ya no tienen caché
      let n: Node | null = r.target;
      while (n && n.parentNode !== ed) n = n.parentNode;
      if (n && n.nodeType === Node.ELEMENT_NODE) cacheLineas.delete(n as Element);
    }
    pedirPaginas(false);
  }).observe(editor(), {
    childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["class", "style", "lang"],
  });
  editor().addEventListener("compositionend", () => pedirPaginas(false));
  window.addEventListener("resize", () => invalidarPaginas()); // también el zoom de Qt
  document.fonts?.addEventListener("loadingdone", () => invalidarPaginas(true));
}

/** Las medidas de la hoja (pagina.para_editor de Python). */
export function configurarPagina(p: Pagina): void {
  PAGINA = { ...p };
  paginaDePython = { ...p };
  const raiz = document.documentElement.style;
  raiz.setProperty("--hoja-ancho", p.anchoMm + "mm");
  raiz.setProperty("--hoja-alto", p.altoMm + "mm");
  raiz.setProperty("--hoja-margen", p.margenMm + "mm");
  raiz.setProperty("--util-ancho", p.anchoMm - 2 * p.margenMm + "mm");
  invalidarPaginas();
}

// --- Zoom de la vista en modo página (ADR-09): transform en <body>; en continuo, el de Qt ---

export function ponerZoomVista(z: number): number {
  const ancla = anclaDeVista();
  zoomPagina = z;
  aplicarZoomVista();
  ajustarRecorte();
  devolverVista(ancla);
  pedirMarcas();
  return zoomEfectivo();
}

function aplicarZoomVista(): void {
  const z = zoomEfectivo();
  const raiz = document.documentElement;
  raiz.style.setProperty("--zoom-vista", String(z));
  raiz.classList.toggle("con-zoom", z !== 1);
}

/** Con menos del 100 %, lo que sobra abajo (el cuerpo ocupa su alto sin escalar). */
function ajustarRecorte(): void {
  const z = zoomEfectivo();
  const raiz = document.documentElement.style;
  if (z < 1) raiz.setProperty("--recorte-zoom", (-(1 - z) * document.body.offsetHeight).toFixed(1) + "px");
  else raiz.removeProperty("--recorte-zoom");
}

/**
 * Ver → Modo página (true) o continuo (false). Devuelve si se ve en modo página y cuántas hojas hay. En vertical se
 * queda en continuo (la v1 del modo página es solo horizontal), pero se recuerda lo pedido.
 */
export function modoPagina(pedido: boolean): { activo: boolean; paginas: number } {
  modoPaginaPedido = !!pedido;
  return ajustarModoPagina();
}

/** Tras cambiar a vertical u horizontal (aplicarVista), si se había pedido el modo página. */
export function reajustarModoPagina(): void {
  if (modoPaginaPedido) ajustarModoPagina();
}

function ajustarModoPagina(): { activo: boolean; paginas: number } {
  const activo = modoPaginaPedido && !editor().classList.contains("vertical");
  const ancla = anclaDeVista();
  modoPaginaActivo = activo;
  document.documentElement.classList.toggle("modo-pagina", activo);
  quitarTodasLasReglas();
  capaHojas().replaceChildren();
  resultadoPaginas = null;
  paginasAvisadas = 0;
  cacheLineas = new WeakMap();
  aplicarZoomVista();
  if (activo) paginar(null);
  ajustarRecorte();
  devolverVista(ancla);
  pedirMarcas();
  const r = resultado();
  return { activo, paginas: r ? r.p0.length : 0 };
}

/** Olvida todas las líneas medidas (cambió la letra, el zoom, la página…). */
export function invalidarPaginas(pronto = false): void {
  invalidaciones++;
  cacheLineas = new WeakMap();
  pedirPaginas(!!pronto);
}

/** Pide un recálculo: pronto = en el fotograma siguiente; si no, tras la pausa. */
export function pedirPaginas(pronto: boolean): void {
  if (!modoPaginaActivo) return;
  if (pronto) {
    clearTimeout(temporizadorPaginas);
    temporizadorPaginas = 0;
    if (!fotogramaPaginas) {
      fotogramaPaginas = requestAnimationFrame(() => {
        fotogramaPaginas = 0;
        paginar();
      });
    }
  } else if (!fotogramaPaginas) {
    clearTimeout(temporizadorPaginas);
    temporizadorPaginas = window.setTimeout(() => {
      temporizadorPaginas = 0;
      paginar();
    }, PAUSA_PAGINAS);
  }
}

// --- La vista quieta al recolocar las hojas ---

/**
 * Dónde se ve el cursor: la letra de detrás (o la de delante, al final de un párrafo). Un cursor en el borde entre
 * dos líneas puede pintarse al final de una o al principio de la otra; si la hoja cambia entre medias, la vista
 * saltaría. coordsAtPos con lado 1 mide la letra de detrás (es lo que hacía el editor viejo con un rango de una letra).
 */
function rectCursor(): { top: number; bottom: number } | null {
  try {
    const r = ctx.view.coordsAtPos(ctx.view.state.selection.head, 1);
    return { top: r.top, bottom: r.bottom };
  } catch {
    return null;
  }
}

interface Ancla {
  scroll: [number, number];
  medir: (() => number | null) | null;
  y: number;
}

/** Un punto de la vista que debe quedarse quieto: el cursor si se ve; si no, el primer párrafo visible. */
function anclaDeVista(): Ancla {
  const d = document.scrollingElement as Element;
  const ancla: Ancla = { scroll: [d.scrollLeft, d.scrollTop], medir: null, y: 0 };
  const rect = rectCursor();
  if (rect && rect.bottom > 0 && rect.top < window.innerHeight) {
    ancla.medir = () => rectCursor()?.top ?? null;
    ancla.y = rect.top;
    return ancla;
  }
  for (const n of Array.from(editor().children)) {
    const r = n.getBoundingClientRect();
    if (r.bottom > 0) {
      ancla.medir = () => (n.isConnected ? n.getBoundingClientRect().top : null);
      ancla.y = r.top;
      break;
    }
  }
  return ancla;
}

function devolverVista(ancla: Ancla): void {
  const d = document.scrollingElement as Element;
  [d.scrollLeft, d.scrollTop] = ancla.scroll;
  const y = ancla.medir ? ancla.medir() : null;
  if (y !== null) d.scrollTop += y - ancla.y;
}

/**
 * Recalcula las páginas y las dibuja. ancla: el punto de la vista que no debe moverse (por defecto, el cursor o el
 * primer párrafo visible; null: no tocar la vista). Mientras el IME compone, se deja para luego.
 */
export function paginar(ancla?: Ancla | null): Calculo | null {
  clearTimeout(temporizadorPaginas);
  temporizadorPaginas = 0;
  if (!modoPaginaActivo) return null;
  if (ctx.view.composing) {
    pedirPaginas(false);
    return null;
  }
  const t0 = performance.now();
  if (ancla === undefined) ancla = anclaDeVista();
  const t1 = performance.now();
  const raiz = document.documentElement.classList;
  raiz.add("sin-zoom"); // medir en px del documento (zoom del modo página)
  let calc: Calculo;
  try {
    calc = calcularPaginas(false);
  } finally {
    raiz.remove("sin-zoom");
  }
  const t2 = performance.now();
  dibujarPaginas(calc);
  ajustarRecorte();
  const t3 = performance.now();
  if (ancla) devolverVista(ancla);
  pedirMarcas();
  calc.ms = performance.now() - t0;
  // Por partes (para las pruebas): la vista antes, medir y repartir, poner las reglas y las hojas, y la vista después
  // (la maquetación con las reglas nuevas se paga aquí, al leer dónde ha quedado el cursor).
  calc.partes = { ancla: t1 - t0, calcular: t2 - t1, dibujar: t3 - t2, vista: performance.now() - t3 };
  resultadoPaginas = calc;
  // RF-42: si cambia el número de hojas, Python rehace «Página X de Y».
  if (calc.p0.length !== paginasAvisadas) {
    paginasAvisadas = calc.p0.length;
    pedir("pag");
  }
  return calc;
}

// --- Las reglas generadas (una o dos por párrafo: relleno y franjas) ---

// (Una a una: las metidas con insertRule no están en el texto del <style>, así que vaciar su texto no las quitaría.)
function quitarTodasLasReglas(): void {
  const hoja = hojaFranjas();
  while (hoja.cssRules.length) hoja.deleteRule(hoja.cssRules.length - 1);
  reglasPagina = new Map();
}

function quitarReglas(el: HTMLElement): void {
  const r = reglasPagina.get(el);
  if (!r) return;
  const hoja = hojaFranjas();
  for (let i = hoja.cssRules.length - 1; i >= 0; i--) {
    if (r.selectores.includes((hoja.cssRules[i] as CSSStyleRule).selectorText)) hoja.deleteRule(i);
  }
  reglasPagina.delete(el);
}

/** Selector del párrafo (sin pseudo): por su posición desde delante si está antes del cursor, desde detrás si no. */
function selectorDe(el: Element, cursor: number): string {
  const hijos = editor().children;
  let i = 0;
  while (hijos[i] !== el) i++;
  return i < cursor ? `#editor > :nth-child(${i + 1})` : `#editor > :nth-last-child(${hijos.length - i})`;
}

/** Índice del párrafo del cursor (cada nodo de la raíz de ProseMirror es un hijo de #editor). */
function indiceCursor(): number {
  return ctx.view.state.selection.$head.index(0);
}

/** Pone las reglas de un párrafo; si son las mismas que ya tiene, no hace nada. */
function ponerReglas(el: HTMLElement, quiere: Quiere, cursor: number): void {
  const fmt = (v: number) => v.toFixed(3);
  const clave = claveReglas(quiere);
  const antes = reglasPagina.get(el);
  if (antes && antes.clave === clave) return;
  const base = antes ? antes.base : el === editor() ? "#editor" : selectorDe(el, cursor);
  quitarReglas(el);
  const hoja = hojaFranjas();
  const selectores: string[] = [];
  const meter = (selector: string, cuerpo: string) => {
    const i = hoja.insertRule(`${selector} { ${cuerpo} }`, hoja.cssRules.length);
    selectores.push((hoja.cssRules[i] as CSSStyleRule).selectorText);
  };
  if (quiere.relleno !== null) meter(base, `padding-block-start: ${fmt(quiere.relleno)}px !important;`);
  if (quiere.franjas.length) meter(base + "::before", reglaFranjas(quiere.franjas));
  reglasPagina.set(el, {
    base, clave, selectores,
    empujeRelleno: quiere.empujeRelleno,
    empujeFranjas: quiere.franjas.reduce((s, f) => s + f.alto, 0),
  });
}

// --- Medir ---

/** Las unidades del flujo: cada párrafo y cada grupo de texto suelto entre párrafos (un bloque anónimo). */
function unidadesDelFlujo(): Unidad[] {
  const out: Unidad[] = [];
  let suelta: Unidad | null = null;
  const nueva = (el: HTMLElement | null): Unidad =>
    ({ el, nodos: [], empujado: 0, T: 0, B: 0, relleno: 0, bordeArriba: 0, abajo: 0, datos: null });
  for (const n of Array.from(editor().childNodes)) {
    if (BLOQUES.has(n.nodeName)) {
      out.push(nueva(n as HTMLElement));
      suelta = null;
    } else if (n.nodeType === Node.TEXT_NODE || n.nodeType === Node.ELEMENT_NODE) {
      if (!suelta) {
        suelta = nueva(null);
        out.push(suelta);
      }
      suelta.nodos.push(n);
    }
  }
  return out;
}

/**
 * Trozos de texto de las raíces dadas, uno por línea y nodo: búsqueda binaria de la última letra que sigue en la
 * línea de la primera (6h.1). Los <br> cuentan como un trozo vacío (una línea vacía no tiene letras). Las lecturas
 * (<rt>, el widget de ruby.ts) no cuentan.
 */
export function trozosDe(raices: readonly Node[]): Trozo[] {
  const rango = document.createRange();
  const trozos: Trozo[] = [];
  const rectLetra = (nodo: Text, i: number) => {
    rango.setStart(nodo, i);
    rango.setEnd(nodo, i + 1);
    return rango.getBoundingClientRect();
  };
  const deTexto = (nodo: Text) => {
    const n = nodo.length;
    let i = 0;
    while (i < n) {
      const r0 = rectLetra(nodo, i);
      let lo = i, hi = n - 1;
      while (lo < hi) {
        const m = (lo + hi + 1) >> 1;
        if (rectLetra(nodo, m).top < r0.bottom - 1) lo = m;
        else hi = m - 1;
      }
      rango.setStart(nodo, i);
      rango.setEnd(nodo, lo + 1);
      const r = rango.getBoundingClientRect();
      trozos.push({ texto: nodo.data.slice(i, lo + 1), arriba: r.top, abajo: r.bottom, nodo, ini: i });
      i = lo + 1;
    }
  };
  const deBr = (br: Element) => {
    const r = br.getBoundingClientRect();
    if (r.height > 0) trozos.push({ texto: "", arriba: r.top, abajo: r.bottom, nodo: br, ini: 0 });
  };
  for (const raiz of raices) {
    if (raiz.nodeType === Node.TEXT_NODE) {
      deTexto(raiz as Text);
      continue;
    }
    if (raiz.nodeName === "BR") {
      deBr(raiz as Element);
      continue;
    }
    const paseo = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode: (n) => {
        if (n.nodeType === Node.TEXT_NODE) return NodeFilter.FILTER_ACCEPT;
        if (n.nodeName === "RT" || n.nodeName === "RP") return NodeFilter.FILTER_REJECT;
        return n.nodeName === "BR" ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
      },
    });
    for (let n = paseo.nextNode(); n; n = paseo.nextNode()) {
      if (n.nodeType === Node.TEXT_NODE) deTexto(n as Text);
      else deBr(n as Element);
    }
  }
  return trozos;
}

/**
 * Lo que es suyo de un párrafo y no cambia mientras no cambie: borde y relleno de arriba (sin el del modo página) y
 * de abajo. Se guarda en la caché: leer el estilo calculado de cientos de párrafos en cada recálculo cuesta.
 */
function bordesDe(el: Element, empujeRelleno: number): Bordes {
  const s = getComputedStyle(el);
  return {
    relleno: (parseFloat(s.paddingTop) || 0) - empujeRelleno,
    bordeArriba: parseFloat(s.borderTopWidth) || 0,
    abajo: (parseFloat(s.borderBottomWidth) || 0) + (parseFloat(s.paddingBottom) || 0),
  };
}

/** Todas las líneas del documento (en px desde arriba del editor y sin empujes) y el reparto en páginas. */
function calcularPaginas(repetir: boolean): Calculo {
  const ed = editor();
  // Fuera las reglas que ya no valen: las del texto suelto, las de los párrafos que han cambiado o se han ido, y las
  // que ahora caen en otro párrafo (cambió el número de párrafos lejos del cursor).
  for (const [el, r] of Array.from(reglasPagina)) {
    if (el === ed || !el.isConnected || el.parentNode !== ed || !cacheLineas.has(el) || !el.matches(r.base)) quitarReglas(el);
  }
  const caja = ed.getBoundingClientRect();
  const origen = caja.top;
  const unidades = unidadesDelFlujo();
  const est = getComputedStyle(ed);
  const reglasRaiz = { huerfanas: parseInt(est.orphans) || 1, viudas: parseInt(est.widows) || 1 };

  // Párrafos: caja medida y, restando lo que empujan las reglas de encima y las suyas, la caja sin empujes.
  let empujado = 0;
  let medidos = 0; // párrafos que se han tenido que medir (no estaban en la caché)
  const dudosos: HTMLElement[] = [];
  for (const u of unidades) {
    u.empujado = empujado; // lo que empujan las reglas de encima
    if (!u.el) continue;
    const r = reglasPagina.get(u.el);
    const relleno = r ? r.empujeRelleno : 0;
    let d = cacheLineas.get(u.el) || null;
    const b = (d && d.bordes) || bordesDe(u.el, relleno);
    const cajaU = u.el.getBoundingClientRect();
    const c = { T: cajaU.top + b.bordeArriba + b.relleno + relleno, B: cajaU.bottom - b.abajo };
    u.relleno = b.relleno; // el suyo, sin el del modo página
    u.bordeArriba = b.bordeArriba;
    u.abajo = b.abajo;
    u.T = c.T - origen - empujado - relleno;
    if (r && d) {
      // Lo que empujan sus franjas es lo que ha crecido (si tiene reglas, no ha cambiado: sus líneas están guardadas).
      const franjas = c.B - c.T - d.alto;
      if (Math.abs(franjas - r.empujeFranjas) > 0.5) dudosos.push(u.el);
      u.B = c.B - origen - empujado - relleno - franjas;
      empujado += relleno + franjas;
    } else {
      u.B = c.B - origen - empujado;
      if (!esSalto(u.el) && (!d || Math.abs(d.alto - (c.B - c.T)) > 0.5)) {
        const s = getComputedStyle(u.el);
        d = {
          alto: c.B - c.T,
          lineas: agruparLineas(trozosDe([u.el]), c.T, c.B),
          margen: parseFloat(s.marginTop) || 0,
          margenAbajo: parseFloat(s.marginBottom) || 0,
          huerfanas: parseInt(s.orphans) || 1,
          viudas: parseInt(s.widows) || 1,
          bordes: b,
        };
        cacheLineas.set(u.el, d);
        medidos++;
      }
    }
    u.datos = d;
  }
  // Un párrafo con franjas que no ha crecido lo que debía (una franja que no cae en el borde de una línea): se mide
  // otra vez sin sus reglas.
  if (dudosos.length && !repetir) {
    for (const el of dudosos) {
      quitarReglas(el);
      cacheLineas.delete(el);
    }
    return calcularPaginas(true);
  }

  const lineas: Linea[] = [];
  let forzado = false;
  const datosDe = (x: Unidad | undefined) => (x && x.datos ? x.datos : { margen: 0, margenAbajo: 0 });
  unidades.forEach((u, iu) => {
    if (u.el && esSalto(u.el)) {
      forzado = true;
      return;
    }
    let ls: LineaLocal[];
    let margen = 0;
    let reglas: { huerfanas: number; viudas: number } = reglasRaiz;
    if (u.el) {
      ls = u.datos ? u.datos.lineas : [];
      margen = u.datos ? u.datos.margen : 0;
      if (u.datos) reglas = u.datos;
    } else {
      // Texto suelto (no tiene reglas: se acaban de quitar): de debajo del párrafo de antes (y su margen) a encima del
      // de después (y el suyo); sin vecinos, los bordes del editor. Se mide donde está ahora.
      const antes = unidades[iu - 1], despues = unidades[iu + 1];
      const T = antes ? antes.B + antes.abajo + datosDe(antes).margenAbajo : 0;
      const B = despues ? despues.T - despues.relleno - despues.bordeArriba - datosDe(despues).margen : caja.bottom - origen - empujado;
      const desplaza = origen + u.empujado;
      u.T = T;
      u.B = B;
      ls = agruparLineas(trozosDe(u.nodos), T + desplaza, B + desplaza);
    }
    ls.forEach((l, i) =>
      lineas.push({
        texto: l.texto, nodo: l.nodo, ini: l.ini, bloque: iu, i, n: ls.length,
        arriba: u.T + l.a, abajo: u.T + l.b,
        forzado: forzado && i === 0, margen: i === 0 ? margen : 0,
        huerfanas: reglas.huerfanas, viudas: reglas.viudas,
      }),
    );
    forzado = false;
  });

  const { paginas, p0 } = repartir(lineas, medidasHoja().util);
  // Dónde está la capa de las hojas respecto al editor (no la mueven las reglas).
  const desde = origen - capaHojas().getBoundingClientRect().top;
  return { lineas, paginas, p0, unidades, desde, medidos, ms: 0 };
}

/** Las reglas que abren el hueco entre hojas y la capa con las hojas (se aprovechan las que ya hay). */
function dibujarPaginas(calc: Calculo): void {
  const hoja = medidasHoja();
  const ed = editor();
  const { lineas, paginas, p0, unidades } = calc;
  const plan = planDeEmpujes(
    lineas, paginas, p0,
    unidades.map((u) => ({ esParrafo: !!u.el, T: u.T, relleno: u.relleno })),
    hoja,
  );
  const quiere = new Map<HTMLElement, Quiere>();
  for (const [clave, q] of plan.quiere) quiere.set(clave < 0 ? ed : (unidades[clave].el as HTMLElement), q);
  const acumulado = plan.acumulado;
  const t0 = performance.now();
  for (const el of Array.from(reglasPagina.keys())) if (!quiere.has(el)) quitarReglas(el);
  const t1 = performance.now();
  const cursor = indiceCursor();
  const t2 = performance.now();
  for (const [el, q] of quiere) ponerReglas(el, q, cursor);
  const t3 = performance.now();

  // Las hojas: arriba de la hoja k = donde empieza su texto (con los empujes) menos el margen de la página. Solo se
  // cambia lo que cambia (rehacerlas todas obliga a maquetar la capa).
  const capa = capaHojas();
  const hojas = capa.children;
  let fin = capa.querySelector(".fin") as HTMLElement | null;
  if (!fin) {
    // deja ver el hueco tras la última hoja
    fin = document.createElement("div");
    fin.className = "fin";
    capa.appendChild(fin);
  }
  while (hojas.length - 1 > p0.length) (fin.previousElementSibling as Element).remove();
  while (hojas.length - 1 < p0.length) {
    const div = document.createElement("div");
    div.className = "hoja";
    capa.insertBefore(div, fin);
  }
  let fondo = 0;
  for (let k = 0; k < p0.length; k++) {
    const div = hojas[k] as HTMLElement;
    const arriba = calc.desde + p0[k] + acumulado[k] - hoja.margen;
    const top = arriba.toFixed(3) + "px";
    if (div.style.top !== top) div.style.top = top;
    const numero = textoNumeroPagina(k, p0.length, NUMERACION);
    const clase = "numero " + NUMERACION.posicion.replace("-", " ");
    const s = div.firstElementChild;
    if (!numero) {
      if (s) s.remove();
    } else if (!s) {
      const n = document.createElement("span");
      n.className = clase;
      n.textContent = numero;
      div.appendChild(n);
    } else {
      if (s.className !== clase) s.className = clase;
      if (s.textContent !== numero) s.textContent = numero;
    }
    fondo = arriba + hoja.alto;
  }
  const top = fondo.toFixed(3) + "px";
  if (fin.style.top !== top) fin.style.top = top;
  calc.partesDibujar = { quitar: t1 - t0, cursor: t2 - t1, reglas: t3 - t2, hojas: performance.now() - t3 };
  calc.acumulado = acumulado;
}

/** Cambiar la numeración solo redibuja los números: no toca el texto ni recalcula las hojas. */
export function configurarNumeracion(n: Partial<Numeracion> | null): void {
  NUMERACION = { ...NUMERACION, ...(n || {}) };
  if (modoPaginaActivo && resultadoPaginas) dibujarPaginas(resultadoPaginas);
}

// --- Navegación (RF-42) y lo que pide Python ---

/**
 * La hoja (desde 0) en la que se ve el cursor: la última que empieza por encima de él (búsqueda binaria entre las
 * hojas de la capa). −1 sin modo página. Solo lee: no recalcula. Se mide la letra de detrás del cursor (rectCursor).
 */
function paginaDelCursor(): number {
  if (!modoPaginaActivo || !resultadoPaginas) return -1;
  const rect = rectCursor();
  if (!rect) return -1;
  const y = (rect.top + rect.bottom) / 2;
  const hojas = capaHojas().querySelectorAll(".hoja");
  let a = 0, b = hojas.length - 1;
  if (b < 0) return -1;
  while (a < b) {
    const m = (a + b + 1) >> 1;
    if (hojas[m].getBoundingClientRect().top <= y) a = m;
    else b = m - 1;
  }
  return a;
}

/** Barra de estado, Ir a página, Estadísticas y RF-42. actual: la hoja del cursor, desde 1 (0 si no hay hojas). */
export function infoPaginas(): { activo: boolean; paginas: number; ms: number; actual: number } {
  return {
    activo: modoPaginaActivo,
    paginas: resultadoPaginas ? resultadoPaginas.p0.length : 0,
    ms: resultadoPaginas ? resultadoPaginas.ms : 0,
    actual: paginaDelCursor() + 1,
  };
}

/** La posición de ProseMirror donde empieza una línea medida (su primera letra, su <br> o su párrafo). */
function posDeLinea(l: Linea | undefined, calc: Calculo): number {
  const v = ctx.view;
  try {
    if (l && l.nodo && l.nodo.nodeType === Node.TEXT_NODE) return v.posAtDOM(l.nodo, Math.min(l.ini, (l.nodo as Text).length));
    if (l && l.nodo && l.nodo.parentNode) {
      const padre = l.nodo.parentNode;
      return v.posAtDOM(padre, Array.prototype.indexOf.call(padre.childNodes, l.nodo)); // un <br>: la línea vacía
    }
    const el = l ? calc.unidades[l.bloque]?.el : null;
    if (el) return v.posAtDOM(el, 0);
  } catch {
    // fuera de la vista: al principio
  }
  return 0;
}

/**
 * Ir a página (Ctrl+G, RF-42): el cursor al principio de la primera línea de la hoja n (desde 1) y la hoja arriba de
 * la vista. Antes se recalcula si hay un cambio pendiente. No hace nada mientras el IME compone (cortaría la palabra).
 * Si la línea empieza con una palabra con furigana, el plugin de la palabra deja el cursor en su borde. Devuelve la
 * hoja a la que ha ido, o 0 si no ha podido.
 */
export function irAPagina(n: number): number {
  if (!modoPaginaActivo || ctx.view.composing) return 0;
  if (temporizadorPaginas || fotogramaPaginas || !resultadoPaginas) {
    cancelAnimationFrame(fotogramaPaginas);
    fotogramaPaginas = 0;
    paginar(null);
  }
  const c = resultadoPaginas;
  if (!c || !c.p0.length) return 0;
  const k = Math.max(0, Math.min(c.p0.length - 1, Math.round(n) - 1));
  const doc = ctx.view.state.doc;
  const pos = Math.max(0, Math.min(doc.content.size, posDeLinea(c.lineas[c.paginas[k]], c)));
  ctx.view.dispatch(ctx.view.state.tr.setSelection(Selection.near(doc.resolve(pos))));
  ctx.view.focus();
  const hoja = capaHojas().querySelectorAll(".hoja")[k];
  const d = document.scrollingElement as Element;
  if (hoja) d.scrollTop += hoja.getBoundingClientRect().top - (HUECO_HOJAS / 2) * zoomEfectivo();
  return k + 1;
}

/** Lo que necesita Python para el recuento de la barra de estado y para Estadísticas: el documento y la selección. */
export function datosEstadisticas(): { documento: string; seleccion: string } {
  return { documento: htmlDe(ctx.view.state.doc), seleccion: htmlDeLaSeleccion() };
}

export function estadisticasConPaginas(): { documento: string; seleccion: string; paginas: ReturnType<typeof infoPaginas> } {
  return { ...datosEstadisticas(), paginas: infoPaginas() };
}
