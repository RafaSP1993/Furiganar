"""In-app checks (PySide6): what Playwright cannot test."""
import json
import pathlib
import shutil
import tempfile
import time

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

import qt_common as qt  # noqa: E402
from PySide6.QtCore import QStandardPaths, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage  # noqa: E402
from qt_common import html, js, menu, menu_texts, pause, respond, wait_for  # noqa: E402

from furiganar import document, page, recovery  # noqa: E402

pytestmark = pytest.mark.qt

DATA = qt.DATA
REPORT_PATH = qt.Report("test_file_and_view_qt")
OUTPUT = REPORT_PATH.output
check = REPORT_PATH.check


def _open_window():
    return qt.open_window(CARPETA_REC)


@pytest.fixture(scope="module")
def window(saved_settings):
    v = _open_window()
    REPORT_PATH.append(f"# Page breaks in the app ({time.strftime('%Y-%m-%d %H:%M')})\n")
    yield v
    v.dirty = False
    v.close()
    shutil.rmtree(TEMPORAL, ignore_errors=True)
    REPORT_PATH.write()


def set_html(v, content, data=None):
    qt.set_html(v, content, data, ms=250)


R = "<ruby>今日<rt>きょう</rt></ruby>"
S = '<div class="salto"></div>'
TEMPORAL = pathlib.Path(tempfile.mkdtemp(prefix="furiganar_pagebreak_"))
CARPETA_REC = TEMPORAL / "recuperacion"


def inline(v, i, at_end=False):
    js(v, f"pruebas.cursorEnLinea({i}, {'true' if at_end else 'false'})")


def write(v, text):
    """Like typing: a real change (notifies Python with «mod:»)."""
    js(v, f"(document.execCommand('insertText', false, {json.dumps(text)}), true)")


def open_panel(action, opened=True):
    """Like clicking it in the View menu. setChecked() does not work: the action of a docked panel (toggleViewAction) only opens or closes it with trigger()."""
    if action.isChecked() != opened:
        action.trigger()


def test_menus(window):
    v = window
    file_menu = menu(v, "Archivo")
    ok = check("Archivo: Abrir reciente (submenú) e Importar texto…",
               "Abrir reciente" in menu_texts(file_menu) and "Importar texto…" in menu_texts(file_menu), repr(menu_texts(file_menu)))
    insert_menu = menu(v, "Insertar")
    ok &= check("Insertar empieza por Salto de página (Ctrl+Intro)",
                menu_texts(insert_menu)[0].startswith("Salto de página") and "Ctrl+Intro" in menu_texts(insert_menu)[0],
                menu_texts(insert_menu)[0])
    format_menu = menu(v, "Formato")
    furigana_menu = next(a.menu() for a in format_menu.actions() if a.menu() and "furigana" in a.text())
    ok &= check("Formato → Tamaño del furigana: 40 a 60 %", len(furigana_menu.actions()) == 5
                and furigana_menu.actions()[2].isChecked(), repr(menu_texts(furigana_menu)))
    view_texts = menu_texts(menu(v, "Ver"))
    ok &= check("Ver: Mostrar marcas de formato y Panel de navegación",
                any(t.startswith("Mostrar marcas de formato") for t in view_texts) and "Panel de navegación" in view_texts, repr(view_texts))
    assert ok, f"ver {OUTPUT}"


def test_recent_files(window):
    v = window
    v.settings.setValue("archivos/recientes", [])
    paths = []
    for i in range(12):
        path = TEMPORAL / f"doc{i}.html"
        document.save(str(path), f"<div>{i}</div>")
        paths.append(path)
        v._open_path(path)
        pause(50)
    recent_list = v._recent_items()
    ok = check("abrir 12 documentos: quedan los 10 últimos, el último primero",
               len(recent_list) == 10 and recent_list[0] == str(paths[-1]) and recent_list[-1] == str(paths[2]), repr(recent_list[:3]))
    v._open_path(paths[5])
    ok &= check("volver a abrir uno lo sube (sin repetirlo)",
                v._recent_items()[0] == str(paths[5]) and len(v._recent_items()) == 10)
    set_html(v, "<div>nuevo</div>")
    path = TEMPORAL / "guardado.html"
    wait_for(lambda fin: v._write(path, lambda: fin()))
    ok &= check("guardar también lo pone el primero", v._recent_items()[0] == str(path))
    v._fill_recent()
    actions = [a for a in v.recent_menu.actions() if not a.isSeparator()]
    ok &= check("el submenú: diez documentos y «Vaciar la lista»",
                len(actions) == 11 and actions[0].text().startswith("&1") and actions[0].toolTip() == str(path),
                repr([a.text() for a in actions[:2]]))
    actions[0].trigger()
    pause(300)
    ok &= check("pulsar uno lo abre", v.path == path and html(v) == "<div>nuevo</div>", str(v.path))
    paths[5].unlink()
    notice = respond("OK")
    v.open_recent(str(paths[5]))
    pause(400)
    ok &= check("uno que ya no existe se quita de la lista (con aviso)",
                str(paths[5]) not in v._recent_items() and bool(notice) and "no existe" in notice[0].lower(),
                str(notice[:1]))
    v.settings.setValue("archivos/recientes", [str(path)])
    ok &= check("con un solo documento en QSettings", v._recent_items() == [str(path)])
    assert ok, f"ver {OUTPUT}"


def test_import_text(window):
    v = window
    utf8 = TEMPORAL / "utf8.txt"
    utf8.write_bytes("日本語の文。\n\n二段落目\n".encode("utf-8"))
    sjis = TEMPORAL / "sjis.txt"
    sjis.write_bytes("髙橋さんの①番目\r\n終わり\r\n".encode("cp932"))
    v._import_path(utf8)
    pause(300)
    ok = check("UTF-8: un párrafo por línea", html(v) == "<div>日本語の文。</div><div><br></div><div>二段落目</div>",
               html(v))
    message = v.statusBar().currentMessage()
    ok &= check("dice la codificación", "UTF-8" in message, message)
    ok &= check("es un documento nuevo, sin nombre y sin guardar", v.path is None and v.dirty)
    v.dirty = False
    v._import_path(sjis)
    pause(300)
    message = v.statusBar().currentMessage()
    ok &= check("Shift-JIS (cp932, con 髙 y ①)", html(v) == "<div>髙橋さんの①番目</div><div>終わり</div>"
                and "Shift-JIS" in message, f"{html(v)} | {message}")
    v.dirty = False
    assert ok, f"ver {OUTPUT}"


def test_autorecovery(window):
    v = window
    v.dirty = False
    set_html(v, "<div>あ</div>")
    copy = CARPETA_REC / f"{v.recovery_id}.html"
    v._autosave()
    pause(200)
    ok = check("sin cambios no se deja copia", not copy.exists())
    inline(v, 0, True)
    write(v, "いう")
    pause(200)
    v._autosave()
    pause(300)
    ok &= check("con cambios, la copia (es un documento de Furiganar)",
                copy.exists() and document.load(str(copy))[0] == "<div>あいう</div>",
                document.load(str(copy))[0] if copy.exists() else "no está")
    before = copy.stat().st_mtime_ns if copy.exists() else 0
    pause(50)
    v._autosave()
    pause(300)
    ok &= check("sin cambios nuevos no se vuelve a write", copy.exists() and copy.stat().st_mtime_ns == before)
    ok &= check("la ventana tiene su candado (QLockFile)",
                (CARPETA_REC / f"{v.recovery_id}.lock").exists() and v._is_window_open(v.recovery_id))
    ok &= check(f"cada {v._copy_timer.interval() // 1000} s", v._copy_timer.interval() == 60_000
                and v._copy_timer.isActive())
    path = TEMPORAL / "con_nombre.html"
    wait_for(lambda fin: v._write(path, lambda: fin()))
    ok &= check("al guardar se borra", not copy.exists())
    write(v, "え")
    pause(200)
    v._autosave()
    pause(300)
    meta = json.loads((CARPETA_REC / f"{v.recovery_id}.json").read_text(encoding="utf-8"))
    ok &= check("la copia sabe de qué archivo es", meta["ruta"] == str(path), meta["ruta"])

    recovery.save(CARPETA_REC, "rota", f"<div>{R}recuperado</div>", document.normalize({"furigana": 55}),
                         str(TEMPORAL / "perdido.html"))
    prompt_result = respond("Recuperar")
    v2 = _open_window()
    pause(1500)
    ok &= check("una segunda ventana ofrece la copia del cierre brusco",
                bool(prompt_result) and "perdido.html" in str(prompt_result[0]), str(prompt_result[:1]))
    ok &= check("y la recupera: texto, datos, nombre y sin guardar",
                html(v2) == f"<div>{R}recuperado</div>" and v2.data["furigana"] == 55
                and v2.path == TEMPORAL / "perdido.html" and v2.dirty, f"{html(v2)} {v2.path} {v2.dirty}")
    ok &= check("la copia vieja pasa a ser de la ventana nueva",
                not (CARPETA_REC / "rota.html").exists()
                and (CARPETA_REC / f"{v2.recovery_id}.html").exists())
    ok &= check("la de la primera ventana (abierta) no se ha tocado",
                (CARPETA_REC / f"{v.recovery_id}.html").exists())
    v2.dirty = False
    v2.close()
    pause(200)
    ok &= check("al cerrar bien, la copia y el candado se borran",
                not (CARPETA_REC / f"{v2.recovery_id}.html").exists()
                and not (CARPETA_REC / f"{v2.recovery_id}.lock").exists())

    recovery.save(CARPETA_REC, "otra", "<div>otra</div>", None, None)
    prompt_result = respond("Descartar")
    v3 = _open_window()
    pause(1500)
    ok &= check("Descartar la borra", bool(prompt_result) and "Sin título" in str(prompt_result[0])
                and not (CARPETA_REC / "otra.html").exists() and html(v3) == "", str(prompt_result[:1]))
    v3.dirty = False
    v3.close()
    pause(200)
    v.dirty = False
    set_html(v, "")
    ok &= check("Nuevo (o Abrir) descarta también la copia del documento de antes",
                not (CARPETA_REC / f"{v.recovery_id}.html").exists())
    real_folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    REPORT_PATH.append(f"  - Carpeta de verdad (no se ha tocado): {pathlib.Path(real_folder) / recovery.RECOVERY_DIR}")
    assert ok, f"ver {OUTPUT}"


def test_format_marks(window):
    v = window
    set_html(v, f'あい<div>{R}の　本</div><div><br></div><div class="e-titulo1">題</div>')
    v.action_marks.setChecked(True)
    pause(200)
    n = js(v, "document.getElementById('marcas').childElementCount")
    ok = check("Ver → Mostrar marcas de formato: un ¶ por línea", n == 4, f"{n}")
    ok &= check("y el 　 con CSS.highlights", js(v, "CSS.highlights.get('marca-espacio').size") == 1)
    ok &= check("se recuerda (QSettings vista/marcas)", v.settings.value("vista/marcas", type=bool) is True)
    js(v, "(pruebas.pedir('marcas'), true)")
    pause(200)
    ok &= check("Ctrl+Mayús+8 (el aviso del editor) lo quita", not v.action_marks.isChecked()
                and js(v, "document.getElementById('marcas').childElementCount") == 0)
    assert ok, f"ver {OUTPUT}"


def test_navigation(window):
    v = window
    set_html(v, f'<div class="e-titulo1">{R}の章</div><div>本文</div><div class="e-titulo2">節</div>'
             '<div class="e-titulo1">終</div>')
    open_panel(v.action_navigation)
    pause(300)
    nav_panel = v.navigation_panel
    REPORT_PATH.append(f"  - Ventana isVisible {v.isVisible()}; panel isVisible {nav_panel.isVisible()}, isHidden {nav_panel.isHidden()}")
    ok = check("el panel está abierto", not nav_panel.isHidden())
    ok &= check("Ver → Panel de navegación: el outline", nav_panel.headings() == ["今日の章", "  節", "終"], repr(nav_panel.headings()))
    item = nav_panel.tree.topLevelItem(0).child(0)
    nav_panel._on_clicked(item, 0)
    pause(200)
    write(v, "x")
    pause(100)
    ok &= check("pulsar un título lleva el cursor a él", '<div class="e-titulo2">x節</div>' in html(v), html(v))
    inline(v, 3, True)
    write(v, "の話")
    pause(1000)
    ok &= check("tras una pausa al write se rehace solo", nav_panel.headings()[-1] == "終の話", repr(nav_panel.headings()))
    long_html = "".join(f'<div class="e-titulo1">第{i}章</div><div>{"あ" * 400}</div>' for i in range(60))
    set_html(v, long_html)
    pause(500)
    ok &= check("al cargar un documento, también", len(nav_panel.headings()) == 60, f"{len(nav_panel.headings())}")
    inline(v, 0, True)
    write(v, "追加")
    pause(1000)
    ok &= check(f"por encima de {v._characters:,} caracteres (umbral 20.000) no se rehace solo",
                nav_panel.headings()[0] == "第0章", nav_panel.headings()[0])
    nav_panel.refresh_button.click()
    pause(300)
    ok &= check("pero sí con Actualizar", nav_panel.headings()[0] == "第0章追加", nav_panel.headings()[0])
    open_panel(v.action_navigation, False)
    v.dirty = False
    assert ok, f"ver {OUTPUT}"


def test_analysis_on_write(window):
    """Grammar analysis rebuilds itself after a pause (needs MeCab)."""
    v = window
    set_html(v, "<div>私は本を読む。</div>")
    open_panel(v.action_analysis)
    pause(800)
    before = dict(v.analysis_count or {})
    inline(v, 0, True)
    write(v, "猫が走る。")
    pause(1200)
    after = dict(v.analysis_count or {})
    ok = check("con el panel abierto, se rehace tras una pausa al write",
               bool(before) and sum(after.values()) > sum(before.values()), f"{before} → {after}")
    v.clear_analysis()
    write(v, "犬")
    pause(1000)
    ok &= check("con el análisis borrado, no se vuelve a hacer solo", v.analysis_count is None)
    open_panel(v.action_analysis, False)
    v.dirty = False
    assert ok, f"ver {OUTPUT}"


def test_furigana_size(window):
    v = window
    set_html(v, f"<div>{R}</div>")
    furigana_menu = next(a.menu() for a in menu(v, "Formato").actions() if a.menu() and "furigana" in a.text())
    furigana_menu.actions()[4].trigger()
    pause(200)
    rel = js(v, "parseFloat(getComputedStyle(editor.querySelector('rt')).fontSize)"
                " / parseFloat(getComputedStyle(editor.querySelector('ruby')).fontSize)")
    ok = check("Formato → Tamaño del furigana → 60 %", abs(rel - 0.6) < 0.01 and v.data["furigana"] == 60
               and v.dirty, f"{rel:.3f}")
    path = TEMPORAL / "furigana.html"
    wait_for(lambda fin: v._write(path, lambda: fin()))
    ok &= check("se guarda con el documento", document.load(str(path))[1]["furigana"] == 60)
    set_html(v, "<div>x</div>")
    ok &= check("un documento nuevo vuelve al 50 %", v.data["furigana"] == 50 and furigana_menu.actions()[2].isChecked())
    v._open_path(path)
    pause(300)
    ok &= check("al abrirlo, el menú marca el suyo", furigana_menu.actions()[4].isChecked())
    v.dirty = False
    assert ok, f"ver {OUTPUT}"


def test_page_break_and_page(window):
    v = window
    doc = "<div>一ページ目</div><div>二ページ目</div>"
    set_html(v, doc)
    inline(v, 0, True)
    v.view.setFocus()
    QTest.keyClick(v.view.focusProxy(), Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    pause(300)
    ok = check("Ctrl+Intro (tecla de verdad) pone el salto", html(v) == f"<div>一ページ目</div>{S}<div><br></div>"
               "<div>二ページ目</div>", html(v))
    v.view.page().triggerAction(QWebEnginePage.WebAction.Undo)
    pause(200)
    ok &= check("Editar → Deshacer lo quita de un paso", html(v) == doc, html(v))
    inline(v, 1)
    insert_menu = menu(v, "Insertar")
    insert_menu.actions()[0].trigger()
    pause(300)
    ok &= check("Insertar → Salto de página", html(v) == f"<div>一ページ目</div>{S}<div>二ページ目</div>", html(v))
    inline(v, 2, True)
    v.insert_page_break()
    pause(300)
    write(v, "三ページ目")
    pause(500)
    ok &= check("el recuento no lo cuenta", v.count_label.text() == "15 caracteres", v.count_label.text())
    ok &= check("la página del editor es la de pagina.py",
                js(v, "pruebas.paginas.pagina().altoUtilPx") == page.editor_metrics()["altoUtilPx"])
    path = DATA / "test_6g_page_breaks.pdf"
    DATA.mkdir(exist_ok=True)
    result = wait_for(lambda: v._export_pdf_to(path), v.view.page().pdfPrintingFinished)
    pause(200)
    pages_count, size = "?", "?"
    try:
        from PySide6.QtPdf import QPdfDocument

        pdf = QPdfDocument()
        pdf.load(str(path))
        pages_count = pdf.pageCount()
        point = pdf.pagePointSize(0)
        size = (round(point.width()), round(point.height()))
        pdf.close()
    except ImportError:
        pass
    a4 = size == "?" or (abs(size[0] - 595) <= 1 and abs(size[1] - 842) <= 1)
    ok &= check("PDF: tres hojas (cada salto empieza una) en A4", bool(result[1]) and pages_count in (3, "?") and a4,
                f"{pages_count} hojas, {size} pt")
    v.dirty = False
    assert ok, f"ver {OUTPUT}"
