"""Los puertos y el estado de los presentadores (ADR-20, RNF-03, H-27).

- Los presentadores no importan Qt (RNF-03).
- `MainWindow` implementa las vistas que declaran los puertos y conserva los nombres que usan las pruebas
  `test_*_qt.py` (H-27). Se mira el código con `ast`: estas pruebas no necesitan PySide6.
- Desde F3.4, los métodos de los puertos están en `main_window.py` y los nombres de siempre (delegaciones), en
  `ui/delegaciones.py`, de la que hereda `MainWindow`; `main_window.py` tiene menos de 400 líneas.
"""
import ast
import inspect
import subprocess
import sys
from pathlib import Path

import pytest

from furiedit import document
from furiedit.presenters import EstadoDocumento, puertos

RAIZ = Path(__file__).resolve().parent.parent
PRESENTADORES = RAIZ / "src" / "furiedit" / "presenters"
SERVICIOS = RAIZ / "src" / "furiedit" / "services"
UI = RAIZ / "src" / "furiedit" / "ui"
VENTANA = UI / "main_window.py"
DELEGACIONES = UI / "delegaciones.py"
# La ventana y lo que salió de ella en F3.4: ninguno abre archivos ni arma el JS de los presentadores.
DE_LA_VENTANA = [VENTANA, DELEGACIONES, *(UI / f"{m}.py" for m in ("apariencia", "ayuda", "cuadros", "paneles",
                                                                  "editor_view"))]


def test_los_presentadores_no_importan_qt():
    # También los servicios (RNF-03), entre ellos los de la ventana de F3.3 (recientes y autorrecuperación).
    for archivo in sorted([*PRESENTADORES.glob("*.py"), *SERVICIOS.glob("*.py")]):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            modulos = []
            if isinstance(nodo, ast.Import):
                modulos = [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0:
                modulos = [nodo.module or ""]
            for modulo in modulos:
                assert not modulo.startswith(("PySide6", "PyQt", "shiboken")), f"{archivo.name} importa {modulo}"


def test_importar_los_presentadores_funciona_aunque_qt_no_este_instalado():
    codigo = (
        "import sys\n"
        "for m in ('PySide6', 'PyQt5', 'PyQt6', 'shiboken6'):\n"
        "    sys.modules[m] = None\n"  # un import de Qt falla con ImportError
        "import furiedit.presenters as p\n"
        "assert p.MainPresenter and p.StylePresenter and p.AnalysisPresenter and p.FilePresenter\n"
        "import furiedit.services.recientes, furiedit.services.autorrecuperacion\n"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo], cwd=RAIZ, capture_output=True, text=True,
        env={"PYTHONPATH": str(RAIZ / "src"), "PATH": ""} | _entorno_minimo(),
    )
    assert resultado.returncode == 0, resultado.stderr


def _entorno_minimo() -> dict[str, str]:
    import os

    return {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE"}}


def _clase(archivo: Path, nombre: str) -> ast.ClassDef:
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    return next(n for n in arbol.body if isinstance(n, ast.ClassDef) and n.name == nombre)


def _clase_ventana() -> ast.ClassDef:
    return _clase(VENTANA, "MainWindow")


def _clases_de_la_ventana() -> list[ast.ClassDef]:
    """`MainWindow` y la mezcla de la que hereda sus nombres de siempre (F3.4)."""
    return [_clase_ventana(), _clase(DELEGACIONES, "Delegaciones")]


def _metodos(clases: list[ast.ClassDef]) -> dict[str, ast.FunctionDef]:
    return {n.name: n for c in clases for n in c.body if isinstance(n, ast.FunctionDef)}


def _metodos_de_la_ventana() -> dict[str, ast.FunctionDef]:
    return _metodos(_clases_de_la_ventana())


def _atributos_de_clase() -> set[str]:
    return {
        t.id for c in _clases_de_la_ventana() for n in c.body if isinstance(n, ast.Assign)
        for t in n.targets if isinstance(t, ast.Name)
    }


def test_la_ventana_hereda_los_nombres_de_siempre_de_delegaciones():
    assert "Delegaciones" in [ast.unparse(b) for b in _clase_ventana().bases]


def test_la_ventana_principal_tiene_menos_de_400_lineas():
    # F3.4 (vista delgada): lo que es solo vista vive en módulos de ui/ y las delegaciones en delegaciones.py.
    assert len(VENTANA.read_text(encoding="utf-8").splitlines()) < 400


@pytest.mark.parametrize(
    "vista", [puertos.VistaPrincipal, puertos.VistaEstilo, puertos.VistaAnalisis, puertos.VistaArchivo]
)
def test_la_ventana_implementa_cada_metodo_de_las_vistas_con_los_mismos_parametros(vista):
    metodos = _metodos([_clase_ventana()])  # los de los puertos, en main_window.py (no en las delegaciones)
    for nombre in (n for n in dir(vista) if not n.startswith("_")):
        assert nombre in metodos, f"MainWindow no tiene {nombre}()"
        esperados = list(inspect.signature(getattr(vista, nombre)).parameters)[1:]  # sin self
        reales = [a.arg for a in metodos[nombre].args.args[1:]]  # sin self
        assert reales == esperados, f"{nombre}: la ventana tiene {reales}, el puerto {esperados}"


NOMBRES_DE_LAS_PRUEBAS_QT = [
    # H-27: lo que los tests de Qt (test_*_qt.py, antes prueba_*_qt.py) usan de la ventana. F3.5 quitó los que ya no
    # usaba nadie (_aviso, _error, _tabla_estadisticas, _actualizar_pagina y, del estado, _cambios y _cambios_copia).
    # La 6i.3 quitó _on_title_changed: los avisos del editor son señales del puente (ADR-22).
    "_set_content", "_cambiar_tabla", "_contar", "_poner_recuento",
    "change_zoom", "show_statistics", "convert_chars", "set_tcy", "apply_format", "clear_format", "set_text_color",
    "set_spacing", "set_paragraph_style", "insert_page_break", "update_style_from_selection", "borrar_analisis",
    "set_font_selection", "set_size_selection", "highlight", "go_to_page", "add_furigana", "edit_reading",
    "manual_furigana", "remove_furigana", "analizar_gramatica", "actualizar_esquema", "ir_a_titulo",
    "_update_title", "_marcar_modificado", "_aplicar_datos", "_aplicar_vista",
    "_aplicar_pagina", "_aplicar_zoom", "_aplicar_marcas", "_pedir_formato",
    "_autoguardar", "_write", "_exportar_pdf", "_abrir_ruta", "_importar_ruta", "_lista_recientes",
    # F3.3: los del menú Archivo (ui/actions.py), los de las pruebas de autorrecuperación y el cierre
    "new", "open", "save", "save_as", "import_text", "export_html", "export_text", "export_pdf", "open_recent",
    "_llenar_recientes", "_ventana_abierta", "_pdf_terminado", "closeEvent", "_close_now",
]
ATRIBUTOS_DEL_ESTADO = ["path", "dirty", "datos", "resaltado_actual", "color_actual", "_caracteres"]


@pytest.mark.parametrize("nombre", NOMBRES_DE_LAS_PRUEBAS_QT)
def test_la_ventana_conserva_los_metodos_que_usan_las_pruebas_de_qt(nombre):
    assert nombre in _metodos_de_la_ventana()


@pytest.mark.parametrize("nombre", ATRIBUTOS_DEL_ESTADO)
def test_la_ventana_sigue_ofreciendo_el_estado_con_su_nombre_de_siempre(nombre):
    assert nombre in _atributos_de_clase()


@pytest.mark.parametrize("nombre", ["zoom", "recuento_analisis", "id_recuperacion"])
def test_zoom_y_recuento_del_analisis_son_propiedades_de_la_ventana(nombre):
    assert nombre in _metodos_de_la_ventana()


def test_la_ventana_no_abre_ya_ni_borra_archivos_por_su_cuenta():
    # F3.3: leer, guardar, exportar y las copias son de `FilePresenter` y de los servicios; la ventana no los llama.
    usados = {
        f"{n.value.id}.{n.attr}" for archivo in DE_LA_VENTANA for n in ast.walk(ast.parse(archivo.read_text("utf-8")))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
    }
    prohibidos = {"document.load", "document.save", "document.importar_texto", "export.export_html",
                  "export.export_text", "recuperacion.guardar", "recuperacion.borrar", "recuperacion.cargar",
                  "recuperacion.pendientes", "recientes.anadir", "recientes.quitar", "recientes.limpiar"}
    assert not (usados & prohibidos), usados & prohibidos


def test_la_ventana_no_arma_ya_js_para_lo_que_cubren_los_presentadores():
    # El JS de formato, furigana, vista y análisis sale de `EditorPuente`: en main_window.py solo quedan los de la
    # propia ventana (HTML del documento, exportar, buscar, menú contextual). Si reaparece, algo se saltó el puerto.
    texto = "\n".join(archivo.read_text(encoding="utf-8") for archivo in DE_LA_VENTANA)
    for fragmento in ("formatear(", "pintarAnalisis(", "terminarPedidoFurigana(", "aplicarPendiente(", "olvidarDatos(",
                      "aplicarCSSDatos(", "activarAutoFurigana(", "infoPaginas()", "irAPagina(",
                      # F3.3: el documento entero va por el adaptador del editor (puerto `EditorDocumento`)
                      "htmlDocumento()", "htmlActual()", "anclarRubies()", "editor.blur()", "editor.focus()"):
        assert fragmento not in texto, fragmento


# ---------- el estado compartido ----------


def test_el_estado_nuevo_es_un_documento_limpio_con_los_datos_por_defecto():
    e = EstadoDocumento()
    assert e.path is None and not e.dirty and e.cambios == 0 and e.caracteres == 0
    assert e.datos == document.DATOS_POR_DEFECTO
    assert e.resaltado_actual == e.datos["resaltados"][0]["id"]
    assert e.color_actual == e.datos["colores"][0]["id"]


def test_los_datos_por_defecto_no_se_comparten_entre_estados():
    a, b = EstadoDocumento(), EstadoDocumento()
    a.datos["furigana"] = 1
    assert b.datos["furigana"] == document.DATOS_POR_DEFECTO["furigana"]


def test_marcar_modificado_cuenta_cada_cambio_y_avisa_solo_del_primero():
    e = EstadoDocumento()
    assert e.marcar_modificado() is True
    assert e.marcar_modificado() is False
    assert (e.dirty, e.cambios) == (True, 2)
