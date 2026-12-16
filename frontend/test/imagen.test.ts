// Imágenes: el bloque <div class="imagen"><img></div>, insertar, cambiar y borrar, el gapcursor, el IME y las letras
// con la imagen seleccionada, el pegado y lo que no entra en el recuento.
import { undo } from "@tiptap/pm/history";
import { GapCursor } from "@tiptap/pm/gapcursor";
import { NodeSelection } from "@tiptap/pm/state";
import { describe, expect, it } from "vitest";
import { ctx } from "../src/contexto";
import { SRC_IMAGEN } from "../src/esquema";
import { formatoSeleccion, usosDatos } from "../src/formato";
import { infoImagen, insertarImagen, ponerImagen } from "../src/imagen";
import { alinear } from "../src/parrafo";
import { datosEstadisticas } from "../src/paginas";
import { esPegarImagen, pegarHtml, textoPlanoDe } from "../src/pegado";
import { agruparLineas, planDeEmpujes, repartir } from "../src/paginas";
import { docDeHtml, htmlSinImagenes } from "../src/serializar";
import { cursor, html, montar, sel, seleccionPM } from "./montar";

const SRC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";
const img = (clases = "a-centro", ancho = "100", alt = "") =>
  `<div class="imagen ${clases}"><img class="w-${ancho}" src="${SRC}" alt="${alt}"></div>`;
const IMG = img();
const deshacer = () => undo(ctx.view.state, ctx.view.dispatch);
/** La posición delante del bloque i de la raíz. */
function antesDe(i: number): number {
  let pos = 0;
  for (let k = 0; k < i; k++) pos += ctx.view.state.doc.child(k).nodeSize;
  return pos;
}
const seleccionar = (i: number) => ctx.view.dispatch(ctx.view.state.tr.setSelection(NodeSelection.create(ctx.view.state.doc, antesDe(i))));
const hueco = (i: number) => ctx.view.dispatch(ctx.view.state.tr.setSelection(new GapCursor(ctx.view.state.doc.resolve(antesDe(i)))));
function tecla(key: string): boolean {
  const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
  return !!ctx.view.someProp("handleKeyDown", (f) => f(ctx.view, e));
}
const escribir = (texto: string) =>
  ctx.view.someProp("handleTextInput", (f) => f(ctx.view, sel().from, sel().to, texto, () => ctx.view.state.tr));

describe("el HTML de la imagen", () => {
  it("vuelve igual, con el texto alternativo escapado", () => {
    const h = `<div>前</div>${img("a-derecha", "50", "猫 &amp; &lt;犬&gt; &quot;x&quot;")}<div>後</div>`;
    montar(h);
    expect(html()).toBe(h);
  });

  it("solo vale una data URI de PNG, JPEG, GIF o WebP en base64; si no, el bloque se descarta entero", () => {
    for (const bien of ["data:image/png;base64,AAAA", "data:image/jpeg;base64,/9j/4A==", "data:image/gif;base64,R0lG", "data:image/webp;base64,UklG"]) {
      expect(SRC_IMAGEN.test(bien)).toBe(true);
    }
    const mal = [
      "https://example.com/a.png", "data:image/svg+xml;base64,PHN2Zy8+", "javascript:alert(1)", "data:image/png,abc",
      "data:image/png;base64,AA AA", "data:image/png;base64,AA==AA", "file:///C:/a.png", "",
    ];
    for (const m of mal) {
      expect(SRC_IMAGEN.test(m)).toBe(false);
      montar(`<div>前</div><div class="imagen a-centro"><img class="w-50" src="${m}" alt=""></div><div>後</div>`);
      expect(html()).toBe("<div>前</div><div>後</div>");
    }
  });

  it("un ancho o una alineación que no conoce toman el valor por defecto", () => {
    montar(`<div class="imagen a-justificado x"><img class="w-33 grande" src="${SRC}"></div><div>後</div>`);
    expect(html()).toBe(`${img("a-centro", "100")}<div>後</div>`);
  });

  it("detrás de una imagen al final del documento queda un párrafo vacío", () => {
    montar(`<div>前</div>${IMG}`);
    expect(html()).toBe(`<div>前</div>${IMG}<div><br></div>`);
    expect(docDeHtml(IMG).lastChild!.type.name).toBe("paragraph");
  });

  it("la lectura no crea ninguna <img> en el documento de la página", () => {
    const antes = document.images.length;
    docDeHtml(`<div>前<img src="https://example.com/x.png">後</div>${IMG}`);
    expect(document.images.length).toBe(antes);
  });
});

describe("insertarImagen", () => {
  it("en medio de un párrafo lo parte, deja el cursor detrás y es un paso de deshacer", () => {
    montar("<div>前後</div>");
    cursor(1);
    expect(insertarImagen(SRC, "foto", "50")).toBe("ok");
    expect(html()).toBe(`<div>前</div>${img("a-centro", "50", "foto")}<div>後</div>`);
    expect(sel().$from.parent.textContent).toBe("後");
    expect(sel().$from.parentOffset).toBe(0);
    deshacer();
    expect(html()).toBe("<div>前後</div>");
  });

  it("al principio no deja un párrafo vacío delante; al final, sí uno detrás", () => {
    montar("<div>前</div>");
    cursor(0);
    insertarImagen(SRC);
    expect(html()).toBe(`${IMG}<div>前</div>`);
    montar("<div>前</div>");
    cursor(1);
    insertarImagen(SRC);
    expect(html()).toBe(`<div>前</div>${IMG}<div><br></div>`);
  });

  it("no parte una palabra con furigana y sustituye la selección", () => {
    montar("<div><ruby>今日<rt>きょう</rt></ruby>は</div>");
    cursor(1);
    insertarImagen(SRC);
    expect(html()).toBe(`<div><ruby>今日<rt>きょう</rt></ruby></div>${IMG}<div>は</div>`);
    montar("<div>前中後</div>");
    seleccionPM(2, 3);
    insertarImagen(SRC);
    expect(html()).toBe(`<div>前</div>${IMG}<div>後</div>`);
  });

  it("con el gapcursor va ahí y con una imagen seleccionada, detrás de ella", () => {
    montar(`${IMG}<div>後</div>`);
    hueco(0);
    insertarImagen(SRC, "", "25");
    expect(html()).toBe(`${img("a-centro", "25")}${IMG}<div>後</div>`);
    seleccionar(1);
    insertarImagen(SRC, "", "50");
    expect(html()).toBe(`${img("a-centro", "25")}${IMG}${img("a-centro", "50")}<div>後</div>`);
  });

  it("rechaza lo que no es una data URI de imagen", () => {
    montar("<div>前</div>");
    expect(insertarImagen("https://example.com/a.png")).toBe("no-valida");
    expect(html()).toBe("<div>前</div>");
  });
});

describe("infoImagen y ponerImagen", () => {
  it("leen y cambian la imagen seleccionada en un paso de deshacer", () => {
    montar(`<div>前</div>${img("a-centro", "50", "猫")}<div>後</div>`);
    cursor(0);
    expect(infoImagen()).toBeNull();
    expect(ponerImagen("25", "derecha", "犬")).toBe("sin-imagen");
    seleccionar(1);
    expect(infoImagen()).toEqual({ ancho: "50", alineacion: "centro", alt: "猫" });
    expect(ponerImagen("75", "derecha", "犬")).toBe("ok");
    expect(html()).toBe(`<div>前</div>${img("a-derecha", "75", "犬")}<div>後</div>`);
    expect(infoImagen()).toEqual({ ancho: "75", alineacion: "derecha", alt: "犬" });
    deshacer();
    expect(html()).toBe(`<div>前</div>${img("a-centro", "50", "猫")}<div>後</div>`);
  });

  it("con la imagen seleccionada, alinear la alinea a ella; otra vez la deja centrada; justificado no hace nada", () => {
    montar(`<div>前</div>${IMG}<div>後</div>`);
    seleccionar(1);
    expect(alinear("derecha")).toBe("ok");
    expect(html()).toBe(`<div>前</div>${img("a-derecha")}<div>後</div>`);
    expect(formatoSeleccion()!.imagen).toEqual({ ancho: "100", alineacion: "derecha" });
    expect(formatoSeleccion()!.parrafo.alineacion).toBe("derecha");
    expect(alinear("derecha")).toBe("ok");
    expect(html()).toBe(`<div>前</div>${IMG}<div>後</div>`);
    expect(alinear("justificado")).toBe("sin-cambio");
    cursor(0);
    expect(formatoSeleccion()!.imagen).toBeNull();
  });
});

describe("escribir y borrar junto a una imagen", () => {
  it("con la imagen seleccionada, lo escrito va justo detrás y no la borra", () => {
    montar(`<div>前</div>${IMG}<div>後</div>`);
    seleccionar(1);
    escribir("雨");
    expect(html()).toBe(`<div>前</div>${IMG}<div>雨後</div>`);
    montar(`${IMG}${IMG}<div>後</div>`);
    seleccionar(0);
    escribir("雨");
    expect(html()).toBe(`${IMG}<div>雨</div>${IMG}<div>後</div>`);
  });

  it("al empezar a componer con la imagen seleccionada, el cursor pasa detrás de ella", () => {
    montar(`<div>前</div>${IMG}<div>後</div>`);
    seleccionar(1);
    ctx.view.dom.dispatchEvent(new CompositionEvent("compositionstart", { bubbles: true }));
    expect(sel() instanceof NodeSelection).toBe(false);
    expect(sel().$from.parent.textContent).toBe("後");
    expect(sel().$from.parentOffset).toBe(0);
  });

  it("un clic en la imagen la selecciona aunque el editor no tenga el foco", () => {
    montar(`<div>前</div>${IMG}<div>後</div>`);
    cursor(0);
    const bloque = ctx.view.dom.querySelector(".imagen img")!;
    bloque.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0, detail: 1 }));
    expect(sel() instanceof NodeSelection).toBe(true);
    expect(infoImagen()).not.toBeNull();
  });

  it("un doble clic en la imagen pide el diálogo (aviso «propImagen»)", () => {
    const puente = montar(`<div>前</div>${IMG}<div>後</div>`);
    const bloque = ctx.view.dom.querySelector(".imagen img")!;
    bloque.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0, detail: 2 }));
    expect(puente.avisos.some((a) => a.startsWith("propImagen:"))).toBe(true);
  });

  it("con el gapcursor, Retroceso borra la imagen de delante y Supr la de detrás, a la primera", () => {
    montar(`<div>前</div>${IMG}${IMG}<div>後</div>`);
    hueco(2);
    expect(tecla("Backspace")).toBe(true);
    expect(html()).toBe(`<div>前</div>${IMG}<div>後</div>`);
    montar(`${IMG}<div>後</div>`);
    hueco(0);
    expect(tecla("Delete")).toBe(true);
    expect(html()).toBe("<div>後</div>");
  });

  it("borrar la última imagen deja siempre un párrafo al final", () => {
    montar(`<div>前</div>${IMG}<div><br></div>`);
    // el párrafo vacío de detrás se quita con la imagen seleccionada: vuelve a salir uno
    ctx.view.dispatch(ctx.view.state.tr.delete(antesDe(2), ctx.view.state.doc.content.size));
    expect(ctx.view.state.doc.lastChild!.type.name).toBe("paragraph");
  });
});

describe("lo que no es texto", () => {
  it("el recuento, las estadísticas y los usos de los datos no llevan las imágenes", () => {
    montar(`<div><mark data-r="r1">前</mark></div>${IMG}<div>後</div>`);
    expect(htmlSinImagenes(ctx.view.state.doc)).toBe('<div><mark data-r="r1">前</mark></div><div>後</div>');
    expect(datosEstadisticas().documento).not.toContain("<img");
    seleccionPM(1, antesDe(2) + 2);
    expect(datosEstadisticas().seleccion).toContain("後");
    expect(datosEstadisticas().seleccion).not.toContain("<img");
    expect(usosDatos().resaltados).toEqual({ r1: 1 });
  });

  it("el texto plano no lleva la imagen ni su texto alternativo", () => {
    montar(`<div>前</div>${img("a-centro", "50", "猫")}<div>後</div>`);
    expect(textoPlanoDe(ctx.view.state.doc.content)).toBe("前\n後");
  });
});

describe("pegar", () => {
  const datos = (texto: string, imagen: boolean) =>
    ({
      getData: (t: string) => (t === "text/plain" ? texto : ""),
      items: imagen ? [{ kind: "file", type: "image/png" }] : [],
    }) as unknown as DataTransfer;

  it("una <img> suelta se descarta, de internet o en data URI, y el texto se queda", () => {
    montar("<div>ああ</div>");
    cursor(1);
    pegarHtml(ctx.view, `<p>前<img src="https://example.com/a.png">中<img src="${SRC}">後</p>`);
    expect(html()).toBe("<div>あ前中後あ</div>");
  });

  it("el bloque de imagen copiado del editor se pega entero", () => {
    montar("<div>ああ</div>");
    cursor(1);
    pegarHtml(ctx.view, `<div>前</div>${img("a-derecha", "25", "x")}<div>後</div>`);
    expect(html()).toBe(`<div>あ前</div>${img("a-derecha", "25", "x")}<div>後あ</div>`);
  });

  it("es una imagen si no trae texto y trae un archivo de imagen o solo una <img>", () => {
    expect(esPegarImagen(datos("", true), "")).toBe(true);
    expect(esPegarImagen(datos("", false), '<img src="https://example.com/a.png">')).toBe(true);
    expect(esPegarImagen(datos("texto de Word", true), "<p>texto de Word</p>")).toBe(false);
    expect(esPegarImagen(datos("", false), `<div class="imagen a-centro"><img class="w-50" src="${SRC}"></div>`)).toBe(false);
    expect(esPegarImagen(datos("", false), "")).toBe(false);
    expect(esPegarImagen(null, "")).toBe(false);
  });
});

describe("modo página con una imagen", () => {
  it("el bloque sin letras es una sola línea del alto de la imagen, que no se parte", () => {
    expect(agruparLineas([], 100, 400)).toEqual([{ a: 0, b: 300, texto: "", nodo: null, ini: 0 }]);
    const lineas = [
      { i: 0, n: 1, bloque: 0, arriba: 0, abajo: 60, forzado: false, margen: 0, huerfanas: 1, viudas: 1 },
      { i: 0, n: 1, bloque: 1, arriba: 60, abajo: 140, forzado: false, margen: 0, huerfanas: 1, viudas: 1 },
    ];
    expect(repartir(lineas, 100)).toEqual({ paginas: [0, 1], p0: [0, 60] });
  });

  it("una imagen que empieza hoja se empuja con relleno, como un párrafo", () => {
    const hoja = { alto: 100, margen: 10, util: 80 };
    const lineas = [{ bloque: 0, i: 0, arriba: 0 }, { bloque: 1, i: 0, arriba: 60 }];
    const unidades = [{ esParrafo: true, T: 0, relleno: 0 }, { esParrafo: true, T: 60, relleno: 0 }];
    const { quiere } = planDeEmpujes(lineas, [0, 1], [0, 60], unidades, hoja);
    expect(quiere.get(1)!.relleno).toBeGreaterThan(0);
    expect(quiere.get(1)!.franjas).toHaveLength(0);
  });
});
