// Transacciones y formato (6i.4, T4): cada herramienta es un paso de deshacer (RF-04), la palabra con furigana
// entra entera (RNF-05) y los estilos de párrafo siguen las reglas de Word (RF-24).
import { beforeEach, describe, expect, it } from "vitest";
import { baseKeymap } from "@tiptap/pm/commands";
import { history, undo } from "@tiptap/pm/history";
import { EditorState, TextSelection } from "@tiptap/pm/state";
import { EditorView } from "@tiptap/pm/view";
import { ctx } from "../src/contexto";
import * as f from "../src/formato";
import { rangoDeLetras, posDeLetra } from "../src/posiciones";
import { Puente } from "../src/puente";
import { pluginRt } from "../src/ruby";
import { insertarSalto } from "../src/salto";
import { docDeHtml, htmlDe } from "../src/serializar";

const TEXTO = "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>";

function montar(html: string): void {
  if (ctx.view) ctx.view.destroy();
  const estado = EditorState.create({ doc: docDeHtml(html), plugins: [history(), pluginRt] });
  ctx.puente = new Puente(false, () => {});
  ctx.view = new EditorView(document.createElement("div"), {
    state: estado,
    dispatchTransaction(tr) {
      ctx.view.updateState(ctx.view.state.apply(tr));
    },
  });
}
const html = () => htmlDe(ctx.view.state.doc);
function elegir(a: number, b: number): void {
  const r = rangoDeLetras(ctx.view.state.doc, a, b)!;
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(ctx.view.state.doc, r.from, r.to)));
}
function cursor(n: number): void {
  const p = posDeLetra(ctx.view.state.doc, n);
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(ctx.view.state.doc, p)));
}
const deshacer = () => undo(ctx.view.state, ctx.view.dispatch);
const ejecutar = (orden: string) => baseKeymap[orden](ctx.view.state, ctx.view.dispatch, ctx.view);

beforeEach(() => montar(TEXTO));

describe("formato de carácter", () => {
  it("negrita sobre texto suelto, y volver a pulsar la quita", () => {
    elegir(4, 7);
    expect(f.formatear("negrita", null)).toBe("ok");
    expect(html()).toContain("<b>とても</b>");
    expect(f.formatear("negrita", null)).toBe("ok");
    expect(html()).toBe(TEXTO);
  });

  it("sin selección no hace nada y lo dice", () => {
    cursor(4);
    expect(f.formatear("negrita", null)).toBe("sin-seleccion");
  });

  it("una selección que empieza y acaba dentro de palabras con furigana las coge enteras", () => {
    elegir(3, 8); // de dentro de 今日 a dentro de 元気
    f.formatear("negrita", null);
    expect(html()).toBe(
      "<div>私は<b><ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby></b>です。</div>",
    );
  });

  it("la selección sigue puesta tras dar formato, y se puede añadir otro encima", () => {
    elegir(4, 7);
    f.formatear("negrita", null);
    const s = ctx.view.state.selection;
    expect(ctx.view.state.doc.textBetween(s.from, s.to)).toBe("とても");
    f.formatear("subrayado", null);
    expect(html()).toContain("<b><u>とても</u></b>");
  });

  it("fuente y tamaño van en un solo <span>, y quitarFormato los quita sin tocar el furigana", () => {
    elegir(2, 7);
    f.formatearVarios([["fuente", '"Yu Mincho"'], ["tamano", "14pt"], ["color", "c1"]]);
    // Chrome (y jsdom) escriben entre comillas un nombre de fuente con espacios, como en el editor viejo.
    expect(html()).toMatch(/<span style="font-family: (&quot;)?Yu Mincho(&quot;)?; font-size: 14pt;" data-c="c1"><ruby>今日/);
    expect(f.quitarFormato()).toBe("ok");
    expect(html()).toBe(TEXTO);
  });

  it("resaltar y colorear alternan con el mismo id", () => {
    elegir(4, 7);
    f.resaltar("r1");
    expect(html()).toContain('<mark data-r="r1">とても</mark>');
    expect(f.formatoSeleccion()!.resaltado).toBe("r1");
    f.resaltar("r1");
    expect(html()).toBe(TEXTO);
  });

  it("縦中横 solo con 2 a 4 cifras", () => {
    montar("<div>第12回</div>");
    elegir(1, 3);
    expect(f.cifrasEnHorizontal()).toBe("ok");
    expect(html()).toBe('<div>第<span class="tcy">12</span>回</div>');
    elegir(0, 2);
    expect(f.cifrasEnHorizontal()).toBe("no-cifras");
  });

  it("formatoSeleccion: puesto solo si lo está en todas las letras", () => {
    elegir(4, 7);
    f.formatear("negrita", true);
    elegir(2, 7);
    expect(f.formatoSeleccion()!.negrita).toBe(false);
    elegir(4, 6);
    expect(f.formatoSeleccion()!.negrita).toBe(true);
    expect(f.formatoSeleccion()!.seleccion).toBe(true);
  });
});

describe("un paso de deshacer por herramienta (RF-04)", () => {
  it("Ctrl+Z deshace el formato de una vez", () => {
    elegir(2, 9);
    f.formatearVarios([["negrita", true], ["subrayado", true], ["fuente", "Meiryo"]]);
    deshacer();
    expect(html()).toBe(TEXTO);
  });

  it("lo escrito antes no se deshace con el formato", () => {
    cursor(12);
    ctx.view.dispatch(ctx.view.state.tr.insertText("よ"));
    elegir(4, 7);
    f.formatear("negrita", null);
    deshacer();
    expect(html()).toContain("です。よ");
    expect(html()).not.toContain("<b>");
  });

  it("el estilo de párrafo y el salto de página, también un paso cada uno", () => {
    cursor(1);
    f.aplicarEstilo("titulo1");
    insertarSalto();
    deshacer();
    expect(html()).toBe(TEXTO.replace("<div>", '<div class="e-titulo1">'));
    deshacer();
    expect(html()).toBe(TEXTO);
  });
});

describe("estilos de párrafo", () => {
  it("se pone a la línea del cursor sin seleccionar, y Normal lo quita", () => {
    montar("<div>一</div><div>二</div>");
    cursor(1);
    expect(f.aplicarEstilo("titulo1")).toBe("ok");
    expect(html()).toBe('<div>一</div><div class="e-titulo1">二</div>');
    expect(f.aplicarEstilo("titulo1")).toBe("sin-cambio");
    expect(f.estiloSeleccion()).toBe("titulo1");
    f.aplicarEstilo("normal");
    expect(html()).toBe("<div>一</div><div>二</div>");
  });

  it("con varios párrafos de estilos distintos, el estilo de la selección es \"\"", () => {
    montar('<div class="e-titulo1">一</div><div>二</div>');
    elegir(0, 2);
    expect(f.estiloSeleccion()).toBe("");
  });

  it("Intro al final de un título da un párrafo Normal; partirlo por la mitad conserva el estilo", () => {
    montar('<div class="e-titulo1">見出し</div>');
    cursor(3);
    ejecutar("Enter");
    expect(html()).toBe('<div class="e-titulo1">見出し</div><div><br></div>');
    montar('<div class="e-titulo1">見出し</div>');
    cursor(1);
    ejecutar("Enter");
    expect(html()).toBe('<div class="e-titulo1">見</div><div class="e-titulo1">出し</div>');
  });

  it("usosDatos y olvidarDatos", () => {
    montar('<div class="e-cita"><mark data-r="r1">a</mark>b<mark data-r="r1">c</mark><span data-c="c1">d</span></div>');
    expect(f.usosDatos()).toEqual({ resaltados: { r1: 2 }, colores: { c1: 1 }, estilos: { cita: 1 } });
    expect(f.olvidarDatos(["r1"], [], ["cita"])).toBe(3);
    expect(html()).toBe('<div>abc<span data-c="c1">d</span></div>');
    deshacer();
    expect(f.usosDatos().resaltados).toEqual({ r1: 2 });
  });
});

describe("salto de página", () => {
  it("en medio de un párrafo lo parte, y el cursor va al de después", () => {
    montar("<div>前後</div>");
    cursor(1);
    expect(insertarSalto()).toBe("ok");
    expect(html()).toBe('<div>前</div><div class="salto"></div><div>後</div>');
    expect(ctx.view.state.selection.$from.parent.textContent).toBe("後");
  });

  it("al final deja una línea vacía Normal detrás; al principio no deja una vacía delante", () => {
    montar('<div class="e-titulo1">前後</div>');
    cursor(2);
    insertarSalto();
    expect(html()).toBe('<div class="e-titulo1">前後</div><div class="salto"></div><div><br></div>');
    montar("<div>前後</div>");
    cursor(0);
    insertarSalto();
    expect(html()).toBe('<div class="salto"></div><div>前後</div>');
  });

  it("no parte una palabra con furigana: con el cursor dentro, va detrás de la palabra", () => {
    cursor(3); // entre 今 y 日
    insertarSalto();
    expect(html()).toContain('<ruby>今日<rt>きょう</rt></ruby></div><div class="salto"></div><div>とても');
  });

  it("Retroceso al principio del párrafo de después lo borra", () => {
    montar('<div>前</div><div class="salto"></div><div>後</div>');
    cursor(1);
    ejecutar("Backspace");
    expect(html()).toBe("<div>前</div><div>後</div>");
  });
});
