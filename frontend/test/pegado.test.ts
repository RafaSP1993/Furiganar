// Copiar y pegar (6i.4, T8; RF-05, criterios 1 a 4).
import { beforeEach, describe, expect, it } from "vitest";
import { undo } from "@tiptap/pm/history";
import { ctx } from "../src/contexto";
import { contenidoDe, fragmentoDeWindows, pegarHtml, textoPlanoDe } from "../src/pegado";
import { cursor, elegir, html, montar, sel } from "./montar";
import { letraDePos } from "../src/posiciones";

beforeEach(() => {
  montar("<div>私は<ruby>今日<rt>きょう</rt></ruby></div><div class=\"salto\"></div><div>一<br>二</div><div><br></div><div>後</div>");
});

describe("copiar (criterio 1)", () => {
  it("el texto plano no lleva lecturas: una línea por párrafo y por <br>, y el salto no añade línea", () => {
    expect(textoPlanoDe(ctx.view.state.doc.content)).toBe("私は今日\n一\n二\n\n後");
  });

  it("el HTML lleva el <ruby> entero; dentro de un párrafo, sin el <div>", () => {
    const d = ctx.view.state.doc;
    elegir(2, 4);
    expect(contenidoDe(d, sel().from, sel().to).toString()).toContain("今日");
    elegir(0, 5);
    const c = contenidoDe(d, sel().from, sel().to);
    expect(c.childCount).toBeGreaterThan(1);
  });
});

describe("pegar (criterios 2 a 4)", () => {
  beforeEach(() => montar("<div>前後</div>"));

  it("se conserva lo que puede poner la barra y el furigana; lo demás se queda en texto", () => {
    cursor(1);
    pegarHtml(
      ctx.view,
      '<b>太</b><u>下</u><s>消</s><em class="bouten">点</em><mark data-r="r1">黄</mark><span data-c="c1">色</span>' +
        '<span style="font-size: 14pt; color: red; background: blue">大</span><i>斜</i><a href="x">リンク</a><img src="x">' +
        '<ruby>漢<rt>かん</rt></ruby><span class="tcy">12</span><span class="tcy">12345</span>',
    );
    expect(html()).toBe(
      '<div>前<b>太</b><u>下</u><s>消</s><em class="bouten">点</em><mark data-r="r1">黄</mark><span data-c="c1">色</span>' +
        '<span style="font-size: 14pt;">大</span>斜リンク<ruby>漢<rt>かん</rt></ruby><span class="tcy">12</span>12345後</div>',
    );
  });

  it("el HTML de Windows: solo el fragmento, y sin líneas en blanco de más", () => {
    const w = "<html><body>\r\n<!--StartFragment--><div>一</div>\r\n<div>二</div><!--EndFragment-->\r\n</body></html>";
    expect(fragmentoDeWindows(w)).toBe("<div>一</div>\r\n<div>二</div>");
    cursor(1);
    pegarHtml(ctx.view, fragmentoDeWindows(w));
    expect(html()).toBe("<div>前一</div><div>二後</div>");
  });

  it("como en Word: el primer párrafo se une al de dentro, el último a su final; un paso de deshacer", () => {
    montar('<div class="e-cita">引用の文</div><div>後</div>');
    cursor(2);
    pegarHtml(ctx.view, '<div>一</div><div class="e-titulo2">二</div><div>三</div>');
    expect(html()).toBe(
      '<div class="e-cita">引用一</div><div class="e-titulo2">二</div><div class="e-cita">三の文</div><div>後</div>',
    );
    expect(letraDePos(ctx.view.state.doc, sel().head)).toBe(5);
    undo(ctx.view.state, ctx.view.dispatch);
    expect(html()).toBe('<div class="e-cita">引用の文</div><div>後</div>');
  });

  it("una palabra pegada junto a otra igual no se funde con ella (id nuevo)", () => {
    montar("<div><ruby>今日<rt>きょう</rt></ruby></div>");
    cursor(2);
    pegarHtml(ctx.view, "<ruby>今日<rt>きょう</rt></ruby>");
    expect(html()).toBe("<div><ruby>今日<rt>きょう</rt></ruby><ruby>今日<rt>きょう</rt></ruby></div>");
  });
});
