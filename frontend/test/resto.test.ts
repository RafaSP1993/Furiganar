// El resto del editor (6i.4, T10): buscar y reemplazar (RF-29), tipo de carácter (RF-25), símbolos (RF-31) y el
// panel de navegación (RF-37). Cada herramienta, un paso de deshacer (RF-04); las palabras con furigana, enteras.
import { redo, undo } from "@tiptap/pm/history";
import { beforeEach, describe, expect, it } from "vitest";
import { ctx } from "../src/contexto";
import { buscar, coincidenciasEnTexto, reemplazar, reemplazarTodo } from "../src/busqueda";
import { aplicarConversion, esquema, insertarSimbolo, irATitulo, textosParaConvertir } from "../src/herramientas";
import { letraDePos } from "../src/posiciones";
import { cursor, elegir, html, montar, sel } from "./montar";

const deshacer = () => undo(ctx.view.state, ctx.view.dispatch);
const rehacer = () => redo(ctx.view.state, ctx.view.dispatch);
const letras = () => [letraDePos(ctx.view.state.doc, sel().from), letraDePos(ctx.view.state.doc, sel().to)];

const TABLAS = { ancho: { "ｶ": "カ", "ﾞ": "゙", "Ａ": "A" }, kana: { "か": "カ", "が": "ガ" } };

describe("coincidenciasEnTexto", () => {
  it("exacta: todas las apariciones, sin solaparse", () => {
    expect(coincidenciasEnTexto("ああああ", "ああ")).toEqual([{ a: 0, b: 2 }, { a: 2, b: 4 }]);
    expect(coincidenciasEnTexto("今日", "")).toEqual([]);
  });

  it("ignorando hiragana/katakana y el ancho, sin cortar una letra ni dejar fuera su marca de sonoro", () => {
    expect(coincidenciasEnTexto("かカ", "カ", { kana: true }, TABLAS)).toEqual([{ a: 0, b: 1 }, { a: 1, b: 2 }]);
    // ｶﾞ son dos letras que dan カ + ゙: buscando カ no se encuentra su principio.
    expect(coincidenciasEnTexto("ｶﾞｶ", "カ", { ancho: true }, TABLAS)).toEqual([{ a: 2, b: 3 }]);
    expect(coincidenciasEnTexto("ＡA", "A", { ancho: true }, TABLAS)).toEqual([{ a: 0, b: 1 }, { a: 1, b: 2 }]);
    expect(coincidenciasEnTexto("かカ", "カ")).toEqual([{ a: 1, b: 2 }]);
  });
});

describe("buscar y reemplazar", () => {
  beforeEach(() => montar("<div>今日は<ruby>今日<rt>きょう</rt></ruby>です。</div><div>今日も</div>"));

  it("buscar selecciona la siguiente; una coincidencia dentro de una palabra con furigana la coge entera", () => {
    cursor(0);
    expect(buscar("今日", false)).toEqual({ total: 3, indice: 1 });
    expect(letras()).toEqual([0, 2]);
    expect(buscar("日", false)).toEqual({ total: 3, indice: 2 });
    expect(letras()).toEqual([3, 5]); // 今日 con furigana, entero
    expect(buscar("今日", false).indice).toBe(3);
    expect(buscar("今日", false).indice).toBe(1); // al final, vuelve al principio
    expect(buscar("今日", true).indice).toBe(3);
    expect(buscar("無い", false)).toEqual({ total: 0, indice: 0 });
  });

  it("Reemplazar quita la lectura de la palabra que toca, es un paso de deshacer y pasa a la siguiente", () => {
    const antes = html();
    cursor(3);
    buscar("日", false);
    expect(reemplazar("日", "曜", null)).toEqual({ total: 2, indice: 2 });
    expect(html()).toBe("<div>今日は今曜です。</div><div>今日も</div>");
    deshacer();
    expect(html()).toBe(antes);
    rehacer();
    expect(html()).toBe("<div>今日は今曜です。</div><div>今日も</div>");
  });

  it("Reemplazar sin la coincidencia seleccionada solo busca", () => {
    cursor(0);
    const antes = html();
    expect(reemplazar("今日", "明日", null).indice).toBe(1);
    expect(html()).toBe(antes);
  });

  it("Reemplazar todo: todas en un paso de deshacer, con el formato de lo que había", () => {
    montar("<div><b>今日</b>は<ruby>今日<rt>きょう</rt></ruby></div><div>今日</div>");
    cursor(1);
    expect(reemplazarTodo("今日", "明日", null)).toBe(3);
    expect(html()).toBe("<div><b>明日</b>は明日</div><div>明日</div>");
    deshacer();
    expect(html()).toBe("<div><b>今日</b>は<ruby>今日<rt>きょう</rt></ruby></div><div>今日</div>");
    expect(reemplazarTodo("無い", "x", null)).toBe(0);
  });

  it("una coincidencia que cruza párrafos no los une (como antes)", () => {
    montar("<div>あい</div><div>うえ</div>");
    expect(reemplazarTodo("いう", "X", null)).toBe(1);
    expect(html()).toBe("<div>あX</div><div>え</div>");
  });
});

describe("tipo de carácter", () => {
  beforeEach(() => montar("<div><b>かな</b>と<ruby>漢字<rt>かんじ</rt></ruby>ｶﾞ</div>"));

  it("da los trozos fuera de las palabras con furigana y cuántas había", () => {
    elegir(0, 7);
    expect(textosParaConvertir()).toEqual({ textos: ["かな", "と", "ｶﾞ"], rubies: 1 });
  });

  it("aplica en un paso de deshacer, conserva el formato y devuelve la selección con el largo nuevo", () => {
    elegir(0, 7);
    textosParaConvertir();
    expect(aplicarConversion(["カナ", "ト", "ガ"])).toBe("ok");
    expect(html()).toBe("<div><b>カナ</b>ト<ruby>漢字<rt>かんじ</rt></ruby>ガ</div>");
    expect(letras()).toEqual([0, 6]);
    deshacer();
    expect(html()).toBe("<div><b>かな</b>と<ruby>漢字<rt>かんじ</rt></ruby>ｶﾞ</div>");
  });

  it("sin cambios o con el documento cambiado entre los dos pasos", () => {
    elegir(0, 2);
    textosParaConvertir();
    expect(aplicarConversion(["かな"])).toBe("sin-cambio");
    expect(aplicarConversion(["カナ"])).toBe("cambiado"); // ya no hay nada pendiente
    ctx.cambios++;
    elegir(0, 2);
    textosParaConvertir();
    ctx.cambios++;
    expect(aplicarConversion(["カナ"])).toBe("cambiado");
  });
});

describe("símbolos", () => {
  beforeEach(() => montar("<div>今日は<ruby>天気<rt>てんき</rt></ruby></div>"));

  it("una pareja sin selección se escribe entera con el cursor en medio", () => {
    cursor(3);
    expect(insertarSimbolo("「", "」")).toBe("ok");
    expect(html()).toBe("<div>今日は「」<ruby>天気<rt>てんき</rt></ruby></div>");
    expect(letras()).toEqual([4, 4]);
  });

  it("con selección, la envuelve con la palabra con furigana entera, en un paso de deshacer", () => {
    elegir(2, 4);
    expect(insertarSimbolo("『", "』")).toBe("ok");
    expect(html()).toBe("<div>今日『は<ruby>天気<rt>てんき</rt></ruby>』</div>");
    expect(letras()).toEqual([3, 6]);
    deshacer();
    expect(html()).toBe("<div>今日は<ruby>天気<rt>てんき</rt></ruby></div>");
  });
});

describe("panel de navegación", () => {
  beforeEach(() =>
    montar('<div class="e-titulo1">第一章　<ruby>始<rt>はじ</rt></ruby>まり</div><div>本文</div><div class="salto"></div>' +
      '<div class="e-titulo2">  節<br>一 </div><div class="e-titulo1"></div>'),
  );

  it("da los títulos con su nivel, su texto en una línea y su línea", () => {
    expect(esquema()).toEqual([
      { nivel: 1, texto: "第一章　始まり", linea: 0 },
      { nivel: 2, texto: "節 一", linea: 3 },
    ]);
  });

  it("irATitulo lleva el cursor al principio del título; si la línea cambió, lo busca por su texto", () => {
    expect(irATitulo(3, "節 一")).toBe(true);
    expect(letras()).toEqual([9, 9]);
    expect(irATitulo(0, "節 一")).toBe(true);
    expect(letras()).toEqual([9, 9]);
    expect(irATitulo(0, "no está")).toBe(false);
  });
});
