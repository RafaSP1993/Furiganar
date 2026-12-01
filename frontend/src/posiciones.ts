// Coordenadas por «letras» ↔ posiciones de ProseMirror. Una letra es un carácter de texto del documento (las
// lecturas no están en él; el salto de página y el <br> no son letras): el mismo recuento que usaban el editor
// viejo (letras, indiceLetra, rangoLetras), la búsqueda, el análisis gramatical de Python y las pruebas.
import type { Node as NodoPM } from "@tiptap/pm/model";

interface Tramo {
  pos: number; // posición de ProseMirror de la primera letra del nodo de texto
  letra: number; // índice de esa letra
  largo: number;
}

const cache = new WeakMap<NodoPM, Tramo[]>();

function tramos(doc: NodoPM): Tramo[] {
  let t = cache.get(doc);
  if (t) return t;
  t = [];
  let letra = 0;
  doc.descendants((n, pos) => {
    if (n.isText) {
      t!.push({ pos, letra, largo: n.text!.length });
      letra += n.text!.length;
    }
    return true;
  });
  cache.set(doc, t);
  return t;
}

/** Cuántas letras tiene el documento. */
export function totalLetras(doc: NodoPM): number {
  const t = tramos(doc);
  return t.length ? t[t.length - 1].letra + t[t.length - 1].largo : 0;
}

/** Cuántas letras hay antes de la posición. */
export function letraDePos(doc: NodoPM, pos: number): number {
  const t = tramos(doc);
  let lo = 0, hi = t.length - 1, k = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (t[m].pos <= pos) { k = m; lo = m + 1; } else hi = m - 1;
  }
  if (k < 0) return 0;
  return t[k].letra + Math.min(pos - t[k].pos, t[k].largo);
}

/**
 * La posición delante de la letra i (con i = total, detrás de la última). `alFinal`: si la letra i empieza un
 * párrafo, la posición al final del anterior en lugar del principio de este (para el final de un rango).
 */
export function posDeLetra(doc: NodoPM, i: number, alFinal = false): number {
  const t = tramos(doc);
  if (!t.length) return 1;
  // El primer nodo de texto que acaba después de la letra i (búsqueda binaria: RNF-02 con documentos largos).
  let lo = 0, hi = t.length - 1, k = t.length;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (i < t[m].letra + t[m].largo) { k = m; hi = m - 1; } else lo = m + 1;
  }
  if (k === t.length) {
    const u = t[t.length - 1];
    return u.pos + u.largo;
  }
  const r = t[k];
  if (alFinal && i === r.letra && k > 0) return t[k - 1].pos + t[k - 1].largo;
  return r.pos + Math.max(0, i - r.letra);
}

/** Los nodos de texto del documento con su posición y su primera letra (para recorrerlos de una vez). */
export function textosDelDoc(doc: NodoPM): ReadonlyArray<{ pos: number; letra: number; largo: number }> {
  return tramos(doc);
}

/** Las posiciones [from, to) de las letras [a, b), o null si el tramo no vale. */
export function rangoDeLetras(doc: NodoPM, a: number, b: number): { from: number; to: number } | null {
  if (a < 0 || b > totalLetras(doc) || b <= a) return null;
  return { from: posDeLetra(doc, a), to: posDeLetra(doc, b, true) };
}
