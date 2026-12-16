// Formato directo del párrafo: clases en el HTML, alineación, sangría, 字下げ, interlineado, listas, borde, sombreado,
// Intro, Retroceso y pegar.
import { afterEach, describe, expect, it } from "vitest";
import { undo } from "@tiptap/pm/history";
import { ctx } from "../src/contexto";
import { aplicarEstilo, formatoSeleccion, olvidarDatos, quitarFormato, usosDatos } from "../src/formato";
import {
  alinear, bordear, estadoParrafo, interlinear, introConFormato, introEnListaVacia, listar, primeraLinea,
  retrocesoEnLista, sangrar, sombrear,
} from "../src/parrafo";
import { pegarHtml } from "../src/pegado";
import { pluginsTeclas } from "../src/teclas";
import { cursor, elegir, html, montar, seleccionPM } from "./montar";

let hoja: HTMLStyleElement | null = null;
function css(reglas: string): void {
  hoja = document.createElement("style");
  hoja.textContent = reglas;
  document.head.appendChild(hoja);
}
afterEach(() => {
  hoja?.remove();
  hoja = null;
});

function deshacer(): void {
  undo(ctx.view.state, ctx.view.dispatch);
}

describe("el HTML del formato de párrafo", () => {
  it("se lee y se escribe con las clases siempre en el mismo orden", () => {
    montar('<div class="il-23 p-1 s-2 a-centro e-titulo1">見出し</div>');
    expect(html()).toBe('<div class="e-titulo1 a-centro s-2 p-1 il-23">見出し</div>');
  });

  it("descarta las clases que no conoce y los valores fuera de rango", () => {
    montar('<div class="a-arriba s-11 il-19 p-2 negrita MsoNormal">本文</div>');
    expect(html()).toBe("<div>本文</div>");
  });

  it("deja igual un documento de la 0.1.0", () => {
    const viejo = '<div class="e-titulo1">見出し</div><div>本文</div><div><br></div><div class="salto"></div><div>次</div>';
    montar(viejo);
    expect(html()).toBe(viejo);
  });

  it("una sola línea vacía con formato de párrafo no se guarda como documento vacío", () => {
    montar('<div class="l-disco"><br></div>');
    expect(html()).toBe('<div class="l-disco"><br></div>');
    montar('<div data-s="r1"><br></div>');
    expect(html()).toBe('<div data-s="r1"><br></div>');
    montar("<div><br></div>");
    expect(html()).toBe("");
  });

  it("guarda la sangría 0 y el 字下げ desactivado, que anulan los del estilo", () => {
    montar('<div class="e-cita s-0 p-0">引用</div>');
    expect(html()).toBe('<div class="e-cita s-0 p-0">引用</div>');
  });
});

describe("alineación", () => {
  it("centra el párrafo del cursor y, al pulsar otra vez, vuelve la del estilo", () => {
    montar("<div>一行目</div><div>二行目</div>");
    cursor(1);
    expect(alinear("centro")).toBe("ok");
    expect(html()).toBe('<div class="a-centro">一行目</div><div>二行目</div>');
    expect(alinear("centro")).toBe("ok");
    expect(html()).toBe("<div>一行目</div><div>二行目</div>");
  });

  it("si la alineación viene del estilo, pulsarla pone la izquierda", () => {
    css(".e-centrado { text-align: center; }");
    montar('<div class="e-centrado">中央</div>');
    cursor(1);
    expect(estadoParrafo().alineacion).toBe("centro");
    alinear("centro");
    expect(html()).toBe('<div class="e-centrado a-izquierda">中央</div>');
  });

  it("actúa sobre todos los párrafos de la selección en un paso de deshacer", () => {
    montar('<div class="a-derecha">一</div><div>二</div><div>三</div>');
    elegir(0, 2);
    alinear("justificado");
    expect(html()).toBe('<div class="a-justificado">一</div><div class="a-justificado">二</div><div>三</div>');
    deshacer();
    expect(html()).toBe('<div class="a-derecha">一</div><div>二</div><div>三</div>');
  });

  it("con párrafos distintos, el estado queda sin marcar", () => {
    montar('<div class="a-derecha">一</div><div>二</div>');
    elegir(0, 2);
    expect(formatoSeleccion()!.parrafo.alineacion).toBe("");
  });

  it("no acepta un valor desconocido", () => {
    montar("<div>一</div>");
    cursor(0);
    expect(alinear("arriba")).toBe("sin-cambio");
  });

  it("Ctrl+E centra y Ctrl+L, Ctrl+R y Ctrl+J ponen las otras", () => {
    montar("<div>一</div>");
    cursor(0);
    const pulsar = (code: string) =>
      pluginsTeclas[0].props.handleKeyDown!.call(pluginsTeclas[0], ctx.view, new KeyboardEvent("keydown", { code, key: code.slice(3).toLowerCase(), ctrlKey: true }));
    expect(pulsar("KeyE")).toBe(true);
    expect(html()).toBe('<div class="a-centro">一</div>');
    pulsar("KeyR");
    expect(html()).toBe('<div class="a-derecha">一</div>');
    pulsar("KeyJ");
    expect(html()).toBe('<div class="a-justificado">一</div>');
    pulsar("KeyL");
    expect(html()).toBe('<div class="a-izquierda">一</div>');
  });

  it("no hace nada mientras el IME compone", () => {
    montar("<div>一</div>");
    cursor(0);
    Object.defineProperty(ctx.view, "composing", { get: () => true, configurable: true });
    expect(alinear("centro")).toBe("componiendo");
    expect(html()).toBe("<div>一</div>");
  });
});

describe("sangría", () => {
  it("sube y baja de 1 em en 1 em, entre 0 y 10", () => {
    montar("<div>本文</div>");
    cursor(0);
    sangrar(1);
    sangrar(1);
    expect(html()).toBe('<div class="s-2">本文</div>');
    sangrar(-1);
    sangrar(-1);
    expect(html()).toBe('<div class="s-0">本文</div>');
    expect(sangrar(-1)).toBe("sin-cambio");
    for (let i = 0; i < 12; i++) sangrar(1);
    expect(html()).toBe('<div class="s-10">本文</div>');
  });

  it("parte de la sangría que se ve (la del estilo)", () => {
    css(".e-cita { margin-left: 40px; margin-inline-start: 40px; font-size: 20px; }"); // en px: jsdom no pasa em a px
    montar('<div class="e-cita">引用</div>');
    cursor(1);
    expect(estadoParrafo().sangria).toBe(2);
    sangrar(-1);
    expect(html()).toBe('<div class="e-cita s-1">引用</div>');
  });
});

describe("primera línea (字下げ)", () => {
  it("se activa y, al pulsar otra vez, se quita", () => {
    montar("<div>本文</div>");
    cursor(0);
    primeraLinea();
    expect(html()).toBe('<div class="p-1">本文</div>');
    expect(formatoSeleccion()!.parrafo.primera).toBe(1);
    primeraLinea();
    expect(html()).toBe("<div>本文</div>");
  });

  it("si la pone el estilo, pulsarla la desactiva con p-0", () => {
    css(".e-jisage { text-indent: 1em; }");
    montar('<div class="e-jisage">本文</div>');
    cursor(1);
    primeraLinea();
    expect(html()).toBe('<div class="e-jisage p-0">本文</div>');
  });
});

describe("interlineado", () => {
  it("pone uno de la lista y «» vuelve al del estilo", () => {
    montar("<div>本文</div>");
    cursor(0);
    expect(interlinear("25")).toBe("ok");
    expect(html()).toBe('<div class="il-25">本文</div>');
    expect(formatoSeleccion()!.parrafo.interlineado).toBe("25");
    interlinear("");
    expect(html()).toBe("<div>本文</div>");
    expect(interlinear("19")).toBe("sin-cambio");
  });
});

describe("estilos, quitar formato, Intro y pegar", () => {
  it("aplicar un estilo quita el formato directo del párrafo", () => {
    montar('<div class="a-centro s-3 p-1 il-30">本文</div>');
    cursor(1);
    aplicarEstilo("titulo1");
    expect(html()).toBe('<div class="e-titulo1">本文</div>');
  });

  it("quitar formato sin selección quita el formato directo del párrafo del cursor", () => {
    montar('<div class="e-cita a-derecha"><b>本文</b></div>');
    cursor(1);
    expect(quitarFormato()).toBe("ok");
    expect(html()).toBe('<div class="e-cita"><b>本文</b></div>');
    expect(quitarFormato()).toBe("sin-seleccion");
  });

  it("quitar formato con selección quita el de las letras y el de sus párrafos en un paso", () => {
    montar('<div class="a-centro"><b>本文</b></div>');
    elegir(0, 2);
    quitarFormato();
    expect(html()).toBe("<div>本文</div>");
    deshacer();
    expect(html()).toBe('<div class="a-centro"><b>本文</b></div>');
  });

  it("Intro al final conserva el formato directo y el párrafo nuevo es Normal", () => {
    montar('<div class="e-titulo1 a-centro il-23">見出し</div>');
    cursor(3);
    expect(introConFormato(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(true);
    expect(html()).toBe('<div class="e-titulo1 a-centro il-23">見出し</div><div class="a-centro il-23"><br></div>');
  });

  it("Intro en medio del párrafo lo deja a splitBlock (las dos mitades lo conservan)", () => {
    montar('<div class="a-centro">見出し</div>');
    cursor(1);
    expect(introConFormato(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
  });

  it("al pegar varios párrafos, el último se queda con el formato del párrafo de destino", () => {
    montar('<div class="a-derecha s-1">前後</div>');
    cursor(1);
    pegarHtml(ctx.view, '<div class="a-centro">一</div><div class="il-30">二</div>');
    expect(html()).toBe('<div class="a-derecha s-1">前一</div><div class="a-derecha s-1">二後</div>');
  });
});

describe("listas", () => {
  it("se leen y se escriben con la clase de la lista detrás de las demás y el sombreado al final", () => {
    montar('<div data-s="r2" class="b-caja n-circulo il-20 a-centro">一</div><div class="l-punto">二</div>');
    expect(html()).toBe('<div class="a-centro il-20 n-circulo b-caja" data-s="r2">一</div><div class="l-punto">二</div>');
  });

  it("descartan una lista, un borde o un sombreado que no conoce", () => {
    montar('<div class="l-cuadro n-romano b-doble" data-s="r 1">本文</div><div data-s="&lt;x&gt;">二</div>');
    expect(html()).toBe("<div>本文</div><div>二</div>");
  });

  it("listar pone viñetas o numeración a los párrafos de la selección y, al pulsar otra vez, la quita", () => {
    montar("<div>一</div><div>二</div><div>三</div>");
    elegir(0, 2);
    expect(listar("cifras")).toBe("ok");
    expect(html()).toBe('<div class="n-cifras">一</div><div class="n-cifras">二</div><div>三</div>');
    expect(estadoParrafo().lista).toBe("cifras");
    expect(listar("cifras")).toBe("ok");
    expect(html()).toBe("<div>一</div><div>二</div><div>三</div>");
  });

  it("cambia de formato sin quitarla y no acepta uno desconocido", () => {
    montar('<div class="l-disco">一</div>');
    cursor(0);
    listar("punto");
    expect(html()).toBe('<div class="l-punto">一</div>');
    listar("kanji");
    expect(html()).toBe('<div class="n-kanji">一</div>');
    expect(listar("romano")).toBe("sin-cambio");
  });

  it("con párrafos distintos, el estado queda sin marcar y listar la pone a todos", () => {
    montar('<div class="l-disco">一</div><div>二</div>');
    elegir(0, 2);
    expect(estadoParrafo().lista).toBe("");
    listar("disco");
    expect(html()).toBe('<div class="l-disco">一</div><div class="l-disco">二</div>');
  });

  it("Intro al final crea otro elemento de la lista", () => {
    montar('<div class="n-cifras">一</div>');
    cursor(1);
    introConFormato(ctx.view.state, ctx.view.dispatch, ctx.view);
    expect(html()).toBe('<div class="n-cifras">一</div><div class="n-cifras"><br></div>');
  });

  it("Intro en un elemento vacío sale de la lista y deja el párrafo", () => {
    montar('<div class="n-cifras">一</div><div class="n-cifras b-caja"><br></div>');
    seleccionPM(4);
    expect(introEnListaVacia(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(true);
    expect(html()).toBe('<div class="n-cifras">一</div><div class="b-caja"><br></div>');
  });

  it("las teclas Intro y Retroceso del editor llegan a estos comandos antes que a los de ProseMirror", () => {
    montar('<div class="l-disco">一</div><div class="l-disco"><br></div>');
    seleccionPM(4);
    const pulsar = (key: string) =>
      pluginsTeclas.some((p) => p.props.handleKeyDown?.call(p, ctx.view, new KeyboardEvent("keydown", { key })));
    expect(pulsar("Enter")).toBe(true);
    expect(html()).toBe('<div class="l-disco">一</div><div><br></div>');
    deshacer();
    seleccionPM(1);
    expect(pulsar("Backspace")).toBe(true);
    expect(html()).toBe('<div>一</div><div class="l-disco"><br></div>');
  });

  it("Intro en un elemento con texto no sale de la lista", () => {
    montar('<div class="n-cifras">一</div>');
    cursor(1);
    expect(introEnListaVacia(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
  });

  it("Retroceso al principio de un elemento quita la viñeta y no une los párrafos", () => {
    montar('<div>前</div><div class="l-disco">一二</div>');
    seleccionPM(4);
    expect(retrocesoEnLista(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(true);
    expect(html()).toBe("<div>前</div><div>一二</div>");
    expect(retrocesoEnLista(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
  });

  it("Retroceso en medio de un elemento lo deja a ProseMirror", () => {
    montar('<div class="l-disco">一二</div>');
    cursor(1);
    expect(retrocesoEnLista(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
  });

  it("Intro y Retroceso no actúan mientras el IME compone", () => {
    montar('<div class="l-disco"><br></div>');
    seleccionPM(1);
    Object.defineProperty(ctx.view, "composing", { get: () => true, configurable: true });
    expect(introEnListaVacia(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
    expect(retrocesoEnLista(ctx.view.state, ctx.view.dispatch, ctx.view)).toBe(false);
    expect(listar("cifras")).toBe("componiendo");
    expect(html()).toBe('<div class="l-disco"><br></div>');
  });

  it("la viñeta y el número no son texto: el HTML solo lleva la clase", () => {
    montar('<div class="n-cifras">今日</div>');
    expect(ctx.view.state.doc.textContent).toBe("今日");
  });
});

describe("borde y sombreado", () => {
  it("bordear pone la caja o la línea inferior y, al pulsar otra vez, la quita", () => {
    montar("<div>一</div><div>二</div>");
    elegir(0, 2);
    bordear("caja");
    expect(html()).toBe('<div class="b-caja">一</div><div class="b-caja">二</div>');
    expect(formatoSeleccion()!.parrafo.borde).toBe("caja");
    bordear("abajo");
    expect(html()).toBe('<div class="b-abajo">一</div><div class="b-abajo">二</div>');
    bordear("abajo");
    expect(html()).toBe("<div>一</div><div>二</div>");
    expect(bordear("doble")).toBe("sin-cambio");
  });

  it("sombrear guarda el id del resaltado en data-s y, al pulsar otra vez, lo quita", () => {
    montar("<div>一</div>");
    cursor(0);
    sombrear("r3");
    expect(html()).toBe('<div data-s="r3">一</div>');
    expect(estadoParrafo().sombreado).toBe("r3");
    sombrear("r3");
    expect(html()).toBe("<div>一</div>");
    expect(sombrear("r 3")).toBe("sin-cambio");
  });

  it("es un paso de deshacer", () => {
    montar("<div>一</div><div>二</div>");
    elegir(0, 2);
    sombrear("r1");
    deshacer();
    expect(html()).toBe("<div>一</div><div>二</div>");
  });

  it("Intro al final conserva la lista, el borde y el sombreado", () => {
    montar('<div class="e-titulo1 l-disco b-caja" data-s="r1">見出し</div>');
    cursor(3);
    introConFormato(ctx.view.state, ctx.view.dispatch, ctx.view);
    expect(html()).toBe('<div class="e-titulo1 l-disco b-caja" data-s="r1">見出し</div><div class="l-disco b-caja" data-s="r1"><br></div>');
  });

  it("quitar formato y aplicar un estilo quitan el borde y el sombreado, pero no la lista", () => {
    montar('<div class="a-centro n-cifras b-caja" data-s="r1">本文</div>');
    cursor(1);
    quitarFormato();
    expect(html()).toBe('<div class="n-cifras">本文</div>');
    montar('<div class="n-kanji b-abajo" data-s="r2">本文</div>');
    cursor(1);
    aplicarEstilo("cita");
    expect(html()).toBe('<div class="e-cita n-kanji">本文</div>');
  });

  it("los párrafos sombreados cuentan como usos de su resaltado y olvidarlo quita el sombreado", () => {
    montar('<div data-s="r1"><mark data-r="r1">一</mark></div><div data-s="r1">二</div><div data-s="r2">三</div>');
    expect(usosDatos().resaltados).toEqual({ r1: 3, r2: 1 });
    expect(olvidarDatos(["r1"], [], [])).toBe(3);
    expect(html()).toBe('<div>一</div><div>二</div><div data-s="r2">三</div>');
    deshacer();
    expect(html()).toBe('<div data-s="r1"><mark data-r="r1">一</mark></div><div data-s="r1">二</div><div data-s="r2">三</div>');
  });

  it("al pegar, el párrafo de destino se queda con su lista, borde y sombreado", () => {
    montar('<div class="l-disco b-caja" data-s="r1">前後</div>');
    cursor(1);
    pegarHtml(ctx.view, '<div class="n-cifras">一</div><div data-s="r2">二</div>');
    expect(html()).toBe('<div class="l-disco b-caja" data-s="r1">前一</div><div class="l-disco b-caja" data-s="r1">二後</div>');
  });
});
