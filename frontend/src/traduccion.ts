// Lo que el editor da para traducir: solo lee el documento. La traducción se hace en Python y sale en su panel.
import type { Node as NodoPM } from "@tiptap/pm/model";
import { ctx } from "./contexto";
import { esquema } from "./esquema";
import { parrafosDeSeleccion } from "./parrafo";

/** El texto de un párrafo, sin lecturas y con los <br> como saltos de línea. */
function textoDeParrafo(n: NodoPM): string {
  let texto = "";
  n.forEach((h) => {
    if (h.isText) texto += h.text;
    else if (h.type === esquema.nodes.br) texto += "\n";
  });
  return texto;
}

/**
 * Los párrafos que hay que traducir, enteros y en orden: los que toca la selección o, sin selección, todos, también los
 * de las celdas. Las imágenes, los saltos de página y los párrafos vacíos no entran.
 */
export function textosParaTraducir(): string[] {
  const { doc, selection } = ctx.view.state;
  const parrafos: NodoPM[] = [];
  if (selection.empty) {
    doc.descendants((n) => {
      if (n.type === esquema.nodes.paragraph) parrafos.push(n);
      return !n.isTextblock;
    });
  } else {
    parrafos.push(...parrafosDeSeleccion().map(({ n }) => n));
  }
  return parrafos.map(textoDeParrafo).filter((texto) => texto.trim());
}
