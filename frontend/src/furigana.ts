// El furigana: la palabra con ruby como bloque para el cursor (RF-03, el plugin de la palabra), la edición manual
// (F2, Quitar furigana, el menú contextual), Añadir furigana a la selección y las lecturas pendientes que pide
// Python por el aviso «furi» (al escribir con el IME y al borrar un carácter de un kanji con furigana).
import type { Fragment, Mark, Node as NodoPM } from "@tiptap/pm/model";
import { AllSelection, Plugin, Selection, TextSelection, type Transaction } from "@tiptap/pm/state";
import { CellSelection } from "@tiptap/pm/tables";
import type { EditorView } from "@tiptap/pm/view";
import { aplicar, componiendo, ctx, enTabla, pedir, ponerClase } from "./contexto";
import { esquema } from "./esquema";
import { ampliarARubies, palabraEn, rubyDe, tramoDeRuby } from "./ruby";
import { contenidoDeCeldas, htmlDeFragmento, sinImagenes, sliceDeHtml } from "./serializar";
import { texto as textoDeLaInterfaz } from "./textos";

export const HAY_KANJI = /[㐀-䶿一-鿿々〆ヶ]/;
const RUBY = esquema.marks.ruby;

// --- Insertar HTML de Python conservando el formato de alrededor (7.10) ---

function marcasDeTexto(doc: NodoPM, from: number, to: number): readonly Mark[] {
  let marcas: readonly Mark[] | null = null;
  doc.nodesBetween(from, to, (n) => {
    if (marcas === null && n.isText) marcas = n.marks;
    return marcas === null;
  });
  return marcas ?? doc.resolve(from).marks();
}

/**
 * Sustituye [from, to) por el HTML (con <ruby>…<rt>…</rt></ruby>) en la transacción. Lo insertado lleva el formato
 * de lo que había (negrita, fuente…; no el ruby). Devuelve dónde ha quedado.
 */
export function reemplazarConHtml(tr: Transaction, from: number, to: number, html: string): { ini: number; fin: number } {
  const marcas = marcasDeTexto(tr.doc, from, to).filter((m) => m.type !== RUBY);
  const antes = tr.steps.length;
  tr.replaceRange(from, to, sliceDeHtml(html));
  const mapa = tr.mapping.slice(antes);
  const ini = mapa.map(from, -1), fin = mapa.map(to, 1);
  for (const m of marcas) tr.addMark(ini, fin, m);
  return { ini, fin };
}

// --- La palabra sobre la que actuar ---

type Tramo = { ini: number; fin: number };
let rubyObjetivo: Tramo | null = null; // el del clic derecho o del doble clic
let rubyEnEdicion: { tramo: Tramo; base: string } | null = null;

const doc = () => ctx.view.state.doc;
const textoDe = (t: Tramo) => doc().textBetween(t.ini, t.fin);
const lecturaDe = (t: Tramo) => (RUBY.isInSet(doc().resolve(t.ini).nodeAfter?.marks || [])?.attrs.lectura as string) || "";

function vale(t: Tramo | null): Tramo | null {
  if (!t || t.fin > doc().content.size) return null;
  const r = tramoDeRuby(doc(), t.ini);
  return r && r.ini === t.ini && r.fin === t.fin ? r : null;
}

/** La palabra con furigana sobre la que actuar: la del clic derecho, la que toca la selección o la pegada al cursor. */
function rubyActual(): Tramo | null {
  const objetivo = vale(rubyObjetivo);
  if (objetivo) return objetivo;
  const s = ctx.view.state.selection;
  if (!s.empty) {
    let r: Tramo | null = null;
    doc().nodesBetween(s.from, s.to, (n, pos) => {
      if (!r && n.isText && rubyDe(n)) r = tramoDeRuby(doc(), Math.max(pos, s.from));
      return !r;
    });
    return r;
  }
  const $p = s.$from;
  if ($p.nodeBefore && rubyDe($p.nodeBefore)) return tramoDeRuby(doc(), s.from - 1);
  if ($p.nodeAfter && rubyDe($p.nodeAfter)) return tramoDeRuby(doc(), s.from + 1);
  return null;
}

export function estadoMenu(): { ruby: boolean; seleccion: boolean; tabla: boolean } {
  return { ruby: !!rubyActual(), seleccion: !ctx.view.state.selection.empty, tabla: enTabla() };
}

type Caja = { x: number; y: number; ancho: number; alto: number };

/** Dónde está la palabra en la ventana del editor, en píxeles de CSS. */
function cajaDe(t: Tramo): Caja {
  const { node } = ctx.view.domAtPos(t.ini + 1, -1);
  const el = node instanceof Element ? node : node.parentElement!;
  const r = (el.closest("ruby") ?? el).getBoundingClientRect();
  return { x: r.left, y: r.top, ancho: r.width, alto: r.height };
}

/** Los datos de la palabra a editar (F2); se recuerda para aplicar el cambio después (Python enseña una lista). */
export function infoRuby(): { base: string; lectura: string; caja: Caja } | null {
  const t = rubyActual();
  rubyEnEdicion = t ? { tramo: t, base: textoDe(t) } : null;
  return t ? { base: textoDe(t), lectura: lecturaDe(t), caja: cajaDe(t) } : null;
}

/** Sustituye la palabra en edición por el HTML, en un paso de deshacer; el cursor, detrás. */
export function reemplazarRuby(html: string): void {
  const e = rubyEnEdicion;
  rubyEnEdicion = null;
  rubyObjetivo = null;
  if (componiendo() || !e || !vale(e.tramo) || textoDe(e.tramo) !== e.base) return;
  const tr = ctx.view.state.tr;
  const { fin } = reemplazarConHtml(tr, e.tramo.ini, e.tramo.fin, html);
  tr.setSelection(TextSelection.create(tr.doc, fin));
  aplicar(tr);
  ctx.view.focus();
}

/** Quita el furigana de las palabras de la selección o, sin selección, de la palabra actual. */
export function quitarFurigana(): boolean {
  if (componiendo()) return false;
  const s = ctx.view.state.selection;
  const tr = ctx.view.state.tr;
  if (!s.empty && !vale(rubyObjetivo)) {
    let hay = false;
    doc().nodesBetween(s.from, s.to, (n) => {
      if (n.isText && rubyDe(n)) hay = true;
      return !hay;
    });
    if (!hay) return false;
    const a = palabraEn(doc(), s.from), b = palabraEn(doc(), s.to);
    tr.removeMark(a ? a.ini : s.from, b ? b.fin : s.to, RUBY);
    return aplicar(tr);
  }
  const t = rubyActual();
  rubyObjetivo = null;
  if (!t) return false;
  tr.removeMark(t.ini, t.fin, RUBY).setSelection(TextSelection.create(tr.doc, t.fin));
  return aplicar(tr);
}

/** El texto seleccionado (sin lecturas) para ponerle furigana a mano. */
export function textoSeleccion(): { texto: string; multilinea: boolean } | null {
  const s = ctx.view.state.selection;
  if (s.empty) return null;
  let br = false;
  doc().nodesBetween(s.from, s.to, (n) => {
    if (n.type === esquema.nodes.br) br = true;
    return true;
  });
  return { texto: doc().textBetween(s.from, s.to), multilinea: br || !s.$from.sameParent(s.$to) };
}

export function mostrarFurigana(visible: boolean): void {
  ponerClase("sin-furigana", !visible);
}

// --- Añadir furigana a la selección, en segundo plano (Fase 2) ---

type Rango = { from: number; to: number };
let pedidoFurigana: { version: number; from: number; to: number; rangos: Rango[] } | null = null;

/**
 * Los rangos de la selección, en el orden del documento: uno por celda elegida en una selección de celdas (sus `from`
 * y `to` abarcan también las celdas de en medio que no están elegidas) y uno solo en las demás.
 */
function rangosDe(s: Selection): Rango[] {
  return s.ranges.map((r) => ({ from: r.$from.pos, to: r.$to.pos })).sort((a, b) => a.from - b.from);
}

/**
 * El HTML de la selección. Sin selección se elige todo el documento con `AllSelection`, que queda seleccionado, como
 * antes: un `TextSelection` del principio al final lo recortaría `tableEditing` a la primera celda si el documento
 * empieza por una tabla. Una selección de celdas da una tabla con esas celdas.
 */
export function htmlSeleccion(): string {
  let s = ctx.view.state.selection;
  if (s.empty) {
    s = new AllSelection(doc());
    ctx.view.dispatch(ctx.view.state.tr.setSelection(s));
  }
  if (s instanceof CellSelection) return htmlDeFragmento(contenidoDeCeldas(s.content()));
  return htmlDeRango(s.from, s.to);
}

/** El HTML de [from, to); dentro de un solo párrafo, sin el <div> (como el cloneContents de antes). */
function htmlDeRango(from: number, to: number, conImagenes = true): string {
  const trozo = doc().slice(from, to);
  const contenido = trozo.openStart > 0 && trozo.content.childCount === 1 && trozo.content.firstChild!.isTextblock
    ? trozo.content.firstChild!.content
    : trozo.content;
  return htmlDeFragmento(conImagenes ? contenido : sinImagenes(contenido));
}

/**
 * El HTML de la selección sin tocarla (sin selección, ""), para las estadísticas: las palabras con furigana entran
 * enteras y las imágenes no entran (no son texto y pesarían megas en cada recuento). Una selección de celdas da solo
 * las celdas elegidas.
 */
export function htmlDeLaSeleccion(): string {
  const s = ctx.view.state.selection;
  if (s.empty) return "";
  if (s instanceof CellSelection) return htmlDeFragmento(contenidoDeCeldas(s.content()));
  const r = ampliarARubies(doc(), s.from, s.to);
  return htmlDeRango(r.from, r.to, false);
}

export function pedirSeleccionFurigana(): { html: string; version: number } {
  const html = htmlSeleccion();
  const s = ctx.view.state.selection;
  pedidoFurigana = { version: ctx.cambios, from: s.from, to: s.to, rangos: rangosDe(s) };
  return { html, version: ctx.cambios };
}

/** Los párrafos de un fragmento o de [from, to) del documento, en orden, también los de las celdas de una tabla. */
function parrafosDe(recorrer: (f: (n: NodoPM, pos: number) => boolean) => void): Array<{ n: NodoPM; pos: number }> {
  const out: Array<{ n: NodoPM; pos: number }> = [];
  recorrer((n, pos) => {
    if (n.type === esquema.nodes.paragraph) {
      out.push({ n, pos });
      return false;
    }
    return !n.isInline;
  });
  return out;
}

/**
 * Pone el resultado de Python párrafo a párrafo, en la transacción. Python solo añade <ruby>, así que su HTML trae los
 * mismos párrafos que se le mandaron, en el mismo orden (también los de las celdas): cada uno sustituye el trozo de su
 * párrafo que estaba elegido, y las tablas, celdas, imágenes y saltos no se tocan. Así el estilo y el formato de cada
 * párrafo se quedan, y una tabla al principio del documento no se rompe (con un solo `replaceRange`, sí). Si el número de
 * párrafos no coincide, no cambia nada y devuelve false.
 */
export function reemplazarPorParrafos(tr: Transaction, rangos: Rango[], html: string): boolean {
  const trozo = sliceDeHtml(html).content;
  // Una selección dentro de un solo párrafo va sin su <div>: el trozo es el texto de ese párrafo.
  const nuevos: Fragment[] = trozo.firstChild?.isInline
    ? [trozo]
    : parrafosDe((f) => trozo.descendants(f)).map(({ n }) => n.content);
  const destino: Array<{ from: number; to: number }> = [];
  for (const r of rangos) {
    for (const { n, pos } of parrafosDe((f) => tr.doc.nodesBetween(r.from, r.to, f))) {
      destino.push({ from: Math.max(r.from, pos + 1), to: Math.min(r.to, pos + n.nodeSize - 1) });
    }
  }
  if (!destino.length || destino.length !== nuevos.length) return false;
  // De atrás adelante: así no se mueven las posiciones de los párrafos de delante.
  for (let i = destino.length - 1; i >= 0; i--) tr.replaceWith(destino[i].from, destino[i].to, nuevos[i]);
  return true;
}

/**
 * html null: no hay nada que cambiar (solo se quita la selección). false si el documento o la selección cambiaron, o si
 * el HTML no trae los mismos párrafos. Lo nuevo es un paso de deshacer y el cursor queda detrás.
 */
export function terminarPedidoFurigana(version: number, html: string | null): boolean {
  const p = pedidoFurigana;
  pedidoFurigana = null;
  const s = ctx.view.state.selection;
  if (componiendo() || !p || p.version !== version || ctx.cambios !== version) return false;
  if (s.from !== p.from || s.to !== p.to) return false;
  const tr = ctx.view.state.tr;
  if (html !== null && !reemplazarPorParrafos(tr, p.rangos, html)) return false;
  const fin = tr.mapping.map(p.rangos[p.rangos.length - 1].to, 1);
  tr.setSelection(Selection.near(tr.doc.resolve(Math.min(fin, tr.doc.content.size)), -1));
  if (html === null) ctx.view.dispatch(tr);
  else aplicar(tr);
  return true;
}

/** Sustituye la selección por el HTML, en un paso de deshacer; el cursor queda detrás de lo insertado. */
export function reemplazarSeleccion(html: string): void {
  if (componiendo()) return;
  const s = ctx.view.state.selection;
  const tr = ctx.view.state.tr;
  const { fin } = reemplazarConHtml(tr, s.from, s.to, html);
  tr.setSelection(TextSelection.create(tr.doc, Math.min(fin, tr.doc.content.size)));
  aplicar(tr);
}

// --- Lecturas pendientes (aviso «furi»; Python contesta con aplicarPendiente) ---

let autoFurigana = false;
let pendiente: { id: number; ini: number; fin: number; texto: string; kana: string } | null = null;
let idPendiente = 0;

export function activarAutoFurigana(activo: boolean): void {
  autoFurigana = !!activo;
}
export const autoFuriganaActivo = () => autoFurigana;

/** Apunta [ini, fin) para que Python le ponga furigana. kana: lo tecleado en el IME, o "" (p. ej. al borrar). */
export function apuntarRango(ini: number, fin: number, kana = ""): void {
  pendiente = { id: ++idPendiente, ini, fin, texto: doc().textBetween(ini, fin), kana };
  ctx.puente.avisar("furi", pendiente.id);
}

/** Las posiciones de la lectura pendiente siguen al documento mientras Python la calcula. */
export function seguirPendiente(tr: Transaction): void {
  if (pendiente && tr.docChanged) {
    pendiente.ini = tr.mapping.map(pendiente.ini, 1);
    pendiente.fin = tr.mapping.map(pendiente.fin, -1);
  }
}

export function textoPendiente(id: number): { texto: string; kana: string } | null {
  return pendiente && pendiente.id === id ? { texto: pendiente.texto, kana: pendiente.kana } : null;
}

/** Pone la lectura que da Python en el trozo pendiente, si sigue igual y el IME no compone. */
export function aplicarPendiente(id: number, html: string): void {
  if (!pendiente || pendiente.id !== id) return;
  const p = pendiente;
  pendiente = null;
  if (componiendo() || p.fin > doc().content.size || doc().textBetween(p.ini, p.fin) !== p.texto) return;
  const estado = ctx.view.state;
  const s = estado.selection;
  const cursorAlFinal = s.empty && s.head === p.fin;
  const tr = estado.tr;
  const { fin } = reemplazarConHtml(tr, p.ini, p.fin, html);
  // Las letras no cambian: el cursor no se mueve (y si estaba al final, queda detrás de la palabra).
  if (cursorAlFinal) tr.setSelection(TextSelection.create(tr.doc, fin));
  aplicar(tr);
}

// --- Furigana al escribir con el IME (RF-02, RF-06) ---
// Mientras se compone, el texto está en kana (からい) hasta que se convierte (辛い): el último texto sin kanji de la
// composición es la lectura exacta de lo confirmado. Python comprueba que encaja; si no, usa la lectura del análisis
// (RF-09: contadores, preferencias, modelo y unidic).
let kanaTecleado = "";

/** La lectura de un compositionupdate: «にほn» + Espacio, el IME convierte la n suelta en ん. */
export function kanaDe(datos: string): string | null {
  return datos && !HAY_KANJI.test(datos) ? datos.replace(/[nｎ]$/, "ん") : null;
}

/** Tras confirmar el IME un texto con kanji, se apunta ese trozo (justo antes del cursor) y se avisa a Python. */
export function apuntarPendiente(texto: string, kana: string): boolean {
  const s = ctx.view.state.selection;
  if (!s.empty || s.head - texto.length < s.$head.start()) return false;
  const ini = s.head - texto.length;
  if (doc().textBetween(ini, s.head) !== texto) return false;
  let conRuby = false;
  doc().nodesBetween(ini, s.head, (n) => {
    if (n.isText && rubyDe(n)) conRuby = true;
    return !conRuby;
  });
  if (conRuby) return false;
  apuntarRango(ini, s.head, kana);
  return true;
}

/** ProseMirror termina la composición un momento después de compositionend: se espera a que acabe. */
function cuandoAcabe(view: EditorView, hacer: () => void, intentos = 10): void {
  if (view.composing && intentos > 0) window.setTimeout(() => cuandoAcabe(view, hacer, intentos - 1), 20);
  else hacer();
}

// --- El plugin de la palabra (RF-03) ---

/** El cursor o un extremo de la selección dentro de una palabra: al borde, según hacia dónde se movía. */
function alBorde(doc: NodoPM, pos: number, antes: number): number {
  const p = palabraEn(doc, pos);
  if (!p) return pos;
  if (antes <= p.ini) return p.fin;
  if (antes >= p.fin) return p.ini;
  return pos - p.ini < p.fin - pos ? p.ini : p.fin;
}

function borrarEnRuby(view: EditorView, haciaAtras: boolean): boolean {
  const s = view.state.selection;
  if (!s.empty) return false;
  const $p = s.$from;
  const vecino = haciaAtras ? $p.nodeBefore : $p.nodeAfter;
  if (!vecino || !rubyDe(vecino)) return false;
  const t = tramoDeRuby(view.state.doc, haciaAtras ? s.from - 1 : s.from + 1);
  if (!t || (haciaAtras ? t.fin !== s.from : t.ini !== s.from)) return false;
  const base = view.state.doc.textBetween(t.ini, t.fin);
  const letras = Array.from(base);
  const quitada = (haciaAtras ? letras[letras.length - 1] : letras[0]).length;
  const tr = view.state.tr;
  if (haciaAtras) tr.delete(t.fin - quitada, t.fin);
  else tr.delete(t.ini, t.ini + quitada);
  const ini = t.ini, fin = t.fin - quitada;
  const resto = tr.doc.textBetween(ini, fin);
  // Lo que queda conserva la marca; la lectura nueva la pide el aviso «furi» (RF-03, criterio 4). Sin furigana
  // automático, o sin kanji, se queda sin lectura, como en el editor viejo.
  const pedirLectura = resto && autoFurigana && HAY_KANJI.test(resto);
  if (resto && !pedirLectura) tr.removeMark(ini, fin, RUBY);
  tr.setSelection(TextSelection.create(tr.doc, haciaAtras ? fin : ini));
  view.dispatch(tr.scrollIntoView());
  if (pedirLectura) apuntarRango(ini, fin);
  return true;
}

function teclas(view: EditorView, e: KeyboardEvent): boolean {
  if (view.composing || e.isComposing || e.ctrlKey || e.altKey || e.metaKey) return false;
  if (e.key === "Backspace" || e.key === "Delete") return borrarEnRuby(view, e.key === "Backspace");
  if (e.shiftKey) return false;
  // Flechas: saltan la palabra con furigana entera, sin pasos invisibles.
  const vertical = view.dom.classList.contains("vertical");
  const avanza = vertical ? "ArrowDown" : "ArrowRight", retrocede = vertical ? "ArrowUp" : "ArrowLeft";
  if (e.key !== avanza && e.key !== retrocede) return false;
  const s = view.state.selection;
  if (!s.empty) return false;
  const adelante = e.key === avanza;
  const vecino = adelante ? s.$from.nodeAfter : s.$from.nodeBefore;
  if (!vecino || !rubyDe(vecino)) return false;
  const t = tramoDeRuby(view.state.doc, adelante ? s.from + 1 : s.from - 1);
  if (!t) return false;
  view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, adelante ? t.fin : t.ini)).scrollIntoView());
  return true;
}

function rubyDeElemento(el: EventTarget | null): HTMLElement | null {
  return el instanceof Element ? (el.closest("#editor ruby") as HTMLElement | null) : null;
}

function tramoDeElemento(view: EditorView, ruby: HTMLElement): Tramo | null {
  try {
    const base = Array.from(ruby.childNodes).find((n) => n.nodeName !== "RT");
    if (!base) return null;
    return tramoDeRuby(view.state.doc, view.posAtDOM(base, 0) + 1);
  } catch {
    return null;
  }
}

let temporizadorPista = 0;
let rubyBajoRaton: HTMLElement | null = null;
const avisoTemporal = () => document.getElementById("aviso") as HTMLElement;

export const pluginPalabra = new Plugin({
  appendTransaction(trs, viejo, nuevo) {
    for (const tr of trs) seguirPendiente(tr);
    if (ctx.view?.composing) return null;
    const s = nuevo.selection;
    if (!(s instanceof TextSelection)) return null;
    const d = nuevo.doc;
    // Dónde estaba el cursor antes, en las posiciones del documento nuevo: dice hacia dónde se movía.
    const antes = trs.reduce((p, tr) => tr.mapping.map(p), viejo.selection.head);
    if (s.empty) {
      const p = alBorde(d, s.head, antes);
      return p === s.head ? null : nuevo.tr.setSelection(TextSelection.create(d, p));
    }
    // Los extremos de una selección se amplían hacia fuera: la palabra entra entera.
    const a = palabraEn(d, s.anchor), h = palabraEn(d, s.head);
    if (!a && !h) return null;
    const anchor = a ? (s.anchor <= s.head ? a.ini : a.fin) : s.anchor;
    const head = h ? (s.head >= s.anchor ? h.fin : h.ini) : s.head;
    return nuevo.tr.setSelection(TextSelection.create(d, anchor, head));
  },
  props: {
    handleKeyDown: teclas,
    handleDOMEvents: {
      // Un clic sobre la lectura pone el cursor delante o detrás de la palabra, según la mitad.
      mousedown(view, e) {
        if (e.button !== 0) return false;
        rubyObjetivo = null;
        const ruby = rubyDeElemento(e.target);
        if (!ruby) return false;
        if (e.detail >= 2) {
          e.preventDefault(); // el doble clic abre F2 (dblclick), no selecciona
          return true;
        }
        if (!(e.target instanceof Element) || !e.target.closest("rt")) return false;
        const t = tramoDeElemento(view, ruby);
        if (!t) return false;
        const caja = ruby.getBoundingClientRect();
        const antesDeLaMitad = view.dom.classList.contains("vertical")
          ? e.clientY < caja.top + caja.height / 2
          : e.clientX < caja.left + caja.width / 2;
        e.preventDefault();
        view.focus();
        view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, antesDeLaMitad ? t.ini : t.fin)));
        return true;
      },
      dblclick(view, e) {
        const ruby = rubyDeElemento(e.target);
        const t = ruby ? tramoDeElemento(view, ruby) : null;
        if (!t) return false;
        avisoTemporal().classList.remove("visible");
        rubyObjetivo = t;
        pedir("f2");
        return true;
      },
      contextmenu(view, e) {
        const ruby = rubyDeElemento(e.target);
        rubyObjetivo = ruby ? tramoDeElemento(view, ruby) : null;
        return false;
      },
      compositionstart() {
        kanaTecleado = "";
        return false;
      },
      compositionupdate(_view, e) {
        const kana = kanaDe((e as CompositionEvent).data);
        if (kana !== null) kanaTecleado = kana;
        return false;
      },
      compositionend(view, e) {
        const texto = (e as CompositionEvent).data;
        if (!autoFurigana || !texto || !HAY_KANJI.test(texto)) return false;
        const kana = kanaTecleado;
        window.setTimeout(() => cuandoAcabe(view, () => apuntarPendiente(texto, kana)), 0);
        return false;
      },
      keydown() {
        rubyObjetivo = null;
        document.body.classList.add("tecleando");
        return false;
      },
      // Ratón quieto sobre una palabra con furigana: tras un momento, la pista.
      mouseover(_view, e) {
        const ruby = rubyDeElemento(e.target);
        if (ruby === rubyBajoRaton) return false;
        rubyBajoRaton = ruby;
        clearTimeout(temporizadorPista);
        if (!ruby) return false;
        temporizadorPista = window.setTimeout(() => {
          if (rubyBajoRaton !== ruby || document.body.classList.contains("tecleando")) return;
          const aviso = avisoTemporal();
          const caja = ruby.getBoundingClientRect();
          aviso.textContent = textoDeLaInterfaz("pistaLectura");
          aviso.style.left = Math.min(Math.max(4, caja.left + (caja.width - aviso.offsetWidth) / 2), window.innerWidth - aviso.offsetWidth - 4) + "px";
          aviso.style.top = caja.bottom + 6 + "px";
          aviso.classList.add("visible");
        }, 700);
        return false;
      },
      mouseleave() {
        rubyBajoRaton = null;
        clearTimeout(temporizadorPista);
        avisoTemporal().classList.remove("visible");
        return false;
      },
    },
  },
});

document.addEventListener("mousemove", () => document.body.classList.remove("tecleando"));
