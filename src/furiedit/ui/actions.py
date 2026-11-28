"""Menús, barras y menú contextual de la ventana principal (Fase 3, F3.2; ADR-20).

Aquí solo se crea y se conecta: cada `QAction` se construye con su texto, su atajo y su pista, y se conecta a un
método de `MainWindow`. Nada se decide aquí (las reglas están en los presentadores). Todos los textos de los menús y
las barras viven en este archivo, para que la 6j los pase por `t()`.

Las funciones reciben la ventana (`v`) y le dejan puestos, con los nombres de siempre, los controles que usan el
resto de la ventana y las pruebas `prueba_*_qt.py` (H-27): `acc_*`, `acciones_*`, `menu_recientes`, `barra_formato`,
`combo_*`, `boton_*`, `menu_resaltados`, `menu_colores` y `lbl_*`.
"""
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QFontDatabase, QIntValidator, QKeySequence
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QComboBox, QFontComboBox, QLabel, QMenu, QToolBar, QToolButton

from .. import document
from ..presenters.estilo import TAMANO_MAX_PT, TAMANO_MIN_PT
from .dialogos import icono_color, icono_letra

if TYPE_CHECKING:
    from .main_window import MainWindow

# Tamaños del furigana que ofrece el menú (en % de la letra; Fase 6g).
TAMANOS_FURIGANA = [40, 45, 50, 55, 60]
# Tamaños del texto, en puntos y como en Word. Por debajo de 12 pt el furigana
# (la mitad) se vuelve difícil de leer, pero se permite: para ver el texto más
# grande sin tocar el documento está el zoom de la vista.
TAMANOS = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]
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
# Temas: clave guardada en QSettings y texto del menú. Los colores están en editor.html.
TEMAS = [
    ("sistema", "Según el &sistema"),
    ("claro", "&Claro"),
    ("sepia", "S&epia"),
    ("oscuro", "&Oscuro"),
]


# ---------- menús ----------


def construir_menus(v: "MainWindow") -> None:
    """La barra de menús entera, en su orden: Archivo, Editar, Furigana, Insertar, Formato, Ver y Ayuda."""
    _menu_archivo(v)
    _menu_editar(v)
    _menu_furigana(v)
    _menu_insertar(v)
    _menu_formato(v)
    _menu_ver(v)
    _menu_ayuda(v)


def _menu_archivo(v: "MainWindow") -> None:
    menu = v.menuBar().addMenu("&Archivo")
    acciones = [
        ("&Nuevo", QKeySequence.StandardKey.New, v.new),
        ("&Abrir…", QKeySequence.StandardKey.Open, v.open),
        None,  # aquí va Abrir reciente
        ("&Guardar", QKeySequence.StandardKey.Save, v.save),
        ("Guardar &como…", QKeySequence.StandardKey.SaveAs, v.save_as),
    ]
    for item in acciones:
        if item is None:
            # Fase 6g: los 10 últimos documentos abiertos o guardados (QSettings).
            v.menu_recientes = menu.addMenu("Abrir &reciente")
            v.menu_recientes.setToolTipsVisible(True)
            v.menu_recientes.aboutToShow.connect(v._llenar_recientes)
            accion = QAction("&Importar texto…", v)
            accion.setToolTip("Abre un .txt (UTF-8 o Shift-JIS) como documento nuevo, sin furigana")
            accion.triggered.connect(lambda _=False: v.import_text())
            menu.addAction(accion)
            menu.addSeparator()
            continue
        texto, atajo, funcion = item
        accion = QAction(texto, v)
        accion.setShortcut(atajo)
        # lambda: evita que Qt pase el argumento "checked" a la función
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu.addAction(accion)

    menu.addSeparator()
    menu_exp = menu.addMenu("&Exportar")
    for texto, funcion in [
        ("&HTML…", v.export_html),
        ("&PDF…", v.export_pdf),
        ("&Texto plano (sin furigana)…", v.export_text),
    ]:
        accion = QAction(texto, v)
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_exp.addAction(accion)


def _menu_editar(v: "MainWindow") -> None:
    W = QWebEnginePage.WebAction
    menu_edit = v.menuBar().addMenu("&Editar")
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
        accion = QAction(texto, v)
        accion.setShortcut(atajo)
        accion.triggered.connect(lambda _=False, a=accion_web: v.view.page().triggerAction(a))
        menu_edit.addAction(accion)
    menu_edit.addSeparator()
    for texto, atajo, reemplazo in [("&Buscar…", "Ctrl+F", False), ("R&eemplazar…", "Ctrl+H", True)]:
        accion = QAction(texto, v)
        accion.setShortcut(QKeySequence(atajo))
        accion.triggered.connect(lambda _=False, r=reemplazo: v.show_find(r))
        menu_edit.addAction(accion)
    # Fase 6h (RF-42): Ir a página, como en Word. Fuera del modo página lo activa.
    accion = QAction("&Ir a página…", v)
    accion.setShortcut(QKeySequence("Ctrl+G"))
    accion.triggered.connect(lambda _=False: v.go_to_page())
    menu_edit.addAction(accion)


def _menu_furigana(v: "MainWindow") -> None:
    menu_furi = v.menuBar().addMenu("&Furigana")
    for texto, atajo, funcion in [
        ("&Añadir furigana", "Ctrl+Shift+F", v.add_furigana),
        ("&Editar lectura…", "F2", v.edit_reading),
        ("Furigana &manual…", "Ctrl+Shift+M", v.manual_furigana),
        ("&Quitar furigana", "Ctrl+Shift+Q", v.remove_furigana),
        ("&Diccionario personal…", "", v.edit_dictionary),
    ]:
        accion = QAction(texto, v)
        accion.setShortcut(QKeySequence(atajo))
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_furi.addAction(accion)

    menu_furi.addSeparator()
    v.acc_mostrar = QAction("Mostrar &furigana", v)
    v.acc_mostrar.setCheckable(True)
    v.acc_mostrar.setChecked(True)
    v.acc_mostrar.setShortcut(QKeySequence("Ctrl+Shift+H"))
    v.acc_mostrar.toggled.connect(
        lambda visible: v._js(f"mostrarFurigana({'true' if visible else 'false'})")
    )
    menu_furi.addAction(v.acc_mostrar)
    v.acc_auto = QAction("Furigana auto&mático al escribir", v)
    v.acc_auto.setCheckable(True)
    v.acc_auto.setChecked(v.ajustes.value("furigana/auto", True, type=bool))
    v.acc_auto.toggled.connect(lambda _v: v._aplicar_auto())
    menu_furi.addAction(v.acc_auto)


def _menu_insertar(v: "MainWindow") -> None:
    """Insertar → símbolos japoneses frecuentes (Fase 6f)."""
    menu = v.menuBar().addMenu("&Insertar")
    # Fase 6g. El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
    accion = QAction("Salto de &página\tCtrl+Intro", v)
    accion.setToolTip("La hoja acaba aquí en el PDF (y en el modo página)")
    accion.triggered.connect(lambda _=False: v.insert_page_break())
    menu.addAction(accion)
    menu.addSeparator()
    for item in SIMBOLOS:
        if item is None:
            menu.addSeparator()
            continue
        ver, nombre, abre, cierra = item
        accion = QAction(f"{ver}    {nombre}", v)
        accion.triggered.connect(lambda _=False, a=abre, c=cierra: v.insert_symbol(a, c))
        menu.addAction(accion)
    menu.addSeparator()
    for titulo, simbolos in (("&Números en círculo", NUMEROS_EN_CIRCULO),
                             ("&Flechas y figuras", FLECHAS_Y_FIGURAS)):
        sub = menu.addMenu(titulo)
        for c in simbolos:
            accion = QAction(c, v)
            accion.triggered.connect(lambda _=False, a=c: v.insert_symbol(a, ""))
            sub.addAction(accion)


def _menu_formato(v: "MainWindow") -> None:
    # Formato del documento. Los atajos (Ctrl+B, Ctrl+U, Ctrl+Mayús+P) los
    # recoge el JS del editor, no Qt: con el editor enfocado Chromium se
    # queda esas teclas antes que Qt (ver editor.html). Por eso estas
    # acciones no llevan setShortcut; las teclas se ven en la pista del
    # botón y en Ayuda → Atajos de teclado.
    menu_fmt = v.menuBar().addMenu("F&ormato")
    v.acciones_formato = []
    for texto, clave, _letra, teclas in FORMATOS:
        accion = QAction(texto, v)
        accion.setCheckable(True)
        accion.setToolTip(f"{texto.replace('&', '')} ({teclas})")
        accion.triggered.connect(lambda _=False, c=clave: v.apply_format(c))
        menu_fmt.addAction(accion)
        v.acciones_formato.append(accion)
    menu_esp = menu_fmt.addMenu("Espaciado entre &caracteres")
    grupo_esp = QActionGroup(v)
    # Ninguno marcado cuando la selección mezcla espaciados distintos.
    grupo_esp.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    v.acciones_espaciado = []
    for texto, valor in ESPACIADOS:
        accion = QAction(texto, v)
        accion.setCheckable(True)
        accion.triggered.connect(lambda _=False, x=valor: v.set_spacing(x))
        grupo_esp.addAction(accion)
        menu_esp.addAction(accion)
        v.acciones_espaciado.append((accion, valor))
    # Fase 6f: tipo de carácter de la selección y cifras en horizontal.
    menu_tipo = menu_fmt.addMenu("Tipo &de carácter")
    menu_tipo.setToolTipsVisible(True)
    for texto, tipo in TIPOS_CARACTER:
        accion = QAction(texto, v)
        accion.setToolTip("Convierte la selección; las palabras con furigana no se tocan")
        accion.triggered.connect(lambda _=False, t=tipo: v.convert_chars(t))
        menu_tipo.addAction(accion)
    v.acc_tcy = QAction("Cifras en &horizontal (縦中横)", v)
    v.acc_tcy.setCheckable(True)
    v.acc_tcy.setToolTip("De 2 a 4 cifras en una sola casilla del texto vertical")
    v.acc_tcy.triggered.connect(lambda _=False: v.set_tcy())
    menu_fmt.addAction(v.acc_tcy)
    # Fase 6g: tamaño del furigana del documento (se guarda con él).
    menu_furigana = menu_fmt.addMenu("Tamaño del &furigana")
    grupo_furi = QActionGroup(v)
    grupo_furi.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    v.acciones_furigana = []
    for pct in TAMANOS_FURIGANA:
        texto = f"{pct} %" + (" (normal)" if pct == document.FURIGANA_NORMAL else "")
        accion = QAction(texto, v)
        accion.setCheckable(True)
        accion.triggered.connect(lambda _=False, x=pct: v.set_furigana_size(x))
        grupo_furi.addAction(accion)
        menu_furigana.addAction(accion)
        v.acciones_furigana.append((accion, pct))
    # Fase 6h (RF-41): numeración de las páginas, del documento (sale en el
    # PDF). Sin atajo: Word no trae ninguno.
    accion = QAction("&Numeración de páginas…", v)
    accion.setToolTip("Número de página en cada hoja del modo página y del PDF")
    accion.triggered.connect(lambda _=False: v.edit_page_numbers())
    menu_fmt.addAction(accion)
    menu_fmt.setToolTipsVisible(True)
    menu_fmt.addSeparator()
    for item in [
        ("Quitar &resaltado", lambda: v.highlight("")),
        ("&Editar resaltados…", v.edit_highlights),
        ("Quitar co&lor del texto", lambda: v.set_text_color("")),
        ("Editar c&olores del texto…", v.edit_colors),
        None,
        ("&Estilos…", v.edit_styles),
        ("&Actualizar estilo según la selección", v.update_style_from_selection),
        None,
        # El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
        ("&Quitar formato\tCtrl+Espacio", v.clear_format),
    ]:
        if item is None:
            menu_fmt.addSeparator()
            continue
        texto, funcion = item
        accion = QAction(texto, v)
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_fmt.addAction(accion)


def _menu_ver(v: "MainWindow") -> None:
    menu_ver = v.menuBar().addMenu("&Ver")
    menu_tema = menu_ver.addMenu("&Tema")
    grupo = QActionGroup(v)
    for clave, texto in TEMAS:
        accion = QAction(texto, v)
        accion.setCheckable(True)
        accion.setChecked(clave == v.tema)
        accion.triggered.connect(lambda _=False, c=clave: v.set_theme(c))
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
        accion = QAction(texto, v)
        accion.setShortcuts([QKeySequence(a) for a in atajos])
        accion.triggered.connect(lambda _=False, p=paso: v.change_zoom(p))
        menu_ver.addAction(accion)
    menu_ver.addSeparator()
    v.acc_vertical = QAction("Texto &vertical", v)
    v.acc_vertical.setCheckable(True)
    v.acc_vertical.setChecked(v.ajustes.value("vista/vertical", False, type=bool))
    v.acc_vertical.setShortcut(QKeySequence("Ctrl+Alt+V"))
    v.acc_vertical.toggled.connect(lambda _v: v._aplicar_vista())
    menu_ver.addAction(v.acc_vertical)
    # Fase 6h: modo página (hojas A4 con su número) o continuo. Es de la
    # vista: se recuerda, no se guarda en el documento. Ctrl+Alt+P es el de
    # «Diseño de impresión» de Word. Solo en horizontal (en vertical, desactivado).
    v.acc_pagina = QAction("Modo &página", v)
    v.acc_pagina.setCheckable(True)
    v.acc_pagina.setChecked(v.ajustes.value("vista/pagina", False, type=bool))
    v.acc_pagina.setShortcut(QKeySequence("Ctrl+Alt+P"))
    v.acc_pagina.toggled.connect(lambda _v: v._aplicar_pagina())
    menu_ver.addAction(v.acc_pagina)
    menu_ver.addSeparator()
    v.acc_concentracion = QAction("Modo &concentración", v)
    v.acc_concentracion.setCheckable(True)
    v.acc_concentracion.setShortcut(QKeySequence("F11"))
    v.acc_concentracion.toggled.connect(v._modo_concentracion)
    menu_ver.addAction(v.acc_concentracion)
    # Fase 6g: marcas de formato (¶ y 　). El atajo lo recoge el editor
    # (Ctrl+Mayús+8 por la tecla física, como Word: en el teclado español es
    # Ctrl+( ); aquí solo se enseña, como el de Quitar formato.
    v.acc_marcas = QAction("Mostrar &marcas de formato\tCtrl+Mayús+8", v)
    v.acc_marcas.setCheckable(True)
    v.acc_marcas.setChecked(v.ajustes.value("vista/marcas", False, type=bool))
    v.acc_marcas.toggled.connect(v._aplicar_marcas)
    menu_ver.addAction(v.acc_marcas)
    menu_ver.addSeparator()
    menu_ver.addAction(v.acc_navegacion)
    menu_ver.addAction(v.acc_analisis)
    accion = QAction("E&stadísticas…", v)
    accion.triggered.connect(lambda _=False: v.show_statistics())
    menu_ver.addAction(accion)
    # Esc también sale, pero solo está activo dentro del modo concentración
    # (fuera, Esc es del IME y de la barra de búsqueda).
    v.acc_salir_concentracion = QAction(v)
    v.acc_salir_concentracion.setShortcut(QKeySequence("Esc"))
    v.acc_salir_concentracion.setEnabled(False)
    v.acc_salir_concentracion.triggered.connect(
        lambda _=False: v.acc_concentracion.setChecked(False)
    )
    v.addAction(v.acc_salir_concentracion)


def _menu_ayuda(v: "MainWindow") -> None:
    menu_ayuda = v.menuBar().addMenu("A&yuda")
    accion = QAction("&Atajos de teclado", v)
    accion.setShortcut(QKeySequence("F1"))
    accion.triggered.connect(lambda _=False: v.show_shortcuts())
    menu_ayuda.addAction(accion)
    accion = QAction("A&cerca de FuriEdit", v)
    accion.triggered.connect(lambda _=False: v.show_about())
    menu_ayuda.addAction(accion)


def registrar_atajos(v: "MainWindow", menu) -> None:
    """Añade a la ventana todas las acciones de menu (y sus submenús).

    Con la barra de menús oculta (modo concentración) sus atajos dejan de funcionar; con las acciones también en la
    ventana siguen activos."""
    for accion in menu.actions():
        if accion.menu():
            registrar_atajos(v, accion.menu())
        elif not accion.shortcut().isEmpty():
            v.addAction(accion)


def rotular_accion_analisis(accion: QAction) -> None:
    """Texto, atajo y pista de Ver → Análisis gramatical (la acción es la del panel)."""
    accion.setText("Análisis &gramatical")
    accion.setShortcut(QKeySequence("Ctrl+Shift+G"))
    accion.setToolTip("Colorear las palabras por categoría (Ctrl+Mayús+G)")


def rotular_accion_navegacion(accion: QAction) -> None:
    """Texto y pista de Ver → Panel de navegación (la acción es la del panel)."""
    accion.setText("Panel de &navegación")
    accion.setToolTip("Los títulos del documento (Título 1 y Título 2): pulsa uno para ir a él")


# ---------- barras ----------


def construir_barra_herramientas(v: "MainWindow") -> None:
    """Barra de formato: fuente y tamaño de la selección, y N S P.

    Los botones son texto, sin iconos que empaquetar. Ninguno se queda el
    foco: al pulsarlos se sigue escribiendo en el texto.
    """
    barra = QToolBar("Formato", v)
    barra.setObjectName("barra_formato")
    barra.setMovable(False)
    barra.setFloatable(False)
    v.addToolBar(Qt.ToolBarArea.TopToolBarArea, barra)
    v.barra_formato = barra

    # Estilo de párrafo: un solo desplegable, como en Word.
    v.combo_estilo = QComboBox()
    v.combo_estilo.setMinimumWidth(120)
    v.combo_estilo.setToolTip("Estilo del párrafo (Formato → Estilos… para cambiarlos)")
    v.combo_estilo.activated.connect(
        lambda _i: v.set_paragraph_style(v.combo_estilo.currentData())
    )
    barra.addWidget(v.combo_estilo)
    v._llenar_combo_estilos()
    barra.addSeparator()

    v.combo_fuente = QFontComboBox()
    v.combo_fuente.setWritingSystem(QFontDatabase.WritingSystem.Japanese)
    v.combo_fuente.setEditable(False)
    v.combo_fuente.setMaximumWidth(220)
    v.combo_fuente.setToolTip("Fuente del texto seleccionado")
    # Variantes verticales antiguas de Windows (@MS 明朝): no se ofrecen.
    for i in range(v.combo_fuente.count() - 1, -1, -1):
        if v.combo_fuente.itemText(i).startswith("@"):
            v.combo_fuente.removeItem(i)
    # activated: solo cuando lo elige el usuario (al refrescar la barra se
    # pone con setCurrentFont, que no debe aplicar nada).
    v.combo_fuente.activated.connect(lambda _i: v.set_font_selection())
    barra.addWidget(v.combo_fuente)

    v.combo_tamano = QComboBox()
    v.combo_tamano.setEditable(True)
    v.combo_tamano.addItems([str(t) for t in TAMANOS])
    v.combo_tamano.setValidator(QIntValidator(TAMANO_MIN_PT, TAMANO_MAX_PT, v))
    v.combo_tamano.setFixedWidth(64)
    v.combo_tamano.setToolTip("Tamaño en puntos del texto seleccionado")
    v.combo_tamano.activated.connect(lambda _i: v.set_size_selection())
    v.combo_tamano.lineEdit().returnPressed.connect(v.set_size_selection)
    barra.addWidget(v.combo_tamano)

    barra.addSeparator()
    for accion, (_texto, _clave, letra, _teclas) in zip(v.acciones_formato, FORMATOS):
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
    v.boton_resaltado = QToolButton()
    v.boton_resaltado.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    v.boton_resaltado.setAutoRaise(True)
    v.boton_resaltado.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    v.menu_resaltados = QMenu(v.boton_resaltado)
    v.boton_resaltado.setMenu(v.menu_resaltados)
    v.boton_resaltado.clicked.connect(lambda: v.highlight(v.resaltado_actual))
    barra.addWidget(v.boton_resaltado)
    v.llenar_menu_resaltados()

    # Color del texto, igual: el botón pone el último y la flecha abre la lista.
    v.boton_color = QToolButton()
    v.boton_color.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    v.boton_color.setAutoRaise(True)
    v.boton_color.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    v.menu_colores = QMenu(v.boton_color)
    v.boton_color.setMenu(v.menu_colores)
    v.boton_color.clicked.connect(lambda: v.set_text_color(v.color_actual))
    barra.addWidget(v.boton_color)
    v.llenar_menu_colores()

    barra.addSeparator()
    boton = QToolButton()
    boton.setDefaultAction(v.acc_analisis)  # abre y cierra el panel; marcado si está abierto
    boton.setAutoRaise(True)
    boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    barra.addWidget(boton)


def construir_barra_estado(v: "MainWindow") -> None:
    """Barra de estado fija: guardado a la izquierda; recuento e interruptores a la derecha.

    Los mensajes temporales (showMessage) tapan solo la parte izquierda.
    """
    barra = v.statusBar()
    v.lbl_guardado = QLabel()
    barra.addWidget(v.lbl_guardado)
    # Un botón plano: al pulsarlo se abren las Estadísticas (como en Word).
    v.lbl_recuento = QToolButton()
    v.lbl_recuento.setAutoRaise(True)
    v.lbl_recuento.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    v.lbl_recuento.setToolTip("Caracteres del texto, sin furigana, espacios ni saltos de línea "
                              "(con selección: los de la selección y los del documento). "
                              "Pulsa para ver las estadísticas.")
    v.lbl_recuento.clicked.connect(lambda _=False: v.show_statistics())
    # «Página X de Y» (RF-42), solo en modo página; al pulsarlo, Ir a página.
    v.lbl_pagina = QToolButton()
    v.lbl_pagina.setAutoRaise(True)
    v.lbl_pagina.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    v.lbl_pagina.setToolTip("Hoja del cursor y número de hojas. Pulsa para ir a otra página (Ctrl+G).")
    v.lbl_pagina.clicked.connect(lambda _=False: v.go_to_page())
    v.lbl_pagina.setVisible(False)
    barra.addPermanentWidget(v.lbl_pagina)
    barra.addPermanentWidget(v.lbl_recuento)
    v._poner_recuento(0)
    # Cada interruptor es un botón plano que equivale a la opción del menú.
    for accion, si, no, ayuda in [
        (v.acc_auto, "Furigana auto ✓", "Furigana auto ✗",
         "Poner furigana al confirmar con el IME (menú Furigana)"),
        (v.acc_mostrar, "Mostrar furigana ✓", "Mostrar furigana ✗",
         "Mostrar u ocultar las lecturas (Ctrl+Mayús+H)"),
        (v.acc_vertical, "Vertical", "Horizontal",
         "Cambiar entre texto horizontal y vertical (Ctrl+Alt+V)"),
        (v.acc_pagina, "Página", "Continuo",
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
        if accion is v.acc_pagina:
            v.boton_pagina = boton


# ---------- listas que se rehacen ----------


def llenar_combo_estilos(v: "MainWindow") -> None:
    v.combo_estilo.blockSignals(True)
    v.combo_estilo.clear()
    for e in document.estilos(v.datos):
        v.combo_estilo.addItem(e["nombre"].replace("&", "&&"), e["id"])
    v.combo_estilo.blockSignals(False)


def llenar_menu_resaltados(v: "MainWindow") -> None:
    """Los resaltados del documento, cada uno con su color y su nombre."""
    v.menu_resaltados.clear()
    for r in v.datos["resaltados"]:
        accion = v.menu_resaltados.addAction(
            icono_color(r["color"]), r["nombre"].replace("&", "&&")
        )
        accion.triggered.connect(lambda _=False, i=r["id"]: v.highlight(i))
    v.menu_resaltados.addSeparator()
    for texto, funcion in [
        ("Quitar resaltado", lambda: v.highlight("")),
        ("Editar resaltados…", v.edit_highlights),
    ]:
        accion = v.menu_resaltados.addAction(texto)
        accion.triggered.connect(lambda _=False, f=funcion: f())
    # El botón enseña el color que se aplicará al pulsarlo.
    actual = v._resaltado(v.resaltado_actual) or v.datos["resaltados"][0]
    v.resaltado_actual = actual["id"]
    v.boton_resaltado.setIcon(icono_color(actual["color"]))
    v.boton_resaltado.setToolTip(f"Resaltar: {actual['nombre']}")


def llenar_menu_colores(v: "MainWindow") -> None:
    """Los colores del texto del documento, con su tono claro de muestra."""
    v.menu_colores.clear()
    for c in document.colores(v.datos):
        accion = v.menu_colores.addAction(icono_color(c["claro"]), c["nombre"].replace("&", "&&"))
        accion.triggered.connect(lambda _=False, i=c["id"]: v.set_text_color(i))
    v.menu_colores.addSeparator()
    for texto, funcion in [
        ("Color automático (quitar)", lambda: v.set_text_color("")),
        ("Editar colores…", v.edit_colors),
    ]:
        accion = v.menu_colores.addAction(texto)
        accion.triggered.connect(lambda _=False, f=funcion: f())
    actual = next((c for c in document.colores(v.datos) if c["id"] == v.color_actual),
                  document.colores(v.datos)[0])
    v.color_actual = actual["id"]
    tinta = v.palette().windowText().color().name()
    v.boton_color.setIcon(icono_letra(actual["claro"], tinta))
    v.boton_color.setToolTip(f"Color del texto: {actual['nombre']}")


def llenar_recientes(v: "MainWindow") -> None:
    """Archivo → Abrir reciente: se rehace cada vez que se abre el submenú."""
    menu = v.menu_recientes
    menu.clear()
    lista = v._lista_recientes()
    if not lista:
        accion = menu.addAction("(No hay documentos recientes)")
        accion.setEnabled(False)
        return
    for i, ruta in enumerate(lista, 1):
        # El número, como en Word, con su letra para el teclado (1–9 y 0).
        texto = f"&{i % 10}  {Path(ruta).name.replace('&', '&&')}"
        accion = menu.addAction(texto)
        accion.setToolTip(ruta)
        accion.triggered.connect(lambda _=False, r=ruta: v.open_recent(r))
    menu.addSeparator()
    accion = menu.addAction("&Vaciar la lista")
    accion.triggered.connect(lambda _=False: v.ajustes.setValue("archivos/recientes", []))


# ---------- menú contextual ----------


def mostrar_menu_contextual(v: "MainWindow", pos) -> None:
    """Clic derecho: opciones de furigana según lo que hay bajo el cursor."""

    def mostrar(estado) -> None:
        estado = estado or {}
        hay_ruby, hay_sel = bool(estado.get("ruby")), bool(estado.get("seleccion"))
        menu = QMenu(v)
        for texto, funcion, activa in [
            ("Editar lectura…", v.edit_reading, hay_ruby),
            ("Quitar furigana", v.remove_furigana, hay_ruby or hay_sel),
            ("Furigana manual…", v.manual_furigana, hay_sel),
            ("Añadir furigana", v.add_furigana, True),
        ]:
            accion = menu.addAction(texto)
            accion.setEnabled(activa)
            accion.triggered.connect(lambda _=False, f=funcion: f())
        menu.addSeparator()
        W = QWebEnginePage.WebAction
        for texto, accion_web in (("Cortar", W.Cut), ("Copiar", W.Copy), ("Pegar", W.Paste)):
            accion = menu.addAction(texto)
            accion.setEnabled(v.view.pageAction(accion_web).isEnabled())
            accion.triggered.connect(
                lambda _=False, a=accion_web: v.view.page().triggerAction(a)
            )
        menu.exec(v.view.mapToGlobal(pos))

    v._js_json("estadoMenu()", mostrar)
