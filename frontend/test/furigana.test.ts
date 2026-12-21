// El plugin de la palabra con ruby (6i.4, T5; RF-03) y la edición del furigana.
import { beforeEach, describe, expect, it } from "vitest";
import { undo } from "@tiptap/pm/history";
import { ctx } from "../src/contexto";
import * as fg from "../src/furigana";
import { letraDePos } from "../src/posiciones";
import { ampliarARubies, palabraEn, tramoDeRuby } from "../src/ruby";
import { cursor, elegir, html, montar, sel, seleccionPM, tecla } from "./montar";

// Letras:  私 は 今 日 と て も 元 気 で す 。   Posiciones: 私=1, は=2, 今=3, 日=4, と=5 …, 元=8, 気=9, で=10
const TEXTO = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>";
const letra = () => letraDePos(ctx.view.state.doc, sel().head);

let puente: ReturnType<typeof montar>;
beforeEach(() => {
  puente = montar(TEXTO);
  fg.activarAutoFurigana(false);
});

describe("la palabra con furigana es un bloque para el cursor (criterios 1 a 3)", () => {
  it("palabraEn y tramoDeRuby", () => {
    const d = ctx.view.state.doc;
    expect(palabraEn(d, 4)).toEqual({ ini: 3, fin: 5 });
    expect(palabraEn(d, 3)).toBeNull(); // al borde no está dentro
    expect(tramoDeRuby(d, 3)).toEqual({ ini: 3, fin: 5 });
    expect(ampliarARubies(d, 4, 9)).toEqual({ from: 3, to: 10 });
  });

  it("dos palabras seguidas no se funden: cada una es su tramo", () => {
    montar("<div><ruby>組<rt>く</rt></ruby><ruby>合<rt>あ</rt></ruby></div>");
    expect(tramoDeRuby(ctx.view.state.doc, 1)).toEqual({ ini: 1, fin: 2 });
    expect(tramoDeRuby(ctx.view.state.doc, 3)).toEqual({ ini: 2, fin: 3 });
  });

  it("el cursor no se queda dentro: va al borde hacia el que se movía", () => {
    seleccionPM(3);
    seleccionPM(4); // un paso a la derecha desde el principio → al final de la palabra
    expect(sel().head).toBe(5);
    seleccionPM(4); // desde el final, un paso a la izquierda → al principio
    expect(sel().head).toBe(3);
  });

  it("un cursor puesto dentro desde lejos va al borde más cercano", () => {
    cursor(11);
    seleccionPM(9); // dentro de 元気 (8-10), viniendo de detrás: al borde más cercano
    expect([8, 10]).toContain(sel().head);
  });

  it("los extremos de una selección se amplían a la palabra entera", () => {
    seleccionPM(2, 4);
    expect([sel().from, sel().to]).toEqual([2, 5]);
    seleccionPM(9, 6);
    expect([sel().anchor, sel().head]).toEqual([10, 6]);
  });

  it("las flechas saltan la palabra entera", () => {
    seleccionPM(3);
    expect(tecla("ArrowRight")).toBe(true);
    expect(sel().head).toBe(5);
    expect(tecla("ArrowLeft")).toBe(true);
    expect(sel().head).toBe(3);
    expect(tecla("ArrowLeft")).toBe(false); // delante hay texto normal: la flecha va sola
  });
});

describe("Retroceso y Supr junto a la palabra (criterio 4)", () => {
  it("Retroceso borra el último carácter del kanji; sin furigana automático, el resto queda sin lectura", () => {
    seleccionPM(5);
    expect(tecla("Backspace")).toBe(true);
    expect(html()).toBe("<div>私は今とても<ruby>元気<rt>げんき</rt></ruby>です。</div>");
    expect(sel().head).toBe(4);
  });

  it("con furigana automático, el resto conserva la marca y se pide la lectura nueva por el aviso «furi»", () => {
    fg.activarAutoFurigana(true);
    seleccionPM(10); // detrás de 元気
    tecla("Backspace");
    expect(html()).toContain("<ruby>元<rt>げんき</rt></ruby>です");
    expect(puente.avisos.at(-1)).toMatch(/^furi:\d+$/);
    const id = Number(puente.avisos.at(-1)!.split(":")[1]);
    expect(fg.textoPendiente(id)).toEqual({ texto: "元", kana: "" });
    fg.aplicarPendiente(id, "<ruby>元<rt>もと</rt></ruby>");
    expect(html()).toContain("<ruby>元<rt>もと</rt></ruby>です");
  });

  it("Supr al principio de la palabra borra el primer carácter", () => {
    seleccionPM(3);
    tecla("Delete");
    expect(html()).toContain("私は日とても");
    expect(sel().head).toBe(3);
  });

  it("si la palabra era de una letra, desaparece entera", () => {
    montar("<div>あ<ruby>字<rt>じ</rt></ruby>い</div>");
    seleccionPM(3);
    tecla("Backspace");
    expect(html()).toBe("<div>あい</div>");
  });
});

describe("edición del furigana", () => {
  it("infoRuby da la caja de la palabra que se edita, no la de otra", () => {
    const rubies = [...ctx.view.dom.querySelectorAll("ruby")];
    rubies.forEach((r, i) => { r.getBoundingClientRect = () => new DOMRect(100 * i, 7, 40, 20); });
    seleccionPM(8);
    expect(fg.infoRuby()).toEqual({ base: "元気", lectura: "げんき", caja: { x: 100, y: 7, ancho: 40, alto: 20 } });
  });

  it("infoRuby y reemplazarRuby (F2) conservan el formato de fuera, y el cursor queda detrás", () => {
    montar("<div><b><ruby>今日<rt>きょう</rt></ruby></b>は</div>");
    seleccionPM(3);
    expect(fg.infoRuby()).toMatchObject({ base: "今日", lectura: "きょう" });
    fg.reemplazarRuby("<ruby>今日<rt>こんにち</rt></ruby>");
    expect(html()).toBe("<div><b><ruby>今日<rt>こんにち</rt></ruby></b>は</div>");
    expect(sel().head).toBe(3);
    undo(ctx.view.state, ctx.view.dispatch);
    expect(html()).toBe("<div><b><ruby>今日<rt>きょう</rt></ruby></b>は</div>");
  });

  it("quitarFurigana: de la palabra junto al cursor y de las de la selección", () => {
    seleccionPM(5);
    expect(fg.quitarFurigana()).toBe(true);
    expect(html()).toBe("<div>私は今日とても<ruby>元気<rt>げんき</rt></ruby>です。</div>");
    montar(TEXTO);
    elegir(0, 12);
    expect(fg.quitarFurigana()).toBe(true);
    expect(html()).toBe("<div>私は今日とても元気です。</div>");
    elegir(0, 2);
    expect(fg.quitarFurigana()).toBe(false);
  });

  it("el <rt> dibujado desaparece también donde no está el primer párrafo (defecto: quedaba encima y dejaba un hueco)", () => {
    montar("<div>あ<ruby>今日<rt>きょう</rt></ruby>い</div><div>う<ruby>元気<rt>げんき</rt></ruby>え</div>");
    seleccionPM(8, 10); // 元気, en el segundo párrafo
    expect(fg.quitarFurigana()).toBe(true);
    expect(html()).toBe("<div>あ<ruby>今日<rt>きょう</rt></ruby>い</div><div>う元気え</div>");
    expect(ctx.view.dom.querySelectorAll("rt")).toHaveLength(1); // solo el de 今日
    expect(ctx.view.dom.textContent).toBe("あ今日きょういう元気え");
  });

  it("estadoMenu y textoSeleccion", () => {
    seleccionPM(5);
    expect(fg.estadoMenu()).toEqual({ ruby: true, seleccion: false, tabla: false });
    elegir(0, 4);
    expect(fg.textoSeleccion()).toEqual({ texto: "私は今日", multilinea: false });
    montar("<div>一</div><div>二</div>");
    elegir(0, 2);
    expect(fg.textoSeleccion()!.multilinea).toBe(true);
  });

  it("Añadir furigana: se aplica si nada cambió y no si el documento cambió entre medias", () => {
    montar("<div>私は今日</div>");
    elegir(2, 4);
    const p = fg.pedirSeleccionFurigana();
    expect(p.html).toBe("今日");
    expect(fg.terminarPedidoFurigana(p.version, "<ruby>今日<rt>きょう</rt></ruby>")).toBe(true);
    expect(html()).toBe("<div>私は<ruby>今日<rt>きょう</rt></ruby></div>");
    expect(letra()).toBe(4);
    elegir(0, 1);
    const q = fg.pedirSeleccionFurigana();
    ctx.cambios++;
    expect(fg.terminarPedidoFurigana(q.version, "<ruby>私<rt>わたし</rt></ruby>")).toBe(false);
  });

  it("sin selección, Añadir furigana coge todo el documento, con sus párrafos", () => {
    montar("<div>一</div><div>二</div>");
    cursor(0);
    expect(fg.pedirSeleccionFurigana().html).toBe("<div>一</div><div>二</div>");
  });
});
