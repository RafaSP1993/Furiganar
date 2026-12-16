// El esquema del documento (ADR-23): el mismo marcado que hoy guarda el editor (RNF-07).
//
// Bloques: el párrafo (<div>, con la clase de estilo «e-<id>», las de su formato directo y el sombreado en data-s),
// el salto de página (<div class="salto">), la imagen (<div class="imagen a-…"><img class="w-…" src alt></div>) y la
// tabla (<table><tbody><tr><td><div>…</div></td></tr></tbody></table>: filas de celdas, y cada celda con sus párrafos).
// En línea: el texto y el salto de línea (<br>). Marcas, de fuera a dentro (es el orden en que se escriben):
// resaltado (<mark data-r>), 縦中横 (<span class="tcy">), negrita (<b>), subrayado (<u>), tachado (<s>), puntos de
// énfasis (<em class="bouten">), fuente, tamaño y espaciado (<span style>), color con nombre (<span data-c>) y,
// la más interna, el ruby (<ruby>base<rt>lectura</rt></ruby>): el kanji es texto con la marca, que guarda la
// lectura y un id (dos palabras seguidas con su furigana no se funden). El <rt> no está en el documento: lo
// dibuja una decoración (ruby.ts) y lo escribe el serializador (serializar.ts).
import { Schema, type DOMOutputSpec, type Mark, type Node as NodoPM } from "@tiptap/pm/model";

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

/** Lo más largo que puede ser la dirección de un enlace. */
export const ENLACE_MAX = 2048;
// La misma regla que `links.VALID_LINK` en Python: el esquema y después nada que sea espacio o carácter de control.
const ENLACE = /^(?:https?:\/\/[^\s\x00-\x1f\x7f]+|mailto:[^\s\x00-\x1f\x7f]+)$/i;

/** Si `href` es una dirección que la app escribe y abre: http, https o mailto, hasta 2048 caracteres. */
export function enlaceValido(href: string): boolean {
  if (href.length > ENLACE_MAX || !ENLACE.test(href)) return false;
  try {
    const url = new URL(href);
    return url.protocol === "mailto:" || !!url.hostname;
  } catch {
    return false;
  }
}

/**
 * Formato directo del párrafo: valores que se guardan como clases («a-centro», «s-2», «p-1», «il-23», «l-disco»,
 * «n-cifras», «b-caja») y el sombreado en data-s (el id de un resaltado).
 */
export const ALINEACIONES = ["izquierda", "centro", "derecha", "justificado"];
export const INTERLINEADOS = ["18", "20", "23", "25", "30"];
export const SANGRIA_MAX = 10;
/** Viñetas (clase «l-») y numeración (clase «n-»): una lista de un nivel. */
export const VINETAS = ["disco", "punto"];
export const NUMERACIONES = ["cifras", "circulo", "kanji"];
export const LISTAS = [...VINETAS, ...NUMERACIONES];
export const BORDES = ["caja", "abajo"];

/**
 * El formato directo de un párrafo sin nada puesto (lo que deja el estilo). Es lo que quitan aplicar un estilo y
 * «Quitar formato»: la lista no está, porque no la quitan.
 */
export const SIN_FORMATO_DIRECTO = {
  alineacion: "", sangria: null, primera: null, interlineado: "", borde: "", sombreado: "",
} as const;

/** El formato directo que dicen las clases y el data-s de un <div>; lo que no conoce se descarta. */
export function formatoDeClases(el: HTMLElement): Record<string, unknown> {
  const out: Record<string, unknown> = { ...SIN_FORMATO_DIRECTO, lista: "" };
  for (const c of Array.from(el.classList)) {
    let m: RegExpExecArray | null;
    if ((m = /^a-(.+)$/.exec(c)) && ALINEACIONES.includes(m[1])) out.alineacion = m[1];
    else if ((m = /^s-(\d{1,2})$/.exec(c)) && Number(m[1]) <= SANGRIA_MAX) out.sangria = Number(m[1]);
    else if ((m = /^p-([01])$/.exec(c))) out.primera = Number(m[1]);
    else if ((m = /^il-(\d\d)$/.exec(c)) && INTERLINEADOS.includes(m[1])) out.interlineado = m[1];
    else if ((m = /^l-(.+)$/.exec(c)) && VINETAS.includes(m[1])) out.lista = m[1];
    else if ((m = /^n-(.+)$/.exec(c)) && NUMERACIONES.includes(m[1])) out.lista = m[1];
    else if ((m = /^b-(.+)$/.exec(c)) && BORDES.includes(m[1])) out.borde = m[1];
  }
  const s = el.getAttribute("data-s") || "";
  if (ID_DATOS.test(s)) out.sombreado = s;
  return out;
}

/** La clase de una lista: «l-disco» para las viñetas, «n-cifras» para la numeración. */
export const claseLista = (lista: string): string => (VINETAS.includes(lista) ? "l-" : "n-") + lista;

/**
 * Las clases de un párrafo, siempre en el mismo orden: estilo, alineación, sangría, primera línea, interlineado,
 * lista y borde.
 */
export function clasesDeParrafo(a: Record<string, unknown>): string {
  const clases: string[] = [];
  if (a.estilo) clases.push("e-" + a.estilo);
  if (a.alineacion) clases.push("a-" + a.alineacion);
  if (a.sangria !== null && a.sangria !== undefined) clases.push("s-" + a.sangria);
  if (a.primera !== null && a.primera !== undefined) clases.push("p-" + a.primera);
  if (a.interlineado) clases.push("il-" + a.interlineado);
  if (a.lista) clases.push(claseLista(a.lista as string));
  if (a.borde) clases.push("b-" + a.borde);
  return clases.join(" ");
}

/** Anchos de una imagen (% de la línea), sus alineaciones y el largo máximo del texto alternativo. */
export const ANCHOS = ["25", "50", "75", "100"];
export const ALINEACIONES_IMAGEN = ["izquierda", "centro", "derecha"];
export const ALT_MAX = 300;
/** Lo único que vale como imagen: una data URI de PNG, JPEG, GIF o WebP en base64 (la misma regla que `images.py`). */
export const SRC_IMAGEN = /^data:image\/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}$/;

/** Los atributos de un bloque de imagen, o false si su src no vale (el bloque se descarta entero). */
function attrsDeImagen(el: HTMLElement): Record<string, unknown> | false {
  const img = el.querySelector("img");
  const src = img?.getAttribute("src") || "";
  if (!img || !SRC_IMAGEN.test(src)) return false;
  const ancho = /(?:^|\s)w-(\d+)(?:\s|$)/.exec(img.getAttribute("class") || "")?.[1] || "";
  const alineacion = /(?:^|\s)a-([a-z]+)(?:\s|$)/.exec(el.getAttribute("class") || "")?.[1] || "";
  return {
    src,
    ancho: ANCHOS.includes(ancho) ? ancho : "100",
    alineacion: ALINEACIONES_IMAGEN.includes(alineacion) ? alineacion : "centro",
    alt: (img.getAttribute("alt") || "").slice(0, ALT_MAX),
  };
}

/** Lo más grande que se puede insertar de una vez: 50 filas y 10 columnas (Tab e «Insertar fila» pasan de 50). */
export const FILAS_MAX = 50;
export const COLUMNAS_MAX = 10;
/** Lo que hace «Editar tabla» (editarTabla en tabla.ts); los mismos nombres que `TABLE_ACTIONS` en Python. */
export const ACCIONES_TABLA = [
  "fila-antes", "fila-despues", "columna-antes", "columna-despues", "borrar-fila", "borrar-columna", "borrar-tabla",
];

const attrsDeParrafo = (el: HTMLElement) => ({ estilo: claseEstilo(el), ...formatoDeClases(el) });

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
      attrs: {
        estilo: { default: "" },
        alineacion: { default: "" },
        sangria: { default: null },
        primera: { default: null },
        interlineado: { default: "" },
        lista: { default: "" },
        borde: { default: "" },
        sombreado: { default: "" },
      },
      parseDOM: [
        { tag: "div", getAttrs: (el) => attrsDeParrafo(el as HTMLElement) },
        { tag: "p", getAttrs: (el) => attrsDeParrafo(el as HTMLElement) },
      ],
      toDOM: (n) => {
        const attrs: Record<string, string> = {};
        const clases = clasesDeParrafo(n.attrs);
        if (clases) attrs.class = clases;
        if (n.attrs.sombreado) attrs["data-s"] = n.attrs.sombreado;
        return ["div", attrs, 0];
      },
    },
    salto: {
      group: "block",
      atom: true,
      selectable: false,
      parseDOM: [{ tag: "div.salto", priority: 60 }],
      toDOM: () => ["div", { class: "salto" }],
    },
    // La imagen ocupa su propio bloque: el texto no la rodea. Va antes que el párrafo (prioridad) y, si su src no
    // vale, la segunda regla la ignora entera para que no quede una línea vacía.
    imagen: {
      group: "block",
      atom: true,
      selectable: true,
      draggable: false,
      attrs: { src: {}, ancho: { default: "100" }, alineacion: { default: "centro" }, alt: { default: "" } },
      parseDOM: [
        { tag: "div.imagen", priority: 60, getAttrs: (el) => attrsDeImagen(el as HTMLElement) },
        { tag: "div.imagen", priority: 59, ignore: true },
      ],
      toDOM: (n) => [
        "div",
        { class: "imagen a-" + n.attrs.alineacion },
        ["img", { class: "w-" + n.attrs.ancho, src: n.attrs.src, alt: n.attrs.alt }],
      ],
    },
    // La tabla, con los papeles que busca prosemirror-tables (tableRole). La celda lleva colspan, rowspan y colwidth
    // porque TableMap los lee, pero siempre valen 1, 1 y null: ni se leen del HTML ni se escriben (sin celdas
    // combinadas). Al leer, td y th son celdas, y thead, tbody y tfoot no son nodos: sus filas entran en orden. Las filas
    // de distinto largo las completa fixTables (tableEditing).
    tabla: {
      group: "block",
      content: "fila+",
      tableRole: "table",
      isolating: true,
      parseDOM: [{ tag: "table" }],
      toDOM: () => ["table", ["tbody", 0]],
    },
    fila: {
      content: "celda+",
      tableRole: "row",
      parseDOM: [{ tag: "tr" }],
      toDOM: () => ["tr", 0],
    },
    celda: {
      content: "paragraph+",
      tableRole: "cell",
      isolating: true,
      attrs: { colspan: { default: 1 }, rowspan: { default: 1 }, colwidth: { default: null } },
      parseDOM: [{ tag: "td", getAttrs: () => ({}) }, { tag: "th", getAttrs: () => ({}) }],
      toDOM: () => ["td", 0],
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
    // El enlace va el primero: queda por fuera de las demás marcas y no parte un <ruby>. Escribir justo detrás de él
    // queda fuera (inclusive: false). Un href que no vale se descarta y el texto entra sin enlace.
    enlace: {
      attrs: { href: {} },
      inclusive: false,
      parseDOM: [
        {
          tag: "a[href]",
          getAttrs: (el) => {
            const href = (el as HTMLElement).getAttribute("href") || "";
            return enlaceValido(href) ? { href } : false;
          },
        },
      ],
      toDOM: (m) => ["a", { href: m.attrs.href }, 0],
    },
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

/**
 * Si detrás de este bloque hace falta un párrafo para seguir escribiendo: la imagen y la tabla. El documento acaba
 * siempre en un párrafo (`docDeHtml` al abrir y `pluginImagenes` tras cada cambio).
 */
export function pideParrafoDetras(n: NodoPM | null | undefined): boolean {
  return !!n && (n.type === esquema.nodes.imagen || n.type === esquema.nodes.tabla);
}
