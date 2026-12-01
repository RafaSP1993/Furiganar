// El <rt> de cada palabra con furigana (ADR-23): una Decoration.widget al final del tramo con la marca ruby.
// No está en el documento ni en el historial y no se selecciona. Lleva las mismas marcas que la última letra,
// así ProseMirror lo dibuja dentro del mismo <ruby> (y del mismo formato) que la palabra.
import type { Node as NodoPM } from "@tiptap/pm/model";
import { Plugin, PluginKey } from "@tiptap/pm/state";
import { AddMarkStep, RemoveMarkStep, type Mapping } from "@tiptap/pm/transform";
import { Decoration, DecorationSet } from "@tiptap/pm/view";
import { ctx } from "./contexto";
import { esquema } from "./esquema";

const componiendoAhora = () => !!ctx.view?.composing;

export const claveRt = new PluginKey<DecorationSet>("rt");

function crearRt(lectura: string): HTMLElement {
  const rt = document.createElement("rt");
  rt.textContent = lectura;
  rt.contentEditable = "false";
  return rt;
}

/** Los <rt> de un párrafo que empieza en `pos`. */
export function rtsDeBloque(bloque: NodoPM, pos: number): Decoration[] {
  const out: Decoration[] = [];
  let actual: ReturnType<typeof rubyDe> = null;
  let fin = 0;
  let ultimo: NodoPM | null = null;
  const cerrar = () => {
    if (actual && ultimo) {
      const lectura = actual.attrs.lectura as string;
      out.push(
        Decoration.widget(fin, () => crearRt(lectura), {
          side: -1,
          marks: ultimo.marks,
          key: "rt:" + actual.attrs.id + ":" + lectura,
          ignoreSelection: true,
        }),
      );
    }
    actual = null;
  };
  bloque.forEach((n, offset) => {
    const r = rubyDe(n);
    if (!r || !actual || !r.eq(actual)) cerrar();
    if (r) {
      actual = r;
      ultimo = n;
      fin = pos + 1 + offset + n.nodeSize;
    }
  });
  cerrar();
  return out;
}

function rubyDe(n: NodoPM) {
  return n.marks.find((m) => m.type === esquema.marks.ruby) || null;
}

function todos(doc: NodoPM): DecorationSet {
  const decos: Decoration[] = [];
  doc.descendants((n, pos) => {
    if (n.isTextblock) {
      decos.push(...rtsDeBloque(n, pos));
      return false;
    }
    return true;
  });
  return DecorationSet.create(doc, decos);
}

export const pluginRt = new Plugin<DecorationSet>({
  key: claveRt,
  state: {
    init: (_, estado) => todos(estado.doc),
    apply(tr, set) {
      if (!tr.docChanged) return set;
      set = set.map(tr.mapping, tr.doc);
      // Mientras el IME compone no se redibuja ningún <rt> (el texto que se compone nunca lleva furigana): así no
      // cambia nada junto a la composición. La transacción que la cierra ya rehace los párrafos tocados.
      if (componiendoAhora()) return set;
      // Solo se rehacen los párrafos que ha tocado la transacción (RNF-02: no se recorre el documento entero).
      // Los pasos de marca (quitar o poner furigana, RF-12) no mueven posiciones y su mapa está vacío: el tramo
      // que hay que rehacer es el suyo, o el <rt> viejo se quedaría dibujado sobre el texto (y deja un hueco).
      const tam = tr.doc.content.size;
      const rehacer = (desde: number, hasta: number, resto: Mapping) => {
        const ini = Math.max(0, resto.map(desde, -1) - 1);
        const fin = Math.min(tam, Math.max(resto.map(hasta, 1) + 1, ini));
        tr.doc.nodesBetween(ini, fin, (n, pos) => {
          if (!n.isTextblock) return true;
          set = set.remove(set.find(pos, pos + n.nodeSize)).add(tr.doc, rtsDeBloque(n, pos));
          return false;
        });
      };
      tr.steps.forEach((step, k) => {
        const resto = tr.mapping.slice(k + 1);
        if (step instanceof AddMarkStep || step instanceof RemoveMarkStep) rehacer(step.from, step.to, resto);
        else step.getMap().forEach((_a, _b, desde, hasta) => rehacer(desde, hasta, resto));
      });
      return set;
    },
  },
  props: {
    decorations: (estado) => claveRt.getState(estado),
  },
});

/** El tramo [ini, fin) de la palabra con furigana que contiene la letra de después de `pos` y la de antes, o null. */
export function palabraEn(doc: NodoPM, pos: number): { ini: number; fin: number } | null {
  const $p = doc.resolve(pos);
  const antes = $p.nodeBefore ? rubyDe($p.nodeBefore) : null;
  const despues = $p.nodeAfter ? rubyDe($p.nodeAfter) : null;
  if (!antes || !despues || !antes.eq(despues)) return null;
  return tramoDeRuby(doc, pos);
}

/** El tramo entero con la misma marca ruby que la letra de antes o de después de `pos`. */
export function tramoDeRuby(doc: NodoPM, pos: number): { ini: number; fin: number } | null {
  const $p = doc.resolve(pos);
  const padre = $p.parent;
  const marca = ($p.nodeAfter && rubyDe($p.nodeAfter)) || ($p.nodeBefore && rubyDe($p.nodeBefore));
  if (!marca) return null;
  const inicio = $p.start();
  let ini = -1, fin = -1;
  let res: { ini: number; fin: number } | null = null;
  padre.forEach((n, offset) => {
    if (res) return;
    const a = inicio + offset;
    if (rubyDe(n)?.eq(marca)) {
      if (ini < 0) ini = a;
      fin = a + n.nodeSize;
    } else if (ini >= 0) {
      if (pos >= ini && pos <= fin) res = { ini, fin };
      ini = -1;
    }
  });
  if (!res && ini >= 0 && pos >= ini && pos <= fin) res = { ini, fin };
  return res;
}

/** El rango ampliado para que ninguna palabra con furigana quede partida (RF-03, criterio 5). */
export function ampliarARubies(doc: NodoPM, from: number, to: number): { from: number; to: number } {
  const a = palabraEn(doc, from);
  const b = to === from ? a : palabraEn(doc, to);
  return { from: a ? a.ini : from, to: b ? b.fin : to };
}

/** La marca ruby de un nodo (o null). */
export { rubyDe };
