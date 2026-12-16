// Modo página (6i.4, T9): la lógica pura del reparto en hojas (RF-40), las líneas a partir de los trozos medidos,
// los empujes entre hojas, las filas de las tablas y la numeración (RF-41). Las medidas de verdad (Chromium) las prueba
// tests/chrome.
import { describe, expect, it } from "vitest";
import {
  agruparLineas,
  EPS_PAGINA,
  HUECO_HOJAS,
  LINEA_ARRIBA_FILA,
  medidasDe,
  numeroKanji,
  NUMERACION_INICIAL,
  planDeEmpujes,
  reglaFila,
  reglaFranjas,
  repartir,
  textoNumeroPagina,
  unidadesDelFlujo,
  type LineaReparto,
} from "../src/paginas";
import { montar } from "./montar";

/** Las líneas de un párrafo de n líneas de 20 px que empieza en `desde`. */
type LineaDePrueba = LineaReparto & { bloque: number };
function parrafo(n: number, desde: number, extra: Partial<LineaReparto> = {}, bloque = 0): LineaDePrueba[] {
  return Array.from({ length: n }, (_, i) => ({
    i, n, bloque,
    arriba: desde + 20 * i,
    abajo: desde + 20 * (i + 1),
    forzado: !!extra.forzado && i === 0,
    margen: i === 0 ? extra.margen ?? 0 : 0,
    huerfanas: extra.huerfanas ?? 1,
    viudas: extra.viudas ?? 1,
  }));
}

describe("repartir (RF-40: cortes de página a partir de las líneas)", () => {
  it("un documento sin líneas tiene una hoja", () => {
    expect(repartir([], 100)).toEqual({ paginas: [], p0: [0] });
  });

  it("lo que cabe va en una hoja; la línea que no cabe empieza la siguiente", () => {
    expect(repartir(parrafo(3, 0), 60).paginas).toEqual([0]);
    expect(repartir(parrafo(5, 0), 70)).toEqual({ paginas: [0, 3], p0: [0, 60] });
  });

  it("el margen de arriba cuenta en la primera hoja y se pierde tras un salto natural", () => {
    const ls = [...parrafo(2, 10, { margen: 10 }), ...parrafo(3, 50, { margen: 10 }, 1)];
    const r = repartir(ls, 60);
    expect(r.p0[0]).toBe(0); // 10 − 10
    expect(r.paginas).toEqual([0, 2]);
    expect(r.p0[1]).toBe(50); // arriba de la línea, sin restar el margen
  });

  it("un salto de página manual empieza hoja aunque quepa (con su margen)", () => {
    const ls = [...parrafo(1, 0), ...parrafo(1, 30, { forzado: true, margen: 5 }, 1)];
    expect(repartir(ls, 1000)).toEqual({ paginas: [0, 1], p0: [0, 25] });
  });

  it("huérfanas: si solo cabría una línea del párrafo, el párrafo entero pasa a la hoja siguiente", () => {
    const ls = [...parrafo(3, 0), ...parrafo(4, 60, { huerfanas: 2 }, 1)];
    expect(repartir(ls, 90).paginas).toEqual([0, 3]);
    const sinRegla = [...parrafo(3, 0), ...parrafo(4, 60, { huerfanas: 1 }, 1)];
    expect(repartir(sinRegla, 90).paginas).toEqual([0, 4]);
  });

  it("viudas: si pasarían menos de las pedidas, se llevan líneas de la hoja de antes", () => {
    expect(repartir(parrafo(5, 0, { huerfanas: 2, viudas: 3 }), 70).paginas).toEqual([0, 2]);
    expect(repartir(parrafo(5, 0, { huerfanas: 2, viudas: 2 }), 70).paginas).toEqual([0, 3]);
  });

  it("las viudas no se cumplen si dejarían una huérfana", () => {
    // 4 líneas, caben 3: viudas 2 pediría dejar 2, pero 4 − 2 < huérfanas 3.
    expect(repartir(parrafo(4, 0, { huerfanas: 3, viudas: 2 }), 70).paginas).toEqual([0, 3]);
  });

  it("un párrafo que ya empieza hoja no se mueve entero por las huérfanas", () => {
    const ls = parrafo(5, 0, { huerfanas: 4 });
    expect(repartir(ls, 70).paginas).toEqual([0, 3]);
  });

  it("con el alto nominal de A4 (1009,13 px) caben 50 líneas de 20 px y no 51", () => {
    const util = medidasDe({ anchoMm: 210, altoMm: 297, margenMm: 15 }).util;
    expect(util).toBeCloseTo(1009.13, 2);
    expect(repartir(parrafo(51, 0), util).paginas).toEqual([0, 50]);
  });
});

describe("repartir con borde y relleno arriba (cabecera)", () => {
  it("una hoja que empieza con el párrafo empieza en su borde, no en su primera línea", () => {
    const ls = [...parrafo(3, 0), ...parrafo(2, 66, { margen: 4 }, 1)];
    ls[3].cabecera = 6;
    const r = repartir(ls, 70);
    expect(r.paginas).toEqual([0, 3]);
    expect(r.p0[1]).toBe(60); // 66 − 6: el margen se pierde, el borde y el relleno no
  });

  it("la cabecera de la primera hoja y la de tras un salto manual cuentan con el margen", () => {
    const ls = parrafo(1, 10, { margen: 3 });
    ls[0].cabecera = 5;
    expect(repartir(ls, 100).p0).toEqual([2]);
  });
});

describe("agruparLineas", () => {
  it("junta los trozos de una misma línea y reparte el alto a partes iguales si miden casi lo mismo", () => {
    const t = (arriba: number, abajo: number, texto: string) => ({ texto, arriba, abajo, nodo: null, ini: 0 });
    const ls = agruparLineas([t(100, 120, "今日"), t(102, 118, "は"), t(121, 140, "雨")], 100, 141);
    expect(ls.map((l) => l.texto)).toEqual(["今日は", "雨"]);
    expect(ls.map((l) => [l.a, l.b])).toEqual([[0, 20.5], [20.5, 41]]);
  });

  it("sin trozos, una línea vacía del alto de la unidad (o ninguna si no tiene alto)", () => {
    expect(agruparLineas([], 0, 20)).toEqual([{ a: 0, b: 20, texto: "", nodo: null, ini: 0 }]);
    expect(agruparLineas([], 0, 0.2)).toEqual([]);
  });
});

describe("planDeEmpujes", () => {
  const hoja = { alto: 100, margen: 10, util: 80 };

  it("una hoja que empieza con un párrafo lleva relleno arriba; dentro de un párrafo, una franja", () => {
    const lineas = [
      { bloque: 0, i: 0, arriba: 0 }, { bloque: 0, i: 1, arriba: 40 },
      { bloque: 1, i: 0, arriba: 80 }, { bloque: 1, i: 1, arriba: 120 },
    ];
    const unidades = [{ T: 0, relleno: 0 }, { T: 80, relleno: 2 }];
    const { quiere, acumulado } = planDeEmpujes(lineas, [0, 2, 3], [0, 80, 120], unidades, hoja);
    // Hoja 2: debe quedar en 0 + 1 × (100 + hueco); estaba en 80.
    const empuje1 = 100 + HUECO_HOJAS - 80;
    expect(quiere.get(1)!.relleno).toBe(2 + empuje1);
    // Hoja 3: dentro del párrafo 1, una franja que acaba en un píxel entero.
    const f = quiere.get(1)!.franjas;
    expect(f).toHaveLength(1);
    expect(f[0].y).toBe(40);
    expect(Number.isInteger(f[0].y + f[0].alto)).toBe(true);
    expect(acumulado).toHaveLength(3);
    expect(acumulado[1]).toBe(empuje1);
  });

  it("un párrafo con borde o sombreado que empieza hoja se empuja con margen: el hueco que tiene más el empuje", () => {
    const lineas = [{ bloque: 0, i: 0, arriba: 0 }, { bloque: 1, i: 0, arriba: 90 }];
    const unidades = [{ T: 0, relleno: 0 }, { T: 90, relleno: 3, caja: true, hueco: 8 }];
    const { quiere } = planDeEmpujes(lineas, [0, 1], [0, 86], unidades, hoja);
    const q = quiere.get(1)!;
    const empuje = 100 + HUECO_HOJAS - 86;
    expect(q.relleno).toBeNull();
    expect(q.margen).toBe(8 + empuje);
    expect(q.empujeMargen).toBe(empuje);
  });

  it("reglaFranjas da la forma de las franjas, medio píxel por debajo de la línea", () => {
    const r = reglaFranjas([{ y: 10, alto: 30 }]);
    expect(r).toContain("polygon(0 10.500px, 100% 10.500px, 100% 40.000px, 0 40.000px)");
    expect(r).toContain("block-size: 40.000px");
    expect(r).not.toContain("background");
  });

  it("con máscara, sale por los lados y pinta el margen de abajo, el hueco y el margen de arriba", () => {
    const r = reglaFranjas([{ y: 10, alto: 100 }], { izquierda: 12, derecha: 8, margen: 30, hueco: 24 });
    // La forma no cambia: la caja de margen del ::before sigue siendo la del texto.
    expect(r).toContain("polygon(0 10.500px, 100% 10.500px, 100% 110.000px, 0 110.000px)");
    expect(r).toContain("inline-size: calc(100% + 20.000px)");
    expect(r).toContain("margin-inline-start: -12.000px; margin-inline-end: -8.000px;");
    // Fin de la franja en 110: margen de arriba de 80 a 110, hueco de 56 a 80 y margen de abajo de 26 a 56.
    expect(r).toContain(
      "linear-gradient(to bottom, transparent 26.000px, var(--papel) 26.000px 56.000px, " +
        "var(--fondo) 56.000px 80.000px, var(--papel) 80.000px 110.000px, transparent 110.000px)",
    );
  });
});

describe("numeración (RF-41)", () => {
  const n = (extra: object) => ({ ...NUMERACION_INICIAL, activa: true, ...extra });

  it("en kanji como japanese-informal", () => {
    expect([1, 10, 11, 20, 105, 1000, 2026].map(numeroKanji)).toEqual(["一", "十", "十一", "二十", "百五", "千", "二千二十六"]);
    expect(numeroKanji(10000)).toBe("10000");
  });

  it("formato, inicio, primera hoja, total, prefijo y sufijo", () => {
    expect(textoNumeroPagina(0, 5, NUMERACION_INICIAL)).toBe("");
    expect(textoNumeroPagina(0, 5, n({ primera: false }))).toBe("");
    expect(textoNumeroPagina(1, 12, n({ formato: "ancho", inicio: 3, total: true }))).toBe("４ / １２");
    expect(textoNumeroPagina(2, 3, n({ prefijo: "- ", sufijo: " -" }))).toBe("- 3 -");
  });
});

describe("las tablas: una unidad por fila", () => {
  const T = (filas: number) => "<table><tbody>" + "<tr><td><div>a</div></td><td><div><br></div></td></tr>".repeat(filas) + "</tbody></table>";

  it("cada fila es una unidad, con su tabla, su índice y cuántas filas hay; el gapcursor no cuenta", () => {
    montar("<div>前</div>" + T(3) + '<div class="salto"></div>' + T(2) + "<div>後</div>");
    const us = unidadesDelFlujo();
    expect(us.map((u) => u.el.nodeName)).toEqual(["DIV", "TR", "TR", "TR", "DIV", "TR", "TR", "DIV"]);
    expect(us.map((u) => (u.tabla ? `${u.fila}/${u.filas}` : "-"))).toEqual(["-", "0/3", "1/3", "2/3", "-", "0/2", "1/2", "-"]);
    expect(us[1].tabla).toBe(us[3].tabla);
    expect(us[5].tabla).not.toBe(us[1].tabla);
  });

  it("repartir: una fila es una línea que no se parte; la fila 0 empieza hoja con la cabecera y el margen de la tabla", () => {
    const fila = (arriba: number, alto: number, extra: Partial<LineaReparto> = {}): LineaReparto => ({
      i: 0, n: 1, arriba, abajo: arriba + alto, forzado: false, margen: 0, cabecera: 0, huerfanas: 1, viudas: 1, ...extra,
    });
    // Un párrafo de 60 px y una tabla de filas de 25 px (la fila 0 con 1 px de cabecera y 8 de margen).
    const ls = [...parrafo(3, 0), fila(69, 25, { cabecera: 1, margen: 8 }), fila(94, 25), fila(119, 25)];
    // Caben 100 px: la fila 1 (de 94 a 119) no cabe y empieza la hoja 2 en su borde.
    expect(repartir(ls, 100)).toEqual({ paginas: [0, 4], p0: [0, 94] });
    // Con 90 px tampoco cabe la fila 0: empieza hoja con su cabecera (el margen se pierde tras un salto natural).
    expect(repartir(ls, 90)).toEqual({ paginas: [0, 3], p0: [0, 68] });
    // Una fila más alta que la hoja empieza hoja y se sale de ella; la siguiente empieza otra.
    const alta = [...parrafo(1, 0), fila(20, 150), fila(170, 20)];
    expect(repartir(alta, 100)).toEqual({ paginas: [0, 1, 2], p0: [0, 20, 170] });
  });
});

describe("planDeEmpujes y reglaFila con filas", () => {
  const hoja = { alto: 100, margen: 10, util: 80 };

  it("una hoja que empieza con la fila 0 empuja la tabla con margen; con otra fila, relleno en sus celdas", () => {
    const lineas = [{ bloque: 0, i: 0, arriba: 0 }, { bloque: 1, i: 0, arriba: 70 }, { bloque: 2, i: 0, arriba: 150 }];
    // La fila 0 es una caja (su relleno es la cabecera, 1 px) con 6 px de hueco encima; la 1, relleno de 3,2 px.
    const unidades = [{ T: 0, relleno: 0 }, { T: 70, relleno: 1, caja: true, hueco: 6 }, { T: 150, relleno: 3.2 }];
    const { quiere, acumulado } = planDeEmpujes(lineas, [0, 1, 2], [0, 69, 150], unidades, hoja);
    const e1 = 100 + HUECO_HOJAS - 69;
    expect(quiere.get(1)!.relleno).toBeNull();
    expect(quiere.get(1)!.margen).toBe(6 + e1);
    const e2 = 2 * (100 + HUECO_HOJAS) - (150 + e1);
    expect(quiere.get(2)!.relleno).toBeCloseTo(3.2 + e2, 9);
    expect(quiere.get(2)!.empujeRelleno).toBe(e2);
    expect(acumulado).toEqual([0, e1, e1 + e2]);
  });

  it("los empujes de relleno y margen van en 1/64 de px, y el acumulado con ellos (no se arrastra el redondeo)", () => {
    const lineas = [{ bloque: 0, i: 0, arriba: 0 }, { bloque: 1, i: 0, arriba: 80.3 }];
    const { quiere, acumulado } = planDeEmpujes(lineas, [0, 1], [0, 80.3], [{ T: 0, relleno: 0 }, { T: 80.3, relleno: 0 }], hoja);
    const e = quiere.get(1)!.empujeRelleno;
    expect(Number.isInteger(e / EPS_PAGINA)).toBe(true);
    expect(Math.abs(e - (100 + HUECO_HOJAS - 80.3))).toBeLessThanOrEqual(EPS_PAGINA / 2);
    expect(acumulado[1]).toBe(e);
  });

  it("reglaFila: arriba de la celda, del alto del empuje y 1 px más ancha por cada lado; papel, hueco, papel y la línea", () => {
    const r = reglaFila(100, 30, 24);
    expect(r).toContain("position: absolute; inset-block-start: 0; inset-inline: -1px; block-size: 100.000px;");
    expect(r).toContain("box-sizing: border-box; pointer-events: none;");
    // La línea es el último px (99 a 100): el margen de arriba de 69 a 99, el hueco de 45 a 69 y el papel hasta 45.
    expect(r).toContain(
      "linear-gradient(to bottom, var(--papel) 0 45.000px, var(--fondo) 45.000px 69.000px, var(--papel) 69.000px 99.000px)",
    );
    expect(LINEA_ARRIBA_FILA).toBe(true);
    expect(r).toContain("border-block-end: 1px solid var(--tinta, #1f1f1f);");
  });
});
