// Tablas: el HTML y la lectura, insertar y editar, las teclas en una tabla y junto a ella, lo que no va en una celda,
// pegar, copiar, el texto plano, el párrafo del final y las letras de las celdas. Y el texto de las celdas: «Añadir
// furigana» por párrafos, la búsqueda con cortes, el análisis, usosDatos, la selección de celdas y las conversiones.
import { baseKeymap } from "@tiptap/pm/commands";
import { GapCursor } from "@tiptap/pm/gapcursor";
import { undo } from "@tiptap/pm/history";
import { AllSelection, NodeSelection, TextSelection } from "@tiptap/pm/state";
import { CellSelection } from "@tiptap/pm/tables";
import { describe, expect, it, vi } from "vitest";
import { datosAnalisis } from "../src/analisis";
import { buscar, coincidenciasEnTexto, reemplazarTodo, textoDelDoc } from "../src/busqueda";
import { ctx, enTabla } from "../src/contexto";
import { ACCIONES_TABLA, COLUMNAS_MAX, FILAS_MAX } from "../src/esquema";
import { formatear, formatoSeleccion, quitarFormato, usosDatos } from "../src/formato";
import { estadoMenu, htmlDeLaSeleccion, pedirSeleccionFurigana, terminarPedidoFurigana } from "../src/furigana";
import { aplicarConversion, textosParaConvertir } from "../src/herramientas";
import { insertarImagen } from "../src/imagen";
import { alinear, introEnListaVacia, parrafosDeSeleccion, retrocesoEnLista } from "../src/parrafo";
import { fragmentoDeWindows, pegarHtml, pluginPegado, textoPlanoDe } from "../src/pegado";
import { letraDePos, posDeLetra, rangoDeLetras, totalLetras } from "../src/posiciones";
import { insertarSalto } from "../src/salto";
import { docDeHtml, htmlDe } from "../src/serializar";
import { editarTabla, insertarTabla } from "../src/tabla";
import { pluginsTeclas } from "../src/teclas";
import { html, montar, sel } from "./montar";

const SRC = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";
const IMG = `<div class="imagen a-centro"><img class="w-100" src="${SRC}" alt=""></div>`;
/** Una tabla con el HTML que guarda el editor: un párrafo por celda (vacío, con su <br>). */
const T = (filas: string[][]) =>
  "<table><tbody>" +
  filas.map((f) => "<tr>" + f.map((c) => `<td><div>${c || "<br>"}</div></td>`).join("") + "</tr>").join("") +
  "</tbody></table>";
const T22 = T([["a", "b"], ["c", "d"]]);

const doc = () => ctx.view.state.doc;
const deshacer = () => undo(ctx.view.state, ctx.view.dispatch);
/** Los bloques de la raíz: el texto de cada párrafo, «imagen», «salto» o «tabla». */
const bloques = () => {
  const out: string[] = [];
  doc().forEach((n) => out.push(n.type.name === "paragraph" ? n.textContent : n.type.name));
  return out;
};
/** El texto de cada tabla: filas → celdas, con los párrafos de una celda unidos con «|». */
const tablas = () => {
  const out: string[][][] = [];
  doc().forEach((t) => {
    if (t.type.name !== "tabla") return;
    const filas: string[][] = [];
    t.forEach((f) => {
      const celdas: string[] = [];
      f.forEach((c) => {
        const ps: string[] = [];
        c.forEach((p) => ps.push(p.textContent));
        celdas.push(ps.join("|"));
      });
      filas.push(celdas);
    });
    out.push(filas);
  });
  return out;
};
/** La posición de la celda [fila, celda] de la tabla t (delante de la celda). */
function posCelda(t: number, f: number, c: number): number {
  let n = -1, pos = -1;
  doc().forEach((b, desde) => {
    if (b.type.name !== "tabla" || ++n !== t) return;
    pos = desde + 1;
    for (let k = 0; k < f; k++) pos += b.child(k).nodeSize;
    pos += 1;
    for (let k = 0; k < c; k++) pos += b.child(f).child(k).nodeSize;
  });
  return pos;
}
/** El cursor al principio (o al final) del texto de una celda de la primera tabla. */
function enCelda(f: number, c: number, alFinal = false): void {
  const pos = posCelda(0, f, c);
  const celda = doc().nodeAt(pos)!;
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), alFinal ? pos + celda.nodeSize - 2 : pos + 2)));
}
/** [fila, celda] del cursor, o null fuera de una tabla. */
function celdaDelCursor(): [number, number] | null {
  const $h = sel().$head;
  for (let d = $h.depth; d > 0; d--) if ($h.node(d).type.name === "celda") return [$h.index(d - 2), $h.index(d - 1)];
  return null;
}
/** El cursor delante del bloque i de la raíz (posición entre bloques). */
function antesDe(i: number): number {
  let pos = 0;
  for (let k = 0; k < i; k++) pos += doc().child(k).nodeSize;
  return pos;
}
const alPrincipioDe = (i: number) => ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), antesDe(i) + 1)));
const alFinalDe = (i: number) =>
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), antesDe(i) + doc().child(i).nodeSize - 1)));
function tecla(key: string, opciones: KeyboardEventInit = {}): boolean {
  const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...opciones });
  return !!ctx.view.someProp("handleKeyDown", (f) => f(ctx.view, e));
}
const escribir = (texto: string) => ctx.view.dispatch(ctx.view.state.tr.insertText(texto));

describe("el HTML de la tabla", () => {
  it("vuelve igual: celdas vacías con <br>, varios párrafos, formato, ruby, listas, enlaces y estilos", () => {
    const h =
      "<div>前</div><table><tbody><tr>" +
      '<td><div>一</div><div class="e-titulo1">二</div></td><td><div><br></div></td></tr><tr>' +
      '<td><div class="n-cifras">三</div><div class="n-cifras">四</div></td>' +
      '<td><div><b>五</b><ruby>日本<rt>にほん</rt></ruby><a href="https://example.com/">六</a></div></td>' +
      "</tr></tbody></table><div>後</div>";
    montar(h);
    expect(html()).toBe(h);
  });

  it("una tabla al final lleva un párrafo vacío detrás, para seguir escribiendo", () => {
    montar("<div>前</div>" + T22);
    expect(bloques()).toEqual(["前", "tabla", ""]);
    expect(html()).toBe("<div>前</div>" + T22 + "<div><br></div>");
  });

  it("el <table> no queda dentro de un párrafo ni deja uno vacío delante, también con texto suelto", () => {
    montar("<div>前</div>" + T22 + "<div>後</div>");
    expect(bloques()).toEqual(["前", "tabla", "後"]);
    montar("前" + T22 + "後");
    expect(bloques()).toEqual(["前", "tabla", "後"]);
  });

  it("descarta colspan, rowspan, style, clases, caption y colgroup; th es una celda y las filas se completan", () => {
    montar(
      '<table class="MsoTable" style="width:100%"><caption>題</caption><colgroup><col width="50"></colgroup>' +
        '<thead><tr><th colspan="2" style="color:red">A</th></tr></thead>' +
        '<tbody><tr><td rowspan="2">b</td><td class="x" width="9">c</td></tr></tbody>' +
        "<tfoot><tr><td>e</td><td>f</td></tr></tfoot></table>",
    );
    expect(tablas()).toEqual([[["A", ""], ["b", "c"], ["e", "f"]]]);
    expect(html()).not.toContain("colspan");
    expect(html()).not.toContain("rowspan");
    expect(html()).not.toContain("題");
    expect(html()).toContain("<td><div>A</div></td><td><div><br></div></td>");
  });

  it("aplana lo que no va en una celda: una tabla dentro pasa a ser sus párrafos y la imagen y el salto se quitan", () => {
    montar(
      "<table><tbody><tr><td><div>a</div>" +
        '<table><tbody><tr><td>x</td><td><div>y</div></td></tr><tr><td></td><td><b>z</b></td></tr></tbody></table>' +
        `<div class="salto"></div>${IMG}<div>b</div></td></tr></tbody></table>`,
    );
    expect(tablas()).toEqual([[["a|x|y|z|b"]]]);
    expect(html()).not.toContain("imagen");
    expect(html()).not.toContain("salto");
    expect(html()).toContain("<div><b>z</b></div>");
  });

  it("una palabra con furigana de una celda lleva el formato entero, como fuera", () => {
    montar("<table><tbody><tr><td><div><ruby><b>日</b>本<rt>にほん</rt></ruby></div></td></tr></tbody></table>");
    expect(html()).toContain("<td><div><b><ruby>日本<rt>にほん</rt></ruby></b></div></td>");
  });
});

describe("insertarTabla", () => {
  it("al principio, en medio y al final de un párrafo, sin un párrafo vacío delante y con uno detrás", () => {
    montar("<div>前後</div>");
    enCeldaOCursor(1);
    expect(insertarTabla(2, 3)).toBe("ok");
    expect(bloques()).toEqual(["前", "tabla", "後"]);
    expect(tablas()).toEqual([[["", "", ""], ["", "", ""]]]);
    expect(celdaDelCursor()).toEqual([0, 0]);
    montar("<div>前後</div>");
    enCeldaOCursor(0);
    insertarTabla(1, 1);
    expect(bloques()).toEqual(["tabla", "前後"]);
    montar("<div>前後</div>");
    enCeldaOCursor(2);
    insertarTabla(1, 1);
    expect(bloques()).toEqual(["前後", "tabla", ""]);
  });

  it("con selección la sustituye; junto a una palabra con furigana no la parte", () => {
    montar("<div>一二三</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), 2, 3)));
    insertarTabla(1, 2);
    expect(bloques()).toEqual(["一", "tabla", "三"]);
    montar("<div><ruby>日本<rt>にほん</rt></ruby>語</div>");
    enCeldaOCursor(2); // dentro de la palabra
    insertarTabla(1, 1);
    expect(bloques()).toEqual(["日本", "tabla", "語"]);
    expect(html()).toContain("<ruby>日本<rt>にほん</rt></ruby></div><table>");
  });

  it("en el gapcursor va ahí, con un párrafo detrás; con una imagen seleccionada, detrás de ella", () => {
    montar(IMG + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(new GapCursor(doc().resolve(0))));
    expect(insertarTabla(1, 2)).toBe("ok");
    expect(bloques()).toEqual(["tabla", "", "imagen", "後"]);
    expect(celdaDelCursor()).toEqual([0, 0]);
    montar("<div>前</div>" + IMG + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(NodeSelection.create(doc(), antesDe(1))));
    insertarTabla(1, 2);
    expect(bloques()).toEqual(["前", "imagen", "tabla", "後"]);
  });

  it("en una celda responde «en-tabla» y fuera de los límites «no-valida», sin tocar nada", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 0);
    const antes = html();
    expect(insertarTabla(2, 2)).toBe("en-tabla");
    alPrincipioDe(1);
    for (const [f, c] of [[0, 3], [FILAS_MAX + 1, 3], [3, 0], [3, COLUMNAS_MAX + 1], [2.5, 3], ["3", 3]] as [number, number][]) {
      expect(insertarTabla(f, c)).toBe("no-valida");
    }
    expect(html()).toBe(antes);
    expect(insertarTabla(FILAS_MAX, COLUMNAS_MAX)).toBe("ok");
    expect(tablas()[1].length).toBe(50);
    expect(tablas()[1][0].length).toBe(10);
  });

  it("es un paso de deshacer", () => {
    montar("<div>前後</div>");
    enCeldaOCursor(1);
    insertarTabla(3, 3);
    deshacer();
    expect(html()).toBe("<div>前後</div>");
  });
});

/** El cursor delante de la letra n del primer párrafo (sin tablas delante). */
function enCeldaOCursor(n: number): void {
  ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), posDeLetra(doc(), n))));
}

describe("editarTabla", () => {
  const casos: Record<string, string[][]> = {
    "fila-antes": [["", ""], ["a", "b"], ["c", "d"]],
    "fila-despues": [["a", "b"], ["", ""], ["c", "d"]],
    "columna-antes": [["", "a", "b"], ["", "c", "d"]],
    "columna-despues": [["a", "", "b"], ["c", "", "d"]],
    "borrar-fila": [["c", "d"]],
    "borrar-columna": [["b"], ["d"]],
  };
  it("las siete acciones, cada una en un paso de deshacer", () => {
    expect(ACCIONES_TABLA).toEqual([...Object.keys(casos), "borrar-tabla"]);
    for (const [accion, esperado] of Object.entries(casos)) {
      montar("<div>前</div>" + T22 + "<div>後</div>");
      enCelda(0, 0);
      expect(editarTabla(accion)).toBe("ok");
      expect(tablas()).toEqual([esperado]);
      deshacer();
      expect(tablas()).toEqual([[["a", "b"], ["c", "d"]]]);
    }
    montar("<div>前</div>" + T22 + "<div>後</div>");
    enCelda(1, 1);
    expect(editarTabla("borrar-tabla")).toBe("ok");
    expect(bloques()).toEqual(["前", "後"]);
    expect(sel().$head.parent.textContent).toBe("後");
    expect(sel().$head.parentOffset).toBe(0);
    deshacer();
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]]]);
  });

  it("borrar la única fila o la única columna borra la tabla", () => {
    montar(T([["a", "b"]]) + "<div>後</div>");
    enCelda(0, 1);
    expect(editarTabla("borrar-fila")).toBe("ok");
    expect(bloques()).toEqual(["後"]);
    montar(T([["a"], ["b"]]) + "<div>後</div>");
    enCelda(1, 0);
    expect(editarTabla("borrar-columna")).toBe("ok");
    expect(bloques()).toEqual(["後"]);
  });

  it("con una selección de celdas, borrar fila borra todas sus filas", () => {
    montar(T([["a", "b"], ["c", "d"], ["e", "f"]]) + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(CellSelection.create(doc(), posCelda(0, 0, 0), posCelda(0, 1, 1))));
    expect(editarTabla("borrar-fila")).toBe("ok");
    expect(tablas()).toEqual([[["e", "f"]]]);
  });

  it("no pasa de 10 columnas; fuera de una tabla, «sin-tabla»; una acción que no existe, «no-valida»", () => {
    montar(T([Array.from({ length: 10 }, (_, i) => String(i))]) + "<div>後</div>");
    enCelda(0, 9);
    expect(editarTabla("columna-despues")).toBe("no-valida");
    expect(editarTabla("columna-antes")).toBe("no-valida");
    expect(tablas()[0][0].length).toBe(10);
    expect(editarTabla("fila-despues")).toBe("ok");
    expect(editarTabla("otra")).toBe("no-valida");
    alPrincipioDe(1);
    expect(editarTabla("fila-despues")).toBe("sin-tabla");
  });
});

describe("las teclas en una tabla", () => {
  it("Tab y Mayús+Tab pasan de celda y eligen su contenido; en la primera, Mayús+Tab no saca el foco", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 0);
    expect(tecla("Tab")).toBe(true);
    expect(celdaDelCursor()).toEqual([0, 1]);
    expect(doc().textBetween(sel().from, sel().to)).toBe("b");
    expect(tecla("Tab")).toBe(true);
    expect(celdaDelCursor()).toEqual([1, 0]);
    expect(tecla("Tab", { shiftKey: true })).toBe(true);
    expect(tecla("Tab", { shiftKey: true })).toBe(true);
    expect(celdaDelCursor()).toEqual([0, 0]);
    expect(doc().textBetween(sel().from, sel().to)).toBe("a");
    expect(tecla("Tab", { shiftKey: true })).toBe(true);
    expect(celdaDelCursor()).toEqual([0, 0]);
  });

  it("Tab en la última celda añade una fila, que es su propio paso de deshacer", () => {
    montar(T22 + "<div>後</div>");
    enCelda(1, 1, true);
    escribir("x");
    expect(tecla("Tab")).toBe(true);
    expect(tablas()).toEqual([[["a", "b"], ["c", "dx"], ["", ""]]]);
    expect(celdaDelCursor()).toEqual([2, 0]);
    deshacer();
    expect(tablas()).toEqual([[["a", "b"], ["c", "dx"]]]);
    deshacer();
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]]]);
  });

  it("fuera de una tabla, Tab no hace nada", () => {
    montar("<div>前</div>" + T22);
    alPrincipioDe(0);
    expect(tecla("Tab")).toBe(false);
    expect(tecla("Tab", { shiftKey: true })).toBe(false);
  });

  it("Retroceso detrás de una tabla va a la última celda sin borrar nada; quita el párrafo vacío si no es el último", () => {
    montar(T22 + "<div>後</div>");
    alPrincipioDe(1);
    expect(tecla("Backspace")).toBe(true);
    expect(celdaDelCursor()).toEqual([1, 1]);
    expect(sel().$head.parentOffset).toBe(1);
    expect(bloques()).toEqual(["tabla", "後"]);
    montar(T22 + "<div><br></div><div>後</div>");
    alPrincipioDe(1);
    tecla("Backspace");
    expect(bloques()).toEqual(["tabla", "後"]);
    expect(celdaDelCursor()).toEqual([1, 1]);
    montar(T22 + "<div><br></div>");
    alPrincipioDe(1);
    tecla("Backspace");
    expect(bloques()).toEqual(["tabla", ""]);
    montar(T22 + "<div><br></div>" + T22);
    alPrincipioDe(1);
    tecla("Backspace");
    expect(bloques()).toEqual(["tabla", "", "tabla", ""]);
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]], [["a", "b"], ["c", "d"]]]);
  });

  it("Supr delante de una tabla va a la primera celda sin borrar nada; quita el párrafo vacío de delante", () => {
    montar("<div>前</div>" + T22);
    alFinalDe(0);
    expect(tecla("Delete")).toBe(true);
    expect(celdaDelCursor()).toEqual([0, 0]);
    expect(sel().$head.parentOffset).toBe(0);
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]]]);
    montar("<div><br></div>" + T22 + "<div>後</div>");
    alPrincipioDe(0);
    tecla("Delete");
    expect(bloques()).toEqual(["tabla", "後"]);
    expect(celdaDelCursor()).toEqual([0, 0]);
  });

  it("con el gapcursor delante de una tabla, Supr y Retroceso entran en ella", () => {
    montar(T22 + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(new GapCursor(doc().resolve(0))));
    expect(tecla("Delete")).toBe(true);
    expect(celdaDelCursor()).toEqual([0, 0]);
    montar(T22 + T22 + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.setSelection(new GapCursor(doc().resolve(antesDe(1)))));
    expect(tecla("Backspace")).toBe(true);
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]], [["a", "b"], ["c", "d"]]]);
    expect(celdaDelCursor()).toEqual([1, 1]);
  });

  it("Retroceso al principio de una celda y Supr al final no salen de ella", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 1);
    expect(tecla("Backspace")).toBe(false);
    expect(baseKeymap.Backspace(ctx.view.state, ctx.view.dispatch)).toBe(false);
    enCelda(0, 0, true);
    expect(tecla("Delete")).toBe(false);
    expect(baseKeymap.Delete(ctx.view.state, ctx.view.dispatch)).toBe(false);
    expect(tablas()).toEqual([[["a", "b"], ["c", "d"]]]);
  });

  it("Intro en un elemento vacío de una lista y Retroceso al principio de uno salen de la lista, también en una celda", () => {
    montar('<table><tbody><tr><td><div class="l-disco">一</div><div class="l-disco"><br></div></td></tr></tbody></table>');
    enCelda(0, 0, true);
    expect(introEnListaVacia(ctx.view.state, ctx.view.dispatch)).toBe(true);
    expect(html()).toContain('<td><div class="l-disco">一</div><div><br></div></td>');
    enCelda(0, 0);
    expect(retrocesoEnLista(ctx.view.state, ctx.view.dispatch)).toBe(true);
    expect(html()).toContain("<td><div>一</div><div><br></div></td>");
  });

  it("Retroceso en un elemento de lista detrás de una tabla quita antes la viñeta", () => {
    montar(T22 + '<div class="l-disco">後</div>');
    alPrincipioDe(1);
    expect(tecla("Backspace")).toBe(false);
  });
});

describe("lo que no va en una celda", () => {
  it("insertarSalto e insertarImagen responden «en-tabla» y no parten la tabla", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 0, true);
    expect(insertarSalto()).toBe("en-tabla");
    expect(insertarImagen(SRC)).toBe("en-tabla");
    expect(bloques()).toEqual(["tabla", "後"]);
    alPrincipioDe(1);
    expect(insertarSalto()).toBe("ok");
  });

  it("Ctrl+Intro en una celda avisa y no hace nada más", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 0, true);
    const aviso = vi.fn();
    (window as unknown as { avisoTemporal: unknown }).avisoTemporal = aviso;
    const e = new KeyboardEvent("keydown", { key: "Enter", code: "Enter", ctrlKey: true, bubbles: true, cancelable: true });
    expect(pluginsTeclas[0].props.handleKeyDown!.call(pluginsTeclas[0], ctx.view, e)).toBe(true);
    expect(aviso).toHaveBeenCalledWith("No se puede poner un salto de página dentro de una tabla");
    expect(bloques()).toEqual(["tabla", "後"]);
  });

  it("estadoMenu y enTabla dicen si el cursor está en una tabla", () => {
    montar(T22 + "<div>後</div>");
    enCelda(1, 0);
    expect(estadoMenu().tabla).toBe(true);
    expect(enTabla()).toBe(true);
    alPrincipioDe(1);
    expect(estadoMenu().tabla).toBe(false);
  });
});

describe("pegar", () => {
  it("en una celda, una tabla pasa a ser párrafos y no añade columnas", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 0, true);
    pegarHtml(ctx.view, "<table><tr><td>x</td><td>y</td></tr><tr><td>z</td><td></td></tr></table>");
    expect(tablas()).toEqual([[["ax|y|z", "b"], ["c", "d"]]]);
  });

  it("en una celda, la imagen y el salto se quitan y la tabla no se parte; varios párrafos con lista y título entran", () => {
    montar(T22 + "<div>後</div>");
    enCelda(0, 1, true);
    pegarHtml(ctx.view, `<div>1</div><div class="salto"></div>${IMG}<div class="e-titulo1">2</div><div class="n-cifras">3</div><div>4</div>`);
    expect(bloques()).toEqual(["tabla", "後"]);
    expect(tablas()).toEqual([[["a", "b1|2|3|4"], ["c", "d"]]]);
    expect(html()).toContain('<div class="e-titulo1">2</div><div class="n-cifras">3</div><div>4</div></td>');
  });

  it("fuera, una tabla entra entera entre dos párrafos, sin dejar uno vacío delante", () => {
    for (const [n, esperado] of [[0, ["tabla", "前後"]], [1, ["前", "tabla", "後"]], [2, ["前後", "tabla", ""]]] as const) {
      montar("<div>前後</div>");
      enCeldaOCursor(n);
      pegarHtml(ctx.view, T([["x", "y"]]));
      expect(bloques()).toEqual(esperado);
      expect(tablas()).toEqual([[["x", "y"]]]);
    }
    montar("<div>前後</div>");
    enCeldaOCursor(1);
    pegarHtml(ctx.view, "<div>一</div>" + T([["x"]]) + "<div>二</div>");
    expect(bloques()).toEqual(["前一", "tabla", "二後"]);
  });

  it("una tabla de Word entra limpia, sin celdas combinadas y con sus filas completas", () => {
    montar("<div>前後</div>");
    enCeldaOCursor(1);
    const word =
      "<html><body><!--StartFragment--><table class=MsoTableGrid border=1 style='border-collapse:collapse'>\r\n" +
      "<tr><td width=100 style='border:solid'><p class=MsoNormal>一<o:p></o:p></p></td>\r\n" +
      "<td colspan=2><p class=MsoNormal><b>二</b></p></td></tr>\r\n" +
      "<tr><td>三</td><td>四</td><td>五</td></tr></table><!--EndFragment--></body></html>";
    pegarHtml(ctx.view, fragmentoDeWindows(word));
    expect(bloques()).toEqual(["前", "tabla", "後"]);
    expect(tablas()).toEqual([[["一", "二", ""], ["三", "四", "五"]]]);
    expect(html()).not.toMatch(/Mso|style|colspan|width/);
    expect(html()).toContain("<td><div><b>二</b></div></td>");
  });
});

describe("copiar y el texto plano", () => {
  it("el texto plano de una tabla: una línea por fila, tabulador entre celdas y los párrafos de una celda con un espacio", () => {
    montar(
      "<div>前</div><table><tbody><tr><td><div>一</div><div>二</div></td><td><div>三<br>四</div></td></tr>" +
        "<tr><td><div><ruby>日本<rt>にほん</rt></ruby></div></td><td><div><br></div></td></tr></tbody></table><div>後</div>",
    );
    expect(textoPlanoDe(doc().content)).toBe("前\n一 二\t三 四\n日本\t\n後");
  });

  it("copiar una selección de celdas da una tabla con esas celdas; cortar las vacía", () => {
    for (const cortar of [false, true]) {
      montar(T([["a", "b", "c"], ["d", "e", "f"]]) + "<div>後</div>");
      ctx.view.dispatch(ctx.view.state.tr.setSelection(CellSelection.create(doc(), posCelda(0, 0, 1), posCelda(0, 1, 2))));
      // jsdom no tiene DataTransfer ni ClipboardEvent: un portapapeles falso con lo que usa copiarCeldas.
      const guardado: Record<string, string> = {};
      const datos = { setData: (t: string, v: string) => (guardado[t] = v), getData: (t: string) => guardado[t] ?? "" };
      const e = Object.assign(new Event(cortar ? "cut" : "copy", { cancelable: true }), { clipboardData: datos }) as unknown as ClipboardEvent;
      const manejar = pluginPegado.props.handleDOMEvents![cortar ? "cut" : "copy"]!;
      expect(manejar.call(pluginPegado, ctx.view, e)).toBe(true);
      expect(datos.getData("text/html")).toBe(T([["b", "c"], ["e", "f"]]));
      expect(datos.getData("text/plain")).toBe("b\tc\ne\tf");
      expect(tablas()).toEqual([cortar ? [["a", "", ""], ["d", "", ""]] : [["a", "b", "c"], ["d", "e", "f"]]]);
    }
  });
});

describe("el resto", () => {
  it("el documento acaba siempre en un párrafo, también tras borrar el que había detrás de una tabla", () => {
    montar("<div>前</div>" + T22 + "<div>後</div>");
    ctx.view.dispatch(ctx.view.state.tr.delete(antesDe(2), doc().content.size));
    expect(bloques()).toEqual(["前", "tabla", ""]);
  });

  it("las letras (posiciones.ts) recorren las celdas en orden", () => {
    montar("<div>前</div>" + T([["一二", "三"], ["", "四"]]) + "<div>後</div>");
    expect(totalLetras(doc())).toBe(6);
    const r = rangoDeLetras(doc(), 1, 3)!;
    expect(doc().textBetween(r.from, r.to)).toBe("一二");
    expect(letraDePos(doc(), posCelda(0, 0, 1) + 2)).toBe(3);
    expect(doc().textBetween(posDeLetra(doc(), 4), posDeLetra(doc(), 5))).toBe("四");
  });
});

// --- El texto de las celdas (bloque b) ---

/** El párrafo vacío que sigue a una tabla al final del documento. */
const VACIO = "<div><br></div>";
/** El HTML que guarda el editor para un HTML de partida. */
const normal = (h: string) => htmlDe(docDeHtml(h));
/** Lo que hace Python con «Añadir furigana», con un analizador falso: «よみ» en cada tramo de kanji fuera de las etiquetas. */
const furiganarComoPython = (h: string) =>
  h.split(/(<[^>]+>)/).map((t) => (t.startsWith("<") ? t : t.replace(/[一-鿿々]+/g, (k) => `<ruby>${k}<rt>よみ</rt></ruby>`))).join("");
/** Elige las celdas de [f1, c1] a [f2, c2] de la primera tabla. */
const elegirCeldas = (f1: number, c1: number, f2: number, c2: number) =>
  ctx.view.dispatch(ctx.view.state.tr.setSelection(CellSelection.create(doc(), posCelda(0, f1, c1), posCelda(0, f2, c2))));
/** Las palabras con furigana del documento, en orden. */
const rubies = () => [...html().matchAll(/<ruby>(.*?)<rt>/g)].map((m) => m[1]);
/** Añadir furigana entero: pide la selección, «Python» la devuelve y se aplica. */
function anadirFurigana(python = furiganarComoPython): boolean {
  const p = pedirSeleccionFurigana();
  return terminarPedidoFurigana(p.version, python(p.html));
}

describe("«Añadir furigana» por párrafos", () => {
  it("sin selección elige todo con AllSelection; con tablas al principio y al final, la estructura se queda", () => {
    const partida = T([["日本", "語学"], ["", "英語"]]) + "<div>漢字です</div>" + T([["中国", "<b>文</b>"]]);
    montar(partida);
    enCelda(0, 0);
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), sel().from)));
    const p = pedirSeleccionFurigana();
    expect(sel() instanceof AllSelection).toBe(true);
    expect(terminarPedidoFurigana(p.version, furiganarComoPython(p.html))).toBe(true);
    expect(bloques()).toEqual(["tabla", "漢字です", "tabla", ""]);
    expect(tablas()).toEqual([[["日本", "語学"], ["", "英語"]], [["中国", "文"]]]);
    expect(rubies()).toEqual(["日本", "語学", "英語", "漢字", "中国", "文"]);
    expect(html()).toContain("<td><div><b><ruby>文<rt>よみ</rt></ruby></b></div></td>");
    expect(sel().empty).toBe(true);
    deshacer();
    expect(html()).toBe(normal(partida));
  });

  it("cada párrafo conserva su estilo y su formato de párrafo, también en las celdas; las imágenes y los saltos se quedan", () => {
    const partida = `<div class="e-titulo1 a-centro">見出し</div>` + IMG +
      `<table><tbody><tr><td><div class="n-cifras">一番</div><div class="n-cifras">二番</div></td></tr></tbody></table>` +
      `<div class="salto"></div><div data-s="r1">最後</div>`;
    montar(partida);
    expect(anadirFurigana()).toBe(true);
    expect(html()).toContain(`<div class="e-titulo1 a-centro"><ruby>見出<rt>よみ</rt></ruby>し</div>`);
    expect(html()).toContain(`<td><div class="n-cifras"><ruby>一番<rt>よみ</rt></ruby></div><div class="n-cifras"><ruby>二番<rt>よみ</rt></ruby></div></td>`);
    expect(html()).toContain(`<div data-s="r1"><ruby>最後<rt>よみ</rt></ruby></div>`);
    expect(bloques()).toEqual(["見出し", "imagen", "tabla", "salto", "最後"]);
  });

  it("con una selección parcial, solo cambia lo elegido de cada párrafo", () => {
    montar("<div>前の漢字</div>" + T([["日本", "語学"]]) + "<div>後の漢字</div>");
    // De «漢字» del primer párrafo a «後» del último, con la tabla en medio.
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), 3, doc().content.size - 4)));
    expect(doc().textBetween(sel().from, sel().to)).toBe("漢字日本語学後");
    expect(anadirFurigana()).toBe(true);
    expect(bloques()).toEqual(["前の漢字", "tabla", "後の漢字"]);
    expect(rubies()).toEqual(["漢字", "日本", "語学", "後"]);
  });

  it("si Python no da los mismos párrafos, no se aplica y responde como si el texto hubiera cambiado", () => {
    const partida = "<div>一</div>" + T22;
    montar(partida);
    expect(anadirFurigana((h) => h + "<div>de más</div>")).toBe(false);
    expect(html()).toBe(normal(partida));
    expect(anadirFurigana((h) => h.replace("<div>一</div>", ""))).toBe(false);
    expect(html()).toBe(normal(partida));
  });

  it("con una selección de celdas, solo en las celdas elegidas; las estadísticas ven solo esas celdas", () => {
    montar(T([["日本", "中国", "韓国"], ["英語", "仏語", "独語"]]));
    elegirCeldas(0, 0, 1, 0);
    expect(htmlDeLaSeleccion()).toBe(T([["日本"], ["英語"]]));
    expect(anadirFurigana()).toBe(true);
    expect(rubies()).toEqual(["日本", "英語"]);
    expect(tablas()).toEqual([[["日本", "中国", "韓国"], ["英語", "仏語", "独語"]]]);
  });
});

describe("búsqueda entre celdas", () => {
  it("coincidenciasEnTexto descarta lo que cruza un corte y sigue buscando desde la letra siguiente", () => {
    expect(coincidenciasEnTexto("日本語学", "本語", null, undefined, [2])).toEqual([]);
    expect(coincidenciasEnTexto("日本語学日本語学", "本語", null, undefined, [2])).toEqual([{ a: 5, b: 7 }]);
    // «ああ» de «a|aaa»: la primera cruza el corte; la de la letra siguiente vale.
    expect(coincidenciasEnTexto("ああああ", "ああ", null, undefined, [1])).toEqual([{ a: 1, b: 3 }]);
    // Empezar o acabar justo en el corte vale.
    expect(coincidenciasEnTexto("日本語学", "日本", null, undefined, [2])).toEqual([{ a: 0, b: 2 }]);
    expect(coincidenciasEnTexto("日本語学", "語学", null, undefined, [2])).toEqual([{ a: 2, b: 4 }]);
  });

  it("los cortes: donde empieza cada celda y detrás de cada tabla", () => {
    montar("<div>前</div>" + T([["日本", "語学"], ["", "英"]]) + "<div>後</div>");
    expect(textoDelDoc(doc())).toEqual({ texto: "前日本語学英後", cortes: [1, 3, 5, 5, 6] });
  });

  it("una coincidencia no cruza de una celda a otra ni de la tabla a lo de detrás; dentro de un párrafo sí", () => {
    montar(T([["日本", "語学"]]) + "<div>学生、日本語学</div>");
    expect(buscar("本語")).toEqual({ total: 1, indice: 1 });
    expect(doc().textBetween(sel().from, sel().to)).toBe("本語");
    expect(sel().$from.parent === doc().lastChild).toBe(true);
    expect(buscar("学学").total).toBe(0);
  });

  it("«Reemplazar todo» en párrafos y celdas conserva la estructura y es un paso de deshacer", () => {
    const partida = "<div>日本</div>" + T([["日本", "語"], ["日本と日本", ""]]) + "<div>日本</div>";
    montar(partida);
    expect(reemplazarTodo("日本", "にっぽん")).toBe(5);
    expect(bloques()).toEqual(["にっぽん", "tabla", "にっぽん"]);
    expect(tablas()).toEqual([[["にっぽん", "語"], ["にっぽんとにっぽん", ""]]]);
    expect(reemplazarTodo("語", "")).toBe(1);
    expect(tablas()).toEqual([[["にっぽん", ""], ["にっぽんとにっぽん", ""]]]);
    deshacer();
    deshacer();
    expect(html()).toBe(normal(partida));
  });
});

describe("el resto del texto de las celdas", () => {
  it("datosAnalisis corta en cada párrafo, también en los de las celdas, con las mismas letras que posiciones.ts", () => {
    montar("<div>前<br>中</div>" + T([["日本", "語学"], ["", "英<br>語"]]) + "<div>後</div>");
    const d = datosAnalisis();
    expect(d.texto).toBe("前中日本語学英語後");
    expect(d.cortes).toEqual([1, 2, 4, 6, 7, 8]);
    expect(d.texto.length).toBe(totalLetras(doc()));
  });

  it("usosDatos cuenta los estilos y el sombreado de los párrafos de las celdas", () => {
    montar(`<div class="e-cita" data-s="r1">一</div><table><tbody><tr><td><div class="e-cita">二</div>` +
      `<div data-s="r1">三</div></td><td><div class="e-nota">四<mark data-r="r2">五</mark></div></td></tr></tbody></table>`);
    expect(usosDatos()).toEqual({ resaltados: { r1: 2, r2: 1 }, colores: {}, estilos: { cita: 2, nota: 1 } });
  });

  it("formato de carácter, «Quitar formato» y la barra con una selección de celdas: solo las celdas elegidas", () => {
    montar(T([["一", "二", "三"], ["四", "五", "六"]]));
    elegirCeldas(0, 0, 1, 0);
    expect(formatear("negrita")).toBe("ok");
    expect(html()).toBe(T([["<b>一</b>", "二", "三"], ["<b>四</b>", "五", "六"]]) + VACIO);
    expect(formatoSeleccion()!.negrita).toBe(true);
    elegirCeldas(0, 0, 0, 1);
    expect(formatoSeleccion()!.negrita).toBe(false);
    expect(formatear("negrita")).toBe("ok");
    expect(html()).toBe(T([["<b>一</b>", "<b>二</b>", "三"], ["<b>四</b>", "五", "六"]]) + VACIO);
    elegirCeldas(0, 1, 1, 1);
    expect(quitarFormato()).toBe("ok");
    expect(html()).toBe(T([["<b>一</b>", "二", "三"], ["<b>四</b>", "五", "六"]]) + VACIO);
  });

  it("formato de párrafo con una selección de celdas: solo los párrafos de las celdas elegidas", () => {
    montar("<div>前</div>" + T([["一", "二"], ["三", "四"]]));
    elegirCeldas(0, 1, 1, 1);
    expect(parrafosDeSeleccion().map(({ n }) => n.textContent)).toEqual(["二", "四"]);
    expect(alinear("centro")).toBe("ok");
    expect(html()).toContain(`<tr><td><div>一</div></td><td><div class="a-centro">二</div></td></tr>`);
    expect(html()).toContain(`<tr><td><div>三</div></td><td><div class="a-centro">四</div></td></tr>`);
    // Una selección de texto que cruza la tabla toca también los párrafos de sus celdas.
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), 1, doc().content.size - 1)));
    expect(parrafosDeSeleccion().map(({ n }) => n.textContent)).toEqual(["前", "一", "二", "三", "四", ""]);
  });

  it("conversiones: en las celdas; con una selección de celdas, solo las elegidas, que siguen elegidas", () => {
    montar("<div>ｶﾞ</div>" + T([["ｱ", "ｲ"], ["ｳ", "ｴ"]]));
    ctx.view.dispatch(ctx.view.state.tr.setSelection(TextSelection.create(doc(), 1, doc().content.size - 1)));
    expect(textosParaConvertir()!.textos).toEqual(["ｶﾞ", "ｱ", "ｲ", "ｳ", "ｴ"]);
    expect(aplicarConversion(["ガ", "ア", "イ", "ウ", "エ"])).toBe("ok");
    expect(bloques()[0]).toBe("ガ");
    expect(tablas()).toEqual([[["ア", "イ"], ["ウ", "エ"]]]);
    elegirCeldas(0, 1, 1, 1);
    expect(textosParaConvertir()!.textos).toEqual(["イ", "エ"]);
    expect(aplicarConversion(["ｲ", "ｴ"])).toBe("ok");
    expect(tablas()).toEqual([[["ア", "ｲ"], ["ウ", "ｴ"]]]);
    expect(sel() instanceof CellSelection).toBe(true);
    const elegidas = (sel() as CellSelection).ranges.map((r) => doc().textBetween(r.$from.pos, r.$to.pos));
    expect(elegidas.sort()).toEqual(["ｲ", "ｴ"]);
  });
});
