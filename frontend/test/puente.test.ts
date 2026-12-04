// La lógica del puente (6i.4, T2; ADR-22): lista blanca, ids, respuestas y los avisos del puente falso.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { COMANDOS_PUENTE, ejecutarLlamada, Puente, type Funcion, type ObjetoPuente } from "../src/puente";

afterEach(() => vi.restoreAllMocks());

function nombresDeSchemas(): string[] {
  // Vitest se ejecuta en frontend/ (npm test).
  const ruta = resolve(process.cwd(), "../src/furiganar/schemas.py");
  const texto = readFileSync(ruta, "utf-8");
  const bloque = /EditorCommand = Literal\[(.*?)\]/s.exec(texto);
  if (!bloque) throw new Error("no está EditorCommand en schemas.py");
  return [...bloque[1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
}

const funciones: Record<string, Funcion> = {
  htmlActual: () => "<div>今日</div>",
  quitarFoco: () => undefined,
  formatear: () => {
    throw new Error("roto");
  },
  datosAnalisis: () => ({ n: 10n }), // un BigInt no se pasa a JSON
  irAPagina: ((n: number) => n + 1) as unknown as Funcion,
};
const buscar = (nombre: string) => funciones[nombre];

describe("la lista blanca", () => {
  it("tiene las 61 funciones de schemas.EditorCommand, en el mismo orden y sin repetir", () => {
    expect(COMANDOS_PUENTE.length).toBe(61);
    expect(new Set(COMANDOS_PUENTE).size).toBe(61);
    expect([...COMANDOS_PUENTE]).toEqual(nombresDeSchemas());
  });

  it("no llama a una función que no está en la lista aunque exista", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const alert = vi.fn();
    const r = ejecutarLlamada(JSON.stringify({ id: 3, funcion: "alert", args: [] }), () => alert);
    expect(alert).not.toHaveBeenCalled();
    expect(JSON.parse(r as string)).toEqual({ id: 3, valor: null });
    expect(error).toHaveBeenCalled();
  });
});

describe("las respuestas", () => {
  it("devuelve el valor con el mismo id y pasa los argumentos", () => {
    expect(JSON.parse(ejecutarLlamada('{"id":7,"funcion":"irAPagina","args":[4]}', buscar) as string)).toEqual({
      id: 7,
      valor: 5,
    });
  });

  it("con id 0 no contesta", () => {
    expect(ejecutarLlamada('{"id":0,"funcion":"htmlActual","args":[]}', buscar)).toBeNull();
  });

  it("undefined se contesta como null", () => {
    expect(JSON.parse(ejecutarLlamada('{"id":2,"funcion":"quitarFoco"}', buscar) as string).valor).toBeNull();
  });

  it("una función que falla, que falta o con un valor que no es JSON contesta null", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    for (const funcion of ["formatear", "buscar", "datosAnalisis"]) {
      const r = ejecutarLlamada(JSON.stringify({ id: 9, funcion }), buscar);
      expect(JSON.parse(r as string)).toEqual({ id: 9, valor: null });
    }
  });

  it("una llamada que no es JSON no contesta", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    expect(ejecutarLlamada("{no es json", buscar)).toBeNull();
  });
});

function objetoFalso() {
  let recibir: (t: string) => void = () => {};
  const objeto = {
    comando: { connect: (f: (t: string) => void) => (recibir = f) },
    responder: vi.fn(), listo: vi.fn(), cambio: vi.fn(), furigana: vi.fn(), lectura: vi.fn(),
    seleccion: vi.fn(), paginas: vi.fn(), marcas: vi.fn(),
  };
  return { objeto: objeto as unknown as ObjetoPuente & typeof objeto, enviar: (t: string) => recibir(t) };
}

describe("los avisos", () => {
  it("el puente falso los guarda con el formato de antes y los pone en el título", () => {
    const titulos: string[] = [];
    const puente = new Puente(false, (t) => titulos.push(t));
    puente.avisar("mod", 1);
    puente.avisar("furi", 2);
    puente.avisar("f2", 3);
    expect(puente.avisos).toEqual(["mod:1", "furi:2", "f2:3"]);
    expect(titulos).toEqual(["mod:1", "furi:2", "f2:3"]);
  });

  it("en Qt, los de antes de conectar salen al conectar, en orden y antes de listo()", () => {
    const puente = new Puente(true, () => {});
    puente.avisar("mod", 1);
    puente.avisar("furi", 4);
    const { objeto } = objetoFalso();
    expect(objeto.cambio).not.toHaveBeenCalled();
    puente.conectar(objeto, buscar);
    expect(objeto.cambio).toHaveBeenCalledTimes(1);
    expect(objeto.furigana).toHaveBeenCalledWith(4);
    expect(objeto.furigana.mock.invocationCallOrder[0]).toBeLessThan(objeto.listo.mock.invocationCallOrder[0]);
    expect(puente.avisos).toEqual([]);
  });

  it("conectado, cada tipo va a su slot", () => {
    const puente = new Puente(true, () => {});
    const { objeto } = objetoFalso();
    puente.conectar(objeto, buscar);
    puente.avisar("sel", 1);
    puente.avisar("pag", 2);
    puente.avisar("marcas", 3);
    puente.avisar("f2", 4);
    expect(objeto.seleccion).toHaveBeenCalled();
    expect(objeto.paginas).toHaveBeenCalled();
    expect(objeto.marcas).toHaveBeenCalled();
    expect(objeto.lectura).toHaveBeenCalled();
  });

  it("un comando por el canal se contesta por responder() solo si lleva id", () => {
    const puente = new Puente(true, () => {});
    const { objeto, enviar } = objetoFalso();
    puente.conectar(objeto, buscar);
    enviar('{"id":0,"funcion":"htmlActual"}');
    expect(objeto.responder).not.toHaveBeenCalled();
    enviar('{"id":5,"funcion":"htmlActual"}');
    expect(objeto.responder).toHaveBeenCalledWith('{"id":5,"valor":"<div>今日</div>"}');
  });
});
