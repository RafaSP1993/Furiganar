// Los textos que enseña el propio editor (6j, RF-43; ADR-12): sus avisos y el rótulo del salto de página.
//
// La tabla de los tres idiomas está en Python (`furiganar/textos.py`): Python los manda en el idioma de la interfaz
// por el puente (`ponerTextos`, ADR-22) al cargar el editor y al cambiar de idioma. Aquí solo se guardan; los de
// abajo, en español, valen hasta entonces (y en las pruebas de Chrome, sin Python).
//
// Este módulo es lógica pura (sin el editor): lo prueba Vitest.

export const TEXTOS_POR_DEFECTO = {
  /** Pista sobre una palabra con furigana. */
  pistaLectura: "Doble clic o F2: cambiar la lectura",
  /** Ctrl+B, Ctrl+U… sin selección. */
  sinSeleccionFormato: "Selecciona primero el texto al que quieres dar formato",
  /** Ctrl+Espacio sin selección. */
  sinSeleccionQuitarFormato: "Selecciona primero el texto al que quieres quitar el formato",
  /** Ctrl+Intro en una celda. */
  saltoEnTabla: "No se puede poner un salto de página dentro de una tabla",
  /** El rótulo de la raya del salto de página (no sale en el PDF). */
  saltoDePagina: "改ページ · Salto de página",
};

export type ClaveTexto = keyof typeof TEXTOS_POR_DEFECTO;

const textos: Record<ClaveTexto, string> = { ...TEXTOS_POR_DEFECTO };

/** El texto de `clave` en el idioma que dio Python. */
export function texto(clave: ClaveTexto): string {
  return textos[clave];
}

/** La variable CSS con el rótulo del salto de página (`content: var(--texto-salto)` en editor.css). */
export function cadenaCss(valor: string): string {
  return '"' + valor.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, " ") + '"';
}

/**
 * Comando del puente (`ponerTextos`): los textos del editor en el idioma de la interfaz. Las claves que no conoce
 * se ignoran y las que faltan se quedan como estaban. No toca el documento ni el historial.
 */
export function ponerTextos(nuevos: Partial<Record<string, string>>, raiz: HTMLElement | null = null): void {
  for (const clave of Object.keys(TEXTOS_POR_DEFECTO) as ClaveTexto[]) {
    const valor = nuevos?.[clave];
    if (typeof valor === "string" && valor) textos[clave] = valor;
  }
  const elemento = raiz ?? (typeof document !== "undefined" ? document.documentElement : null);
  elemento?.style.setProperty("--texto-salto", cadenaCss(textos.saltoDePagina));
}
