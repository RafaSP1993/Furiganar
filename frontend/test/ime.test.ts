// IME y furigana al escribir (6i.4, T6; RF-02, RF-06): el kana tecleado, el aviso «furi», la lectura pendiente
// sin cortar la composición, el cursor detrás de la palabra, y nada escribe mientras el IME compone.
import { beforeEach, describe, expect, it } from "vitest";
import { ctx } from "../src/contexto";
import { formatear } from "../src/formato";
import * as fg from "../src/furigana";
import { insertarSalto } from "../src/salto";
import { elegir, html, montar, sel, seleccionPM } from "./montar";

let puente: ReturnType<typeof montar>;
beforeEach(() => {
  puente = montar("<div>私は</div>");
  fg.activarAutoFurigana(true);
});

function escribir(texto: string): void {
  ctx.view.dispatch(ctx.view.state.tr.insertText(texto));
}
function componiendo(si: boolean): void {
  Object.defineProperty(ctx.view, "composing", { get: () => si, configurable: true });
}
const ultimoId = () => Number(puente.avisos.at(-1)!.split(":")[1]);

describe("el kana tecleado", () => {
  it("se queda con lo que no lleva kanji, y la n suelta del final es ん", () => {
    expect(kana("にほn")).toBe("にほん");
    expect(kana("にほｎ")).toBe("にほん");
    expect(kana("からい")).toBe("からい");
    expect(kana("辛い")).toBeNull();
    expect(kana("")).toBeNull();
  });
  const kana = fg.kanaDe;
});

describe("la lectura pendiente", () => {
  it("lo confirmado con kanji se apunta y se avisa «furi» con su número", () => {
    seleccionPM(3);
    escribir("日本");
    expect(fg.apuntarPendiente("日本", "にほん")).toBe(true);
    expect(puente.avisos.at(-1)).toMatch(/^furi:\d+$/);
    expect(fg.textoPendiente(ultimoId())).toEqual({ texto: "日本", kana: "にほん" });
    expect(fg.textoPendiente(ultimoId() + 1)).toBeNull();
  });

  it("al aplicarla, el cursor queda detrás de la palabra con furigana", () => {
    seleccionPM(3);
    escribir("日本");
    fg.apuntarPendiente("日本", "にほん");
    fg.aplicarPendiente(ultimoId(), "<ruby>日本<rt>にほん</rt></ruby>");
    expect(html()).toBe("<div>私は<ruby>日本<rt>にほん</rt></ruby></div>");
    expect(sel().head).toBe(5);
  });

  it("si se sigue escribiendo mientras Python calcula, la lectura va al mismo trozo y el cursor no se mueve", () => {
    seleccionPM(3);
    escribir("日本");
    fg.apuntarPendiente("日本", "にほん");
    escribir("語");
    fg.aplicarPendiente(ultimoId(), "<ruby>日本<rt>にほん</rt></ruby>");
    expect(html()).toBe("<div>私は<ruby>日本<rt>にほん</rt></ruby>語</div>");
    expect(sel().head).toBe(6);
  });

  it("si el trozo cambió, no se toca", () => {
    seleccionPM(3);
    escribir("日本");
    fg.apuntarPendiente("日本", "にほん");
    ctx.view.dispatch(ctx.view.state.tr.delete(3, 4));
    fg.aplicarPendiente(ultimoId(), "<ruby>日本<rt>にほん</rt></ruby>");
    expect(html()).toBe("<div>私は本</div>");
  });

  it("lo que ya lleva furigana no se apunta", () => {
    montar("<div><ruby>日本<rt>にほん</rt></ruby></div>");
    seleccionPM(3);
    expect(fg.apuntarPendiente("日本", "")).toBe(false);
  });
});

describe("mientras el IME compone, nada escribe en el documento (RF-02)", () => {
  it("aplicarPendiente espera: no corta la composición", () => {
    seleccionPM(3);
    escribir("日本");
    fg.apuntarPendiente("日本", "にほん");
    componiendo(true);
    fg.aplicarPendiente(ultimoId(), "<ruby>日本<rt>にほん</rt></ruby>");
    componiendo(false);
    expect(html()).toBe("<div>私は日本</div>");
  });

  it("formato, salto y Añadir furigana contestan lo de siempre y no tocan nada", () => {
    elegir(0, 2);
    const pedido = fg.pedirSeleccionFurigana();
    componiendo(true);
    expect(formatear("negrita", null)).toBe("sin-seleccion");
    expect(insertarSalto()).toBe("sin-cursor");
    expect(fg.terminarPedidoFurigana(pedido.version, "<ruby>私<rt>わたし</rt></ruby>")).toBe(false);
    componiendo(false);
    expect(html()).toBe("<div>私は</div>");
  });
});
