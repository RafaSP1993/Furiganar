// Decoraciones (6i.4, T7): los datos para el análisis, el paso de letras a posiciones y que nada entra en el
// documento. CSS.highlights no existe en jsdom: aquí se prueba lo que no pinta.
import { beforeEach, describe, expect, it } from "vitest";
import { ctx } from "../src/contexto";
import * as an from "../src/analisis";
import { formatear } from "../src/formato";
import { elegir, html, montar } from "./montar";

beforeEach(() => montar("<div>今日は<ruby>良<rt>よ</rt></ruby>い</div><div>天気<br>です。</div><div class=\"salto\"></div><div>終</div>"));

describe("datosAnalisis", () => {
  it("da el texto sin lecturas y dónde empieza cada línea (párrafo o <br>)", () => {
    const d = an.datosAnalisis();
    expect(d.texto).toBe("今日は良い天気です。終");
    expect(d.cortes).toEqual([5, 7, 10]);
    expect(d.version).toBe(ctx.cambios);
  });
});

describe("pintarAnalisis", () => {
  it("si el texto cambió desde datosAnalisis, no pinta y dice false", () => {
    const d = an.datosAnalisis();
    expect(an.pintarAnalisis(d.version + 1, [[0, 2, "sustantivo"]])).toBe(false);
    expect(an.pintarAnalisis(d.version, [[0, 2, "sustantivo"]])).toBe(true);
  });

  it("no cambia el documento ni el historial", () => {
    const antes = html();
    const d = an.datosAnalisis();
    an.pintarAnalisis(d.version, [[0, 2, "sustantivo"], [3, 5, "adjetivo"]]);
    elegir(0, 2);
    formatear("negrita", null);
    an.borrarAnalisis();
    expect(html()).toBe(antes.replace("今日は", "<b>今日</b>は"));
  });

  it("sin CSS.highlights, analisisDisponible dice que no", () => {
    expect(an.analisisDisponible()).toBe(false);
  });
});

describe("rangoDOM (el rango que se colorea)", () => {
  it("cubre la letra aunque sea la última de su nodo: un kanji solo con furigana y una partícula delante de un <ruby>", () => {
    montar("<div><ruby>私<rt>わたし</rt></ruby>たちは<ruby>今日<rt>きょう</rt></ruby></div>");
    // 私 (posiciones 1–2), たち (2–4), は (4–5), 今日 (5–7)
    expect(an.rangoDOM(1, 2)?.toString()).toBe("私");
    expect(an.rangoDOM(2, 4)?.toString()).toBe("たち");
    expect(an.rangoDOM(4, 5)?.toString()).toBe("は");
    expect(an.rangoDOM(5, 7)?.toString()).toBe("今日");
  });
});
