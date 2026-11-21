"""Fase 6g dentro de la app (PySide6): lo que Playwright no puede probar.

Construye la ventana de verdad (oculta) y comprueba con el Chromium de PySide6:
los menús nuevos; Archivo → Abrir reciente (QSettings); Importar texto (UTF-8
y Shift-JIS); la autorrecuperación (la copia cada 60 s, que se borra al
guardar y al cerrar, y una segunda ventana que ofrece recuperar la copia de
un cierre brusco pero no la de una ventana abierta: QLockFile); las marcas de
formato; el panel de navegación (y que se rehace solo tras una pausa al
escribir, como el análisis gramatical); el tamaño del furigana; el salto de
página con Ctrl+Intro, Deshacer y el PDF; y la página fija (A4, 15 mm).
Deja un PDF con dos saltos para mirarlo.

Escribe el resultado en `tests/datos/prueba_6g_qt.md` y el PDF en
`tests/datos/prueba_6g_saltos.pdf`.

Uso (en el .venv, desde la carpeta del proyecto):
    pytest tests/prueba_6g_qt.py -s
No entra en un `pytest` a secas (el nombre no empieza por test_). Lo deja
todo como estaba: los ajustes de QSettings se copian al empezar y se
devuelven al acabar, y las copias de autorrecuperación van a una carpeta
temporal (no se toca %APPDATA%).
"""
import json
import pathlib
import shutil
import tempfile
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from furiedit import document, pagina, recuperacion  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DATOS = RAIZ / "tests/datos"
SALIDA = DATOS / "prueba_6g_qt.md"
R = "<ruby>今日<rt>きょう</rt></ruby>"
S = '<div class="salto"></div>'
INFORME = []
TEMPORAL = pathlib.Path(tempfile.mkdtemp(prefix="furiedit_6g_"))
CARPETA_REC = TEMPORAL / "recuperacion"


def _esperar(arrancar, senal=None, limite=20000):
    bucle = QEventLoop()
    caja = []

    def fin(*args):
        caja.append(args)
        bucle.quit()

    if senal is not None:
        senal.connect(fin)
        arrancar()
    else:
        arrancar(fin)
    QTimer.singleShot(limite, bucle.quit)
    bucle.exec()
    if senal is not None:
        senal.disconnect(fin)
    if not caja:
        raise TimeoutError("Qt no respondió a tiempo")
    return caja[0]


def _pausa(ms=150):
    _esperar(lambda fin: QTimer.singleShot(ms, fin))


def _abrir_ventana():
    from furiedit.ui.main_window import MainWindow

    v = MainWindow(carpeta_recuperacion=CARPETA_REC)
    v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    v.show()
    if not v._cargado:
        _esperar(lambda: None, v.view.loadFinished)
    _pausa(300)
    return v


@pytest.fixture(scope="module")
def ventana():
    app = QApplication.instance() or QApplication([])  # noqa: F841
    ajustes = QSettings("FuriEdit", "FuriEdit")
    copia_ajustes = {k: ajustes.value(k) for k in ajustes.allKeys()}
    v = _abrir_ventana()
    INFORME.append(f"# Fase 6g en la app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    yield v
    v.dirty = False  # que no pregunte por guardar
    v.close()
    # QSettings como estaba (también la geometría que guarda el cierre).
    for k in ajustes.allKeys():
        if k not in copia_ajustes:
            ajustes.remove(k)
    for k, valor in copia_ajustes.items():
        ajustes.setValue(k, valor)
    ajustes.sync()
    shutil.rmtree(TEMPORAL, ignore_errors=True)
    DATOS.mkdir(exist_ok=True)
    SALIDA.write_text("\n".join(INFORME) + "\n", encoding="utf-8")
    print(f"\nResultado escrito en {SALIDA}")


def js(v, codigo):
    """Evalúa en el editor y devuelve el resultado (como texto JSON, igual que la app)."""
    texto = _esperar(lambda fin: v.view.page().runJavaScript(f"JSON.stringify({codigo})", 0, fin))[0]
    return json.loads(texto) if texto else None


def poner(v, html, datos=None):
    v._set_content(html, None, datos)
    _pausa(250)


def html(v):
    return js(v, "sinAnclas(editor.innerHTML)")


def en_linea(v, i, al_final=False):
    js(v, f"(cursorEnBordeDeLinea(lineasDeNodos(editor)[{i}], {'true' if al_final else 'false'}), true)")


def escribir(v, texto):
    """Como al teclear: un cambio de verdad (avisa a Python con «mod:»)."""
    js(v, f"(document.execCommand('insertText', false, {json.dumps(texto)}), true)")


def abrir_panel(accion, abierto=True):
    """Como al pulsarlo en el menú Ver. setChecked() no sirve: la acción de un
    panel acoplado (toggleViewAction) solo lo abre o lo cierra con trigger()."""
    if accion.isChecked() != abierto:
        accion.trigger()


def anota(nombre, ok, detalle=""):
    INFORME.append(f"- {'OK' if ok else 'FALLO'}: {nombre}" + (f" — {detalle}" if detalle else ""))
    return ok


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


def test_menus(ventana):
    v = ventana
    archivo = menu(v, "Archivo")
    ok = anota("Archivo: Abrir reciente (submenú) e Importar texto…",
               "Abrir reciente" in textos(archivo) and "Importar texto…" in textos(archivo), repr(textos(archivo)))
    insertar = menu(v, "Insertar")
    ok &= anota("Insertar empieza por Salto de página (Ctrl+Intro)",
                textos(insertar)[0].startswith("Salto de página") and "Ctrl+Intro" in textos(insertar)[0],
                textos(insertar)[0])
    formato = menu(v, "Formato")
    furi = next(a.menu() for a in formato.actions() if a.menu() and "furigana" in a.text())
    ok &= anota("Formato → Tamaño del furigana: 40 a 60 %", len(furi.actions()) == 5
                and furi.actions()[2].isChecked(), repr(textos(furi)))
    ver = textos(menu(v, "Ver"))
    ok &= anota("Ver: Mostrar marcas de formato y Panel de navegación",
                any(t.startswith("Mostrar marcas de formato") for t in ver) and "Panel de navegación" in ver, repr(ver))
    assert ok, f"ver {SALIDA}"


def test_recientes(ventana):
    v = ventana
    v.ajustes.setValue("archivos/recientes", [])
    rutas = []
    for i in range(12):
        ruta = TEMPORAL / f"doc{i}.html"
        document.save(str(ruta), f"<div>{i}</div>")
        rutas.append(ruta)
        v._abrir_ruta(ruta)
        _pausa(50)
    lista = v._lista_recientes()
    ok = anota("abrir 12 documentos: quedan los 10 últimos, el último primero",
               len(lista) == 10 and lista[0] == str(rutas[-1]) and lista[-1] == str(rutas[2]), repr(lista[:3]))
    v._abrir_ruta(rutas[5])
    ok &= anota("volver a abrir uno lo sube (sin repetirlo)",
                v._lista_recientes()[0] == str(rutas[5]) and len(v._lista_recientes()) == 10)
    poner(v, "<div>nuevo</div>")
    ruta = TEMPORAL / "guardado.html"
    _esperar(lambda fin: v._write(ruta, lambda: fin()))
    ok &= anota("guardar también lo pone el primero", v._lista_recientes()[0] == str(ruta))
    v._llenar_recientes()
    acciones = [a for a in v.menu_recientes.actions() if not a.isSeparator()]
    ok &= anota("el submenú: diez documentos y «Vaciar la lista»",
                len(acciones) == 11 and acciones[0].text().startswith("&1") and acciones[0].toolTip() == str(ruta),
                repr([a.text() for a in acciones[:2]]))
    acciones[0].trigger()
    _pausa(300)
    ok &= anota("pulsar uno lo abre", v.path == ruta and html(v) == "<div>nuevo</div>", str(v.path))
    rutas[5].unlink()
    aviso = responder("OK")
    v.open_recent(str(rutas[5]))
    _pausa(400)
    ok &= anota("uno que ya no existe se quita de la lista (con aviso)",
                str(rutas[5]) not in v._lista_recientes() and bool(aviso) and "no existe" in aviso[0].lower(),
                str(aviso[:1]))
    v.ajustes.setValue("archivos/recientes", [str(ruta)])  # un solo elemento: QSettings da un texto
    ok &= anota("con un solo documento en QSettings", v._lista_recientes() == [str(ruta)])
    assert ok, f"ver {SALIDA}"


def test_importar(ventana):
    v = ventana
    utf8 = TEMPORAL / "utf8.txt"
    utf8.write_bytes("日本語の文。\n\n二段落目\n".encode("utf-8"))
    sjis = TEMPORAL / "sjis.txt"
    sjis.write_bytes("髙橋さんの①番目\r\n終わり\r\n".encode("cp932"))
    v._importar_ruta(utf8)
    _pausa(300)
    ok = anota("UTF-8: un párrafo por línea", html(v) == "<div>日本語の文。</div><div><br></div><div>二段落目</div>",
               html(v))
    mensaje = v.statusBar().currentMessage()
    ok &= anota("dice la codificación", "UTF-8" in mensaje, mensaje)
    ok &= anota("es un documento nuevo, sin nombre y sin guardar", v.path is None and v.dirty)
    v.dirty = False
    v._importar_ruta(sjis)
    _pausa(300)
    mensaje = v.statusBar().currentMessage()
    ok &= anota("Shift-JIS (cp932, con 髙 y ①)", html(v) == "<div>髙橋さんの①番目</div><div>終わり</div>"
                and "Shift-JIS" in mensaje, f"{html(v)} | {mensaje}")
    v.dirty = False
    assert ok, f"ver {SALIDA}"


def test_autorrecuperacion(ventana):
    v = ventana
    v.dirty = False
    poner(v, "<div>あ</div>")
    copia = CARPETA_REC / f"{v.id_recuperacion}.html"
    v._autoguardar()
    _pausa(200)
    ok = anota("sin cambios no se deja copia", not copia.exists())
    en_linea(v, 0, True)
    escribir(v, "いう")
    _pausa(200)
    v._autoguardar()
    _pausa(300)
    ok &= anota("con cambios, la copia (es un documento de FuriEdit)",
                copia.exists() and document.load(str(copia))[0] == "<div>あいう</div>",
                document.load(str(copia))[0] if copia.exists() else "no está")
    antes = copia.stat().st_mtime_ns if copia.exists() else 0
    _pausa(50)
    v._autoguardar()
    _pausa(300)
    ok &= anota("sin cambios nuevos no se vuelve a escribir", copia.exists() and copia.stat().st_mtime_ns == antes)
    ok &= anota("la ventana tiene su candado (QLockFile)",
                (CARPETA_REC / f"{v.id_recuperacion}.lock").exists() and v._ventana_abierta(v.id_recuperacion))
    ok &= anota(f"cada {v._timer_copia.interval() // 1000} s", v._timer_copia.interval() == 60_000
                and v._timer_copia.isActive())
    ruta = TEMPORAL / "con_nombre.html"
    _esperar(lambda fin: v._write(ruta, lambda: fin()))
    ok &= anota("al guardar se borra", not copia.exists())
    escribir(v, "え")
    _pausa(200)
    v._autoguardar()
    _pausa(300)
    meta = json.loads((CARPETA_REC / f"{v.id_recuperacion}.json").read_text(encoding="utf-8"))
    ok &= anota("la copia sabe de qué archivo es", meta["ruta"] == str(ruta), meta["ruta"])

    # Una copia de una ventana que se cerró de golpe (sin candado) y la de esta,
    # que sigue abierta: una segunda ventana ofrece solo la primera.
    recuperacion.guardar(CARPETA_REC, "rota", f"<div>{R}recuperado</div>", document.normalizar({"furigana": 55}),
                         str(TEMPORAL / "perdido.html"))
    visto = responder("Recuperar")
    v2 = _abrir_ventana()
    _pausa(1500)
    ok &= anota("una segunda ventana ofrece la copia del cierre brusco",
                bool(visto) and "perdido.html" in str(visto[0]), str(visto[:1]))
    ok &= anota("y la recupera: texto, datos, nombre y sin guardar",
                html(v2) == f"<div>{R}recuperado</div>" and v2.datos["furigana"] == 55
                and v2.path == TEMPORAL / "perdido.html" and v2.dirty, f"{html(v2)} {v2.path} {v2.dirty}")
    ok &= anota("la copia vieja pasa a ser de la ventana nueva",
                not (CARPETA_REC / "rota.html").exists()
                and (CARPETA_REC / f"{v2.id_recuperacion}.html").exists())
    ok &= anota("la de la primera ventana (abierta) no se ha tocado",
                (CARPETA_REC / f"{v.id_recuperacion}.html").exists())
    v2.dirty = False
    v2.close()
    _pausa(200)
    ok &= anota("al cerrar bien, la copia y el candado se borran",
                not (CARPETA_REC / f"{v2.id_recuperacion}.html").exists()
                and not (CARPETA_REC / f"{v2.id_recuperacion}.lock").exists())

    recuperacion.guardar(CARPETA_REC, "otra", "<div>otra</div>", None, None)
    visto = responder("Descartar")
    v3 = _abrir_ventana()
    _pausa(1500)
    ok &= anota("Descartar la borra", bool(visto) and "Sin título" in str(visto[0])
                and not (CARPETA_REC / "otra.html").exists() and html(v3) == "", str(visto[:1]))
    v3.dirty = False
    v3.close()
    _pausa(200)
    v.dirty = False
    poner(v, "")
    ok &= anota("Nuevo (o Abrir) descarta también la copia del documento de antes",
                not (CARPETA_REC / f"{v.id_recuperacion}.html").exists())
    INFORME.append(f"  - Carpeta de verdad (no se ha tocado): {pathlib.Path(v.ruta_diccionario).parent / 'recuperacion'}")
    assert ok, f"ver {SALIDA}"


def test_marcas(ventana):
    v = ventana
    poner(v, f'あい<div>{R}の　本</div><div><br></div><div class="e-titulo1">題</div>')
    v.acc_marcas.setChecked(True)
    _pausa(200)
    n = js(v, "capaMarcas.childElementCount")
    ok = anota("Ver → Mostrar marcas de formato: un ¶ por línea", n == 4, f"{n}")
    ok &= anota("y el 　 con CSS.highlights", js(v, "CSS.highlights.get('marca-espacio').size") == 1)
    ok &= anota("se recuerda (QSettings vista/marcas)", v.ajustes.value("vista/marcas", type=bool) is True)
    js(v, "(pedir('marcas'), true)")  # lo que hace Ctrl+Mayús+8 en el editor
    _pausa(200)
    ok &= anota("Ctrl+Mayús+8 (el aviso del editor) lo quita", not v.acc_marcas.isChecked()
                and js(v, "capaMarcas.childElementCount") == 0)
    assert ok, f"ver {SALIDA}"


def test_navegacion(ventana):
    v = ventana
    poner(v, f'<div class="e-titulo1">{R}の章</div><div>本文</div><div class="e-titulo2">節</div>'
             '<div class="e-titulo1">終</div>')
    abrir_panel(v.acc_navegacion)
    _pausa(300)
    p = v.panel_navegacion
    INFORME.append(f"  - Ventana isVisible {v.isVisible()}; panel isVisible {p.isVisible()}, isHidden {p.isHidden()}")
    ok = anota("el panel está abierto", not p.isHidden())
    ok &= anota("Ver → Panel de navegación: el esquema", p.titulos() == ["今日の章", "  節", "終"], repr(p.titulos()))
    item = p.arbol.topLevelItem(0).child(0)
    p._pulsado(item, 0)
    _pausa(200)
    escribir(v, "x")
    _pausa(100)
    ok &= anota("pulsar un título lleva el cursor a él", '<div class="e-titulo2">x節</div>' in html(v), html(v))
    en_linea(v, 3, True)
    escribir(v, "の話")
    _pausa(1000)  # la pausa de los paneles (600 ms)
    ok &= anota("tras una pausa al escribir se rehace solo", p.titulos()[-1] == "終の話", repr(p.titulos()))
    largo = "".join(f'<div class="e-titulo1">第{i}章</div><div>{"あ" * 400}</div>' for i in range(60))
    poner(v, largo)
    _pausa(500)
    ok &= anota("al cargar un documento, también", len(p.titulos()) == 60, f"{len(p.titulos())}")
    en_linea(v, 0, True)
    escribir(v, "追加")
    _pausa(1000)
    ok &= anota(f"por encima de {v._caracteres:,} caracteres (umbral 20.000) no se rehace solo",
                p.titulos()[0] == "第0章", p.titulos()[0])
    p.boton_actualizar.click()
    _pausa(300)
    ok &= anota("pero sí con Actualizar", p.titulos()[0] == "第0章追加", p.titulos()[0])
    abrir_panel(v.acc_navegacion, False)
    v.dirty = False
    assert ok, f"ver {SALIDA}"


def test_analisis_al_escribir(ventana):
    """El análisis gramatical se rehace solo tras una pausa (8.4; necesita MeCab)."""
    v = ventana
    poner(v, "<div>私は本を読む。</div>")
    abrir_panel(v.acc_analisis)
    _pausa(800)
    antes = dict(v.recuento_analisis or {})
    en_linea(v, 0, True)
    escribir(v, "猫が走る。")
    _pausa(1200)
    despues = dict(v.recuento_analisis or {})
    ok = anota("con el panel abierto, se rehace tras una pausa al escribir",
               bool(antes) and sum(despues.values()) > sum(antes.values()), f"{antes} → {despues}")
    v.borrar_analisis()
    escribir(v, "犬")
    _pausa(1000)
    ok &= anota("con el análisis borrado, no se vuelve a hacer solo", v.recuento_analisis is None)
    abrir_panel(v.acc_analisis, False)
    v.dirty = False
    assert ok, f"ver {SALIDA}"


def test_tamano_furigana(ventana):
    v = ventana
    poner(v, f"<div>{R}</div>")
    furi = next(a.menu() for a in menu(v, "Formato").actions() if a.menu() and "furigana" in a.text())
    furi.actions()[4].trigger()  # 60 %
    _pausa(200)
    rel = js(v, "parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)"
                " / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)")
    ok = anota("Formato → Tamaño del furigana → 60 %", abs(rel - 0.6) < 0.01 and v.datos["furigana"] == 60
               and v.dirty, f"{rel:.3f}")
    ruta = TEMPORAL / "furigana.html"
    _esperar(lambda fin: v._write(ruta, lambda: fin()))
    ok &= anota("se guarda con el documento", document.load(str(ruta))[1]["furigana"] == 60)
    poner(v, "<div>x</div>")
    ok &= anota("un documento nuevo vuelve al 50 %", v.datos["furigana"] == 50 and furi.actions()[2].isChecked())
    v._abrir_ruta(ruta)
    _pausa(300)
    ok &= anota("al abrirlo, el menú marca el suyo", furi.actions()[4].isChecked())
    v.dirty = False
    assert ok, f"ver {SALIDA}"


def test_salto_y_pagina(ventana):
    v = ventana
    doc = "<div>一ページ目</div><div>二ページ目</div>"
    poner(v, doc)
    en_linea(v, 0, True)
    v.view.setFocus()
    QTest.keyClick(v.view.focusProxy(), Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    _pausa(300)
    ok = anota("Ctrl+Intro (tecla de verdad) pone el salto", html(v) == f"<div>一ページ目</div>{S}<div><br></div>"
               "<div>二ページ目</div>", html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    _pausa(200)
    ok &= anota("Editar → Deshacer lo quita de un paso", html(v) == doc, html(v))
    en_linea(v, 1)
    insertar = menu(v, "Insertar")
    insertar.actions()[0].trigger()
    _pausa(300)
    ok &= anota("Insertar → Salto de página", html(v) == f"<div>一ページ目</div>{S}<div>二ページ目</div>", html(v))
    en_linea(v, 2, True)
    v.insert_page_break()
    _pausa(300)
    escribir(v, "三ページ目")
    _pausa(500)
    ok &= anota("el recuento no lo cuenta", v.lbl_recuento.text() == "15 caracteres", v.lbl_recuento.text())
    ok &= anota("la página del editor es la de pagina.py",
                js(v, "PAGINA.altoUtilPx") == pagina.para_editor()["altoUtilPx"])
    ruta = DATOS / "prueba_6g_saltos.pdf"
    DATOS.mkdir(exist_ok=True)
    resultado = _esperar(lambda: v._exportar_pdf(ruta), v.view.page().pdfPrintingFinished)
    _pausa(200)
    hojas, tamano = "?", "?"
    try:
        from PySide6.QtPdf import QPdfDocument

        pdf = QPdfDocument()
        pdf.load(str(ruta))
        hojas = pdf.pageCount()
        punto = pdf.pagePointSize(0)
        tamano = (round(punto.width()), round(punto.height()))
        pdf.close()
    except ImportError:
        pass
    # A4 = 595,28 × 841,89 pt: según cómo redondee Chromium la hoja, 841 o 842.
    a4 = tamano == "?" or (abs(tamano[0] - 595) <= 1 and abs(tamano[1] - 842) <= 1)
    ok &= anota("PDF: tres hojas (cada salto empieza una) en A4", bool(resultado[1]) and hojas in (3, "?") and a4,
                f"{hojas} hojas, {tamano} pt")
    v.dirty = False
    assert ok, f"ver {SALIDA}"
