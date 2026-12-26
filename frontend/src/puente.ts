// El puente con Python (6i.3, ADR-22), en TypeScript (6i.4, T2).
//
// Dentro de Furiganar, Python inyecta qwebchannel.js y registra su objeto `puente` en un QWebChannel. Los
// avisos van a un slot de `puente` cada uno (cambio, furigana(n), lectura, seleccion, paginas, marcas), y los
// comandos de Python llegan por su señal `comando`: una llamada en JSON con la función (de COMANDOS_PUENTE),
// sus argumentos y el número de la respuesta (0: no se espera). Lo que devuelve la función vuelve por
// `puente.responder`. Fuera de Qt (las pruebas de Chrome) no hay canal: el puente falso deja cada aviso en
// `avisosPuente` y en el título, con el formato de antes («mod:N», «furi:N», «f2:N»…).
//
// Este módulo es lógica pura (sin el editor): lo prueba Vitest.

/** Las funciones que Python puede llamar: la misma lista que `schemas.EditorCommand` (las 77). */
export const COMANDOS_PUENTE = [
  // furigana
  "activarAutoFurigana", "pedirSeleccionFurigana", "terminarPedidoFurigana", "textoPendiente",
  "aplicarPendiente", "infoRuby", "reemplazarRuby", "textoSeleccion", "reemplazarSeleccion",
  "quitarFurigana", "mostrarFurigana", "estadoMenu",
  // el documento entero
  "htmlDocumento", "htmlActual", "ponerContenido", "quitarFoco", "darFoco", "deshacer", "rehacer",
  // vista y página
  "aplicarTema", "aplicarVista", "mostrarMarcas", "ponerZoomVista", "avisoTemporal", "configurarPagina",
  "modoPagina", "infoPaginas", "irAPagina", "datosEstadisticas", "estadisticasConPaginas", "tablasBusqueda",
  // idioma de la interfaz (6j, RF-43): los textos propios del editor
  "ponerTextos",
  // formato
  "formatear", "quitarFormato", "resaltar", "colorear", "aplicarEstilo", "formatoSeleccion", "estadoYUsos",
  "usosDatos", "formatoParaEstilo", "cifrasEnHorizontal", "textosParaConvertir", "aplicarConversion",
  "insertarSimbolo", "insertarSalto",
  // párrafo
  "alinear", "sangrar", "primeraLinea", "interlinear", "listar", "bordear", "sombrear",
  // enlaces, imágenes y tablas
  "infoEnlace", "ponerEnlace", "quitarEnlace", "insertarImagen", "infoImagen", "ponerImagen",
  "insertarTabla", "editarTabla",
  // datos del documento
  "aplicarCSSDatos", "configurarNumeracion", "olvidarDatos",
  // búsqueda
  "buscar", "reemplazar", "reemplazarTodo",
  // análisis y navegación
  "analisisDisponible", "aplicarCSSAnalisis", "modoAnalisis", "mostrarCategorias", "datosAnalisis",
  "pintarAnalisis", "borrarAnalisis", "esquema", "irATitulo",
  // traducción
  "textosParaTraducir",
] as const;

export type NombreComando = (typeof COMANDOS_PUENTE)[number];
export type Funcion = (...args: never[]) => unknown;
export type Comandos = Partial<Record<NombreComando, Funcion>>;

const LISTA_BLANCA: ReadonlySet<string> = new Set(COMANDOS_PUENTE);

/** El tipo de aviso (como en el título de antes) → el slot de Python. */
export const SLOTS_AVISO = {
  mod: "cambio", furi: "furigana", f2: "lectura", sel: "seleccion", pag: "paginas", marcas: "marcas",
  enlace: "pedirEnlace", abrir: "abrirEnlace", imagen: "pegarImagen", propImagen: "pedirImagen",
} as const;
export type TipoAviso = keyof typeof SLOTS_AVISO;

/** Lo que el editor usa del objeto `puente` de Python (`ui/puente.EditorBridge`). */
export interface ObjetoPuente {
  comando: { connect(f: (texto: string) => void): void };
  responder(texto: string): void;
  listo(): void;
  cambio(): void;
  furigana(n: number): void;
  lectura(): void;
  seleccion(): void;
  paginas(): void;
  marcas(): void;
  pedirEnlace(): void;
  abrirEnlace(): void;
  pegarImagen(): void;
  pedirImagen(): void;
}

/**
 * Ejecuta una llamada de Python (`LlamadaAlEditor` en JSON) y da la respuesta (`RespuestaDelEditor` en JSON),
 * o null si no se espera (id 0) o la llamada no se entiende. Una función fuera de la lista blanca, que no
 * existe o que falla contesta null y lo dice en la consola.
 */
export function ejecutarLlamada(texto: string, buscar: (nombre: string) => Funcion | undefined): string | null {
  let llamada: { id?: unknown; funcion?: unknown; args?: unknown };
  try {
    llamada = JSON.parse(texto);
  } catch {
    console.error("Puente: la llamada no es JSON");
    return null;
  }
  if (llamada === null || typeof llamada !== "object") {
    console.error("Puente: la llamada no es un objeto");
    return null;
  }
  const nombre = String(llamada.funcion);
  const args = Array.isArray(llamada.args) ? (llamada.args as never[]) : [];
  let valor: unknown = null;
  const funcion = LISTA_BLANCA.has(nombre) ? buscar(nombre) : undefined;
  if (typeof funcion !== "function") {
    console.error("Puente: el editor no tiene la función " + nombre);
  } else {
    try {
      valor = funcion(...args);
    } catch (e) {
      console.error("Puente: " + nombre + ": " + ((e instanceof Error && e.stack) || String(e)));
      valor = null;
    }
  }
  const id = typeof llamada.id === "number" ? llamada.id : 0;
  if (!id) return null;
  try {
    return JSON.stringify({ id, valor: valor === undefined ? null : valor });
  } catch {
    console.error("Puente: la respuesta de " + nombre + " no se puede pasar a JSON");
    return JSON.stringify({ id, valor: null });
  }
}

/** Los avisos del editor a Python, con el canal de verdad o con el puente falso. */
export class Puente {
  /** El puente falso: los avisos que habrían ido a Python («mod:1», «furi:2»…). */
  readonly avisos: string[] = [];
  private objeto: ObjetoPuente | null = null;
  private enEspera: Array<[TipoAviso, number]> = [];

  constructor(
    private readonly enQt: boolean,
    private readonly ponerTitulo: (titulo: string) => void,
  ) {}

  get conectado(): boolean {
    return this.objeto !== null;
  }

  avisar(tipo: TipoAviso, n: number): void {
    if (this.objeto) this.enviar(tipo, n);
    else if (this.enQt) this.enEspera.push([tipo, n]);
    else {
      this.avisos.push(tipo + ":" + n);
      this.ponerTitulo(tipo + ":" + n);
    }
  }

  /** El canal está listo: se atienden los comandos, salen los avisos guardados y se dice a Python que ya está. */
  conectar(objeto: ObjetoPuente, buscar: (nombre: string) => Funcion | undefined): void {
    this.objeto = objeto;
    objeto.comando.connect((texto) => {
      const respuesta = ejecutarLlamada(texto, buscar);
      if (respuesta !== null) objeto.responder(respuesta);
    });
    const espera = this.enEspera;
    this.enEspera = [];
    espera.forEach(([tipo, n]) => this.enviar(tipo, n));
    objeto.listo();
  }

  private enviar(tipo: TipoAviso, n: number): void {
    const objeto = this.objeto as ObjetoPuente;
    if (tipo === "furi") objeto.furigana(n);
    else objeto[SLOTS_AVISO[tipo]]();
  }
}

interface VentanaConQt {
  qt?: { webChannelTransport?: unknown };
  QWebChannel?: new (transporte: unknown, listo: (canal: { objects: { puente: ObjetoPuente } }) => void) => unknown;
}

/** Crea el puente de la página: el de verdad si hay `qt.webChannelTransport`, el falso si no. */
export function iniciarPuente(buscar: (nombre: string) => Funcion | undefined): Puente {
  const w = window as unknown as VentanaConQt;
  const transporte = w.qt?.webChannelTransport;
  const puente = new Puente(!!transporte, (t) => (document.title = t));
  if (!transporte) return puente;
  const abrir = (): void => {
    if (typeof w.QWebChannel !== "function") {
      console.error("Puente: falta qwebchannel.js; el editor no puede hablar con Python");
      return;
    }
    new w.QWebChannel(transporte, (canal) => puente.conectar(canal.objects.puente, buscar));
  };
  // qwebchannel.js lo inyecta Python al crear el documento; si llegara tarde, se espera a la carga.
  if (typeof w.QWebChannel === "function") abrir();
  else window.addEventListener("load", abrir, { once: true });
  return puente;
}
