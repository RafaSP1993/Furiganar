"""Menús, barras y menú contextual de la ventana principal (Fase 3, F3.2; ADR-20).

Aquí solo se crea y se conecta: cada `QAction` se construye con su texto, su atajo y su pista, y se conecta a un
método de `MainWindow`. Nada se decide aquí (las reglas están en los presentadores).

Desde la 6j (RF-43) los textos salen de la tabla de `furiedit.textos`: cada control fijo se rotula con
`v.rotulos` (`ui/traduccion.py`), que los vuelve a poner al cambiar de idioma sin rehacer nada; las listas que se
rehacen (resaltados, colores, recientes y el menú contextual) leen `t()` cada vez que se llenan.

Las funciones reciben la ventana (`v`) y le dejan puestos, con los nombres de siempre, los controles que usan el
resto de la ventana y los tests `test_*_qt.py` (H-27): `acc_*`, `acciones_*`, `menu_recientes`, `barra_formato`,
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
from ..textos import IDIOMAS, idioma, t
from .iconos import icono_color, icono_letra

if TYPE_CHECKING:
    from .main_window import MainWindow

# Tamaños del furigana que ofrece el menú (en % de la letra; Fase 6g).
TAMANOS_FURIGANA = [40, 45, 50, 55, 60]
# Tamaños del texto, en puntos y como en Word. Por debajo de 12 pt el furigana
# (la mitad) se vuelve difícil de leer, pero se permite: para ver el texto más
# grande sin tocar el documento está el zoom de la vista.
TAMANOS = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]
# Formatos de la barra: clave del JS (y de sus textos: `formato.<clave>`, su letra y sus teclas).
FORMATOS = ["negrita", "subrayado", "bouten", "tachado"]
# Espaciado entre caracteres (文字間隔) de la selección, en em: así va con el
# tamaño de la letra. «Normal» quita el espaciado propio (queda el del estilo).
ESPACIADOS = [
    ("espaciado.estrecho", -0.05),
    ("espaciado.normal", 0.0),
    ("espaciado.ancho", 0.1),
    ("espaciado.mas_ancho", 0.25),
    ("espaciado.muy_ancho", 0.5),
]
# Tipo de carácter (文字種変換, Fase 6f): clave del texto del menú y tipo de conversion.py.
TIPOS_CARACTER = [
    ("tipo.hiragana", "hiragana"),
    ("tipo.katakana", "katakana"),
    ("tipo.completo", "completo"),
    ("tipo.medio", "medio"),
]
# Símbolos japoneses frecuentes (menú Insertar, Fase 6f): (lo que se ve, clave del
# nombre, lo que se escribe, cierre). Con cierre es una pareja: sin selección se escribe
# con el cursor en medio; con selección, la envuelve. El IME ya ofrece el resto.
SIMBOLOS = [
    ("「」", "simbolo.comillas", "「", "」"),
    ("『』", "simbolo.comillas_dobles", "『", "』"),
    ("（）", "simbolo.parentesis", "（", "）"),
    ("【】", "simbolo.corchetes", "【", "】"),
    ("〔〕", "simbolo.corchetes_concha", "〔", "〕"),
    None,
    ("〜", "simbolo.raya_ondulada", "〜", ""),
    ("…", "simbolo.puntos", "…", ""),
    ("……", "simbolo.puntos_dobles", "……", ""),
    ("・", "simbolo.punto_medio", "・", ""),
    ("※", "simbolo.nota", "※", ""),
    ("〇", "simbolo.cero", "〇", ""),
    ("々", "simbolo.repeticion", "々", ""),
    ("〃", "simbolo.idem", "〃", ""),
    ("〒", "simbolo.codigo_postal", "〒", ""),
]
NUMEROS_EN_CIRCULO = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
FLECHAS_Y_FIGURAS = "→←↑↓○●◎△▲□■◇◆☆★♪"
# Temas: clave guardada en QSettings y clave del texto del menú. Los colores están en editor.html.
TEMAS = [
    ("sistema", "tema.sistema"),
    ("claro", "tema.claro"),
    ("sepia", "tema.sepia"),
    ("oscuro", "tema.oscuro"),
]


def _accion(v: "MainWindow", clave: str, **valores: object) -> QAction:
    """Una acción con su texto de la tabla (se vuelve a poner al cambiar de idioma)."""
    accion = QAction(v)
    v.rotulos.texto(accion, clave, **valores)
    return accion


def _menu(v: "MainWindow", padre, clave: str) -> QMenu:
    """Un menú (o submenú) con su título de la tabla."""
    menu = padre.addMenu("")
    v.rotulos.titulo(menu, clave)
    return menu


def nombre_formato(clave: str) -> str:
    """El nombre de un formato sin el & del atajo de teclado («Negrita»)."""
    return t(f"formato.{clave}").replace("&", "")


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
    menu = _menu(v, v.menuBar(), "menu.archivo")
    acciones = [
        ("accion.nuevo", QKeySequence.StandardKey.New, v.new),
        ("accion.abrir", QKeySequence.StandardKey.Open, v.open),
        None,  # aquí va Abrir reciente
        ("accion.guardar", QKeySequence.StandardKey.Save, v.save),
        ("accion.guardar_como", QKeySequence.StandardKey.SaveAs, v.save_as),
    ]
    for item in acciones:
        if item is None:
            # Fase 6g: los 10 últimos documentos abiertos o guardados (QSettings).
            v.menu_recientes = _menu(v, menu, "menu.abrir_reciente")
            v.menu_recientes.setToolTipsVisible(True)
            v.menu_recientes.aboutToShow.connect(v._llenar_recientes)
            accion = _accion(v, "accion.importar_texto")
            v.rotulos.pista(accion, "pista.importar_texto")
            accion.triggered.connect(lambda _=False: v.import_text())
            menu.addAction(accion)
            menu.addSeparator()
            continue
        clave, atajo, funcion = item
        accion = _accion(v, clave)
        accion.setShortcut(atajo)
        # lambda: evita que Qt pase el argumento "checked" a la función
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu.addAction(accion)

    menu.addSeparator()
    menu_exp = _menu(v, menu, "menu.exportar")
    for clave, funcion in [
        ("accion.exportar_html", v.export_html),
        ("accion.exportar_pdf", v.export_pdf),
        ("accion.exportar_texto", v.export_text),
    ]:
        accion = _accion(v, clave)
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_exp.addAction(accion)


def _menu_editar(v: "MainWindow") -> None:
    W = QWebEnginePage.WebAction
    menu_edit = _menu(v, v.menuBar(), "menu.editar")
    for item in [
        ("accion.deshacer", QKeySequence.StandardKey.Undo, W.Undo),
        ("accion.rehacer", QKeySequence.StandardKey.Redo, W.Redo),
        None,
        ("accion.cortar", QKeySequence.StandardKey.Cut, W.Cut),
        ("accion.copiar", QKeySequence.StandardKey.Copy, W.Copy),
        ("accion.pegar", QKeySequence.StandardKey.Paste, W.Paste),
        ("accion.seleccionar_todo", QKeySequence.StandardKey.SelectAll, W.SelectAll),
    ]:
        if item is None:
            menu_edit.addSeparator()
            continue
        clave, atajo, accion_web = item
        accion = _accion(v, clave)
        accion.setShortcut(atajo)
        accion.triggered.connect(lambda _=False, a=accion_web: v.view.page().triggerAction(a))
        menu_edit.addAction(accion)
    menu_edit.addSeparator()
    for clave, atajo, reemplazo in [("accion.buscar", "Ctrl+F", False), ("accion.reemplazar", "Ctrl+H", True)]:
        accion = _accion(v, clave)
        accion.setShortcut(QKeySequence(atajo))
        accion.triggered.connect(lambda _=False, r=reemplazo: v.show_find(r))
        menu_edit.addAction(accion)
    # Fase 6h (RF-42): Ir a página, como en Word. Fuera del modo página lo activa.
    accion = _accion(v, "accion.ir_a_pagina")
    accion.setShortcut(QKeySequence("Ctrl+G"))
    accion.triggered.connect(lambda _=False: v.go_to_page())
    menu_edit.addAction(accion)


def _menu_furigana(v: "MainWindow") -> None:
    menu_furi = _menu(v, v.menuBar(), "menu.furigana")
    for clave, atajo, funcion in [
        ("accion.anadir_furigana", "Ctrl+Shift+F", v.add_furigana),
        ("accion.editar_lectura", "F2", v.edit_reading),
        ("accion.furigana_manual", "Ctrl+Shift+M", v.manual_furigana),
        ("accion.quitar_furigana", "Ctrl+Shift+Q", v.remove_furigana),
        ("accion.diccionario", "", v.edit_dictionary),
    ]:
        accion = _accion(v, clave)
        accion.setShortcut(QKeySequence(atajo))
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_furi.addAction(accion)

    menu_furi.addSeparator()
    v.acc_mostrar = _accion(v, "accion.mostrar_furigana")
    v.acc_mostrar.setCheckable(True)
    v.acc_mostrar.setChecked(True)
    v.acc_mostrar.setShortcut(QKeySequence("Ctrl+Shift+H"))
    v.acc_mostrar.toggled.connect(lambda visible: v._editor.mostrar_furigana(visible))
    menu_furi.addAction(v.acc_mostrar)
    v.acc_auto = _accion(v, "accion.furigana_auto")
    v.acc_auto.setCheckable(True)
    v.acc_auto.setChecked(v.ajustes.value("furigana/auto", True, type=bool))
    v.acc_auto.toggled.connect(lambda _v: v._aplicar_auto())
    menu_furi.addAction(v.acc_auto)


def _menu_insertar(v: "MainWindow") -> None:
    """Insertar → símbolos japoneses frecuentes (Fase 6f)."""
    menu = _menu(v, v.menuBar(), "menu.insertar")
    # Fase 6g. El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
    accion = _accion(v, "accion.salto_de_pagina")
    v.rotulos.pista(accion, "pista.salto_de_pagina")
    accion.triggered.connect(lambda _=False: v.insert_page_break())
    menu.addAction(accion)
    menu.addSeparator()
    for item in SIMBOLOS:
        if item is None:
            menu.addSeparator()
            continue
        ver, clave, abre, cierra = item
        accion = QAction(v)
        v.rotulos.poner(lambda a=accion, ver=ver, clave=clave: a.setText(f"{ver}    {t(clave)}"))
        accion.triggered.connect(lambda _=False, a=abre, c=cierra: v.insert_symbol(a, c))
        menu.addAction(accion)
    menu.addSeparator()
    for clave, simbolos in (("menu.numeros_en_circulo", NUMEROS_EN_CIRCULO),
                            ("menu.flechas_y_figuras", FLECHAS_Y_FIGURAS)):
        sub = _menu(v, menu, clave)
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
    menu_fmt = _menu(v, v.menuBar(), "menu.formato")
    v.acciones_formato = []
    for clave in FORMATOS:
        accion = _accion(v, f"formato.{clave}")
        accion.setCheckable(True)
        v.rotulos.poner(lambda a=accion, c=clave: a.setToolTip(
            t("pista.formato", nombre=nombre_formato(c), teclas=t(f"formato.{c}.teclas"))))
        accion.triggered.connect(lambda _=False, c=clave: v.apply_format(c))
        menu_fmt.addAction(accion)
        v.acciones_formato.append(accion)
    menu_esp = _menu(v, menu_fmt, "menu.espaciado")
    grupo_esp = QActionGroup(v)
    # Ninguno marcado cuando la selección mezcla espaciados distintos.
    grupo_esp.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    v.acciones_espaciado = []
    for clave, valor in ESPACIADOS:
        accion = _accion(v, clave)
        accion.setCheckable(True)
        accion.triggered.connect(lambda _=False, x=valor: v.set_spacing(x))
        grupo_esp.addAction(accion)
        menu_esp.addAction(accion)
        v.acciones_espaciado.append((accion, valor))
    # Fase 6f: tipo de carácter de la selección y cifras en horizontal.
    menu_tipo = _menu(v, menu_fmt, "menu.tipo_de_caracter")
    menu_tipo.setToolTipsVisible(True)
    for clave, tipo in TIPOS_CARACTER:
        accion = _accion(v, clave)
        v.rotulos.pista(accion, "pista.tipo_de_caracter")
        accion.triggered.connect(lambda _=False, x=tipo: v.convert_chars(x))
        menu_tipo.addAction(accion)
    v.acc_tcy = _accion(v, "accion.cifras_en_horizontal")
    v.acc_tcy.setCheckable(True)
    v.rotulos.pista(v.acc_tcy, "pista.cifras_en_horizontal")
    v.acc_tcy.triggered.connect(lambda _=False: v.set_tcy())
    menu_fmt.addAction(v.acc_tcy)
    # Fase 6g: tamaño del furigana del documento (se guarda con él).
    menu_furigana = _menu(v, menu_fmt, "menu.tamano_furigana")
    grupo_furi = QActionGroup(v)
    grupo_furi.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    v.acciones_furigana = []
    for pct in TAMANOS_FURIGANA:
        clave = "accion.tamano_furigana_normal" if pct == document.FURIGANA_NORMAL else "accion.tamano_furigana"
        accion = _accion(v, clave, pct=pct)
        accion.setCheckable(True)
        accion.triggered.connect(lambda _=False, x=pct: v.set_furigana_size(x))
        grupo_furi.addAction(accion)
        menu_furigana.addAction(accion)
        v.acciones_furigana.append((accion, pct))
    # Fase 6h (RF-41): numeración de las páginas, del documento (sale en el
    # PDF). Sin atajo: Word no trae ninguno.
    accion = _accion(v, "accion.numeracion")
    v.rotulos.pista(accion, "pista.numeracion")
    accion.triggered.connect(lambda _=False: v.edit_page_numbers())
    menu_fmt.addAction(accion)
    menu_fmt.setToolTipsVisible(True)
    menu_fmt.addSeparator()
    for item in [
        ("accion.quitar_resaltado", lambda: v.highlight("")),
        ("accion.editar_resaltados", v.edit_highlights),
        ("accion.quitar_color", lambda: v.set_text_color("")),
        ("accion.editar_colores", v.edit_colors),
        None,
        ("accion.estilos", v.edit_styles),
        ("accion.actualizar_estilo", v.update_style_from_selection),
        None,
        # El atajo lo recoge el editor (como Ctrl+B): aquí solo se enseña.
        ("accion.quitar_formato", v.clear_format),
    ]:
        if item is None:
            menu_fmt.addSeparator()
            continue
        clave, funcion = item
        accion = _accion(v, clave)
        accion.triggered.connect(lambda _=False, f=funcion: f())
        menu_fmt.addAction(accion)


def _menu_ver(v: "MainWindow") -> None:
    menu_ver = _menu(v, v.menuBar(), "menu.ver")
    menu_tema = _menu(v, menu_ver, "menu.tema")
    grupo = QActionGroup(v)
    for clave, texto in TEMAS:
        accion = _accion(v, texto)
        accion.setCheckable(True)
        accion.setChecked(clave == v.tema)
        accion.triggered.connect(lambda _=False, c=clave: v.set_theme(c))
        grupo.addAction(accion)
        menu_tema.addAction(accion)
    # 6j (RF-43, criterio 1): Ver → Idioma, con cada idioma escrito en su propio idioma. El cambio es al momento.
    menu_idioma = _menu(v, menu_ver, "menu.ver.idioma")
    grupo_idioma = QActionGroup(v)
    v.acciones_idioma = []
    for codigo in IDIOMAS:
        accion = _accion(v, f"idioma.{codigo}")
        accion.setCheckable(True)
        accion.setChecked(codigo == idioma())
        accion.triggered.connect(lambda _=False, c=codigo: v.cambiar_idioma(c))
        grupo_idioma.addAction(accion)
        menu_idioma.addAction(accion)
        v.acciones_idioma.append((accion, codigo))
    menu_ver.addSeparator()
    # Zoom de la vista: agranda lo que se ve sin cambiar el documento (el
    # tamaño del texto es de la barra de formato). No sale en el PDF.
    for clave, atajos, paso in [
        ("accion.acercar", ["Ctrl++", "Ctrl+="], 1),
        ("accion.alejar", ["Ctrl+-"], -1),
        ("accion.zoom_normal", ["Ctrl+0"], 0),
    ]:
        accion = _accion(v, clave)
        accion.setShortcuts([QKeySequence(a) for a in atajos])
        accion.triggered.connect(lambda _=False, p=paso: v.change_zoom(p))
        menu_ver.addAction(accion)
    menu_ver.addSeparator()
    v.acc_vertical = _accion(v, "accion.texto_vertical")
    v.acc_vertical.setCheckable(True)
    v.acc_vertical.setChecked(v.ajustes.value("vista/vertical", False, type=bool))
    v.acc_vertical.setShortcut(QKeySequence("Ctrl+Alt+V"))
    v.acc_vertical.toggled.connect(lambda _v: v._aplicar_vista())
    menu_ver.addAction(v.acc_vertical)
    # Fase 6h: modo página (hojas A4 con su número) o continuo. Es de la
    # vista: se recuerda, no se guarda en el documento. Ctrl+Alt+P es el de
    # «Diseño de impresión» de Word. Solo en horizontal (en vertical, desactivado).
    v.acc_pagina = _accion(v, "accion.modo_pagina")
    v.acc_pagina.setCheckable(True)
    v.acc_pagina.setChecked(v.ajustes.value("vista/pagina", False, type=bool))
    v.acc_pagina.setShortcut(QKeySequence("Ctrl+Alt+P"))
    v.acc_pagina.toggled.connect(lambda _v: v._aplicar_pagina())
    menu_ver.addAction(v.acc_pagina)
    menu_ver.addSeparator()
    v.acc_concentracion = _accion(v, "accion.modo_concentracion")
    v.acc_concentracion.setCheckable(True)
    v.acc_concentracion.setShortcut(QKeySequence("F11"))
    v.acc_concentracion.toggled.connect(v._modo_concentracion)
    menu_ver.addAction(v.acc_concentracion)
    # Fase 6g: marcas de formato (¶ y 　). El atajo lo recoge el editor
    # (Ctrl+Mayús+8 por la tecla física, como Word: en el teclado español es
    # Ctrl+( ); aquí solo se enseña, como el de Quitar formato.
    v.acc_marcas = _accion(v, "accion.marcas")
    v.acc_marcas.setCheckable(True)
    v.acc_marcas.setChecked(v.ajustes.value("vista/marcas", False, type=bool))
    v.acc_marcas.toggled.connect(v._aplicar_marcas)
    menu_ver.addAction(v.acc_marcas)
    menu_ver.addSeparator()
    menu_ver.addAction(v.acc_navegacion)
    menu_ver.addAction(v.acc_analisis)
    accion = _accion(v, "accion.estadisticas")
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
    menu_ayuda = _menu(v, v.menuBar(), "menu.ayuda")
    accion = _accion(v, "accion.atajos")
    accion.setShortcut(QKeySequence("F1"))
    accion.triggered.connect(lambda _=False: v.show_shortcuts())
    menu_ayuda.addAction(accion)
    accion = _accion(v, "accion.acerca_de")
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


def rotular_accion_analisis(v: "MainWindow", accion: QAction) -> None:
    """Texto, atajo y pista de Ver → Análisis gramatical (la acción es la del panel)."""
    v.rotulos.texto(accion, "accion.analisis")
    accion.setShortcut(QKeySequence("Ctrl+Shift+G"))
    v.rotulos.pista(accion, "pista.analisis")


def rotular_accion_navegacion(v: "MainWindow", accion: QAction) -> None:
    """Texto y pista de Ver → Panel de navegación (la acción es la del panel)."""
    v.rotulos.texto(accion, "accion.navegacion")
    v.rotulos.pista(accion, "pista.navegacion")


# ---------- barras ----------


def construir_barra_herramientas(v: "MainWindow") -> None:
    """Barra de formato: fuente y tamaño de la selección, y N S P.

    Los botones son texto, sin iconos que empaquetar. Ninguno se queda el
    foco: al pulsarlos se sigue escribiendo en el texto.
    """
    barra = QToolBar(v)
    v.rotulos.titulo(barra, "barra.formato")
    barra.setObjectName("barra_formato")
    barra.setMovable(False)
    barra.setFloatable(False)
    v.addToolBar(Qt.ToolBarArea.TopToolBarArea, barra)
    v.barra_formato = barra

    # Estilo de párrafo: un solo desplegable, como en Word.
    v.combo_estilo = QComboBox()
    v.combo_estilo.setMinimumWidth(120)
    v.rotulos.pista(v.combo_estilo, "pista.combo_estilo")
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
    v.rotulos.pista(v.combo_fuente, "pista.combo_fuente")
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
    v.combo_tamano.addItems([str(x) for x in TAMANOS])
    v.combo_tamano.setValidator(QIntValidator(TAMANO_MIN_PT, TAMANO_MAX_PT, v))
    v.combo_tamano.setFixedWidth(64)
    v.rotulos.pista(v.combo_tamano, "pista.combo_tamano")
    v.combo_tamano.activated.connect(lambda _i: v.set_size_selection())
    v.combo_tamano.lineEdit().returnPressed.connect(v.set_size_selection)
    barra.addWidget(v.combo_tamano)

    barra.addSeparator()
    for accion, clave in zip(v.acciones_formato, FORMATOS, strict=True):
        boton = QToolButton()
        v.rotulos.texto(boton, f"formato.{clave}.letra")
        boton.setCheckable(True)
        boton.setAutoRaise(True)
        v.rotulos.poner(lambda b=boton, a=accion: b.setToolTip(a.toolTip()))  # la de su acción, ya rotulada
        boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        fuente = boton.font()
        fuente.setBold(clave == "negrita")
        fuente.setUnderline(clave == "subrayado")
        fuente.setStrikeOut(clave == "tachado")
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
    v.rotulos.pista(v.lbl_recuento, "pista.recuento")
    v.lbl_recuento.clicked.connect(lambda _=False: v.show_statistics())
    # «Página X de Y» (RF-42), solo en modo página; al pulsarlo, Ir a página.
    v.lbl_pagina = QToolButton()
    v.lbl_pagina.setAutoRaise(True)
    v.lbl_pagina.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    v.rotulos.pista(v.lbl_pagina, "pista.pagina")
    v.lbl_pagina.clicked.connect(lambda _=False: v.go_to_page())
    v.lbl_pagina.setVisible(False)
    barra.addPermanentWidget(v.lbl_pagina)
    barra.addPermanentWidget(v.lbl_recuento)
    v._poner_recuento(0)
    # Cada interruptor es un botón plano que equivale a la opción del menú.
    for accion, si, no, ayuda in [
        (v.acc_auto, "interruptor.auto_si", "interruptor.auto_no", "pista.interruptor_auto"),
        (v.acc_mostrar, "interruptor.mostrar_si", "interruptor.mostrar_no", "pista.interruptor_mostrar"),
        (v.acc_vertical, "interruptor.vertical", "interruptor.horizontal", "pista.interruptor_vertical"),
        (v.acc_pagina, "interruptor.pagina", "interruptor.continuo", "pista.interruptor_pagina"),
    ]:
        boton = QToolButton()
        boton.setAutoRaise(True)
        v.rotulos.pista(boton, ayuda)
        boton.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el foco sigue en el texto
        boton.clicked.connect(lambda _=False, a=accion: a.toggle())

        def rotular(activa: bool, b=boton, si=si, no=no) -> None:
            b.setText(t(si) if activa else t(no))

        accion.toggled.connect(rotular)
        v.rotulos.poner(lambda r=rotular, a=accion: r(a.isChecked()))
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
    for clave, funcion in [
        ("lista.quitar_resaltado", lambda: v.highlight("")),
        ("lista.editar_resaltados", v.edit_highlights),
    ]:
        accion = v.menu_resaltados.addAction(t(clave))
        accion.triggered.connect(lambda _=False, f=funcion: f())
    # El botón enseña el color que se aplicará al pulsarlo.
    actual = v._resaltado(v.resaltado_actual) or v.datos["resaltados"][0]
    v.resaltado_actual = actual["id"]
    v.boton_resaltado.setIcon(icono_color(actual["color"]))
    v.boton_resaltado.setToolTip(t("pista.resaltar", nombre=actual["nombre"]))


def llenar_menu_colores(v: "MainWindow") -> None:
    """Los colores del texto del documento, con su tono claro de muestra."""
    v.menu_colores.clear()
    for c in document.colores(v.datos):
        accion = v.menu_colores.addAction(icono_color(c["claro"]), c["nombre"].replace("&", "&&"))
        accion.triggered.connect(lambda _=False, i=c["id"]: v.set_text_color(i))
    v.menu_colores.addSeparator()
    for clave, funcion in [
        ("lista.color_automatico", lambda: v.set_text_color("")),
        ("lista.editar_colores", v.edit_colors),
    ]:
        accion = v.menu_colores.addAction(t(clave))
        accion.triggered.connect(lambda _=False, f=funcion: f())
    actual = next((c for c in document.colores(v.datos) if c["id"] == v.color_actual),
                  document.colores(v.datos)[0])
    v.color_actual = actual["id"]
    tinta = v.palette().windowText().color().name()
    v.boton_color.setIcon(icono_letra(actual["claro"], tinta))
    v.boton_color.setToolTip(t("pista.color_del_texto", nombre=actual["nombre"]))


def llenar_recientes(v: "MainWindow") -> None:
    """Archivo → Abrir reciente: se rehace cada vez que se abre el submenú."""
    menu = v.menu_recientes
    menu.clear()
    lista = v._lista_recientes()
    if not lista:
        accion = menu.addAction(t("lista.sin_recientes"))
        accion.setEnabled(False)
        return
    for i, ruta in enumerate(lista, 1):
        # El número, como en Word, con su letra para el teclado (1–9 y 0).
        texto = f"&{i % 10}  {Path(ruta).name.replace('&', '&&')}"
        accion = menu.addAction(texto)
        accion.setToolTip(ruta)
        accion.triggered.connect(lambda _=False, r=ruta: v.open_recent(r))
    menu.addSeparator()
    accion = menu.addAction(t("lista.vaciar_recientes"))
    accion.triggered.connect(lambda _=False: v.ajustes.setValue("archivos/recientes", []))


# ---------- menú contextual ----------


def mostrar_menu_contextual(v: "MainWindow", pos) -> None:
    """Clic derecho: opciones de furigana según lo que hay bajo el cursor."""

    def mostrar(estado) -> None:
        estado = estado or {}
        hay_ruby, hay_sel = bool(estado.get("ruby")), bool(estado.get("seleccion"))
        menu = QMenu(v)
        for clave, funcion, activa in [
            ("contextual.editar_lectura", v.edit_reading, hay_ruby),
            ("contextual.quitar_furigana", v.remove_furigana, hay_ruby or hay_sel),
            ("contextual.furigana_manual", v.manual_furigana, hay_sel),
            ("contextual.anadir_furigana", v.add_furigana, True),
        ]:
            accion = menu.addAction(t(clave))
            accion.setEnabled(activa)
            accion.triggered.connect(lambda _=False, f=funcion: f())
        menu.addSeparator()
        W = QWebEnginePage.WebAction
        for clave, accion_web in (("contextual.cortar", W.Cut), ("contextual.copiar", W.Copy),
                                  ("contextual.pegar", W.Paste)):
            accion = menu.addAction(t(clave))
            accion.setEnabled(v.view.pageAction(accion_web).isEnabled())
            accion.triggered.connect(
                lambda _=False, a=accion_web: v.view.page().triggerAction(a)
            )
        menu.exec(v.view.mapToGlobal(pos))

    v._editor.estado_menu(mostrar)
