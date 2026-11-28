"""Lo que comparten los tests de Qt (`test_*_qt.py`): no es un test (H-16, 6i.2 F3.5).

Antes, cada `prueba_*_qt.py` tenía su copia de `_esperar`, `_pausa`, `ventana`, `js`, `poner`, `anota`… Aquí
están una sola vez, y las esperas van por pytest-qt (`qtbot`): `waitSignal` para una señal, `waitCallback` para
una respuesta de `runJavaScript` y `waitUntil` para una condición. El `QtBot` es el de la sesión (fixture `bot`
de `tests/conftest.py`): las ventanas son de módulo (los tests de cada archivo van en orden sobre la misma
ventana) y el `qtbot` de pytest-qt es de función.

Importa PySide6: solo lo importan los tests de Qt, después de su `pytest.importorskip`.
"""
import json
import pathlib
import re
import time
import unicodedata

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DATOS = RAIZ / "tests/datos"
LIMITE = 20000  # ms; el de siempre (test_modo_pagina_qt usa 60000)

BOT = None  # el QtBot de la sesión: lo pone la fixture `bot` de conftest.py


def _bot():
    if BOT is None:
        raise RuntimeError("falta la fixture `bot` (tests/conftest.py)")
    return BOT


# ---------------------------------------------------------------------------
# Esperas
# ---------------------------------------------------------------------------


def esperar(arrancar, senal=None, limite=LIMITE):
    """Arranca algo y espera su respuesta; devuelve sus argumentos (una tupla).

    Con `senal`: llama a `arrancar()` y espera esa señal. Sin ella: llama a `arrancar(fin)` y espera a que se
    llame a `fin`. Si no llega en `limite` ms, `TimeoutError` (el de pytest-qt), como antes.
    """
    bot = _bot()
    if senal is not None:
        with bot.waitSignal(senal, timeout=limite) as espera:
            arrancar()
        return tuple(espera.args or ())
    with bot.waitCallback(timeout=limite) as fin:
        arrancar(fin)
    return tuple(fin.args or ())


def pausa(ms=150):
    """Una pausa fija: tras un cambio que no avisa cuando ha terminado (los mismos ms que antes)."""
    _bot().wait(ms)


def esperar_hasta(condicion, limite=LIMITE):
    """Espera a que `condicion()` sea verdad (sin pausa fija)."""
    _bot().waitUntil(condicion, timeout=limite)


# ---------------------------------------------------------------------------
# El informe en Markdown de cada test (tests/datos/<nombre>.md)
# ---------------------------------------------------------------------------


class Informe:
    """Las líneas del informe; `anota()` apunta una comprobación con OK o FALLO y la devuelve."""

    def __init__(self, nombre):
        self.salida = DATOS / f"{nombre}.md"
        self.lineas = []

    def append(self, linea):
        self.lineas.append(linea)

    def anota(self, nombre, ok, detalle=""):
        self.lineas.append(f"- {'OK' if ok else 'FALLO'}: {nombre}" + (f" — {detalle}" if detalle else ""))
        return ok

    def escribir(self):
        self.salida.parent.mkdir(exist_ok=True)
        self.salida.write_text("\n".join(self.lineas) + "\n", encoding="utf-8")
        print(f"\nResultado escrito en {self.salida}")


# ---------------------------------------------------------------------------
# La ventana y el editor
# ---------------------------------------------------------------------------


def abrir_ventana(carpeta_recuperacion=None, limite=LIMITE, tamano=None):
    """`MainWindow` de verdad, oculta, con el editor cargado (como en main.py, sin argumentos o con la carpeta
    de las copias de autorrecuperación). `tamano` (ancho, alto): se pone antes de mostrarla."""
    from furiedit.ui.main_window import MainWindow

    v = MainWindow() if carpeta_recuperacion is None else MainWindow(carpeta_recuperacion=carpeta_recuperacion)
    v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    if tamano is not None:
        v.resize(*tamano)
    v.show()
    esperar_hasta(lambda: v._cargado, limite)
    pausa(300)
    return v


def js(v, codigo, limite=LIMITE, atrapar=False):
    """Evalúa en el editor y devuelve el resultado (como texto JSON, igual que la app).

    Con `atrapar`, un error de JS vuelve como `RuntimeError` en lugar de como `None`.
    """
    if atrapar:
        codigo = (f"(() => {{ try {{ return JSON.stringify({codigo}); }} "
                  f"catch (e) {{ return JSON.stringify({{error: String(e)}}); }} }})()")
    else:
        codigo = f"JSON.stringify({codigo})"
    texto = esperar(lambda fin: v.view.page().runJavaScript(codigo, 0, fin), limite=limite)[0]
    r = json.loads(texto) if texto else None
    if atrapar and isinstance(r, dict) and set(r) == {"error"}:
        raise RuntimeError(r["error"])
    return r


def poner(v, html, datos=None, ms=200):
    """Otro documento en el editor (como al abrir uno), y una pausa."""
    v._set_content(html, None, datos)
    pausa(ms)


def elegir(v, ini, fin):
    js(v, f"(seleccionar(rangoLetras(editor, {ini}, {fin})), true)")


def todo(v):
    js(v, "(seleccionar(rangoLetras(editor, 0, letras(editor).length)), true)")


def html(v):
    return js(v, "sinAnclas(editor.innerHTML)")


def menu(v, nombre):
    return next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == nombre)


def textos(m):
    return [a.text().replace("&", "") for a in m.actions()]


RELOJES = []  # que el recolector no se lleve los de responder()


def responder(boton, limite=8000):
    """Pulsa el botón con ese texto en el próximo cuadro de mensaje que salga.
    Lo busca cada 100 ms (el cuadro sale cuando le toca). Devuelve una lista que
    recibe el texto del cuadro (vacía si no sale ninguno)."""
    visto = []
    reloj = QTimer()
    RELOJES.append(reloj)
    reloj.setInterval(100)
    inicio = time.time()

    def mirar():
        caja = QApplication.activeModalWidget()
        if isinstance(caja, QMessageBox):
            visto.append(caja.text())
            for b in caja.buttons():
                if b.text().replace("&", "") == boton:
                    b.click()
                    break
            else:
                caja.reject()
            reloj.stop()
        elif time.time() - inicio > limite / 1000:
            reloj.stop()

    reloj.timeout.connect(mirar)
    reloj.start()
    return visto


# ---------------------------------------------------------------------------
# El PDF con QtPdf (antes, `_franjas` de prueba_paginas_qt.py, que usaba también prueba_6h_qt.py)
# ---------------------------------------------------------------------------


def franjas_pdf(ruta, banda=40, extremos=40):
    """Como paginas_comun.numeros_de_pdf pero con QtPdf: texto de las franjas de arriba y abajo.

    QPdfDocument.getSelection(p1, p2) solo funciona si p1 y p2 caen encima de una
    letra (si no, devuelve una selección vacía), así que se mira la posición de
    cada letra. Solo las primeras y las últimas de la página: el número de las
    cajas de margen se escribe antes o después del texto, no en medio, y mirar
    todas tardaría demasiado. `bruto` es el final del texto de la página, para
    el informe cuando algo falla.
    """
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    doc.load(str(ruta))
    salida = []
    for i in range(doc.pageCount()):
        tam = doc.pagePointSize(i)
        w, h = tam.width(), tam.height()
        texto = doc.getAllText(i).text()
        n = len(texto)
        indices = sorted(set(range(min(extremos, n))) | set(range(max(0, n - extremos), n)))
        abajo, arriba, xs = "", "", []
        for j in indices:
            sel = doc.getSelectionAtIndex(i, j, 1)
            letra = re.sub(r"\s", "", sel.text())
            if "\u2f00" <= letra[:1] <= "\u2fdf":  # radical ⼀ en vez de 一 (como en Chrome)
                letra = unicodedata.normalize("NFKC", letra)
            if not letra:
                continue  # saltos de línea que añade el lector: sin caja
            caja = sel.boundingRectangle()
            if caja.top() >= h - banda:
                abajo += letra
                xs.append(caja.left())
            elif caja.bottom() <= banda:
                arriba += letra
                xs.append(caja.left())
        salida.append({"abajo": abajo, "arriba": arriba, "ancho": w, "alto": h,
                       "x": xs[:1], "bruto": re.sub(r"\s", " ", texto[-15:])})
    doc.close()
    return salida
