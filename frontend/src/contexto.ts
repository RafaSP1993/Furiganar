// Lo que comparten los módulos del editor: la vista de ProseMirror, el puente y el contador de cambios.
import { closeHistory } from "@tiptap/pm/history";
import type { ResolvedPos } from "@tiptap/pm/model";
import type { EditorState, Transaction } from "@tiptap/pm/state";
import type { EditorView } from "@tiptap/pm/view";
import type { Puente } from "./puente";

export const ctx = {
  view: null as unknown as EditorView,
  puente: null as unknown as Puente,
  /** El número del último aviso «mod» (las pruebas lo leen). */
  cambios: 0,
  /** Tras una herramienta, la transacción siguiente que cambie el documento empieza otro paso de deshacer. */
  cerrarSiguiente: false,
};

/** true mientras el IME compone: las funciones que escriben no hacen nada (RF-02). */
export function componiendo(): boolean {
  return ctx.view.composing;
}

/** Si la posición está dentro de una celda de tabla. */
export function enCelda($pos: ResolvedPos): boolean {
  for (let d = $pos.depth; d > 0; d--) if ($pos.node(d).type.spec.tableRole === "cell") return true;
  return false;
}

/** Si el cursor o la selección (un extremo o una selección de celdas) están en una tabla. */
export function enTabla(estado: EditorState = ctx.view.state): boolean {
  return enCelda(estado.selection.$from) || enCelda(estado.selection.$to);
}

/** Avisa a Python de que el documento ha cambiado (aviso «mod»). */
export function avisarCambio(): void {
  ctx.puente.avisar("mod", ++ctx.cambios);
}

/** Las clases de #editor que no son de ProseMirror (vertical, sin-furigana…): van por la prop attributes. */
const clases = new Set<string>();
export function atributosEditor(): Record<string, string> {
  return { spellcheck: "false", lang: "ja", class: [...clases].join(" ") };
}
export function ponerClase(nombre: string, activa: boolean): void {
  if (activa === clases.has(nombre)) return;
  if (activa) clases.add(nombre);
  else clases.delete(nombre);
  ctx.view.setProps({ attributes: atributosEditor() });
}

let pedidos = 0;
/** Avisos a Python fuera del flujo de cambios («f2», «sel», «pag», «marcas», «enlace», «abrir», «imagen» y «propImagen»). */
export function pedir(tipo: "f2" | "sel" | "pag" | "marcas" | "enlace" | "abrir" | "imagen" | "propImagen"): void {
  ctx.puente.avisar(tipo, ++pedidos);
}

/**
 * Despacha la transacción de una herramienta como un solo paso de deshacer (RF-04): ni se junta con lo que se
 * escribió antes ni con lo que se escriba después. Devuelve si cambió el documento.
 */
export function aplicar(tr: Transaction): boolean {
  if (!tr.docChanged) return false;
  ctx.view.dispatch(closeHistory(tr).setMeta("herramienta", true));
  ctx.cerrarSiguiente = true;
  return true;
}
