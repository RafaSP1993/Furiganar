// El esquema y el serializador (6i.4, T3): el HTML de hoy entra y sale igual (load(save(x)) == x, RNF-07).
import { describe, expect, it } from "vitest";
import type { Node as NodoPM } from "@tiptap/pm/model";
import { docDeHtml, htmlDe, sliceDeHtml } from "../src/serializar";
import { letraDePos, posDeLetra, rangoDeLetras, totalLetras } from "../src/posiciones";
import { rtsDeBloque } from "../src/ruby";

/** El documento sin los ids de las palabras con furigana (cambian en cada lectura). */
function sinIds(doc: NodoPM): unknown {
  return JSON.parse(JSON.stringify(doc.toJSON()).replace(/"id":"p\d+"/g, '"id":"-"'));
}
const ida = (html: string) => htmlDe(docDeHtml(html));

// HTML de hoy, tal como lo guarda el editor viejo (de prueba_formato, prueba_cursor_furigana, test_document…).
const IGUALES = [
  "<div>私は<ruby>今日<rt>きょう</rt></ruby>とても<ruby>元気<rt>げんき</rt></ruby>です。</div>",
  "<div><ruby>日本語<rt>にほんご</rt></ruby>のテキストは、<ruby>組<rt>く</rt></ruby>み<ruby>合<rt>あ</rt></ruby>わせて</div>",
  "<div>一</div><div><br></div><div>三</div>",
  "<div>食<b>べ</b>る</div>",
  "<div><b><ruby>今日<rt>きょう</rt></ruby>は</b>晴れ</div>",
  '<div class="e-titulo1">見出し</div><div class="salto"></div><div>本文</div>',
  '<div><mark data-r="r1">赤い</mark>と<span class="tcy">12</span>日</div>',
  '<div><em class="bouten">強調</em><s>取消</s></div>',
  '<div><span data-c="c2">色</span>の<ruby>字<rt>じ</rt></ruby></div>',
  "<div>上<br>下</div>",
  '<div class="e-cita"><br></div>',
  "<div>&lt;b&gt; と &amp; は文字</div>",
];

describe("el HTML de hoy sale igual", () => {
  for (const h of IGUALES) {
    it(h, () => expect(ida(h)).toBe(h));
  }

  it("un documento vacío se guarda vacío (Descartar la copia y Nuevo dejan \"\")", () => {
    expect(ida("")).toBe("");
    expect(ida("<div><br></div>")).toBe("");
    expect(ida('<div class="e-cita"><br></div>')).toBe('<div class="e-cita"><br></div>');
    expect(ida("<div><br></div><div><br></div>")).toBe("<div><br></div><div><br></div>");
  });

  it("fuente, tamaño, espaciado y color en un solo <span>, como la barra de hoy", () => {
    const h = ida('<div><span style="font-family: Meiryo; font-size: 14pt; letter-spacing: 0.1em" data-c="c1">字</span></div>');
    const span = new DOMParser().parseFromString(h, "text/html").querySelector("span") as HTMLElement;
    expect(span.parentElement?.nodeName).toBe("DIV");
    expect(span.querySelector("span")).toBeNull();
    expect(span.style.fontFamily).toBe("Meiryo");
    expect(span.style.fontSize).toBe("14pt");
    expect(span.style.letterSpacing).toBe("0.1em");
    expect(span.dataset.c).toBe("c1");
  });
});

describe("load(save(x)) == x", () => {
  const VARIOS = [
    ...IGUALES,
    "<div><u><b>とても</b></u></div>",
    '<div><span style="font-family: Meiryo">a<span style="font-size: 20px">b</span></span>c</div>',
    '<div><span class="tcy"><span style="font-size: 12pt" data-c="c1">10</span></span></div>',
    "一<br>二<br><br>四",
    "<div><ruby><b>今</b>日<rt>きょう</rt></ruby></div>",
  ];
  for (const h of VARIOS) {
    it(h, () => {
      const doc = docDeHtml(h);
      expect(sinIds(docDeHtml(htmlDe(doc)))).toEqual(sinIds(doc));
    });
  }
});

describe("al abrir y al pegar", () => {
  it("el <rt> pasa al atributo de la marca y no queda como texto", () => {
    const doc = docDeHtml("<div><ruby>今日<rt>きょう</rt></ruby>は</div>");
    expect(doc.textContent).toBe("今日は");
    const marca = doc.firstChild!.firstChild!.marks.find((m) => m.type.name === "ruby")!;
    expect(marca.attrs.lectura).toBe("きょう");
  });

  it("varias lecturas de un <ruby> se juntan, y <rp> no entra", () => {
    const doc = docDeHtml("<div><ruby>漢字<rp>(</rp><rt>かん</rt><rt>じ</rt><rp>)</rp></ruby></div>");
    expect(doc.textContent).toBe("漢字");
    expect(doc.firstChild!.firstChild!.marks[0].attrs.lectura).toBe("かんじ");
  });

  it("un <ruby> sin lectura es texto normal", () => {
    expect(ida("<div><ruby>今日</ruby></div>")).toBe("<div>今日</div>");
  });

  it("dos palabras seguidas con furigana no se funden (cada una con su id)", () => {
    const doc = docDeHtml("<div><ruby>組<rt>く</rt></ruby><ruby>合<rt>あ</rt></ruby></div>");
    expect(doc.firstChild!.childCount).toBe(2);
    expect(rtsDeBloque(doc.firstChild!, 0).length).toBe(2);
  });

  it("el formato en parte de una palabra con furigana se extiende a la palabra entera", () => {
    expect(ida("<div><ruby><b>今</b>日<rt>きょう</rt></ruby></div>")).toBe("<div><b><ruby>今日<rt>きょう</rt></ruby></b></div>");
  });

  it("el texto suelto en la raíz forma una línea por cada <br>", () => {
    expect(ida("一<br>二<br><br>四")).toBe("<div>一</div><div>二</div><div><br></div><div>四</div>");
  });

  it("se quitan las anclas viejas (\\u200b) y los ids que no valen", () => {
    expect(ida('<div>​<mark data-r="no vale">a</mark><span data-c="x;y">b</span></div>')).toBe("<div>ab</div>");
  });

  it("lo que no permite el esquema se queda solo con su texto", () => {
    expect(ida('<div><i>c</i><a href="x">d</a><font color="red">e</font><script>no</script></div>')).toBe("<div>cde</div>");
  });

  it("un trozo en línea (lo que da Python para una palabra) entra como texto con su marca", () => {
    const s = sliceDeHtml("<ruby>今日<rt>きょう</rt></ruby>");
    const primero = s.content.firstChild!;
    const texto = primero.isText ? primero : primero.firstChild!;
    expect(texto.text).toBe("今日");
    expect(texto.marks[0].attrs.lectura).toBe("きょう");
  });
});

describe("letras ↔ posiciones", () => {
  // Letras:  私 は 今 日 | 元 気   (dos párrafos, con un salto de página en medio)
  const doc = docDeHtml('<div>私は<ruby>今日<rt>きょう</rt></ruby></div><div class="salto"></div><div>元気</div>');

  it("las lecturas, el salto y el <br> no son letras", () => {
    expect(totalLetras(doc)).toBe(6);
    expect(totalLetras(docDeHtml("<div>a<br>b</div>"))).toBe(2);
  });

  it("ida y vuelta en todas las letras", () => {
    for (let i = 0; i <= 6; i++) expect(letraDePos(doc, posDeLetra(doc, i))).toBe(i);
  });

  it("un rango que acaba al final de un párrafo no entra en el siguiente", () => {
    const r = rangoDeLetras(doc, 2, 4)!;
    expect(doc.textBetween(r.from, r.to)).toBe("今日");
    expect(doc.resolve(r.to).parent).toBe(doc.firstChild);
  });

  it("un rango fuera del documento o vacío no vale", () => {
    expect(rangoDeLetras(doc, 3, 3)).toBeNull();
    expect(rangoDeLetras(doc, 5, 7)).toBeNull();
  });
});
