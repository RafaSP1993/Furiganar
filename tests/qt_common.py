"""Helpers shared by the Qt tests (`test_*_qt.py`); this is not a test."""
import json
import pathlib
import re
import time
import unicodedata

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "tests/datos"
LIMITE = 20000

BOT = None


def _bot():
    if BOT is None:
        raise RuntimeError("falta la fixture `bot` (tests/conftest.py)")
    return BOT


def wait_for(arrancar, senal=None, limite=LIMITE):
    """Start something and wait for its reply, returning its arguments as a tuple."""
    bot = _bot()
    if senal is not None:
        with bot.waitSignal(senal, timeout=limite) as espera:
            arrancar()
        return tuple(espera.args or ())
    with bot.waitCallback(timeout=limite) as fin:
        arrancar(fin)
    return tuple(fin.args or ())


def pause(ms=150):
    """Pause for a fixed time after a change that does not signal completion."""
    _bot().wait(ms)


def wait_until(condicion, limite=LIMITE):
    """Wait until `condicion()` is true, with no fixed pause."""
    _bot().waitUntil(condicion, timeout=limite)


class Report:
    """Report lines; `check()` records a check as OK or FALLO and returns it."""

    def __init__(self, name):
        self.output = DATA / f"{name}.md"
        self.lineas = []

    def append(self, line):
        self.lineas.append(line)

    def check(self, name, ok, detalle=""):
        self.lineas.append(f"- {'OK' if ok else 'FALLO'}: {name}" + (f" — {detalle}" if detalle else ""))
        return ok

    def write(self):
        self.output.parent.mkdir(exist_ok=True)
        self.output.write_text("\n".join(self.lineas) + "\n", encoding="utf-8")
        print(f"\nResultado escrito en {self.output}")


def open_window(recovery_folder=None, limite=LIMITE, tamano=None):
    """A real, hidden `MainWindow` with the editor loaded (as in main.py, with or without the autorecovery folder)."""
    from furiganar.ui.main_window import MainWindow

    v = MainWindow() if recovery_folder is None else MainWindow(recovery_folder=recovery_folder)
    v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    if tamano is not None:
        v.resize(*tamano)
    v.show()
    wait_until(lambda: v._loaded, limite)
    pause(300)
    return v


def js(v, codigo, limite=LIMITE, atrapar=False):
    """Evaluate `codigo` in the editor and return the result (JSON text, as the app does)."""
    if atrapar:
        codigo = (f"(() => {{ try {{ return JSON.stringify({codigo}); }} "
                  f"catch (e) {{ return JSON.stringify({{error: String(e)}}); }} }})()")
    else:
        codigo = f"JSON.stringify({codigo})"
    text = wait_for(lambda fin: v.view.page().runJavaScript(codigo, 0, fin), limite=limite)[0]
    r = json.loads(text) if text else None
    if atrapar and isinstance(r, dict) and set(r) == {"error"}:
        raise RuntimeError(r["error"])
    return r


def set_html(v, html, data=None, ms=200):
    """Load another document into the editor (as when opening one), then pause."""
    v._set_content(html, None, data)
    pause(ms)


def choose(v, ini, fin):
    js(v, f"pruebas.elegir({ini}, {fin})")


def all_text(v):
    js(v, "pruebas.elegir(0, pruebas.letras())")


def html(v):
    return js(v, "htmlDocumento()")


def menu(v, name):
    return next(a.menu() for a in v.menuBar().actions() if a.text().replace("&", "") == name)


def menu_texts(m):
    return [a.text().replace("&", "") for a in m.actions()]


RELOJES = []


def respond(boton, limite=8000):
    """Click the button with that text in the next message box that appears."""
    visto = []
    reloj = QTimer()
    RELOJES.append(reloj)
    reloj.setInterval(100)
    inicio = time.time()

    def poll():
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

    reloj.timeout.connect(poll)
    reloj.start()
    return visto


def pdf_bands(ruta, banda=40, extremos=40):
    """Like pages_common.pdf_numbers but through QtPdf: top and bottom band text."""
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    doc.load(str(ruta))
    salida = []
    for i in range(doc.pageCount()):
        tam = doc.pagePointSize(i)
        w, h = tam.width(), tam.height()
        text = doc.getAllText(i).text()
        n = len(text)
        indices = sorted(set(range(min(extremos, n))) | set(range(max(0, n - extremos), n)))
        bottom, top, xs = "", "", []
        for j in indices:
            sel = doc.getSelectionAtIndex(i, j, 1)
            letra = re.sub(r"\s", "", sel.text())
            if "\u2f00" <= letra[:1] <= "\u2fdf":
                letra = unicodedata.normalize("NFKC", letra)
            if not letra:
                continue
            caja = sel.boundingRectangle()
            if caja.top() >= h - banda:
                bottom += letra
                xs.append(caja.left())
            elif caja.bottom() <= banda:
                top += letra
                xs.append(caja.left())
        salida.append({"abajo": bottom, "arriba": top, "ancho": w, "alto": h,
                       "x": xs[:1], "bruto": re.sub(r"\s", " ", text[-15:])})
    doc.close()
    return salida
