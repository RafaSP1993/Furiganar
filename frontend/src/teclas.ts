// Las teclas del editor (6i.4, T4). Los atajos de formato se miran por la tecla física (e.code), como en el editor
// viejo, para que valgan con cualquier distribución; mientras el IME compone, ninguna tecla propia actúa.
import { baseKeymap, chainCommands } from "@tiptap/pm/commands";
import { redo, undo } from "@tiptap/pm/history";
import { keymap } from "@tiptap/pm/keymap";
import { Plugin } from "@tiptap/pm/state";
import type { EditorView } from "@tiptap/pm/view";
import { pedir } from "./contexto";
import { esquema } from "./esquema";
import { formatear, quitarFormato, type TipoFormato } from "./formato";
import { alinear, introConFormato, introEnListaVacia, retrocesoEnLista } from "./parrafo";
import { insertarSalto } from "./salto";
import { texto } from "./textos";

const avisoTemporal = (texto: string) =>
  (window as unknown as { avisoTemporal: (t: string) => void }).avisoTemporal(texto);

const TECLAS_FORMATO: Record<string, TipoFormato> = { KeyB: "negrita", KeyU: "subrayado" };
const TECLAS_FORMATO_MAYUS: Record<string, TipoFormato> = { KeyP: "bouten", KeyX: "tachado" };
const TECLAS_ALINEACION: Record<string, string> = { KeyL: "izquierda", KeyE: "centro", KeyR: "derecha", KeyJ: "justificado" };

function atajo(view: EditorView, e: KeyboardEvent): boolean {
  if (view.composing || e.isComposing || !e.ctrlKey || e.altKey || e.metaKey) return false;
  if (e.code === "KeyI" && !e.shiftKey) return true; // sin cursiva: la barra no la ofrece
  if (e.key === "Enter" && !e.shiftKey) {
    if (insertarSalto() === "en-tabla") avisoTemporal(texto("saltoEnTabla")); // un salto no va en una tabla
    return true;
  }
  if (e.code === "Digit8" && e.shiftKey) {
    pedir("marcas"); // Ctrl+Mayús+8: lo decide Python, que recuerda si se ven
    return true;
  }
  if (e.code === "KeyK" && !e.shiftKey) {
    pedir("enlace"); // Ctrl+K: Python abre el diálogo de enlace
    return true;
  }
  if (!e.shiftKey && TECLAS_ALINEACION[e.code]) {
    alinear(TECLAS_ALINEACION[e.code]);
    return true;
  }
  if (e.code === "Space" && !e.shiftKey) {
    if (quitarFormato() === "sin-seleccion") avisoTemporal(texto("sinSeleccionQuitarFormato"));
    return true;
  }
  const tipo = (e.shiftKey ? TECLAS_FORMATO_MAYUS : TECLAS_FORMATO)[e.code];
  if (!tipo) return false;
  if (formatear(tipo, null) === "sin-seleccion") avisoTemporal(texto("sinSeleccionFormato"));
  return true;
}

/** Mayús+Intro: salto de línea dentro del párrafo (<br>), como hacía Chromium. */
const saltoDeLinea = chainCommands((estado, dispatch) => {
  if (dispatch) dispatch(estado.tr.replaceSelectionWith(esquema.nodes.br.create()).scrollIntoView());
  return true;
});

export const pluginsTeclas = [
  new Plugin({ props: { handleKeyDown: atajo } }),
  keymap({ "Mod-z": undo, "Mod-y": redo, "Shift-Mod-z": redo, "Shift-Enter": saltoDeLinea }),
  // Intro: en un elemento de lista vacío sale de la lista; al final de un párrafo, el nuevo es Normal y conserva el
  // formato directo del párrafo (introConFormato); al partir uno por la mitad (splitBlock), las dos mitades conservan el
  // estilo y el formato. Retroceso al principio de un elemento de lista le quita la viñeta o el número. Como en Word.
  keymap({ Enter: chainCommands(introEnListaVacia, introConFormato), Backspace: retrocesoEnLista }),
  keymap(baseKeymap),
];
