// Enlaces: la marca <a href>, su validación, poner, editar y quitar, Ctrl+K y los clics.
import { undo } from "@tiptap/pm/history";
import { describe, expect, it } from "vitest";
import { infoEnlace, ponerEnlace, quitarEnlace } from "../src/enlace";
import { enlaceValido } from "../src/esquema";
import { pegarHtml } from "../src/pegado";
import { pluginsTeclas } from "../src/teclas";
import { ctx } from "../src/contexto";
import { cursor, elegir, html, montar, seleccionPM } from "./montar";

const URL = "https://example.com/a?b=1#c";
const deshacer = () => undo(ctx.view.state, ctx.view.dispatch);

describe("la dirección", () => {
  it("solo vale http, https y mailto, hasta 2048 caracteres y sin espacios", () => {
    for (const bien of [URL, "http://a.b", "mailto:ana@example.com", "HTTPS://EXAMPLE.COM"]) {
      expect(enlaceValido(bien)).toBe(true);
    }
    const mal = [
      "javascript:alert(1)", "file:///C:/x.html", "data:text/html,x", "ftp://a.b", "https://", "http:foo",
      "https://a b.com", "https://a.b/\u0007", "example.com", "", "https://a.b/" + "x".repeat(2040),
    ];
    for (const m of mal) expect(enlaceValido(m)).toBe(false);
  });
});

describe("el HTML del enlace", () => {
  it("va por fuera del <ruby> y de las demás marcas, y vuelve igual", () => {
    const h = `<div>前<a href="${URL}"><b><ruby>今日<rt>きょう</rt></ruby>は</b>晴れ</a>後</div>`;
    montar(h);
    expect(html()).toBe(h);
  });

  it("al abrir o pegar descarta la dirección que no vale y deja el texto", () => {
    montar('<div><a href="javascript:alert(1)">一</a><a href="file:///C:/x">二</a><a>三</a><a href="mailto:a@b.c">四</a></div>');
    expect(html()).toBe('<div>一二三<a href="mailto:a@b.c">四</a></div>');
    montar("<div>前後</div>");
    cursor(1);
    pegarHtml(ctx.view, '<a href="javascript:void(0)">x</a><a href="https://ok.example">y</a>');
    expect(html()).toBe('<div>前x<a href="https://ok.example">y</a>後</div>');
  });
});

describe("ponerEnlace", () => {
  it("con selección y el mismo texto envuelve el texto, conserva el furigana y es un paso de deshacer", () => {
    montar("<div>前<ruby>今日<rt>きょう</rt></ruby>は後</div>");
    elegir(1, 4);
    expect(infoEnlace()).toEqual({ texto: "今日は", href: "", seleccion: true, varios: false });
    expect(ponerEnlace("今日は", URL)).toBe("ok");
    expect(html()).toBe(`<div>前<a href="${URL}"><ruby>今日<rt>きょう</rt></ruby>は</a>後</div>`);
    deshacer();
    expect(html()).toBe("<div>前<ruby>今日<rt>きょう</rt></ruby>は後</div>");
  });

  it("una palabra con furigana entra entera aunque la selección la toque a medias", () => {
    montar("<div>前<ruby>今日<rt>きょう</rt></ruby>は</div>");
    elegir(0, 2);
    ponerEnlace("", URL);
    expect(html()).toBe(`<div><a href="${URL}">前<ruby>今日<rt>きょう</rt></ruby></a>は</div>`);
  });

  it("con otro texto lo cambia, con el formato de la primera letra y sin furigana", () => {
    montar("<div>前<b><ruby>今日<rt>きょう</rt></ruby>は</b>後</div>");
    elegir(1, 4);
    ponerEnlace("こちら", URL);
    expect(html()).toBe(`<div>前<a href="${URL}"><b>こちら</b></a>後</div>`);
  });

  it("sin selección dentro de un enlace, o justo detrás, edita ese enlace", () => {
    montar('<div>前<a href="https://a.example">リンク</a>後</div>');
    cursor(2);
    expect(infoEnlace()).toEqual({ texto: "リンク", href: "https://a.example", seleccion: false, varios: false });
    ponerEnlace("リンク", "https://b.example");
    expect(html()).toBe('<div>前<a href="https://b.example">リンク</a>後</div>');
    cursor(4);
    ponerEnlace("ここ", "https://b.example");
    expect(html()).toBe('<div>前<a href="https://b.example">ここ</a>後</div>');
  });

  it("sin selección fuera de un enlace inserta el texto, o la dirección si no hay texto", () => {
    montar("<div>前後</div>");
    cursor(1);
    expect(infoEnlace()).toEqual({ texto: "", href: "", seleccion: false, varios: false });
    ponerEnlace("ここ", "https://a.example");
    expect(html()).toBe('<div>前<a href="https://a.example">ここ</a>後</div>');
    cursor(0);
    ponerEnlace("", "mailto:a@b.c");
    expect(html()).toBe('<div><a href="mailto:a@b.c">mailto:a@b.c</a>前<a href="https://a.example">ここ</a>後</div>');
  });

  it("nunca inserta dentro de una palabra con furigana", () => {
    montar("<div><ruby>今日<rt>きょう</rt></ruby></div>");
    seleccionPM(2);
    ponerEnlace("x", "https://a.example");
    expect(html()).toBe('<div><ruby>今日<rt>きょう</rt></ruby><a href="https://a.example">x</a></div>');
  });

  it("lo que se escribe justo detrás del enlace queda fuera", () => {
    montar("<div>前</div>");
    cursor(1);
    ponerEnlace("ここ", "https://a.example");
    ctx.view.dispatch(ctx.view.state.tr.insertText("後"));
    expect(html()).toBe('<div>前<a href="https://a.example">ここ</a>後</div>');
  });

  it("con varios párrafos envuelve cada uno y no cambia el texto", () => {
    montar("<div>一</div><div>二</div>");
    elegir(0, 2);
    expect(infoEnlace().varios).toBe(true);
    ponerEnlace("otro", "https://a.example");
    expect(html()).toBe('<div><a href="https://a.example">一</a></div><div><a href="https://a.example">二</a></div>');
  });

  it("no pone una dirección que no vale ni actúa mientras el IME compone", () => {
    montar("<div>前</div>");
    elegir(0, 1);
    expect(ponerEnlace("前", "javascript:alert(1)")).toBe("no-valida");
    expect(ponerEnlace("前", "file:///C:/x")).toBe("no-valida");
    Object.defineProperty(ctx.view, "composing", { get: () => true, configurable: true });
    expect(ponerEnlace("前", URL)).toBe("componiendo");
    expect(html()).toBe("<div>前</div>");
  });
});

describe("quitarEnlace e infoEnlace", () => {
  it("quita el enlace de la selección o el del cursor y deja el texto", () => {
    montar('<div><a href="https://a.example">一二</a>三<a href="https://b.example">四</a></div>');
    cursor(1);
    expect(quitarEnlace()).toBe("ok");
    expect(html()).toBe('<div>一二三<a href="https://b.example">四</a></div>');
    elegir(0, 4);
    expect(quitarEnlace()).toBe("ok");
    expect(html()).toBe("<div>一二三四</div>");
    expect(quitarEnlace()).toBe("sin-enlace");
  });

  it("con enlaces distintos en la selección no da dirección", () => {
    montar('<div><a href="https://a.example">一</a><a href="https://b.example">二</a></div>');
    elegir(0, 2);
    expect(infoEnlace().href).toBe("");
  });
});

describe("teclas y clics", () => {
  it("Ctrl+K pide a Python el diálogo", () => {
    const puente = montar("<div>前</div>");
    const e = new KeyboardEvent("keydown", { key: "k", code: "KeyK", ctrlKey: true });
    expect(pluginsTeclas[0].props.handleKeyDown!.call(pluginsTeclas[0], ctx.view, e)).toBe(true);
    expect(puente.avisos.some((a) => a.startsWith("enlace:"))).toBe(true);
  });

  it("un clic en un enlace no navega", () => {
    montar('<div><a href="https://a.example">リンク</a></div>');
    const a = ctx.view.dom.querySelector("a")!;
    const clic = new MouseEvent("click", { bubbles: true, cancelable: true });
    a.dispatchEvent(clic);
    expect(clic.defaultPrevented).toBe(true);
  });

  it("Ctrl+clic pone el cursor en el enlace y pide a Python que lo abra; sin Ctrl no", () => {
    const puente = montar('<div>前<a href="https://a.example">リンク</a></div>');
    const a = ctx.view.dom.querySelector("a")!;
    const clic = (ctrlKey: boolean) => {
      const e = new MouseEvent("mouseup", { ctrlKey });
      Object.defineProperty(e, "target", { value: a.firstChild });
      return !!ctx.view.someProp("handleClick", (f) => f(ctx.view, 3, e));
    };
    expect(clic(false)).toBe(false);
    expect(puente.avisos.some((x) => x.startsWith("abrir:"))).toBe(false);
    expect(clic(true)).toBe(true);
    expect(ctx.view.state.selection.from).toBe(3);
    expect(puente.avisos.some((x) => x.startsWith("abrir:"))).toBe(true);
    expect(infoEnlace().href).toBe("https://a.example");
  });

  it("Ctrl+clic no hace nada mientras el IME compone", () => {
    const puente = montar('<div>前<a href="https://a.example">リンク</a></div>');
    const a = ctx.view.dom.querySelector("a")!;
    Object.defineProperty(ctx.view, "composing", { get: () => true, configurable: true });
    const e = new MouseEvent("mouseup", { ctrlKey: true });
    Object.defineProperty(e, "target", { value: a });
    expect(!!ctx.view.someProp("handleClick", (f) => f(ctx.view, 3, e))).toBe(true);
    expect(puente.avisos.some((x) => x.startsWith("abrir:"))).toBe(false);
  });
});
