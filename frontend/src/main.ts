// El editor de Furiganar (6i.4, ADR-23): ProseMirror con el puente de la 6i.3 (ADR-22).
import "./editor.css";
import { EditorState, type Transaction } from "@tiptap/pm/state";
import { EditorView } from "@tiptap/pm/view";
import { history, redo, undo } from "@tiptap/pm/history";
import { gapCursor } from "@tiptap/pm/gapcursor";
import { closeHistory } from "@tiptap/pm/history";
import { atributosEditor, avisarCambio, ctx, pedir } from "./contexto";
import * as analisis from "./analisis";
import * as formato from "./formato";
import * as busqueda from "./busqueda";
import * as enlace from "./enlace";
import * as furigana from "./furigana";
import * as herramientas from "./herramientas";
import * as imagen from "./imagen";
import * as paginas from "./paginas";
import * as parrafo from "./parrafo";
import * as tabla from "./tabla";
import { textosParaTraducir } from "./traduccion";
import { pluginPegado } from "./pegado";
import { insertarSalto } from "./salto";
import { pluginsTeclas } from "./teclas";
import { COMANDOS_PUENTE, iniciarPuente, type Comandos, type Funcion } from "./puente";
import { instalarPruebas } from "./pruebas";
import { pluginRt } from "./ruby";
import { docDeHtml, htmlDe } from "./serializar";
import { ponerTextos } from "./textos";

function nuevoEstado(html: string): EditorState {
  return EditorState.create({ doc: docDeHtml(html || "<div></div>"), plugins: [
    history(), imagen.pluginImagenes, gapCursor(), pluginPegado, furigana.pluginPalabra, enlace.pluginEnlaces,
    imagen.tecladoImagenes, ...tabla.pluginsTabla, ...pluginsTeclas, pluginRt, tabla.tablaEditable(),
  ] });
}

const montaje = document.getElementById("editor") as HTMLElement;
ctx.view = new EditorView(
  { mount: montaje },
  {
    state: nuevoEstado(""),
    attributes: atributosEditor(),
    dispatchTransaction(tr: Transaction) {
      // Lo que se escribe justo después de una herramienta es otro paso de deshacer (RF-04).
      if (ctx.cerrarSiguiente && tr.docChanged) {
        closeHistory(tr);
        ctx.cerrarSiguiente = false;
      }
      ctx.view.updateState(ctx.view.state.apply(tr));
      analisis.seguirAnalisis(tr);
      if (tr.docChanged) {
        avisarCambio();
        analisis.pedirMarcas();
      }
      if (tr.docChanged || tr.selectionSet) avisarSeleccion();
    },
  },
);

// La barra de formato sigue a la selección: aviso «sel», juntando los de 100 ms (salta con cada tecla).
let temporizadorSel = 0;
function avisarSeleccion(): void {
  clearTimeout(temporizadorSel);
  temporizadorSel = window.setTimeout(() => pedir("sel"), 100);
}

// --- Funciones del puente ---

function ponerContenido(html: string): void {
  // Un documento nuevo: sin historial ni aviso «mod», como el innerHTML de antes.
  analisis.borrarAnalisis();
  ctx.view.updateState(nuevoEstado(html));
  analisis.pedirMarcas();
  ctx.view.focus();
}

// El <style> de los datos del documento (resaltados, colores, estilos): lo genera Python (document.css_de_datos).
function aplicarCSSDatos(css: string): void {
  let el = document.getElementById("furiganar-datos-css") as HTMLStyleElement | null;
  if (!el) {
    el = document.createElement("style");
    el.id = "furiganar-datos-css";
    document.head.appendChild(el);
  }
  el.textContent = css;
  analisis.pedirMarcas(); // el tamaño de la letra o del furigana mueve los ¶
  paginas.invalidarPaginas(true); // y las líneas de las hojas (6h)
}
const htmlActual = (): string => htmlDe(ctx.view.state.doc);
const htmlDocumento = (): string => htmlDe(ctx.view.state.doc);
const quitarFoco = (): void => (ctx.view.dom as HTMLElement).blur();
// Editar → Deshacer y Rehacer (el menú de Qt): el historial es el de ProseMirror, no el de Chromium (WebAction.Undo
// no hace nada con él). Mientras el IME compone, nada.
const deshacer = (): boolean => !ctx.view.composing && undo(ctx.view.state, ctx.view.dispatch);
const rehacer = (): boolean => !ctx.view.composing && redo(ctx.view.state, ctx.view.dispatch);
const darFoco = (): void => ctx.view.focus();

function aplicarTema(nombre: string): void {
  const raiz = document.documentElement.classList;
  raiz.toggle("tema-sepia", nombre === "sepia");
  raiz.toggle("tema-oscuro", nombre === "oscuro");
}

// Aviso flotante (fuera de <body>, por el zoom del modo página).
const aviso = document.getElementById("aviso") as HTMLElement;
document.documentElement.appendChild(aviso);
let temporizadorAviso = 0;
function avisoTemporal(texto: string, ms?: number): void {
  clearTimeout(temporizadorAviso);
  aviso.textContent = texto;
  aviso.style.left = (window.innerWidth - aviso.offsetWidth) / 2 + "px";
  aviso.style.top = "12px";
  aviso.classList.add("visible");
  temporizadorAviso = window.setTimeout(() => aviso.classList.remove("visible"), ms || 2500);
}

const comandos: Comandos = {
  ponerContenido, htmlActual, htmlDocumento, quitarFoco, darFoco, deshacer, rehacer, aplicarTema, avisoTemporal, aplicarCSSDatos,
  ponerTextos,
  analisisDisponible: analisis.analisisDisponible, datosAnalisis: analisis.datosAnalisis,
  pintarAnalisis: analisis.pintarAnalisis, borrarAnalisis: analisis.borrarAnalisis,
  mostrarCategorias: analisis.mostrarCategorias, modoAnalisis: analisis.modoAnalisis,
  aplicarCSSAnalisis: analisis.aplicarCSSAnalisis, mostrarMarcas: analisis.mostrarMarcas,
  formatear: formato.formatear, quitarFormato: formato.quitarFormato, resaltar: formato.resaltar,
  colorear: formato.colorear, aplicarEstilo: formato.aplicarEstilo, formatoSeleccion: formato.formatoSeleccion,
  estadoYUsos: formato.estadoYUsos, usosDatos: formato.usosDatos, formatoParaEstilo: formato.formatoParaEstilo,
  cifrasEnHorizontal: formato.cifrasEnHorizontal, olvidarDatos: formato.olvidarDatos, insertarSalto,
  alinear: parrafo.alinear, sangrar: parrafo.sangrar, primeraLinea: parrafo.primeraLinea, interlinear: parrafo.interlinear,
  listar: parrafo.listar, bordear: parrafo.bordear, sombrear: parrafo.sombrear,
  infoEnlace: enlace.infoEnlace, ponerEnlace: enlace.ponerEnlace, quitarEnlace: enlace.quitarEnlace,
  insertarImagen: imagen.insertarImagen, infoImagen: imagen.infoImagen, ponerImagen: imagen.ponerImagen,
  insertarTabla: tabla.insertarTabla, editarTabla: tabla.editarTabla,
  activarAutoFurigana: furigana.activarAutoFurigana, pedirSeleccionFurigana: furigana.pedirSeleccionFurigana,
  terminarPedidoFurigana: furigana.terminarPedidoFurigana, textoPendiente: furigana.textoPendiente,
  aplicarPendiente: furigana.aplicarPendiente, infoRuby: furigana.infoRuby, reemplazarRuby: furigana.reemplazarRuby,
  textoSeleccion: furigana.textoSeleccion, reemplazarSeleccion: furigana.reemplazarSeleccion,
  quitarFurigana: furigana.quitarFurigana, mostrarFurigana: furigana.mostrarFurigana, estadoMenu: furigana.estadoMenu,
  configurarPagina: paginas.configurarPagina, modoPagina: paginas.modoPagina, infoPaginas: paginas.infoPaginas,
  irAPagina: paginas.irAPagina, configurarNumeracion: paginas.configurarNumeracion,
  ponerZoomVista: paginas.ponerZoomVista, datosEstadisticas: paginas.datosEstadisticas,
  estadisticasConPaginas: paginas.estadisticasConPaginas,
  tablasBusqueda: busqueda.tablasBusqueda, buscar: busqueda.buscar, reemplazar: busqueda.reemplazar,
  reemplazarTodo: busqueda.reemplazarTodo, aplicarVista: herramientas.aplicarVista,
  textosParaConvertir: herramientas.textosParaConvertir, aplicarConversion: herramientas.aplicarConversion,
  insertarSimbolo: herramientas.insertarSimbolo, esquema: herramientas.esquema, irATitulo: herramientas.irATitulo,
  textosParaTraducir,
} as Comandos;

// Las funciones del puente van también en window: las pruebas las llaman directamente, como antes.
const ventana = window as unknown as Record<string, unknown>;
for (const nombre of COMANDOS_PUENTE) {
  ventana[nombre] = comandos[nombre]!;
}
paginas.iniciarPaginas();
ctx.puente = iniciarPuente((nombre) => ventana[nombre] as Funcion | undefined);
ventana.avisosPuente = ctx.puente.avisos;
instalarPruebas();
ctx.view.focus();
