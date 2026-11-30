// Copiar y pegar (6i.4, T8; RF-05). Pegar: el HTML del portapapeles pasa por el parser del esquema (lo que no puede
// poner la barra se queda solo con su texto), en lugar del htmlLimpio() del editor viejo. Copiar: el texto plano sin
// lecturas y el HTML con el <ruby> entero, el mismo marcado que se guarda.
import { Fragment, type Node as NodoPM, type Slice } from "@tiptap/pm/model";
import { Plugin, TextSelection } from "@tiptap/pm/state";
import type { EditorView } from "@tiptap/pm/view";
import { aplicar } from "./contexto";
import { esquema } from "./esquema";
import { ampliarARubies } from "./ruby";
import { htmlDeFragmento, sliceDeHtml } from "./serializar";

/** El texto plano de un fragmento: una línea por párrafo (y por <br>), sin lecturas; el salto de página no es texto. */
export function textoPlanoDe(fragmento: Fragment): string {
  const lineas: string[] = [];
  const linea = (bloque: NodoPM) => {
    let s = "";
    bloque.forEach((n) => (s += n.isText ? n.text : n.type === esquema.nodes.br ? "\n" : ""));
    return s;
  };
  let suelto = "";
  fragmento.forEach((n) => {
    if (n.isTextblock) lineas.push(linea(n));
    else if (n.isInline) suelto += n.isText ? n.text : n.type === esquema.nodes.br ? "\n" : "";
  });
  return suelto + lineas.join("\n");
}

/** El contenido de [from, to) para el portapapeles: dentro de un solo párrafo, sin el párrafo (como antes). */
export function contenidoDe(doc: NodoPM, from: number, to: number): Fragment {
  const trozo = doc.slice(from, to);
  return trozo.openStart > 0 && trozo.content.childCount === 1 && trozo.content.firstChild!.isTextblock
    ? trozo.content.firstChild!.content
    : trozo.content;
}

/** Windows envuelve lo copiado: <html><body><!--StartFragment-->…<!--EndFragment-->. */
export function fragmentoDeWindows(html: string): string {
  const ini = html.indexOf("<!--StartFragment-->"), fin = html.indexOf("<!--EndFragment-->");
  return ini !== -1 && fin > ini ? html.slice(ini + "<!--StartFragment-->".length, fin) : html;
}

function copiar(view: EditorView, e: ClipboardEvent, cortar: boolean): boolean {
  const s = view.state.selection;
  if (s.empty || !e.clipboardData) return false;
  const r = ampliarARubies(view.state.doc, s.from, s.to);
  const contenido = contenidoDe(view.state.doc, r.from, r.to);
  e.preventDefault();
  e.clipboardData.setData("text/html", htmlDeFragmento(contenido));
  e.clipboardData.setData("text/plain", textoPlanoDe(contenido));
  if (cortar) aplicar(view.state.tr.deleteRange(r.from, r.to).scrollIntoView());
  return true;
}

/** Pega un HTML en la selección (ampliada a las palabras con furigana), en un paso de deshacer. */
export function pegarHtml(view: EditorView, html: string): void {
  const s = view.state.selection;
  const r = ampliarARubies(view.state.doc, s.from, s.to);
  // Cada palabra con furigana pegada lleva un id nuevo (lo da el parser): no se funde con una igual de al lado.
  const trozo: Slice = sliceDeHtml(html);
  const $fin = view.state.doc.resolve(r.to);
  const estiloFinal = $fin.parent.type === esquema.nodes.paragraph ? $fin.parent.attrs.estilo : null;
  const tr = view.state.tr.replaceRange(r.from, r.to, trozo);
  const fin = tr.mapping.map(r.to, 1);
  // Como en Word: con varios párrafos, el último pegado se une a la cola del párrafo de destino y se queda con su
  // estilo (ProseMirror le dejaría el del HTML pegado).
  const varios = trozo.content.childCount > 1 && !!trozo.content.firstChild?.isTextblock;
  const $nuevo = tr.doc.resolve(fin);
  if (varios && estiloFinal !== null && $nuevo.parent.type === esquema.nodes.paragraph && $nuevo.parent.attrs.estilo !== estiloFinal) {
    tr.setNodeMarkup($nuevo.before(), undefined, { ...$nuevo.parent.attrs, estilo: estiloFinal });
  }
  tr.setSelection(TextSelection.create(tr.doc, fin)).scrollIntoView();
  aplicar(tr);
}

export const pluginPegado = new Plugin({
  props: {
    handlePaste(view, e) {
      if (view.composing) return true;
      const html = fragmentoDeWindows(e.clipboardData?.getData("text/html") || "");
      if (!html.trim()) return false; // texto plano: lo pega ProseMirror (una línea por párrafo)
      e.preventDefault();
      pegarHtml(view, html);
      return true;
    },
    clipboardTextSerializer: (trozo) => textoPlanoDe(trozo.content),
    handleDOMEvents: {
      copy: (view, e) => copiar(view, e as ClipboardEvent, false),
      cut: (view, e) => copiar(view, e as ClipboardEvent, true),
    },
  },
});
