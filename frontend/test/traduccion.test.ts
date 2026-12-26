// Lo que se manda a traducir: todo o los párrafos de la selección, sin lecturas, imágenes ni saltos de página.
import { NodeSelection } from "@tiptap/pm/state";
import { CellSelection } from "@tiptap/pm/tables";
import { beforeEach, describe, expect, it } from "vitest";
import { ctx } from "../src/contexto";
import { textosParaTraducir } from "../src/traduccion";
import { cursor, elegir, html, montar } from "./montar";

const SRC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";
const IMAGEN = `<div class="imagen a-centro"><img class="w-100" src="${SRC}" alt=""></div>`;
const TABLA =
  "<table><tbody><tr><td><div>一</div><div>二</div></td><td><div>三</div></td></tr>" +
  "<tr><td><div>四</div></td><td><div><br></div></td></tr></tbody></table>";

/** Las posiciones de los nodos de un tipo. */
function posiciones(tipo: string): number[] {
  const out: number[] = [];
  ctx.view.state.doc.descendants((n, pos) => {
    if (n.type.name === tipo) out.push(pos);
    return true;
  });
  return out;
}

describe("textosParaTraducir", () => {
  beforeEach(() =>
    montar(
      '<div class="e-titulo1">題名</div><div>今日は<ruby>良<rt>よ</rt></ruby>い<b>天気</b>です。<br>明日も。</div>' +
        `<div><br></div>${IMAGEN}<div class="salto"></div><div class="l-disco">項目</div>${TABLA}<div>終わり</div>`,
    ),
  );

  it("sin selección da el documento entero, en orden y también las celdas", () => {
    cursor(4);
    expect(textosParaTraducir()).toEqual(["題名", "今日は良い天気です。\n明日も。", "項目", "一", "二", "三", "四", "終わり"]);
  });

  it("con selección da enteros los párrafos que toca", () => {
    elegir(1, 4);
    expect(textosParaTraducir()).toEqual(["題名", "今日は良い天気です。\n明日も。"]);
  });

  it("con una selección de celdas da solo las elegidas", () => {
    const [primera, , tercera] = posiciones("celda");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(CellSelection.create(ctx.view.state.doc, primera, tercera)));
    expect(textosParaTraducir()).toEqual(["一", "二", "四"]);
  });

  it("no manda las lecturas", () => {
    expect(textosParaTraducir().join("")).not.toContain("よ");
  });

  it("se salta las imágenes, los saltos de página y los párrafos vacíos", () => {
    ctx.view.dispatch(ctx.view.state.tr.setSelection(NodeSelection.create(ctx.view.state.doc, posiciones("imagen")[0])));
    expect(textosParaTraducir()).toEqual([]);
    montar(`<div>　</div>${IMAGEN}<div class="salto"></div><div><br></div>`);
    expect(textosParaTraducir()).toEqual([]);
  });

  it("no cambia el documento", () => {
    const antes = html();
    textosParaTraducir();
    expect(html()).toBe(antes);
  });
});
