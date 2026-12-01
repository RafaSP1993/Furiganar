// Una vista de ProseMirror para los tests (jsdom), con el puente falso y los plugins del editor.
import { history } from "@tiptap/pm/history";
import { EditorState, TextSelection } from "@tiptap/pm/state";
import { EditorView } from "@tiptap/pm/view";
import { ctx } from "../src/contexto";
import { pluginPalabra } from "../src/furigana";
import { posDeLetra, rangoDeLetras } from "../src/posiciones";
import { Puente } from "../src/puente";
import { pluginRt } from "../src/ruby";
import { docDeHtml, htmlDe } from "../src/serializar";

export function montar(html: string): Puente {
  if (ctx.view) ctx.view.destroy();
  const estado = EditorState.create({ doc: docDeHtml(html), plugins: [history(), pluginPalabra, pluginRt] });
  ctx.puente = new Puente(false, () => {});
  const dom = document.createElement("div");
  document.body.appendChild(dom);
  ctx.view = new EditorView(dom, {
    state: estado,
    dispatchTransaction(tr) {
      ctx.view.updateState(ctx.view.state.apply(tr));
    },
  });
  return ctx.puente;
}
export const html = () => htmlDe(ctx.view.state.doc);
export function elegir(a: number, b: number): void {
  const r = rangoDeLetras(ctx.view.state.doc, a, b)!;
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(ctx.view.state.doc, r.from, r.to)));
}
export function cursor(n: number): void {
  const p = posDeLetra(ctx.view.state.doc, n);
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(ctx.view.state.doc, p)));
}
/** Pone la selección en posiciones de ProseMirror (sin pasar por las letras). */
export function seleccionPM(anchor: number, head = anchor): void {
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(ctx.view.state.doc, anchor, head)));
}
export const sel = () => ctx.view.state.selection;
export function tecla(key: string, opciones: KeyboardEventInit = {}): boolean {
  const e = new KeyboardEvent("keydown", { key, ...opciones });
  return !!ctx.view.someProp("handleKeyDown", (f) => f(ctx.view, e));
}
