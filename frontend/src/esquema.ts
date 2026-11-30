// El esquema del documento (ADR-23): el mismo marcado que hoy guarda el editor (RNF-07).
//
// Bloques: el párrafo (<div>, con la clase de estilo «e-<id>») y el salto de página (<div class="salto">).
// En línea: el texto y el salto de línea (<br>). Marcas, de fuera a dentro (es el orden en que se escriben):
// resaltado (<mark data-r>), 縦中横 (<span class="tcy">), negrita (<b>), subrayado (<u>), tachado (<s>), puntos de
// énfasis (<em class="bouten">), fuente, tamaño y espaciado (<span style>), color con nombre (<span data-c>) y,
// la más interna, el ruby (<ruby>base<rt>lectura</rt></ruby>): el kanji es texto con la marca, que guarda la
// lectura y un id (dos palabras seguidas con su furigana no se funden). El <rt> no está en el documento: lo
// dibuja una decoración (ruby.ts) y lo escribe el serializador (serializar.ts).
import { Schema, type DOMOutputSpec, type Mark } from "@tiptap/pm/model";

/** Los ids de resaltado, color y estilo que acepta document.py: acaban dentro de un selector de CSS. */
export const ID_DATOS = /^[A-Za-z0-9_-]{1,32}$/;
export const TAMANO = /^[0-9.]+(pt|px|em|rem|%)$/;
export const ESPACIADO = /^-?[0-9.]+em$/;

export function claseEstilo(el: HTMLElement): string {
  const m = /(?:^|\s)e-([A-Za-z0-9_-]{1,32})(?:\s|$)/.exec(el.className || "");
  return m ? m[1] : "";
}

export function familiaLimpia(v: string): string {
  return v.replace(/["'\\{};<>]/g, "").trim().slice(0, 64);
}

let ultimoId = 0;
/** Un id nuevo para una palabra con furigana (solo vive en el documento abierto; no se guarda). */
export function nuevoIdRuby(): string {
  return "p" + ++ultimoId;
}

const estiloSpan = (propiedad: string) => (m: Mark): DOMOutputSpec => ["span", { style: `${propiedad}: ${m.attrs.v}` }, 0];

export const esquema = new Schema({
  nodes: {
    doc: { content: "block+" },
    paragraph: {
      group: "block",
      content: "inline*",
      attrs: { estilo: { default: "" } },
      parseDOM: [
        { tag: "div", getAttrs: (el) => ({ estilo: claseEstilo(el as HTMLElement) }) },
        { tag: "p", getAttrs: (el) => ({ estilo: claseEstilo(el as HTMLElement) }) },
      ],
      toDOM: (n) => (n.attrs.estilo ? ["div", { class: "e-" + n.attrs.estilo }, 0] : ["div", 0]),
    },
    salto: {
      group: "block",
      atom: true,
      selectable: false,
      parseDOM: [{ tag: "div.salto", priority: 60 }],
      toDOM: () => ["div", { class: "salto" }],
    },
    text: { group: "inline" },
    br: {
      inline: true,
      group: "inline",
      selectable: false,
      parseDOM: [{ tag: "br" }],
      toDOM: () => ["br"],
    },
  },
  marks: {
    resaltado: {
      attrs: { id: {} },
      parseDOM: [
        {
          tag: "mark",
          getAttrs: (el) => (ID_DATOS.test((el as HTMLElement).dataset.r || "") ? { id: (el as HTMLElement).dataset.r } : false),
        },
      ],
      toDOM: (m) => ["mark", { "data-r": m.attrs.id }, 0],
    },
    tcy: {
      inclusive: false,
      // Solo con lo que puede poner el menú (de 2 a 4 cifras); si no, el texto entra sin el 縦中横 (RF-05).
      parseDOM: [{ tag: "span.tcy", priority: 60, getAttrs: (el) => (/^[0-9０-９]{2,4}$/.test((el as HTMLElement).textContent || "") ? null : false) }],
      toDOM: () => ["span", { class: "tcy" }, 0],
    },
    negrita: { parseDOM: [{ tag: "b" }, { tag: "strong" }], toDOM: () => ["b", 0] },
    subrayado: { parseDOM: [{ tag: "u" }], toDOM: () => ["u", 0] },
    tachado: { parseDOM: [{ tag: "s" }, { tag: "strike" }, { tag: "del" }], toDOM: () => ["s", 0] },
    bouten: { parseDOM: [{ tag: "em.bouten" }], toDOM: () => ["em", { class: "bouten" }, 0] },
    fuente: {
      attrs: { v: {} },
      parseDOM: [{ style: "font-family", getAttrs: (v) => (familiaLimpia(v) ? { v: familiaLimpia(v) } : false) }],
      toDOM: estiloSpan("font-family"),
    },
    tamano: {
      attrs: { v: {} },
      parseDOM: [{ style: "font-size", getAttrs: (v) => (TAMANO.test(v.trim()) ? { v: v.trim() } : false) }],
      toDOM: estiloSpan("font-size"),
    },
    espaciado: {
      attrs: { v: {} },
      parseDOM: [{ style: "letter-spacing", getAttrs: (v) => (ESPACIADO.test(v.trim()) ? { v: v.trim() } : false) }],
      toDOM: estiloSpan("letter-spacing"),
    },
    color: {
      attrs: { id: {} },
      parseDOM: [
        {
          tag: "span[data-c]",
          getAttrs: (el) => (ID_DATOS.test((el as HTMLElement).dataset.c || "") ? { id: (el as HTMLElement).dataset.c } : false),
        },
      ],
      toDOM: (m) => ["span", { "data-c": m.attrs.id }, 0],
    },
    ruby: {
      attrs: { lectura: {}, id: {} },
      inclusive: false,
      parseDOM: [
        {
          tag: "ruby",
          getAttrs: (el) => {
            const lectura = Array.from((el as HTMLElement).querySelectorAll("rt"))
              .map((rt) => rt.textContent || "")
              .join("");
            return lectura ? { lectura, id: nuevoIdRuby() } : false;
          },
        },
      ],
      // data-l solo en el HTML que se guarda: el serializador lo cambia por el <rt>.
      toDOM: (m) => ["ruby", { "data-l": m.attrs.lectura }, 0],
    },
  },
});

export const T = esquema.marks;
