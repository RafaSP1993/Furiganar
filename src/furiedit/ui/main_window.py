"""Ventana principal: QWebEngineView con el editor contenteditable + menús."""
import copy
import json
import time
from pathlib import Path

from PySide6.QtCore import (
    QLockFile,
    QMarginsF,
    QPoint,
    QSettings,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QFont,
    QFontDatabase,
    QIntValidator,
    QKeySequence,
    QPageLayout,
    QPageSize,
)
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFontComboBox,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QToolBar,
    QToolButton,
)

from .. import (
    __version__,
    conversion,
    diccionario,
    document,
    export,
    gramatica,
    pagina,
    readings,
    recientes,
    recuperacion,
)
from ..readings import kata_to_hira, lecturas_candidatas
from ..render import furigana_ime, furiganize_html, ruby_html
from .dialogos import (
    DialogoColoresTexto,
    DialogoDiccionario,
    DialogoEstilos,
    DialogoLectura,
    DialogoNumeracion,
    DialogoResaltados,
    icono_color,
    icono_letra,
)
from .find_bar import FindBar
from .panel_analisis import PanelAnalisis
from .panel_navegacion import PanelNavegacion

EDITOR_HTML = Path(__file__).parent / "editor.html"
FILTRO = "Documentos FuriEdit (*.html *.htm);;Todos los archivos (*)"
FILTRO_TEXTO = "Texto (*.txt);;Todos los archivos (*)"
JS_GET_HTML = "htmlDocumento()"
# Autorrecuperación (Fase 6g): cada cuánto se deja una copia si hay cambios.
AUTOGUARDADO_MS = 60_000
# Paneles que se rehacen solos al escribir (análisis gramatical y navegación):
# ~600 ms después del último cambio, y solo por debajo de este tamaño (en
# caracteres, como el recuento); por encima, con su botón (sección 8.4).
PAUSA_PANELES_MS = 600
LIMITE_PANELES = 20_000
# Tamaños del furigana que ofrece el menú (en % de la letra; Fase 6g).
TAMANOS_FURIGANA = [40, 45, 50, 55, 60]
# Tamaños del texto, en puntos y como en Word. Por debajo de 12 pt el furigana
# (la mitad) se vuelve difícil de leer, pero se permite: para ver el texto más
# grande sin tocar el documento está el zoom de la vista.
TAMANOS = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]
TAMANO_MIN_PT, TAMANO_MAX_PT = 6, 200
# Zoom de la vista (no toca el documento), como el de Word.
ZOOM_MIN, ZOOM_MAX, ZOOM_PASO = 0.5, 3.0, 0.1
# Formatos de la barra: nombre en el menú, clave del JS y letra del botón.
FORMATOS = [
    ("&Negrita", "negrita", "N", "Ctrl+B"),
    ("&Subrayado", "subrayado", "S", "Ctrl+U"),
    ("&Puntos de énfasis (傍点)", "bouten", "P", "Ctrl+Mayús+P"),
    ("&Tachado", "tachado", "T", "Ctrl+Mayús+X"),
]
# Espaciado entre caracteres (文字間隔) de la selección, en em: así va con el
# tamaño de la letra. «Normal» quita el espaciado propio (queda el del estilo).
ESPACIADOS = [
    ("&Estrecho (−0,05 em)", -0.05),
    ("&Normal", 0.0),
    ("&Ancho (+0,1 em)", 0.1),
    ("&Más ancho (+0,25 em)", 0.25),
    ("Muy anc&ho (+0,5 em)", 0.5),
]
# Tipo de carácter (文字種変換, Fase 6f): texto del menú y tipo de conversion.py.
TIPOS_CARACTER = [
    ("&Hiragana (ひらがな)", "hiragana"),
    ("&Katakana (カタカナ)", "katakana"),
    ("Ancho &completo (全角)", "completo"),
    ("&Medio ancho (半角)", "medio"),
]
# Símbolos japoneses frecuentes (menú Insertar, Fase 6f): (lo que se ve, nombre,
# lo que se escribe, cierre). Con cierre es una pareja: sin selección se escribe
# con el cursor en medio; con selección, la envuelve. El IME ya ofrece el resto.
SIMBOLOS = [
    ("「」", "Comillas (かぎかっこ)", "「", "」"),
    ("『』", "Comillas dobles (二重かぎかっこ)", "『", "』"),
    ("（）", "Paréntesis (丸かっこ)", "（", "）"),
    ("【】", "Corchetes (隅付きかっこ)", "【", "】"),
    ("〔〕", "Corchetes de concha (亀甲かっこ)", "〔", "〕"),
    None,
    ("〜", "Raya ondulada (波ダッシュ)", "〜", ""),
    ("…", "Puntos suspensivos (三点リーダー)", "…", ""),
    ("……", "Puntos suspensivos dobles (……)", "……", ""),
    ("・", "Punto medio (中黒)", "・", ""),
    ("※", "Nota (米印)", "※", ""),
    ("〇", "Cero (漢数字のゼロ)", "〇", ""),
    ("々", "Repetición de kanji (踊り字)", "々", ""),
    ("〃", "Ídem (同じく記号)", "〃", ""),
    ("〒", "Código postal (郵便記号)", "〒", ""),
]
NUMEROS_EN_CIRCULO = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
FLECHAS_Y_FIGURAS = "→←↑↓○●◎△▲□■◇◆☆★♪"
# A partir de este tamaño (caracteres de HTML) el autofurigana muestra el
# cursor de espera: por debajo tarda tan poco que solo sería un parpadeo.
LIMITE_ESPERA = 3000
# Temas: clave guardada en QSettings y texto del menú. Los colores están en editor.html.
TEMAS = [
    ("sistema", "Según el &sistema"),
    ("claro", "&Claro"),
    ("sepia", "S&epia"),
    ("oscuro", "&Oscuro"),
]
# Fondo de la vista mientras carga la página (el mismo --fondo del CSS): sin destello blanco.
FONDOS = {"claro": "#eeece7", "sepia": "#e8dfcc", "oscuro": "#1b1b1d"}


def _abierto(panel) -> bool:
    """¿Está abierto el panel (el usuario no lo ha cerrado)?

    No sirve isVisible(): da False si la ventana no se ve (minimizada, o en la
    prueba de Qt, que la abre sin pintarla), y el panel sigue abierto.
    isHidden() solo mira si al panel lo han ocultado (cerrado, o el modo
    concentración)."""
    return not panel.isHidden()


def _cifra(n: int) -> str:
    """1234 -> «1.234», como se escriben los números en español."""
    return f"{n:,}".replace(",", ".")


class EditorView(QWebEngineView):
    """Vista web que avisa del clic derecho en lugar de mostrar el menú de Chromium.

    contextMenuEvent llega después de que la página haya procesado el clic
    (el JS ya sabe sobre qué palabra se pulsó), a diferencia del modo
    CustomContextMenu de Qt, que lo intercepta antes.
    """

    menu_pedido = Signal(QPoint)

    def contextMenuEvent(self, event) -> None:
        self.menu_pedido.emit(event.pos())


class MainWindow(QMainWindow):
    def __init__(self, carpeta_recuperacion: Path | None = None) -> None:
        """carpeta_recuperacion: dónde dejar las copias de autorrecuperación (por
        defecto, la carpeta de datos de la app; las pruebas ponen otra)."""
        super().__init__()
        self.path: Path | None = None
        self.dirty = False
        # Datos del documento (se guardan con él): hoy, los resaltados.
        self.datos = copy.deepcopy(document.DATOS_POR_DEFECTO)
        self.resaltado_actual = self.datos["resaltados"][0]["id"]
        self.color_actual = self.datos["colores"][0]["id"]
        self._cargado = False  # hasta que carga editor.html no hay funciones JS que llamar

        self.view = EditorView(self)
        # El editor avisa de cada modificación cambiando su título a "mod:N".
        self.view.titleChanged.connect(self._on_title_changed)
        self.view.load(QUrl.fromLocalFile(str(EDITOR_HTML)))
        self.view.menu_pedido.connect(self._menu_contextual)
        self.view.page().pdfPrintingFinished.connect(self._pdf_terminado)
        self.setCentralWidget(self.view)

        self.find_bar = FindBar(self, self._js_json)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, self.find_bar)

        # Preferencias de la vista (no se guardan en el documento).
        self.ajustes = QSettings("FuriEdit", "FuriEdit")
        self.zoom = float(self.ajustes.value("vista/zoom", 1.0))
        self.tema = str(self.ajustes.value("vista/tema", "sistema"))
        self.view.loadFinished.connect(lambda _ok: self._al_cargar_editor())

        # La ventana se abre donde se cerró (tamaño, posición y si estaba maximizada).
        geometria = self.ajustes.value("ventana/geometria")
        if geometria is None or not self.restoreGeometry(geometria):
            self.resize(900, 650)
        self._geometria_previa = None  # la de antes del modo concentración

        # Diccionario personal: lecturas fijas del usuario, en su carpeta de datos.
        carpeta = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        self.ruta_diccionario = Path(carpeta) / "diccionario.json"
        diccionario.activar(diccionario.cargar(self.ruta_diccionario))

        # Autorrecuperación (Fase 6g): esta ventana deja sus copias con su id, y
        # un candado (QLockFile) dice a otro FuriEdit que la ventana sigue abierta.
        self.carpeta_recuperacion = Path(carpeta_recuperacion or Path(carpeta) / recuperacion.CARPETA)
        self.id_recuperacion = recuperacion.nuevo_id()
        self._candado = None
        try:
            self.carpeta_recuperacion.mkdir(parents=True, exist_ok=True)
            self._candado = QLockFile(str(self.carpeta_recuperacion / f"{self.id_recuperacion}.lock"))
            self._candado.setStaleLockTime(0)  # vale mientras viva el proceso, no 30 s
            self._candado.tryLock(0)
        except OSError:
            pass  # sin carpeta no hay copias; la app funciona igual
        self._recuperacion_ofrecida = False
        self._cambios = 0         # sube con cada cambio del documento
        self._cambios_copia = 0   # los que tenía la última copia
        self._caracteres = 0      # los del último recuento (para el umbral de los paneles)
        self._timer_copia = QTimer(self)
        self._timer_copia.setInterval(AUTOGUARDADO_MS)
        self._timer_copia.timeout.connect(self._autoguardar)
        self._timer_copia.start()
        # Análisis gramatical y navegación: se rehacen tras una pausa al escribir.
        self._timer_paneles = QTimer(self)
        self._timer_paneles.setSingleShot(True)
        self._timer_paneles.setInterval(PAUSA_PANELES_MS)
        self._timer_paneles.timeout.connect(self._actualizar_paneles)

        # Recuento de caracteres: se pide ~300 ms después del último cambio,
        # no en cada tecla.
        self._timer_recuento = QTimer(self)
        self._timer_recuento.setSingleShot(True)
        self._timer_recuento.setInterval(300)
        self._timer_recuento.timeout.connect(self._contar)

        self._build_panel_analisis()
        self._build_panel_navegacion()
        self._build_menu()
        self._build_toolbar()
        self._build_status_bar()
        # Con la barra de menús oculta (modo concentración) sus atajos dejan de
        # funcionar; añadiendo las acciones también a la ventana siguen activos.
        self._registrar_atajos(self.menuBar())
        QApplication.styleHints().colorSchemeChanged.connect(
            lambda _esquema: self.tema == "sistema" and self._aplicar_tema()
        )
        self._aplicar_tema()
        self._update_title()

    # ---------- menú ----------

    def _build_menu(self) -> None:
        menu = self.menuBar().addMenu("&Archivo")
        acciones = [
            ("&Nuevo", QKeySequence.StandardKey.New, self.new),
            ("&Abrir…", QKeySequence.StandardKey.Open, self.open),
            None,  # aquí va Abrir reciente
            ("&Guardar", QKeySequence.StandardKey.Save, self.save),
            ("Guardar &como…", QKeySequence.StandardKey.SaveAs, self.save_as),
        ]
        for item in acciones:
            if item is None:
                # Fase 6g: los 10 últimos documentos abiertos o guardados (QSettings).
                self.menu_recientes = menu.addMenu("Abrir &reciente")
                self.menu_recientes.setToolTipsVisible(True)
                self.menu_recientes.aboutToShow.connect(self._llenar_recientes)
                accion = QAction("&Importar texto…", self)
                accion.setToolTip("Abre un .txt (UTF-8 o Shift-JIS) como documento nuevo, sin furigana")
                accion.triggered.connect(lambda _=False: self.import_text())
                menu.addAction(accion)
                menu.addSeparator()
                continue
            texto, atajo, funcion = item
            accion = QAction(texto, self)
            accion.setShortcut(atajo)
            # lambda: evita que Qt pase el argumento "checked" a la función
            accion.triggered.connect(lambda _=False, f=funcion: f())
            menu.addAction(accion)

        menu.addSeparator()
        menu_exp = menu.addMenu("&Exportar")
        for texto, funcion in [
            ("&HTML…", self.export_html),
            ("&PDF…", self.export_pdf),
            ("&Texto plano (sin furigana)…", self.export_text),
        ]:
            accion = QAction(texto, self)
            accion.triggered.connect(lambda _=False, f=funcion: f())
            menu_exp.addAction(accion)

        W = QWebEnginePage.WebAction
        menu_edit = self.menuBar().addMenu("&Editar")
        for item in [
            ("&Deshacer", QKeySequence.StandardKey.Undo, W.Undo),
            ("&Rehacer", QKeySequence.StandardKey.Redo, W.Redo),
            None,
            ("Cor&tar", QKeySequence.StandardKey.Cut, W.Cut),
            ("&Copiar", QKeySequence.StandardKey.Copy, W.Copy),
            ("&Pegar", QKeySequence.StandardKey.Paste, W.Paste),
            ("Seleccionar &todo", QKeySequence.StandardKey.SelectAll, W.SelectAll),
        ]:
            if item is None:
                menu_edit.addSeparator()
                continue
            texto, atajo, accion_web = item
            accion = QAction(texto, self)
            accion.setShortcut(atajo)
            accion.triggered.connect(lambda _=False, a=accion_web: self.view.page().triggerAction(a))
            menu_edit.addAction(accion)
        menu_edit.addSeparator()
        for texto, atajo, reemplazo in [("&Buscar…", "Ctrl+F", False), ("R&eemplazar…", "Ctrl+H", True)]:
            accion = QAction(texto, self)
            accion.setShortcut(QKeySequence(atajo))
            accion.triggered.connect(lambda _=False, r=reemplazo: self.show_find(r))
            menu_edit.addAction(accion)
        # Fase 6h (RF-42): Ir a página, como en Word. Fuera del modo página lo activa.
        accion = QAction("&Ir a página…", self)
        accion.setShortcut(QKeySequence("Ctrl+G"))
        accion.triggered.connect(lambda _=False: self.go_to_page())
        menu_edit.addAction(accion)

        menu_furi = self.menuBar().addMenu("&Furigana")
        for texto, atajo, funcion in [
            ("&Añadir furigana", "Ctrl+Shift+F", self.add_furigana),
            ("&Editar lectura…", "F2", self.edit_reading),
            ("Furigana &manual…", "Ctrl+Shift+M", self.manual_furigana),
            ("&Quitar furigana", "Ctrl+Shift+Q", self.remove_furigana),
            ("&Diccionario personal…", "", self.edit_dictionary),
        ]:
            accion = QAction(texto, self)
            accion.setShortcut(QKeySequence(atajo))
            accion.triggered.connect(lambda _=False, f=funcion: f())
            menu_furi.addAction(accion)

        menu_furi.addSeparator()
        self.acc_mostrar = QAction("Mostrar &furigana", self)
        self.acc_mostrar.setCheckable(True)
        self.acc_mostrar.setChecked(True)
        self.acc_mostrar.setShortcut(QKeySequence("Ctrl+Shift+H"))
        self.acc_mostrar.toggled.connect(
            lambda visible: self._js(f"mostrarFurigana({'true' if visible else 'false'})")
        )
        menu_furi.addAction(self.acc_mostrar)
        self.acc_auto = QAction("Furigana auto&mático al escribir", self)
        self.acc_auto.setCheckable(True)
        self.acc_auto.setChecked(self.ajustes.value("furigana/auto", True, type=bool))
        self.acc_auto.toggled.connect(lambda _v: self._aplicar_auto())
        menu_furi.addAction(self.acc_auto)

        self._build_menu_insertar()

        # Formato del documento. Los atajos (Ctrl+B, Ctrl+U, Ctrl+Mayús+P) los
        # recoge el JS del editor, no Qt: con el editor enfocado Chromium se
        # queda esas teclas antes que Qt (ver editor.html). Por eso estas
        # acciones no llevan setShortcut; las teclas se ven en la pista del
        # botón y en Ayuda → Atajos de teclado.
        menu_fmt = self.menuBar().addMenu("F&ormato")
        self.acciones_formato = []
        for texto, clave, _letra, teclas in FORMATOS:
            accion = QAction(texto, self)
            accion.setCheckable(True)
            accion.setToolTip(f"{texto.replace('&', '')} ({teclas})")
            accion.triggered.connect(lambda _=False, c=clave: self.apply_format(c))
            menu_fmt.addAction(accion)
            self.acciones_formato.append(accion)
        menu_esp = menu_fmt.addMenu("Espaciado entre &caracteres")
        grupo_esp = QActionGroup(self)
        # Ninguno marcado cuando la selección mezcla espaciados distintos.
        grupo_esp.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.acciones_espaciado = []
        for texto, valor in ESPACIADOS:
            accion = QAction(texto, self)
            accion.setCheckable(True)
            accion.triggered.connect(lambda _=False, v=valor: self.set_spacing(v))
            grupo_esp.addAction(accion)
            menu_esp.addAction(accion)
            self.acciones_espaciado.append((accion, valor))
        # Fase 6f: tipo de carácter de la selección y cifras en horizontal.
        menu_tipo = menu_fmt.addMenu("Tipo &de carácter")
        menu_tipo.setToolTipsVisible(True)
        for texto, tipo in TIPOS_CARACTER:
            accion = QAction(texto, self)
            accion.setToolTip("Convierte la selección; las palabras con furigana no se tocan")
            accion.triggered.connect(lambda _=False, t=tipo: self.convert_chars(t))
            menu_tipo.addAction(accion)
        self.acc_tcy = QAction("Cifras en &horizontal (縦中横)", self)
        self.acc_tcy.setCheckable(True)
        self.acc_tcy.setToolTip("De 2 a 4 cifras en una sola casilla del texto vertical")
        self.acc_tcy.triggered.connect(lambda _=False: self.set_tcy())
        menu_fmt.addAction(self.acc_tcy)
        # Fase 6g: tamaño del furigana del documento (se guarda con él).
        menu_furigana = menu_fmt.addMenu("Tamaño del &furigana")
        grupo_furi = QActionGroup(self)
        grupo_furi.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.acciones_furigana = []
        for pct in TAMANOS_FURIGANA:
            texto = f"{pct} %" + (" (normal)" if pct == document.FURIGANA_NORMAL else "")
            accion = QAction(texto, self)
            accion.setCheckable(True)
            accion.triggered.connect(lambda _=False, v=pct: self.set_furigana_size(v))
            grupo_furi.addAction(accion)
            menu_furigana.addAction(accion)
            self.acciones_furigana.append((accion, pct))
        # Fase 6h (RF-41): numeración de las páginas, del documento (sale en el
        # PDF). Sin atajo: Word no trae ninguno.
        accion = QAction("&Numeración de páginas…", self)
        accion.setToolTip("Número de página en cada hoja del modo página y del PDF")
        accion.triggered.connect(lambda _=False: self.edit_page_numbers())
        menu_fmt.addAction(accion)
        menu_fmt.setToolTipsVisible(True)
        menu_fmt.addSeparator()
        for item in [
            ("Quitar &resaltado", lambda: self.highlight("")),
            ("&Editar resaltados…", self.edit_highlights),
            ("Quitar co&lor del texto", lambda: self.set_text_color("")),
            ("Editar c&olores del texto…", self.edit_colors),
            None,
            ("&Estilos…", self.edit_styles),
            ("&Actualizar estilo según la selección", self.update_style_from_selection),
            None,
            # El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
            ("&Quitar formato\tCtrl+Espacio", self.clear_format),
        ]:
            if item is None:
                menu_fmt.addSeparator()
                continue
            texto, funcion = item
            accion = QAction(texto, self)
            accion.triggered.connect(lambda _=False, f=funcion: f())
            menu_fmt.addAction(accion)

        menu_ver = self.menuBar().addMenu("&Ver")
        menu_tema = menu_ver.addMenu("&Tema")
        grupo = QActionGroup(self)
        for clave, texto in TEMAS:
            accion = QAction(texto, self)
            accion.setCheckable(True)
            accion.setChecked(clave == self.tema)
            accion.triggered.connect(lambda _=False, c=clave: self.set_theme(c))
            grupo.addAction(accion)
            menu_tema.addAction(accion)
        menu_ver.addSeparator()
        # Zoom de la vista: agranda lo que se ve sin cambiar el documento (el
        # tamaño del texto es de la barra de formato). No sale en el PDF.
        for texto, atajos, paso in [
            ("&Acercar", ["Ctrl++", "Ctrl+="], 1),
            ("A&lejar", ["Ctrl+-"], -1),
            ("&Zoom normal", ["Ctrl+0"], 0),
        ]:
            accion = QAction(texto, self)
            accion.setShortcuts([QKeySequence(a) for a in atajos])
            accion.triggered.connect(lambda _=False, p=paso: self.change_zoom(p))
            menu_ver.addAction(accion)
        menu_ver.addSeparator()
        self.acc_vertical = QAction("Texto &vertical", self)
        self.acc_vertical.setCheckable(True)
        self.acc_vertical.setChecked(self.ajustes.value("vista/vertical", False, type=bool))
        self.acc_vertical.setShortcut(QKeySequence("Ctrl+Alt+V"))
        self.acc_vertical.toggled.connect(lambda _v: self._aplicar_vista())
        menu_ver.addAction(self.acc_vertical)
        # Fase 6h: modo página (hojas A4 con su número) o continuo. Es de la
        # vista: se recuerda, no se guarda en el documento. Ctrl+Alt+P es el de
        # «Diseño de impresión» de Word. Solo en horizontal (en vertical, desactivado).
        self.acc_pagina = QAction("Modo &página", self)
        self.acc_pagina.setCheckable(True)
        self.acc_pagina.setChecked(self.ajustes.value("vista/pagina", False, type=bool))
        self.acc_pagina.setShortcut(QKeySequence("Ctrl+Alt+P"))
        self.acc_pagina.toggled.connect(lambda _v: self._aplicar_pagina())
        menu_ver.addAction(self.acc_pagina)
        menu_ver.addSeparator()
        self.acc_concentracion = QAction("Modo &concentración", self)
        self.acc_concentracion.setCheckable(True)
        self.acc_concentracion.setShortcut(QKeySequence("F11"))
        self.acc_concentracion.toggled.connect(self._modo_concentracion)
        menu_ver.addAction(self.acc_concentracion)
        # Fase 6g: marcas de formato (¶ y 　). El atajo lo recoge el editor
        # (Ctrl+Mayús+8 por la tecla física, como Word: en el teclado español es
        # Ctrl+( ); aquí solo se enseña, como el de Quitar formato.
        self.acc_marcas = QAction("Mostrar &marcas de formato\tCtrl+Mayús+8", self)
        self.acc_marcas.setCheckable(True)
        self.acc_marcas.setChecked(self.ajustes.value("vista/marcas", False, type=bool))
        self.acc_marcas.toggled.connect(self._aplicar_marcas)
        menu_ver.addAction(self.acc_marcas)
        menu_ver.addSeparator()
        menu_ver.addAction(self.acc_navegacion)
        menu_ver.addAction(self.acc_analisis)
        accion = QAction("E&stadísticas…", self)
        accion.triggered.connect(lambda _=False: self.show_statistics())
        menu_ver.addAction(accion)
        # Esc también sale, pero solo está activo dentro del modo concentración
        # (fuera, Esc es del IME y de la barra de búsqueda).
        self.acc_salir_concentracion = QAction(self)
        self.acc_salir_concentracion.setShortcut(QKeySequence("Esc"))
        self.acc_salir_concentracion.setEnabled(False)
        self.acc_salir_concentracion.triggered.connect(
            lambda _=False: self.acc_concentracion.setChecked(False)
        )
        self.addAction(self.acc_salir_concentracion)

        menu_ayuda = self.menuBar().addMenu("A&yuda")
        accion = QAction("&Atajos de teclado", self)
        accion.setShortcut(QKeySequence("F1"))
        accion.triggered.connect(lambda _=False: self.show_shortcuts())
        menu_ayuda.addAction(accion)
        accion = QAction("A&cerca de FuriEdit", self)
        accion.triggered.connect(lambda _=False: self.show_about())
        menu_ayuda.addAction(accion)

    def _build_menu_insertar(self) -> None:
        """Insertar → símbolos japoneses frecuentes (Fase 6f)."""
        menu = self.menuBar().addMenu("&Insertar")
        # Fase 6g. El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
        accion = QAction("Salto de &página\tCtrl+Intro", self)
        accion.setToolTip("La hoja acaba aquí en el PDF (y en el modo página)")
        accion.triggered.connect(lambda _=False: self.insert_page_break())
        menu.addAction(accion)
        menu.addSeparator()
        for item in SIMBOLOS:
            if item is None:
                menu.addSeparator()
                continue
            ver, nombre, abre, cierra = item
            accion = QAction(f"{ver}    {nombre}", self)
            accion.triggered.connect(lambda _=False, a=abre, c=cierra: self.insert_symbol(a, c))
            menu.addAction(accion)
        menu.addSeparator()
        for titulo, simbolos in (("&Números en círculo", NUMEROS_EN_CIRCULO),
                                 ("&Flechas y figuras", FLECHAS_Y_FIGURAS)):
            sub = menu.addMenu(titulo)
            for c in simbolos:
                accion = QAction(c, self)
                accion.triggered.connect(lambda _=False, a=c: self.insert_symbol(a, ""))
                sub.addAction(accion)

    def _registrar_atajos(self, menu) -> None:
        """Añade a la ventana todas las acciones de menu (y sus submenús)."""
        for accion in menu.actions():
            if accion.menu():
                self._registrar_atajos(accion.menu())
            elif not accion.shortcut().isEmpty():
                self.addAction(accion)

    def _build_toolbar(self) -> None:
        """Barra de formato: fuente y tamaño de la selección, y N S P.

        Los botones son texto, sin iconos que empaquetar. Ninguno se queda el
        foco: al pulsarlos se sigue escribiendo en el texto.
        """
        barra = QToolBar("Formato", self)
        barra.setObjectName("barra_formato")
        barra.setMovable(False)
        barra.setFloatable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, barra)
        self.barra_formato = barra

        # Estilo de párrafo: un solo desplegable, como en Word.
        self.combo_estilo = QComboBox()
        self.combo_estilo.setMinimumWidth(120)
        self.combo_estilo.setToolTip("Estilo del párrafo (Formato → Estilos… para cambiarlos)")
        self.combo_estilo.activated.connect(
            lambda _i: self.set_paragraph_style(self.combo_estilo.currentData())
        )
        barra.addWidget(self.combo_estilo)
        self._llenar_combo_estilos()
        barra.addSeparator()

        self.combo_fuente = QFontComboBox()
        self.combo_fuente.setWritingSystem(QFontDatabase.WritingSystem.Japanese)
        self.combo_fuente.setEditable(False)
        self.combo_fuente.setMaximumWidth(220)
        self.combo_fuente.setToolTip("Fuente del texto seleccionado")
        # Variantes verticales antiguas de Windows (@MS 明朝): no se ofrecen.
        for i in range(self.combo_fuente.count() - 1, -1, -1):
            if self.combo_fuente.itemText(i).startswith("@"):
                self.combo_fuente.removeItem(i)
        # activated: solo cuando lo elige el usuario (al refrescar la barra se
        # pone con setCurrentFont, que no debe aplicar nada).
        self.combo_fuente.activated.connect(lambda _i: self.set_font_selection())
        barra.addWidget(self.combo_fuente)

        self.combo_tamano = QComboBox()
        self.combo_tamano.setEditable(True)
        self.combo_tamano.addItems([str(t) for t in TAMANOS])
        self.combo_tamano.setValidator(QIntValidator(TAMANO_MIN_PT, TAMANO_MAX_PT, self))
        self.combo_tamano.setFixedWidth(64)
        self.combo_tamano.setToolTip("Tamaño en puntos del texto seleccionado")
        self.combo_tamano.activated.connect(lambda _i: self.set_size_selection())
        self.combo_tamano.lineEdit().returnPressed.connect(self.set_size_selection)
        barra.addWidget(self.combo_tamano)

        barra.addSeparator()
        for accion, (_texto, _clave, letra, _teclas) in zip(self.acciones_formato, FORMATOS):
            boton = QToolButton()
            boton.setText(letra)
            boton.setCheckable(True)
            boton.setAutoRaise(True)
            boton.setToolTip(accion.toolTip())
            boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            fuente = boton.font()
            fuente.setBold(letra == "N")
            fuente.setUnderline(letra == "S")
            fuente.setStrikeOut(letra == "T")
            boton.setFont(fuente)
            boton.clicked.connect(lambda _=False, a=accion: a.trigger())
            accion.toggled.connect(boton.setChecked)
            barra.addWidget(boton)

        barra.addSeparator()
        # Botón dividido, como en Word: al pulsarlo se aplica el último color;
        # la flecha abre la lista de resaltados del documento.
        self.boton_resaltado = QToolButton()
        self.boton_resaltado.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.boton_resaltado.setAutoRaise(True)
        self.boton_resaltado.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.menu_resaltados = QMenu(self.boton_resaltado)
        self.boton_resaltado.setMenu(self.menu_resaltados)
        self.boton_resaltado.clicked.connect(lambda: self.highlight(self.resaltado_actual))
        barra.addWidget(self.boton_resaltado)
        self._llenar_menu_resaltados()

        # Color del texto, igual: el botón pone el último y la flecha abre la lista.
        self.boton_color = QToolButton()
        self.boton_color.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.boton_color.setAutoRaise(True)
        self.boton_color.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.menu_colores = QMenu(self.boton_color)
        self.boton_color.setMenu(self.menu_colores)
        self.boton_color.clicked.connect(lambda: self.set_text_color(self.color_actual))
        barra.addWidget(self.boton_color)
        self._llenar_menu_colores()

        barra.addSeparator()
        boton = QToolButton()
        boton.setDefaultAction(self.acc_analisis)  # abre y cierra el panel; marcado si está abierto
        boton.setAutoRaise(True)
        boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        barra.addWidget(boton)

    def _llenar_combo_estilos(self) -> None:
        self.combo_estilo.blockSignals(True)
        self.combo_estilo.clear()
        for e in document.estilos(self.datos):
            self.combo_estilo.addItem(e["nombre"].replace("&", "&&"), e["id"])
        self.combo_estilo.blockSignals(False)

    def _llenar_menu_resaltados(self) -> None:
        """Los resaltados del documento, cada uno con su color y su nombre."""
        self.menu_resaltados.clear()
        for r in self.datos["resaltados"]:
            accion = self.menu_resaltados.addAction(
                icono_color(r["color"]), r["nombre"].replace("&", "&&")
            )
            accion.triggered.connect(lambda _=False, i=r["id"]: self.highlight(i))
        self.menu_resaltados.addSeparator()
        for texto, funcion in [
            ("Quitar resaltado", lambda: self.highlight("")),
            ("Editar resaltados…", self.edit_highlights),
        ]:
            accion = self.menu_resaltados.addAction(texto)
            accion.triggered.connect(lambda _=False, f=funcion: f())
        # El botón enseña el color que se aplicará al pulsarlo.
        actual = self._resaltado(self.resaltado_actual) or self.datos["resaltados"][0]
        self.resaltado_actual = actual["id"]
        self.boton_resaltado.setIcon(icono_color(actual["color"]))
        self.boton_resaltado.setToolTip(f"Resaltar: {actual['nombre']}")

    def _resaltado(self, ident: str) -> dict | None:
        return next((r for r in self.datos["resaltados"] if r["id"] == ident), None)

    def _llenar_menu_colores(self) -> None:
        """Los colores del texto del documento, con su tono claro de muestra."""
        self.menu_colores.clear()
        for c in document.colores(self.datos):
            accion = self.menu_colores.addAction(icono_color(c["claro"]), c["nombre"].replace("&", "&&"))
            accion.triggered.connect(lambda _=False, i=c["id"]: self.set_text_color(i))
        self.menu_colores.addSeparator()
        for texto, funcion in [
            ("Color automático (quitar)", lambda: self.set_text_color("")),
            ("Editar colores…", self.edit_colors),
        ]:
            accion = self.menu_colores.addAction(texto)
            accion.triggered.connect(lambda _=False, f=funcion: f())
        actual = next((c for c in document.colores(self.datos) if c["id"] == self.color_actual),
                      document.colores(self.datos)[0])
        self.color_actual = actual["id"]
        tinta = self.palette().windowText().color().name()
        self.boton_color.setIcon(icono_letra(actual["claro"], tinta))
        self.boton_color.setToolTip(f"Color del texto: {actual['nombre']}")

    def _build_status_bar(self) -> None:
        """Barra de estado fija: guardado a la izquierda; recuento e interruptores a la derecha.

        Los mensajes temporales (showMessage) tapan solo la parte izquierda.
        """
        barra = self.statusBar()
        self.lbl_guardado = QLabel()
        barra.addWidget(self.lbl_guardado)
        # Un botón plano: al pulsarlo se abren las Estadísticas (como en Word).
        self.lbl_recuento = QToolButton()
        self.lbl_recuento.setAutoRaise(True)
        self.lbl_recuento.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lbl_recuento.setToolTip("Caracteres del texto, sin furigana, espacios ni saltos de línea "
                                     "(con selección: los de la selección y los del documento). "
                                     "Pulsa para ver las estadísticas.")
        self.lbl_recuento.clicked.connect(lambda _=False: self.show_statistics())
        # «Página X de Y» (RF-42), solo en modo página; al pulsarlo, Ir a página.
        self.lbl_pagina = QToolButton()
        self.lbl_pagina.setAutoRaise(True)
        self.lbl_pagina.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lbl_pagina.setToolTip("Hoja del cursor y número de hojas. Pulsa para ir a otra página (Ctrl+G).")
        self.lbl_pagina.clicked.connect(lambda _=False: self.go_to_page())
        self.lbl_pagina.setVisible(False)
        barra.addPermanentWidget(self.lbl_pagina)
        barra.addPermanentWidget(self.lbl_recuento)
        self._poner_recuento(0)
        # Cada interruptor es un botón plano que equivale a la opción del menú.
        for accion, si, no, ayuda in [
            (self.acc_auto, "Furigana auto ✓", "Furigana auto ✗",
             "Poner furigana al confirmar con el IME (menú Furigana)"),
            (self.acc_mostrar, "Mostrar furigana ✓", "Mostrar furigana ✗",
             "Mostrar u ocultar las lecturas (Ctrl+Mayús+H)"),
            (self.acc_vertical, "Vertical", "Horizontal",
             "Cambiar entre texto horizontal y vertical (Ctrl+Alt+V)"),
            (self.acc_pagina, "Página", "Continuo",
             "Cambiar entre modo página (hojas A4 con su número) y continuo (Ctrl+Alt+P)"),
        ]:
            boton = QToolButton()
            boton.setAutoRaise(True)
            boton.setToolTip(ayuda)
            boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el foco sigue en el texto
            boton.clicked.connect(lambda _=False, a=accion: a.toggle())

            def rotular(activa: bool, b=boton, si=si, no=no) -> None:
                b.setText(si if activa else no)

            accion.toggled.connect(rotular)
            rotular(accion.isChecked())
            # Desactivado si su acción lo está (el modo página, en vertical).
            accion.changed.connect(lambda b=boton, a=accion: b.setEnabled(a.isEnabled()))
            barra.addPermanentWidget(boton)
            if accion is self.acc_pagina:
                self.boton_pagina = boton

    # ---------- vista ----------

    def _al_cargar_editor(self) -> None:
        self._cargado = True
        self._aplicar_vista()
        self._aplicar_auto()
        self._aplicar_tema()
        self._aplicar_datos()
        # Tablas para buscar ignorando el ancho o el tipo de kana (Fase 6f).
        self._js(f"tablasBusqueda({json.dumps(conversion.tablas_busqueda())})")
        # La página fija (A4, 15 mm; Fase 6g): la misma que usa el PDF.
        self._js(f"configurarPagina({json.dumps(pagina.para_editor())})")
        self._aplicar_pagina()  # también el zoom
        self._aplicar_marcas(self.acc_marcas.isChecked())
        self._contar()
        self._pedir_formato()
        self._preparar_analisis()
        if _abierto(self.panel_navegacion):
            self.actualizar_esquema()
        # ¿Quedaron copias de un cierre brusco? Una vez, y fuera de la señal de carga.
        if not self._recuperacion_ofrecida:
            self._recuperacion_ofrecida = True
            QTimer.singleShot(0, self._ofrecer_recuperacion)

    def _aplicar_auto(self) -> None:
        activo = self.acc_auto.isChecked()
        self._js(f"activarAutoFurigana({'true' if activo else 'false'})")
        self.ajustes.setValue("furigana/auto", activo)

    def _aplicar_vista(self) -> None:
        """Aplica la orientación del texto al editor y la recuerda.

        La fuente y el tamaño ya no son de la vista, sino del documento: se
        cambian con la barra de formato (Fase 6c).
        """
        vertical = self.acc_vertical.isChecked()
        self._js(f"aplicarVista({'true' if vertical else 'false'})")
        self.ajustes.setValue("vista/vertical", vertical)
        # El modo página es solo horizontal (6h): en vertical, desactivado (el
        # editor ya se ve continuo; se recuerda lo elegido para volver).
        self.acc_pagina.setEnabled(not vertical)
        self.boton_pagina.setToolTip(
            "El modo página solo está en horizontal" if vertical else
            "Cambiar entre modo página (hojas A4 con su número) y continuo (Ctrl+Alt+P)")
        if vertical and self.acc_pagina.isChecked() and self._cargado:
            self._aviso("El modo página solo está en horizontal: en vertical el texto se ve continuo.")
        self._aplicar_zoom()  # en vertical el modo página no se ve: el zoom vuelve a Qt
        self._actualizar_pagina()

    def _aplicar_pagina(self) -> None:
        """Ver → Modo página o continuo (Fase 6h). Es de la vista: se recuerda en
        QSettings, no en el documento. Las hojas y los números los pone el editor."""
        activo = self.acc_pagina.isChecked()
        self._js(f"modoPagina({'true' if activo else 'false'})")
        self.ajustes.setValue("vista/pagina", activo)
        self._aplicar_zoom()  # en modo página el zoom lo hace el editor
        self._actualizar_pagina()

    def _actualizar_pagina(self) -> None:
        """«Página X de Y» en la barra de estado (RF-42): X es la hoja del cursor.
        Solo se ve en modo página; lo pide el editor al cambiar el número de
        hojas («pag:») y al moverse el cursor («sel:»)."""
        if not (self.acc_pagina.isChecked() and self.acc_pagina.isEnabled()):
            self.lbl_pagina.setVisible(False)
            return

        def al_recibir(info) -> None:
            info = info or {}
            total = info.get("paginas") or 0
            if not (info.get("activo") and total):
                self.lbl_pagina.setVisible(False)
                return
            self.lbl_pagina.setText(f"Página {_cifra(info.get('actual') or 1)} de {_cifra(total)}")
            self.lbl_pagina.setVisible(True)

        self._js_json("infoPaginas()", al_recibir)

    def go_to_page(self) -> None:
        """Editar → Ir a página (Ctrl+G, RF-42): el cursor al principio de la hoja
        pedida. Fuera del modo página, primero lo activa (en vertical no puede)."""
        if self.acc_vertical.isChecked():
            self._aviso("El modo página solo está en horizontal: pasa a horizontal (Ctrl+Alt+V) para ir a una página.")
            return
        if not self.acc_pagina.isChecked():
            self.acc_pagina.setChecked(True)  # el editor pone las hojas antes de responder a lo de abajo

        def al_recibir(info) -> None:
            info = info or {}
            total = info.get("paginas") or 0
            if not total:
                return
            n, aceptado = QInputDialog.getInt(self, "Ir a página", f"Página (de 1 a {_cifra(total)}):",
                                              info.get("actual") or 1, 1, total)
            self.view.setFocus()
            if aceptado:
                self._js_json(f"irAPagina({int(n)})", self._tras_ir_a_pagina)

        self._js_json("infoPaginas()", al_recibir)

    def _tras_ir_a_pagina(self, hoja) -> None:
        if not hoja:
            self._aviso("Termina primero la palabra que estás escribiendo con el IME.")
        self._actualizar_pagina()

    # ---------- formato ----------

    def apply_format(self, clave: str) -> None:
        """Pone o quita un formato en la selección (lo aplica el JS del editor)."""
        self.view.setFocus()  # el foco puede estar en la barra
        self._js_json(f"formatear({json.dumps(clave)}, null)", self._tras_formato)

    def clear_format(self) -> None:
        self.view.setFocus()
        self._js_json("quitarFormato()", self._tras_formato)

    def highlight(self, ident: str) -> None:
        """Resalta la selección con ese resaltado ("" = quitar el resaltado)."""
        self.view.setFocus()
        if not ident:
            self._js_json("formatear('resaltado', '')", self._tras_formato)
            return
        self.resaltado_actual = ident
        self._llenar_menu_resaltados()
        self._js_json(f"resaltar({json.dumps(ident)})", self._tras_formato)

    def set_text_color(self, ident: str) -> None:
        """Color con nombre para la selección ("" = el del texto)."""
        self.view.setFocus()
        if not ident:
            self._js_json("formatear('color', '')", self._tras_formato)
            return
        self.color_actual = ident
        self._llenar_menu_colores()
        self._js_json(f"colorear({json.dumps(ident)})", self._tras_formato)

    def set_spacing(self, em: float) -> None:
        """Espaciado entre caracteres de la selección (0 = sin espaciado propio)."""
        self.view.setFocus()
        valor = f"{em:g}em" if em else ""
        self._js_json(f"formatear('espaciado', {json.dumps(valor)})", self._tras_formato)

    # ---------- escritura en japonés (Fase 6f) ----------

    def convert_chars(self, tipo: str) -> None:
        """Formato → Tipo de carácter: convierte la selección (conversion.py).

        El editor da los trozos de texto de la selección, sin las palabras con
        furigana; Python los convierte y el editor los sustituye por copia, en
        un paso de deshacer. Las palabras con furigana se saltan y se avisa.
        """
        self.view.setFocus()

        def al_recibir(info) -> None:
            if not info:
                self._aviso("Selecciona primero el texto que quieres convertir.")
                return
            nuevos = [conversion.convertir(t, tipo) for t in info["textos"]]
            saltadas = int(info.get("rubies") or 0)

            def tras(resultado) -> None:
                avisos = []
                if resultado == "cambiado":
                    avisos.append("El texto ha cambiado mientras se convertía: vuelve a intentarlo.")
                elif resultado == "sin-cambio":
                    avisos.append("No había nada que convertir.")
                if saltadas:
                    palabras = "palabra" if saltadas == 1 else "palabras"
                    avisos.append(f"Se han saltado {saltadas} {palabras} con furigana "
                                  "(cambia la lectura con F2).")
                if avisos:
                    self._aviso(" ".join(avisos))
                self._pedir_formato()

            self._js_json(f"aplicarConversion({json.dumps(nuevos)})", tras)

        self._js_json("textosParaConvertir()", al_recibir)

    def set_tcy(self) -> None:
        """Formato → Cifras en horizontal (縦中横): pone o quita, de 2 a 4 cifras."""
        self.view.setFocus()

        def tras(resultado) -> None:
            if resultado == "no-cifras":
                self._aviso("Selecciona de 2 a 4 cifras (por ejemplo, 12) para ponerlas en horizontal.")
            elif resultado == "sin-seleccion":
                self._aviso("Selecciona primero las cifras (de 2 a 4) que quieres en horizontal.")
            elif resultado == "ok" and not self.acc_vertical.isChecked():
                self._aviso("Hecho: las cifras se verán en horizontal con el texto vertical.")
            self._pedir_formato()

        self._js_json("cifrasEnHorizontal()", tras)

    def insert_symbol(self, abre: str, cierra: str = "") -> None:
        """Insertar → un símbolo (o una pareja, que envuelve la selección si la hay)."""
        self.view.setFocus()
        self._js(f"insertarSimbolo({json.dumps(abre)}, {json.dumps(cierra)})")

    # ---------- documento y página (Fase 6g) ----------

    def insert_page_break(self) -> None:
        """Insertar → Salto de página (Ctrl+Intro lo recoge el editor)."""
        self.view.setFocus()

        def tras(resultado) -> None:
            if resultado == "sin-cursor":
                self._aviso("Coloca el cursor donde quieres que acabe la página.")

        self._js_json("insertarSalto()", tras)

    def set_furigana_size(self, pct: int) -> None:
        """Formato → Tamaño del furigana: cambia los datos del documento, no el texto."""
        if pct == self.datos.get("furigana"):
            return
        self.datos = document.normalizar({**self.datos, "furigana": pct})
        self._aplicar_datos()
        self._marcar_modificado()
        self._aviso(f"Furigana al {self.datos['furigana']} % de la letra.")

    def edit_page_numbers(self) -> None:
        """Formato → Numeración de páginas… (RF-41): cambia los datos del
        documento, no el texto. Como el tamaño del furigana, marca el documento
        como modificado y no entra en Ctrl+Z."""
        dialogo = DialogoNumeracion(self, self.datos["numeracion"])
        aceptado = dialogo.exec()
        self.view.setFocus()
        if not aceptado:
            return
        nuevos = document.normalizar({**self.datos, "numeracion": dialogo.numeracion()})
        if nuevos["numeracion"] == self.datos["numeracion"]:
            return
        self.datos = nuevos
        self._aplicar_datos()
        self._marcar_modificado()
        if not self.datos["numeracion"]["activa"]:
            self._aviso("Páginas sin numerar.")
        elif self.acc_pagina.isChecked() and self.acc_pagina.isEnabled():
            self._aviso("Páginas numeradas.")
        else:
            self._aviso("Páginas numeradas: los números se ven en modo página (Ctrl+Alt+P) y en el PDF.")

    def _aplicar_marcas(self, visibles: bool) -> None:
        """Ver → Mostrar marcas de formato (es de la vista: se recuerda, no se guarda)."""
        self._js(f"mostrarMarcas({'true' if visibles else 'false'})")
        self.ajustes.setValue("vista/marcas", bool(visibles))

    def _marcar_modificado(self) -> None:
        self._cambios += 1
        if not self.dirty:
            self.dirty = True
            self._update_title()

    def set_paragraph_style(self, ident: str) -> None:
        """Estilo del párrafo donde está el cursor (o de los seleccionados)."""
        self.view.setFocus()
        self._js_json(f"aplicarEstilo({json.dumps(ident)})", self._tras_estilo)

    def _tras_estilo(self, resultado) -> None:
        if resultado == "sin-seleccion":
            self._aviso("Coloca el cursor en el párrafo al que quieres dar estilo.")
        self._pedir_formato()

    def edit_styles(self) -> None:
        """Diálogo «Estilos…». El formato de la selección sirve de base para uno nuevo."""

        def al_recibir(info) -> None:
            info = info or {}
            usos = (info.get("usos") or {}).get("estilos", {})
            dialogo = DialogoEstilos(self, document.estilos(self.datos), info.get("estado") or {}, usos)
            if not dialogo.exec():
                return
            self._cambiar_tabla("estilos", dialogo.resultado())

        self._js_json("({estado: formatoSeleccion(), usos: usosDatos()})", al_recibir)

    def edit_highlights(self) -> None:
        """Nombre y color de los resaltados: cambia el documento, no el texto."""

        def al_recibir(usos) -> None:
            dialogo = DialogoResaltados(self, self.datos["resaltados"], (usos or {}).get("resaltados"))
            if dialogo.exec():
                self._cambiar_tabla("resaltados", dialogo.resultado())

        self._js_json("usosDatos()", al_recibir)

    def edit_colors(self) -> None:
        """Nombre y tonos (claro y oscuro) de los colores del texto."""

        def al_recibir(usos) -> None:
            dialogo = DialogoColoresTexto(self, document.colores(self.datos), (usos or {}).get("colores"))
            if dialogo.exec():
                self._cambiar_tabla("colores", dialogo.resultado())

        self._js_json("usosDatos()", al_recibir)

    def _cambiar_tabla(self, clave: str, filas: list[dict]) -> None:
        """Pone la tabla nueva (resaltados, colores o estilos) en los datos del
        documento y, si se ha quitado alguno, se lo quita también al texto: si
        no, quedarían marcas huérfanas. Lo del texto se deshace con Ctrl+Z."""
        quedan = {f["id"] for f in filas}
        quitados = [f["id"] for f in self.datos[clave] if f["id"] not in quedan]
        self.datos = document.normalizar({**self.datos, clave: filas})
        self._aplicar_datos()
        if quitados:
            listas = {"resaltados": [], "colores": [], "estilos": []}
            listas[clave] = quitados
            self._js(f"olvidarDatos({json.dumps(listas['resaltados'])}, "
                     f"{json.dumps(listas['colores'])}, {json.dumps(listas['estilos'])})")
        self._marcar_modificado()
        self._pedir_formato()

    def update_style_from_selection(self) -> None:
        """Lo que la selección tiene distinto de su párrafo pasa a su estilo (como en Word)."""

        def al_recibir(info) -> None:
            if not info:
                self._aviso("Selecciona el texto con el formato que quieres para su estilo.")
                return
            if not info.get("estilo"):
                self._aviso("La selección abarca párrafos con estilos distintos.")
                return
            cambios = info.get("cambios") or {}
            if not cambios:
                self._aviso("Selecciona texto con un formato distinto del de su estilo.")
                return
            estilos = copy.deepcopy(document.estilos(self.datos))
            estilo = next((e for e in estilos if e["id"] == info["estilo"]), None)
            if estilo is None:
                return
            estilo.update(cambios)
            self._cambiar_tabla("estilos", estilos)
            self._aviso(f"Estilo «{estilo['nombre']}» actualizado.")

        self.view.setFocus()
        self._js_json("formatoParaEstilo()", al_recibir)

    def _aplicar_datos(self) -> None:
        """Pasa al editor el CSS de los datos y rehace la lista de resaltados.

        El CSS lo genera la misma función que escribe el <style> del archivo
        guardado, así que lo que se ve y lo que se guarda no se separan.
        """
        self._js(f"aplicarCSSDatos({json.dumps(document.css_de_datos(self.datos))})")
        # Los números de las hojas del modo página (RF-41); no toca el texto.
        self._js(f"configurarNumeracion({json.dumps(self.datos['numeracion'])})")
        self._llenar_menu_resaltados()
        self._llenar_menu_colores()
        self._llenar_combo_estilos()
        for accion, pct in self.acciones_furigana:
            accion.setChecked(pct == self.datos.get("furigana"))

    def set_font_selection(self) -> None:
        """Fuente del texto seleccionado."""
        familia = self.combo_fuente.currentFont().family()
        if not familia:
            return
        self.view.setFocus()
        self._js_json(f"formatear('fuente', {json.dumps(chr(34) + familia + chr(34))})",
                      self._tras_formato)

    def set_size_selection(self) -> None:
        """Tamaño en puntos del texto seleccionado."""
        texto = self.combo_tamano.currentText().strip()
        if not texto.isdigit():
            return
        puntos = max(TAMANO_MIN_PT, min(TAMANO_MAX_PT, int(texto)))
        self.view.setFocus()
        self._js_json(f"formatear('tamano', {json.dumps(f'{puntos}pt')})", self._tras_formato)

    def _tras_formato(self, resultado) -> None:
        if resultado == "sin-seleccion":
            self._aviso("Selecciona primero el texto al que quieres dar formato.")
        self._pedir_formato()

    def _pedir_formato(self) -> None:
        self._js_json("formatoSeleccion()", self._refrescar_formato)

    def _refrescar_formato(self, estado) -> None:
        """Pone la barra de formato tal como está la selección."""
        estado = estado or {}
        for accion, (_texto, clave, _letra, _teclas) in zip(self.acciones_formato, FORMATOS):
            accion.setChecked(bool(estado.get(clave)))
        self.acc_tcy.setChecked(bool(estado.get("tcy")))
        espaciado = estado.get("espaciado")
        for accion, valor in self.acciones_espaciado:
            accion.setChecked(espaciado is not None and abs(espaciado - valor) < 0.005)
        familia = estado.get("fuente") or ""
        if familia and familia != self.combo_fuente.currentFont().family():
            self.combo_fuente.blockSignals(True)
            self.combo_fuente.setCurrentFont(QFont(familia))
            self.combo_fuente.blockSignals(False)
        puntos = estado.get("tamano") or 0
        texto = f"{puntos:g}" if puntos else ""
        if texto != self.combo_tamano.currentText():
            self.combo_tamano.blockSignals(True)
            self.combo_tamano.setCurrentText(texto)
            self.combo_tamano.blockSignals(False)
        # Normal es el predeterminado: es lo que se enseña mientras no haya
        # nada que mirar. En blanco solo si los párrafos tienen estilos distintos.
        fila = self.combo_estilo.findData(estado.get("estilo", "normal"))
        if fila != self.combo_estilo.currentIndex():
            self.combo_estilo.blockSignals(True)
            self.combo_estilo.setCurrentIndex(fila)
            self.combo_estilo.blockSignals(False)

    def set_theme(self, tema: str) -> None:
        self.tema = tema
        self._aplicar_tema()

    def _aplicar_tema(self) -> None:
        """Aplica el tema al editor (CSS) y a la ventana Qt, y lo recuerda.

        Sepia usa la ventana clara. «Según el sistema» deja que Qt siga al
        sistema y elige claro u oscuro para el editor.
        """
        E = Qt.ColorScheme
        hints = QApplication.styleHints()
        esquema = {"claro": E.Light, "sepia": E.Light, "oscuro": E.Dark}.get(self.tema, E.Unknown)
        hints.setColorScheme(esquema)
        if self.tema in FONDOS:
            css = self.tema
        else:
            css = "oscuro" if hints.colorScheme() == E.Dark else "claro"
        self.view.page().setBackgroundColor(QColor(FONDOS[css]))
        self._js(f"aplicarTema({json.dumps(css)})")
        self.ajustes.setValue("vista/tema", self.tema)

    def _modo_concentracion(self, activo: bool) -> None:
        """Pantalla completa sin menús ni barras: solo el texto (F11 / Esc)."""
        self.acc_salir_concentracion.setEnabled(activo)
        if activo:
            self._geometria_previa = self.saveGeometry()
            self._estaba_maximizada = self.isMaximized()
            self.menuBar().hide()
            self.barra_formato.hide()
            self.statusBar().hide()
            self._panel_estaba_abierto = self.panel_analisis.isVisible()
            self.panel_analisis.hide()
            self.find_bar.hide()
            self.showFullScreen()
            self._js("avisoTemporal('F11 o Esc: salir del modo concentración')")
        else:
            self.menuBar().show()
            self.barra_formato.show()
            self.statusBar().show()
            if getattr(self, "_panel_estaba_abierto", False):
                self.panel_analisis.show()
            if self._estaba_maximizada:
                self.showMaximized()
            else:
                self.showNormal()
            self._geometria_previa = None
        self.view.setFocus()

    def change_zoom(self, paso: int) -> None:
        """Zoom de la vista: paso > 0 acerca, < 0 aleja, 0 vuelve al 100 %.

        No toca el documento: el texto se guarda igual (como el zoom de Word).
        """
        nuevo = 1.0 if paso == 0 else self.zoom + paso * ZOOM_PASO
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, round(nuevo, 2)))
        self._aplicar_zoom()
        self.ajustes.setValue("vista/zoom", self.zoom)
        self._aviso(f"Zoom: {round(self.zoom * 100)} %")

    def _aplicar_zoom(self) -> None:
        """El zoom de la vista. En modo página lo hace el editor ampliando la vista
        entera (el texto se maqueta al 100 %, como en el PDF; con el zoom de Qt
        alguna hoja cambiaba de línea); en modo continuo, Qt (setZoomFactor)."""
        en_pagina = self.acc_pagina.isChecked() and not self.acc_vertical.isChecked()
        self.view.setZoomFactor(1.0 if en_pagina else self.zoom)
        self._js(f"ponerZoomVista({self.zoom if en_pagina else 1})")

    def show_find(self, con_reemplazo: bool) -> None:
        """Muestra la barra de búsqueda con el texto seleccionado (si lo hay)."""
        self._js_json(
            "textoSeleccion()",
            lambda info: self.find_bar.mostrar(con_reemplazo, (info or {}).get("texto", "")),
        )

    def _menu_contextual(self, pos) -> None:
        """Clic derecho: opciones de furigana según lo que hay bajo el cursor."""

        def mostrar(estado) -> None:
            estado = estado or {}
            hay_ruby, hay_sel = bool(estado.get("ruby")), bool(estado.get("seleccion"))
            menu = QMenu(self)
            for texto, funcion, activa in [
                ("Editar lectura…", self.edit_reading, hay_ruby),
                ("Quitar furigana", self.remove_furigana, hay_ruby or hay_sel),
                ("Furigana manual…", self.manual_furigana, hay_sel),
                ("Añadir furigana", self.add_furigana, True),
            ]:
                accion = menu.addAction(texto)
                accion.setEnabled(activa)
                accion.triggered.connect(lambda _=False, f=funcion: f())
            menu.addSeparator()
            W = QWebEnginePage.WebAction
            for texto, accion_web in (("Cortar", W.Cut), ("Copiar", W.Copy), ("Pegar", W.Paste)):
                accion = menu.addAction(texto)
                accion.setEnabled(self.view.pageAction(accion_web).isEnabled())
                accion.triggered.connect(
                    lambda _=False, a=accion_web: self.view.page().triggerAction(a)
                )
            menu.exec(self.view.mapToGlobal(pos))

        self._js_json("estadoMenu()", mostrar)

    # ---------- estado y título ----------

    def _on_title_changed(self, title: str) -> None:
        if title.startswith("furi:"):
            self._furigana_al_escribir(int(title[5:]))
            return
        if title.startswith("f2:"):  # doble clic sobre una palabra con furigana
            QTimer.singleShot(0, self.edit_reading)  # fuera de la señal de la página
            return
        if title.startswith("sel:"):  # se ha movido la selección
            self._pedir_formato()
            self._timer_recuento.start()  # el recuento enseña también el de la selección
            self._actualizar_pagina()  # «Página X de Y» sigue al cursor
            return
        if title.startswith("pag:"):  # ha cambiado el número de hojas del modo página
            self._actualizar_pagina()
            return
        if title.startswith("marcas:"):  # Ctrl+Mayús+8 en el editor
            self.acc_marcas.toggle()
            return
        if title.startswith("mod:"):
            self._timer_recuento.start()  # reinicia la espera de 300 ms
            if self._paneles_al_dia():
                self._timer_paneles.start()  # y la de los paneles (600 ms)
            self._marcar_modificado()

    def _update_title(self) -> None:
        nombre = self.path.name if self.path else "Sin título"
        marca = "*" if self.dirty else ""
        self.setWindowTitle(f"{nombre}{marca} - FuriEdit")
        if self.dirty:
            self.lbl_guardado.setText("Sin guardar")
        else:
            self.lbl_guardado.setText("Guardado" if self.path else "")

    def _contar(self) -> None:
        """Pide el HTML al editor y muestra cuántos caracteres tiene (y la selección)."""

        def al_recibir(info) -> None:
            info = info or {}
            seleccion = info.get("seleccion") or ""
            self._caracteres = export.contar_caracteres(info.get("documento") or "")
            self._poner_recuento(self._caracteres,
                                 export.contar_caracteres(seleccion) if seleccion else None)

        self._js_json("datosEstadisticas()", al_recibir)

    def _poner_recuento(self, n: int, en_seleccion: int | None = None) -> None:
        texto = f"{_cifra(n)} {'carácter' if n == 1 else 'caracteres'}"
        if en_seleccion is not None:  # como Word: «12 de 418 caracteres»
            texto = f"{_cifra(en_seleccion)} de {texto}"
        self.lbl_recuento.setText(texto)

    def show_statistics(self) -> None:
        """Estadísticas del documento y, si hay, de la selección (Fase 6f)."""

        def al_recibir(info) -> None:
            info = info or {}
            doc = export.estadisticas(info.get("documento") or "")
            seleccion = info.get("seleccion") or ""
            sel = export.estadisticas(seleccion) if seleccion else None
            # Las hojas A4 del modo página (RF-42): el mismo cálculo que la pantalla.
            hojas = info.get("paginas") or {}
            doc["paginas_a4"] = hojas.get("paginas") if hojas.get("activo") else None
            caja = QMessageBox(self)
            caja.setWindowTitle("Estadísticas")
            caja.setText(self._tabla_estadisticas(doc, sel))
            caja.exec()

        self._js_json("Object.assign(datosEstadisticas(), {paginas: infoPaginas()})", al_recibir)

    @staticmethod
    def _tabla_estadisticas(doc: dict, sel: dict | None) -> str:
        """La tabla del diálogo: una columna para el documento y otra para la selección."""
        columnas = [("Documento", doc)] + ([("Selección", sel)] if sel else [])

        def paginas(e: dict) -> str:
            return f"{_cifra(e['paginas_400'])} ({_cifra(e['lineas_400'])} líneas)"

        def hojas_a4(e: dict) -> str:
            if e is sel:
                return ""  # de la selección no se calculan
            n = e.get("paginas_a4")
            return _cifra(n) if n else "— (activa el modo página)"

        filas = [
            ("Caracteres (文字数)", lambda e: _cifra(e["caracteres"])),
            ("Caracteres con espacios", lambda e: _cifra(e["caracteres_con_espacios"])),
            ("Párrafos", lambda e: _cifra(e["parrafos"])),
            ("Páginas de 400字詰め", paginas),
            ("Páginas A4 (modo página)", hojas_a4),
        ]
        celda = "<td style='padding:2px 0 2px 18px' align='right'>{}</td>"
        cabecera = "<tr><td></td>" + "".join(celda.format(f"<b>{t}</b>") for t, _e in columnas) + "</tr>"
        cuerpo = "".join(
            f"<tr><td>{nombre}</td>" + "".join(celda.format(valor(e)) for _t, e in columnas) + "</tr>"
            for nombre, valor in filas
        )
        nota = ("<p style='color:gray'>Sin furigana. 400字詰め: 20 × 20 casillas, cada párrafo en "
                "una línea nueva y un carácter por casilla.</p>")
        return f"<table>{cabecera}{cuerpo}</table>{nota}"

    def _set_content(self, html: str, path: Path | None, datos: dict | None = None) -> None:
        """Vuelca html en el editor y deja el documento como 'limpio'."""
        self.datos = copy.deepcopy(datos or document.DATOS_POR_DEFECTO)
        self._aplicar_datos()
        js = (
            "(function(){var e=document.getElementById('editor');"
            f"e.innerHTML={json.dumps(html)};anclarRubies();pedirMarcas();e.focus();}})()"
        )
        self.borrar_analisis()  # el análisis era del documento anterior
        self.view.page().runJavaScript(js, lambda _r: self._tras_cargar_contenido())
        self.path = path
        self.dirty = False
        self._update_title()
        # La copia de autorrecuperación era del documento de antes (ya guardado o descartado).
        self._borrar_copia()

    def _tras_cargar_contenido(self) -> None:
        self._contar()
        if _abierto(self.panel_analisis):  # con el panel abierto, el documento nuevo sale analizado
            self.analizar_gramatica()
        if _abierto(self.panel_navegacion):
            self.actualizar_esquema()

    def _error(self, titulo: str, error: Exception) -> None:
        QMessageBox.warning(self, titulo, str(error))

    # ---------- cambios sin guardar ----------

    def _confirm_discard(self, then) -> None:
        """Ejecuta then() si no hay cambios, o tras guardar/descartar si los hay."""
        if not self.dirty:
            then()
            return
        B = QMessageBox.StandardButton
        resp = QMessageBox.question(
            self,
            "Cambios sin guardar",
            "El documento tiene cambios sin guardar. ¿Quieres guardarlos?",
            B.Save | B.Discard | B.Cancel,
            B.Save,
        )
        if resp == B.Save:
            self.save(then)
        elif resp == B.Discard:
            then()
        # Cancel: no se hace nada

    def closeEvent(self, event) -> None:
        if not self.dirty:
            # En modo concentración se guarda la ventana de antes (no la pantalla completa).
            self.ajustes.setValue("ventana/geometria", self._geometria_previa or self.saveGeometry())
            # Cierre bien hecho: la copia de autorrecuperación sobra.
            self._timer_copia.stop()
            self._borrar_copia()
            if self._candado is not None:
                self._candado.unlock()
            event.accept()
            return
        event.ignore()
        self._confirm_discard(self._close_now)

    def _close_now(self) -> None:
        self.dirty = False
        self.close()

    # ---------- furigana ----------

    def add_furigana(self) -> None:
        """Pide al editor el HTML seleccionado, le añade furigana y lo reinserta."""

        def al_recibir(html) -> None:
            if not html:
                return
            espera = len(html) > LIMITE_ESPERA
            if espera:
                self._empezar_espera("Añadiendo furigana…")
            try:
                nuevo = furiganize_html(html)
            except Exception:
                self._terminar_espera(espera)
                raise
            if nuevo == html:
                # Nada que cambiar: no se marca como modificado y se quita la
                # selección automática para no dejar todo el texto resaltado.
                self.view.page().runJavaScript("window.getSelection().collapseToEnd()")
                self._terminar_espera(espera)
                return
            # La espera acaba cuando Chromium termina de insertar (callback).
            js = f"reemplazarSeleccion({json.dumps(nuevo)})"
            self.view.page().runJavaScript(js, lambda _r: self._terminar_espera(espera))

        self.view.page().runJavaScript("htmlSeleccion()", al_recibir)

    def _empezar_espera(self, mensaje: str) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self.statusBar().showMessage(mensaje)
        QApplication.processEvents()  # que se vea antes del trabajo pesado

    def _terminar_espera(self, habia_espera: bool) -> None:
        if habia_espera:
            QApplication.restoreOverrideCursor()
            self.statusBar().clearMessage()

    def _furigana_al_escribir(self, id_pendiente: int) -> None:
        """El IME acaba de confirmar un texto con kanji: se le pone furigana."""

        def al_recibir(pendiente) -> None:
            if not pendiente:
                return
            # kana = lo tecleado en el IME antes de convertir (lectura exacta).
            html = furigana_ime(pendiente["texto"], pendiente["kana"])
            if html:
                self._js(f"aplicarPendiente({id_pendiente}, {json.dumps(html)})")

        self._js_json(f"textoPendiente({id_pendiente})", al_recibir)

    def edit_reading(self) -> None:
        """Cambia la lectura del furigana junto al cursor (o bajo el clic derecho).

        Ofrece las lecturas conocidas de la palabra (辛 -> から, つら) y permite
        recordarla en el diccionario personal.
        """

        def al_recibir(info) -> None:
            if not info:
                self._aviso("Coloca el cursor junto a una palabra con furigana o haz doble clic sobre ella.")
                return
            base = info["base"]
            dialogo = DialogoLectura(
                self, "Editar lectura", base, lecturas_candidatas(base, info["lectura"]), True
            )
            if dialogo.exec():
                lectura = dialogo.lectura()
                self._js(f"reemplazarRuby({json.dumps(ruby_html(base, lectura))})")
                if dialogo.recordar.isChecked():
                    self._recordar(base, lectura)

        self._js_json("infoRuby()", al_recibir)

    def manual_furigana(self) -> None:
        """Pone a mano la lectura del texto seleccionado."""

        def al_recibir(info) -> None:
            if not info or not info["texto"].strip():
                self._aviso("Selecciona primero el texto al que quieres poner furigana.")
                return
            if info["multilinea"]:
                self._aviso("Selecciona texto de una sola línea.")
                return
            texto = info["texto"].strip()
            dialogo = DialogoLectura(
                self, "Furigana manual", texto, lecturas_candidatas(texto), False
            )
            if dialogo.exec() and dialogo.lectura():
                lectura = dialogo.lectura()
                self._js(f"reemplazarSeleccion({json.dumps(ruby_html(info['texto'], lectura))})")
                if dialogo.recordar.isChecked():
                    self._recordar(texto, lectura)

        self._js_json("textoSeleccion()", al_recibir)

    def _recordar(self, palabra: str, lectura: str) -> None:
        """Guarda (o, con lectura vacía, quita) una lectura del diccionario personal."""
        entradas = dict(readings.personal)
        if lectura.strip():
            entradas[palabra] = kata_to_hira(lectura.strip())
        else:
            entradas.pop(palabra, None)
        self._guardar_diccionario(entradas)

    def edit_dictionary(self) -> None:
        dialogo = DialogoDiccionario(self, readings.personal)
        if dialogo.exec():
            self._guardar_diccionario(dialogo.entradas())

    def _guardar_diccionario(self, entradas: dict[str, str]) -> None:
        try:
            diccionario.guardar(self.ruta_diccionario, entradas)
        except OSError as e:
            self._error("No se pudo guardar el diccionario personal", e)
            return
        diccionario.activar(entradas)
        self.statusBar().showMessage("Diccionario personal guardado.", 3000)

    def remove_furigana(self) -> None:
        """Quita el furigana de la selección, o el de la palabra junto al cursor."""

        def al_recibir(quitado) -> None:
            if not quitado:
                self._aviso("No hay furigana que quitar aquí.")

        self._js_json("quitarFurigana()", al_recibir)

    # ---------- ayuda ----------

    def show_shortcuts(self) -> None:
        """Tabla de atajos, sacada de los propios menús (siempre al día)."""
        filas = []

        def recorrer(menu, ruta: str) -> None:
            for accion in menu.actions():
                nombre = accion.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
                nombre = nombre.rstrip("…")
                if accion.menu():
                    recorrer(accion.menu(), f"{ruta}{nombre} → ")
                elif accion.shortcuts():
                    teclas = " o ".join(
                        a.toString(QKeySequence.SequenceFormat.NativeText) for a in accion.shortcuts()
                    )
                    filas.append((teclas, ruta + nombre))

        for accion in self.menuBar().actions():
            recorrer(accion.menu(), "")
        # Los del formato los recoge el editor, no Qt: no están en los menús.
        filas += [(teclas, f"Formato → {texto.replace('&', '')}")
                  for texto, _clave, _letra, teclas in FORMATOS]
        filas.append(("Ctrl+Espacio", "Formato → Quitar formato"))
        filas.append(("Ctrl+Intro", "Insertar → Salto de página"))
        filas.append(("Ctrl+Mayús+8", "Ver → Mostrar marcas de formato"))
        filas += [
            ("Doble clic", "Furigana → Editar lectura (sobre una palabra con furigana)"),
            ("Esc", "Salir del modo concentración / cerrar la búsqueda"),
            ("Alt+Mayús", "Cambiar al teclado japonés (Windows)"),
        ]
        tabla = "".join(
            f"<tr><td style='padding:2px 16px 2px 0'><b>{t}</b></td><td>{d}</td></tr>"
            for t, d in filas
        )
        caja = QMessageBox(self)
        caja.setWindowTitle("Atajos de teclado")
        caja.setText(f"<table>{tabla}</table>")
        caja.exec()

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "Acerca de FuriEdit",
            f"<h3>FuriEdit {__version__}</h3>"
            "<p>Editor de texto japonés con furigana sobre los kanjis.<br>"
            "Lo que ves es lo que se guarda: un archivo HTML estándar.</p>"
            "<p>Hecho con PySide6 (Qt, LGPLv3), fugashi (MeCab) y unidic-lite (UniDic).<br>"
            "El modelo de lecturas se entrenó con el corpus Tanaka (CC BY), KWDLC y el corpus anotado de "
            "Wikipedia (CC BY-SA 4.0) de ku-nlp.</p>",
        )

    # ---------- análisis gramatical (Fase 6d) ----------

    def _build_panel_analisis(self) -> None:
        """Panel a la derecha, cerrado al empezar (Ver → Análisis gramatical)."""
        visibles = self.ajustes.value("analisis/visibles", gramatica.CLAVES)
        visibles = [visibles] if isinstance(visibles, str) else list(visibles or [])  # QSettings y listas de 1
        self.panel_analisis = PanelAnalisis(
            self,
            visibles,
            str(self.ajustes.value("analisis/modo", "fondo")),
            self.ajustes.value("analisis/terminaciones", True, type=bool),
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.panel_analisis)
        self.panel_analisis.hide()
        self.recuento_analisis: dict[str, int] | None = None  # None = no hay análisis
        self._reintentos_analisis = 0
        p = self.panel_analisis
        p.analizar.connect(self.analizar_gramatica)
        p.borrar.connect(self.borrar_analisis)
        p.categorias_cambiadas.connect(self._categorias_analisis)
        p.modo_cambiado.connect(self._modo_analisis)
        p.terminaciones_cambiadas.connect(self._terminaciones_analisis)

        self.acc_analisis = p.toggleViewAction()
        self.acc_analisis.setText("Análisis &gramatical")
        self.acc_analisis.setShortcut(QKeySequence("Ctrl+Shift+G"))
        self.acc_analisis.setToolTip("Colorear las palabras por categoría (Ctrl+Mayús+G)")
        # Al abrir el panel se analiza, si no hay análisis: es lo que se espera ver.
        self.acc_analisis.toggled.connect(
            lambda abierto: abierto and self.recuento_analisis is None and self.analizar_gramatica()
        )

    def _preparar_analisis(self) -> None:
        """Al cargar el editor: colores, modo y categorías; y si el motor admite CSS.highlights."""
        p = self.panel_analisis
        self._js(f"aplicarCSSAnalisis({json.dumps(gramatica.css_analisis())})")
        self._js(f"modoAnalisis({json.dumps(p.modo())})")
        self._js(f"mostrarCategorias({json.dumps(p.visibles())})")

        def comprobar(disponible) -> None:
            if not disponible:
                p.desactivar("Este motor web no admite CSS.highlights: el análisis no está disponible.")

        self._js_json("analisisDisponible()", comprobar)

    def analizar_gramatica(self) -> None:
        """Pide el texto al editor, lo analiza y pinta el resultado."""
        if self._cargado and self.panel_analisis.widget().isEnabled():
            self._js_json("datosAnalisis()", self._al_recibir_texto_analisis)

    def _al_recibir_texto_analisis(self, datos) -> None:
        if not datos:
            return
        try:
            tramos = gramatica.analizar_documento(
                datos["texto"], datos["cortes"], self.panel_analisis.terminaciones()
            )
        except Exception as e:  # p. ej. falta el diccionario de MeCab en el ejecutable
            self._error("No se pudo analizar el texto", e)
            return
        recuento = gramatica.recuento(tramos)

        def al_pintar(ok) -> None:
            if ok:
                self._reintentos_analisis = 0
                self.recuento_analisis = recuento
                self.panel_analisis.poner_recuento(recuento)
            elif self._reintentos_analisis < 3:
                # Se escribió algo mientras se analizaba: las posiciones ya no
                # valen. Se vuelve a pedir el texto al momento.
                self._reintentos_analisis += 1
                QTimer.singleShot(200, self.analizar_gramatica)

        self._js_json(f"pintarAnalisis({int(datos['version'])}, {json.dumps(tramos)})", al_pintar)

    def borrar_analisis(self) -> None:
        self._js("borrarAnalisis()")
        self.recuento_analisis = None
        self.panel_analisis.poner_recuento(None)

    def _categorias_analisis(self, visibles: list[str]) -> None:
        self._js(f"mostrarCategorias({json.dumps(visibles)})")
        self.ajustes.setValue("analisis/visibles", visibles)

    def _modo_analisis(self, modo: str) -> None:
        self._js(f"modoAnalisis({json.dumps(modo)})")
        self.ajustes.setValue("analisis/modo", modo)

    def _terminaciones_analisis(self, incluir: bool) -> None:
        self.ajustes.setValue("analisis/terminaciones", incluir)
        if self.recuento_analisis is not None:  # cambia cómo se agrupa: se rehace
            self.analizar_gramatica()

    # ---------- panel de navegación (Fase 6g) ----------

    def _build_panel_navegacion(self) -> None:
        """Panel a la izquierda, cerrado al empezar (Ver → Panel de navegación)."""
        self.panel_navegacion = PanelNavegacion(self)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.panel_navegacion)
        self.panel_navegacion.hide()
        self.panel_navegacion.ir_a.connect(self.ir_a_titulo)
        self.panel_navegacion.actualizar.connect(self.actualizar_esquema)
        self.acc_navegacion = self.panel_navegacion.toggleViewAction()
        self.acc_navegacion.setText("Panel de &navegación")
        self.acc_navegacion.setToolTip("Los títulos del documento (Título 1 y Título 2): pulsa uno para ir a él")
        self.acc_navegacion.toggled.connect(lambda abierto: abierto and self.actualizar_esquema())

    def actualizar_esquema(self) -> None:
        if self._cargado:
            self._js_json("esquema()", lambda titulos: self.panel_navegacion.poner(titulos or []))

    def ir_a_titulo(self, linea: int, texto: str) -> None:
        def tras(encontrado) -> None:
            if not encontrado:
                self._aviso("Ese título ya no está en el documento.")
                self.actualizar_esquema()

        self.view.setFocus()
        self._js_json(f"irATitulo({int(linea)}, {json.dumps(texto)})", tras)

    def _paneles_al_dia(self) -> bool:
        """¿Hay algún panel abierto que se rehaga solo al escribir?"""
        analisis = _abierto(self.panel_analisis) and self.recuento_analisis is not None
        return analisis or _abierto(self.panel_navegacion)

    def _actualizar_paneles(self) -> None:
        """Tras una pausa al escribir: rehace el análisis gramatical (si lo hay)
        y el esquema. Por encima de LIMITE_PANELES caracteres no se hace solo:
        cada panel tiene su botón (Analizar, Actualizar)."""
        if self._caracteres > LIMITE_PANELES:
            return
        if _abierto(self.panel_navegacion):
            self.actualizar_esquema()
        if _abierto(self.panel_analisis) and self.recuento_analisis is not None:
            self.analizar_gramatica()

    def _js(self, codigo: str) -> None:
        # Antes de cargar se omite: _al_cargar_editor vuelve a aplicar la vista y el tema.
        if self._cargado:
            self.view.page().runJavaScript(codigo)

    def _js_json(self, expresion: str, callback) -> None:
        """Evalúa expresion en la página y pasa el resultado a callback.

        El valor viaja como texto JSON: Qt no siempre convierte bien objetos
        y booleanos de JavaScript a Python, pero los textos sí.
        """
        self.view.page().runJavaScript(
            f"JSON.stringify({expresion})",
            lambda texto: callback(json.loads(texto) if texto else None),
        )

    def _aviso(self, texto: str) -> None:
        self.statusBar().showMessage(texto, 4000)

    # ---------- exportar ----------

    def _ruta_export(self, titulo: str, filtro: str, sufijo: str) -> Path | None:
        """Pide dónde exportar, proponiendo el nombre del documento actual."""
        base = self.path.with_suffix(sufijo) if self.path else Path("documento" + sufijo)
        nombre, _ = QFileDialog.getSaveFileName(self, titulo, str(base), filtro)
        if not nombre:
            return None
        ruta = Path(nombre)
        return ruta if ruta.suffix else ruta.with_suffix(sufijo)

    def _exportar_con(self, ruta: Path, escribir) -> None:
        """Pide el HTML al editor y lo escribe con escribir(ruta, html, datos)."""

        def al_recibir(html) -> None:
            try:
                escribir(str(ruta), html or "", self.datos)
            except OSError as e:
                self._error("No se pudo exportar", e)
                return
            self._aviso(f"Exportado: {ruta}")

        self.view.page().runJavaScript(JS_GET_HTML, al_recibir)

    def export_html(self) -> None:
        if ruta := self._ruta_export("Exportar a HTML", "Página web (*.html)", ".html"):
            self._exportar_con(ruta, export.export_html)

    def export_text(self) -> None:
        if ruta := self._ruta_export("Exportar a texto plano", "Texto (*.txt)", ".txt"):
            self._exportar_con(ruta, export.export_text)

    def export_pdf(self) -> None:
        """PDF en A4 tal como se ve el editor (furigana, fuente, vertical, saltos de página…)."""
        if ruta := self._ruta_export("Exportar a PDF", "PDF (*.pdf)", ".pdf"):
            self._exportar_pdf(ruta)

    def _exportar_pdf(self, ruta: Path) -> None:
        """El PDF en ruta, sin diálogo (lo usa también tests/prueba_6f_qt.py)."""
        # La página fija de la v1 (pagina.py): la misma que usa el modo página.
        m = pagina.MARGEN_MM
        hoja = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(m, m, m, m),
            QPageLayout.Unit.Millimeter,
        )
        self._aviso("Generando PDF…")
        # Chromium pinta los márgenes de la página con el fondo de la vista:
        # en blanco mientras se exporta (con tema oscuro saldrían negros).
        self.view.page().setBackgroundColor(QColor("white"))
        # El zoom es de la vista, no del documento: el PDF sale al 100 %.
        self.view.setZoomFactor(1.0)
        # Sin foco en el editor, para que no salga el cursor en el PDF.
        self.view.page().runJavaScript(
            "editor.blur()",
            lambda _r: self.view.page().printToPdf(str(ruta), hoja),
        )

    def _pdf_terminado(self, ruta: str, ok: bool) -> None:
        self._aplicar_tema()  # devuelve a la vista el fondo del tema
        self._aplicar_zoom()
        self._js("editor.focus()")
        if ok:
            self._aviso(f"Exportado: {ruta}")
        else:
            QMessageBox.warning(self, "No se pudo exportar", f"No se pudo crear {ruta}")

    # ---------- acciones de archivo ----------

    def new(self) -> None:
        self._confirm_discard(lambda: self._set_content("", None))

    def open(self) -> None:
        self._confirm_discard(self._open_dialog)

    def _open_dialog(self) -> None:
        nombre, _ = QFileDialog.getOpenFileName(self, "Abrir", "", FILTRO)
        if nombre:
            self._abrir_ruta(Path(nombre))

    def _abrir_ruta(self, ruta: Path) -> bool:
        """Abre un documento (sin preguntar: quien llama ya lo ha hecho)."""
        try:
            html, datos = document.load(str(ruta))
        except (OSError, ValueError) as e:
            self._error("No se pudo abrir el archivo", e)
            return False
        self._set_content(html, ruta, datos)
        self._anadir_reciente(ruta)
        return True

    # ---------- archivos recientes (Fase 6g) ----------

    def _lista_recientes(self) -> list[str]:
        return recientes.limpiar(self.ajustes.value("archivos/recientes"))

    def _anadir_reciente(self, ruta: Path) -> None:
        self.ajustes.setValue("archivos/recientes", recientes.anadir(self._lista_recientes(), str(ruta)))

    def _llenar_recientes(self) -> None:
        """Archivo → Abrir reciente: se rehace cada vez que se abre el submenú."""
        menu = self.menu_recientes
        menu.clear()
        lista = self._lista_recientes()
        if not lista:
            accion = menu.addAction("(No hay documentos recientes)")
            accion.setEnabled(False)
            return
        for i, ruta in enumerate(lista, 1):
            # El número, como en Word, con su letra para el teclado (1–9 y 0).
            texto = f"&{i % 10}  {Path(ruta).name.replace('&', '&&')}"
            accion = menu.addAction(texto)
            accion.setToolTip(ruta)
            accion.triggered.connect(lambda _=False, r=ruta: self.open_recent(r))
        menu.addSeparator()
        accion = menu.addAction("&Vaciar la lista")
        accion.triggered.connect(lambda _=False: self.ajustes.setValue("archivos/recientes", []))

    def open_recent(self, ruta: str) -> None:
        """Abre un documento de la lista; si ya no existe, se quita de ella."""

        def abrir() -> None:
            if not Path(ruta).is_file():
                self.ajustes.setValue("archivos/recientes", recientes.quitar(self._lista_recientes(), ruta))
                QMessageBox.warning(self, "No se encuentra el archivo",
                                    f"{ruta}\n\nNo existe o se ha movido: se quita de la lista.")
                return
            self._abrir_ruta(Path(ruta))

        self._confirm_discard(abrir)

    # ---------- importar texto plano (Fase 6g) ----------

    def import_text(self) -> None:
        """Archivo → Importar texto…: un .txt (UTF-8 o Shift-JIS) como documento nuevo."""
        self._confirm_discard(self._import_dialog)

    def _import_dialog(self) -> None:
        nombre, _ = QFileDialog.getOpenFileName(self, "Importar texto", "", FILTRO_TEXTO)
        if nombre:
            self._importar_ruta(Path(nombre))

    def _importar_ruta(self, ruta: Path) -> None:
        """Sin diálogo (lo usa también tests/prueba_6g_qt.py)."""
        try:
            html, codificacion = document.importar_texto(str(ruta))
        except OSError as e:
            self._error("No se pudo importar el archivo", e)
            return
        # Es un documento nuevo, sin nombre: el .txt no se toca.
        self._set_content(html, None, None)
        self._marcar_modificado()
        self.statusBar().showMessage(
            f"Importado «{ruta.name}» ({codificacion}). Para ponerle lecturas: Furigana → Añadir furigana.",
            10000,
        )

    # ---------- autorrecuperación (Fase 6g) ----------

    def _autoguardar(self) -> None:
        """Cada 60 s: si hay cambios desde la última copia, deja otra.

        Se pide el HTML con htmlActual, que no toca el documento (htmlDocumento
        limpia los ruby y podría molestar al IME a media palabra)."""
        if not self._cargado or not self.dirty or self._cambios == self._cambios_copia:
            return
        cambios = self._cambios
        ruta = str(self.path) if self.path else None

        def al_recibir(html) -> None:
            try:
                recuperacion.guardar(self.carpeta_recuperacion, self.id_recuperacion,
                                     html or "", self.datos, ruta)
            except OSError:
                return  # se reintenta en el siguiente minuto
            self._cambios_copia = cambios

        self.view.page().runJavaScript("htmlActual()", al_recibir)

    def _borrar_copia(self) -> None:
        recuperacion.borrar(self.carpeta_recuperacion, self.id_recuperacion)
        self._cambios_copia = self._cambios

    def _ventana_abierta(self, ident: str) -> bool:
        """¿Sigue abierta la ventana de esa copia (en este u otro FuriEdit)?

        Su candado está tomado mientras el proceso vive; si FuriEdit se cerró de
        golpe, el candado se queda en disco pero QLockFile ve que su proceso ya
        no existe y lo puede tomar."""
        if ident == self.id_recuperacion:
            return True
        candado = QLockFile(str(self.carpeta_recuperacion / f"{ident}.lock"))
        candado.setStaleLockTime(0)
        if candado.tryLock(0):
            candado.unlock()  # lo borra: era de una ventana que ya no está
            return False
        return True

    def _ofrecer_recuperacion(self) -> None:
        """Al arrancar: si hay copias de un cierre brusco, se ofrece recuperarlas
        (la más nueva primero; en esta ventana cabe una)."""
        for copia in recuperacion.pendientes(self.carpeta_recuperacion, self._ventana_abierta):
            nombre = Path(copia["ruta"]).name if copia["ruta"] else "Sin título"
            fecha = time.strftime("%d/%m/%Y a las %H:%M", time.localtime(copia["fecha"]))
            caja = QMessageBox(self)
            caja.setIcon(QMessageBox.Icon.Question)
            caja.setWindowTitle("Recuperar documento")
            caja.setText(f"FuriEdit no se cerró bien la última vez. Hay una copia de «{nombre}» "
                         f"del {fecha} con cambios que no se llegaron a guardar.")
            caja.setInformativeText("¿Quieres recuperarla?")
            si = caja.addButton("Recuperar", QMessageBox.ButtonRole.AcceptRole)
            no = caja.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
            caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
            caja.setDefaultButton(si)
            caja.exec()
            if caja.clickedButton() is si:
                self._recuperar(copia)
                return
            if caja.clickedButton() is not no:
                return  # «Ahora no»: se queda para la próxima vez
            recuperacion.borrar(self.carpeta_recuperacion, copia["id"])

    def _recuperar(self, copia: dict) -> None:
        """Pone la copia en el editor, sin guardar (el original no se toca hasta Guardar)."""
        try:
            html, datos = recuperacion.cargar(self.carpeta_recuperacion, copia["id"])
        except (OSError, ValueError) as e:
            self._error("No se pudo recuperar la copia", e)
            return
        ruta = Path(copia["ruta"]) if copia["ruta"] else None
        self._set_content(html, ruta, datos)
        self._marcar_modificado()
        # La copia pasa a ser de esta ventana: si se volviera a caer, seguiría ahí.
        try:
            recuperacion.guardar(self.carpeta_recuperacion, self.id_recuperacion, html, datos, copia["ruta"])
            self._cambios_copia = self._cambios
            recuperacion.borrar(self.carpeta_recuperacion, copia["id"])
        except OSError:
            pass
        self.statusBar().showMessage("Documento recuperado: guárdalo para no perder los cambios.", 10000)

    def save(self, then=None) -> None:
        if self.path is None:
            self.save_as(then)
        else:
            self._write(self.path, then)

    def save_as(self, then=None) -> None:
        nombre, _ = QFileDialog.getSaveFileName(self, "Guardar como", "", FILTRO)
        if not nombre:
            return
        path = Path(nombre)
        if not path.suffix:
            path = path.with_suffix(".html")
        self._write(path, then)

    def _write(self, path: Path, then) -> None:
        """Pide el innerHTML al editor (asíncrono) y lo guarda en path."""

        def al_recibir(html) -> None:
            try:
                document.save(str(path), html or "", self.datos)
            except OSError as e:
                self._error("No se pudo guardar el archivo", e)
                return
            self.path = path
            self.dirty = False
            self._update_title()
            self._borrar_copia()  # ya está guardado: la copia sobra
            self._anadir_reciente(path)
            if then:
                then()

        self.view.page().runJavaScript(JS_GET_HTML, al_recibir)
