// Modo página (6i.4, T9): la lógica pura del reparto en hojas (RF-40), las líneas a partir de los trozos medidos,
// los empujes entre hojas y la numeración (RF-41). Las medidas de verdad (Chromium) las prueba tests/chrome.
import { describe, expect, it } from "vitest";
import {
  agruparLineas,
  HUECO_HOJAS,
  medidasDe,
  numeroKanji,
  NUMERACION_INICIAL,
  planDeEmpujes,
  reglaFranjas,
  repartir,
  textoNumeroPagina,
  type LineaReparto,
} from "../src/paginas";

/** Las líneas de un párrafo de n líneas de 20 px que empieza en `desde`. */
function parrafo(n: number, desde: number, extra: Partial<LineaReparto> = {}, bloque = 0) {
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
    const unidades = [{ esParrafo: true, T: 0, relleno: 0 }, { esParrafo: true, T: 80, relleno: 2 }];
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

  it("el texto suelto pone sus franjas en el editor (clave −1)", () => {
    const { quiere } = planDeEmpujes(
      [{ bloque: 0, i: 0, arriba: 0 }, { bloque: 0, i: 1, arriba: 80 }],
      [0, 1], [0, 80], [{ esParrafo: false, T: 0, relleno: 0 }], hoja,
    );
    expect([...quiere.keys()]).toEqual([-1]);
  });

  it("reglaFranjas da la forma de las franjas, medio píxel por debajo de la línea", () => {
    const r = reglaFranjas([{ y: 10, alto: 30 }]);
    expect(r).toContain("polygon(0 10.500px, 100% 10.500px, 100% 40.000px, 0 40.000px)");
    expect(r).toContain("block-size: 40.000px");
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
