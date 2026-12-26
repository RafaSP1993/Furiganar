"""Menus, toolbars, and the context menu of the main window."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QFontDatabase, QIntValidator, QKeySequence, QPalette
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QComboBox, QFontComboBox, QLabel, QMenu, QToolBar, QToolButton

from .. import document
from ..presenters.style import MAX_FONT_SIZE_PT, MIN_FONT_SIZE_PT
from ..schemas import ALIGNMENTS, BORDERS, BULLETS, LINE_SPACINGS, NUMBERINGS, TABLE_ACTIONS
from ..texts import LANGUAGES, language, t
from .icons import color_icon, letter_icon, paragraph_icon

if TYPE_CHECKING:
    from .main_window import MainWindow

FURIGANA_SIZES = [40, 45, 50, 55, 60]
FONT_SIZES = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]
FORMATS = ["negrita", "subrayado", "bouten", "tachado"]
SPACINGS = [
    ("espaciado.estrecho", -0.05),
    ("espaciado.normal", 0.0),
    ("espaciado.ancho", 0.1),
    ("espaciado.mas_ancho", 0.25),
    ("espaciado.muy_ancho", 0.5),
]
CHARACTER_TYPES = [
    ("tipo.hiragana", "hiragana"),
    ("tipo.katakana", "katakana"),
    ("tipo.completo", "completo"),
    ("tipo.medio", "medio"),
]
SYMBOLS = [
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
CIRCLED_NUMBERS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
ARROWS_AND_SHAPES = "→←↑↓○●◎△▲□■◇◆☆★♪"
ALIGNMENT_KEYS = {"izquierda": "Ctrl+L", "centro": "Ctrl+E", "derecha": "Ctrl+R", "justificado": "Ctrl+J"}
VERTICAL_ALIGNMENTS = {"izquierda", "derecha"}
THEMES = [
    ("sistema", "tema.sistema"),
    ("claro", "tema.claro"),
    ("sepia", "tema.sepia"),
    ("oscuro", "tema.oscuro"),
]


def _action(window: "MainWindow", key: str, **values: object) -> QAction:
    """Return an action with its table text (reapplied on language change)."""
    action = QAction(window)
    window.labels.text(action, key, **values)
    return action


def _menu(window: "MainWindow", parent, key: str) -> QMenu:
    """Return a menu (or submenu) with its table title."""
    menu = parent.addMenu("")
    window.labels.title(menu, key)
    return menu


def format_name(key: str) -> str:
    """Return a format name without the keyboard-shortcut & (e.g. "Bold")."""
    return t(f"formato.{key}").replace("&", "")


def build_menus(window: "MainWindow") -> None:
    """Build the whole menu bar in order: File, Edit, Furigana, Insert, Format, Translate, View, and Help."""
    _file_menu(window)
    _edit_menu(window)
    _furigana_menu(window)
    _insert_menu(window)
    _format_menu(window)
    _translate_menu(window)
    _view_menu(window)
    _help_menu(window)


def _file_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.archivo")
    actions = [
        ("accion.nuevo", QKeySequence.StandardKey.New, window.new),
        ("accion.abrir", QKeySequence.StandardKey.Open, window.open),
        None,
        ("accion.guardar", QKeySequence.StandardKey.Save, window.save),
        ("accion.guardar_como", QKeySequence.StandardKey.SaveAs, window.save_as),
    ]
    for item in actions:
        if item is None:
            window.recent_menu = _menu(window, menu, "menu.abrir_reciente")
            window.recent_menu.setToolTipsVisible(True)
            window.recent_menu.aboutToShow.connect(window._fill_recent)
            action = _action(window, "accion.import_text")
            window.labels.tooltip(action, "pista.import_text")
            action.triggered.connect(lambda _=False: window.import_text())
            menu.addAction(action)
            menu.addSeparator()
            continue
        key, shortcut, function = item
        action = _action(window, key)
        action.setShortcut(shortcut)
        action.triggered.connect(lambda _=False, f=function: f())
        menu.addAction(action)

    menu.addSeparator()
    export_menu = _menu(window, menu, "menu.exportar")
    for key, function in [
        ("accion.exportar_html", window.export_html),
        ("accion.exportar_pdf", window.export_pdf),
        ("accion.exportar_texto", window.export_text),
    ]:
        action = _action(window, key)
        action.triggered.connect(lambda _=False, f=function: f())
        export_menu.addAction(action)


def _edit_menu(window: "MainWindow") -> None:
    web_action = QWebEnginePage.WebAction
    menu = _menu(window, window.menuBar(), "menu.editar")
    for item in [
        ("accion.deshacer", QKeySequence.StandardKey.Undo, web_action.Undo),
        ("accion.rehacer", QKeySequence.StandardKey.Redo, web_action.Redo),
        None,
        ("accion.cortar", QKeySequence.StandardKey.Cut, web_action.Cut),
        ("accion.copiar", QKeySequence.StandardKey.Copy, web_action.Copy),
        ("accion.pegar", QKeySequence.StandardKey.Paste, web_action.Paste),
        ("accion.seleccionar_todo", QKeySequence.StandardKey.SelectAll, web_action.SelectAll),
    ]:
        if item is None:
            menu.addSeparator()
            continue
        key, shortcut, action_id = item
        action = _action(window, key)
        action.setShortcut(shortcut)
        action.triggered.connect(lambda _=False, a=action_id: window.view.page().triggerAction(a))
        menu.addAction(action)
    menu.addSeparator()
    for key, shortcut, with_replace in [("accion.buscar", "Ctrl+F", False), ("accion.reemplazar", "Ctrl+H", True)]:
        action = _action(window, key)
        action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(lambda _=False, r=with_replace: window.show_find(r))
        menu.addAction(action)
    action = _action(window, "accion.go_to_page")
    action.setShortcut(QKeySequence("Ctrl+G"))
    action.triggered.connect(lambda _=False: window.go_to_page())
    menu.addAction(action)


def _furigana_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.furigana")
    for key, shortcut, function in [
        ("accion.anadir_furigana", "Ctrl+Shift+F", window.add_furigana),
        ("accion.editar_lectura", "F2", window.edit_reading),
        ("accion.furigana_manual", "Ctrl+Shift+M", window.manual_furigana),
        ("accion.remove_furigana", "Ctrl+Shift+Q", window.remove_furigana),
    ]:
        action = _action(window, key)
        action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(lambda _=False, f=function: f())
        menu.addAction(action)

    menu.addSeparator()
    window.action_show_furigana = _action(window, "accion.mostrar_furigana")
    window.action_show_furigana.setCheckable(True)
    window.action_show_furigana.setChecked(True)
    window.action_show_furigana.setShortcut(QKeySequence("Ctrl+Shift+H"))
    window.action_show_furigana.toggled.connect(lambda visible: window._editor.show_furigana(visible))
    menu.addAction(window.action_show_furigana)
    window.action_auto = _action(window, "accion.furigana_auto")
    window.action_auto.setCheckable(True)
    window.action_auto.setChecked(window.settings.value("furigana/auto", True, type=bool))
    window.action_auto.toggled.connect(lambda _checked: window._apply_auto())
    menu.addAction(window.action_auto)


def _insert_menu(window: "MainWindow") -> None:
    """Insert → frequent Japanese symbols."""
    menu = _menu(window, window.menuBar(), "menu.insertar")
    action = _action(window, "accion.salto_de_pagina")
    window.labels.tooltip(action, "pista.salto_de_pagina")
    action.triggered.connect(lambda _=False: window.insert_page_break())
    menu.addAction(action)
    menu.addSeparator()
    # Ctrl+K is caught by the editor (it asks for the dialog); the key is only shown in the text.
    window.action_link = _action(window, "accion.enlace")
    window.labels.tooltip(window.action_link, "pista.enlace")
    window.action_link.triggered.connect(lambda _=False: window.edit_link())
    menu.addAction(window.action_link)
    action = _action(window, "accion.quitar_enlace")
    window.labels.tooltip(action, "pista.quitar_enlace")
    action.triggered.connect(lambda _=False: window.remove_link())
    menu.addAction(action)
    menu.addSeparator()
    # Images: no shortcut (Word has none to insert a picture); a double click on an image opens its properties.
    window.action_image = _action(window, "accion.imagen")
    window.labels.tooltip(window.action_image, "pista.imagen")
    window.action_image.triggered.connect(lambda _=False: window.insert_image())
    menu.addAction(window.action_image)
    action = _action(window, "accion.propiedades_imagen")
    window.labels.tooltip(action, "pista.propiedades_imagen")
    action.triggered.connect(lambda _=False: window.edit_image())
    menu.addAction(action)
    menu.addSeparator()
    _table_menus(window, menu)
    menu.addSeparator()
    for item in SYMBOLS:
        if item is None:
            menu.addSeparator()
            continue
        display, key, opening, closing = item
        action = QAction(window)
        window.labels.add(lambda a=action, d=display, k=key: a.setText(f"{d}    {t(k)}"))
        action.triggered.connect(lambda _=False, a=opening, c=closing: window.insert_symbol(a, c))
        menu.addAction(action)
    menu.addSeparator()
    for key, symbols in (("menu.numeros_en_circulo", CIRCLED_NUMBERS),
                         ("menu.flechas_y_figuras", ARROWS_AND_SHAPES)):
        submenu = _menu(window, menu, key)
        for symbol in symbols:
            action = QAction(symbol, window)
            action.triggered.connect(lambda _=False, a=symbol: window.insert_symbol(a, ""))
            submenu.addAction(action)


def _table_menus(window: "MainWindow", menu: QMenu) -> None:
    """Insert → Table… and the Edit Table submenu, always active: outside a table its actions give a notice."""
    # No shortcut to insert a table: Word has none either.
    window.action_table = _action(window, "accion.tabla")
    window.labels.tooltip(window.action_table, "pista.tabla")
    window.action_table.triggered.connect(lambda _=False: window.insert_table())
    menu.addAction(window.action_table)
    window.table_menu = _menu(window, menu, "menu.editar_tabla")
    window.labels.tooltip(window.table_menu.menuAction(), "pista.editar_tabla")
    window.table_actions = []
    for value in TABLE_ACTIONS:
        if value == "borrar-fila":
            window.table_menu.addSeparator()
        action = _action(window, f"accion.tabla.{value}")
        action.triggered.connect(lambda _=False, v=value: window.edit_table(v))
        window.table_menu.addAction(action)
        window.table_actions.append(action)


def _format_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.formato")
    window.format_actions = []
    for key in FORMATS:
        action = _action(window, f"formato.{key}")
        action.setCheckable(True)
        window.labels.add(lambda a=action, k=key: a.setToolTip(
            t("pista.formato", nombre=format_name(k), teclas=t(f"formato.{k}.teclas"))))
        action.triggered.connect(lambda _=False, k=key: window.apply_format(k))
        menu.addAction(action)
        window.format_actions.append(action)
    spacing_menu = _menu(window, menu, "menu.espaciado")
    spacing_group = QActionGroup(window)
    spacing_group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    window.spacing_actions = []
    for key, value in SPACINGS:
        action = _action(window, key)
        action.setCheckable(True)
        action.triggered.connect(lambda _=False, v=value: window.set_spacing(v))
        spacing_group.addAction(action)
        spacing_menu.addAction(action)
        window.spacing_actions.append((action, value))
    type_menu = _menu(window, menu, "menu.tipo_de_caracter")
    type_menu.setToolTipsVisible(True)
    for key, character_type in CHARACTER_TYPES:
        action = _action(window, key)
        window.labels.tooltip(action, "pista.tipo_de_caracter")
        action.triggered.connect(lambda _=False, t=character_type: window.convert_chars(t))
        type_menu.addAction(action)
    window.action_tcy = _action(window, "accion.horizontal_digits")
    window.action_tcy.setCheckable(True)
    window.labels.tooltip(window.action_tcy, "pista.horizontal_digits")
    window.action_tcy.triggered.connect(lambda _=False: window.set_tcy())
    menu.addAction(window.action_tcy)
    menu.addSeparator()
    _paragraph_menus(window, menu)
    menu.addSeparator()
    furigana_menu = _menu(window, menu, "menu.tamano_furigana")
    furigana_group = QActionGroup(window)
    furigana_group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    window.furigana_actions = []
    for percent in FURIGANA_SIZES:
        key = "accion.tamano_furigana_normal" if percent == document.FURIGANA_NORMAL else "accion.tamano_furigana"
        action = _action(window, key, pct=percent)
        action.setCheckable(True)
        action.triggered.connect(lambda _=False, p=percent: window.set_furigana_size(p))
        furigana_group.addAction(action)
        furigana_menu.addAction(action)
        window.furigana_actions.append((action, percent))
    action = _action(window, "accion.numeracion")
    window.labels.tooltip(action, "pista.numeracion")
    action.triggered.connect(lambda _=False: window.edit_page_numbers())
    menu.addAction(action)
    menu.setToolTipsVisible(True)
    menu.addSeparator()
    for item in [
        ("accion.remove_highlight", lambda: window.highlight("")),
        ("accion.editar_resaltados", window.edit_highlights),
        ("accion.remove_color", lambda: window.set_text_color("")),
        ("accion.editar_colores", window.edit_colors),
        None,
        ("accion.estilos", window.edit_styles),
        ("accion.actualizar_estilo", window.update_style_from_selection),
        None,
        ("accion.remove_format", window.clear_format),
    ]:
        if item is None:
            menu.addSeparator()
            continue
        key, function = item
        action = _action(window, key)
        action.triggered.connect(lambda _=False, f=function: f())
        menu.addAction(action)


def alignment_key(window: "MainWindow", value: str) -> str:
    """Return the text key of an alignment: in vertical text, left and right read as top and bottom."""
    vertical = getattr(window, "action_vertical", None) is not None and window.is_vertical()
    return f"accion.alinear.{value}" + (".vertical" if vertical and value in VERTICAL_ALIGNMENTS else "")


def line_spacing_text(value: float) -> str:
    """Return 1.8 as "1,8" in Spanish and "1.8" otherwise."""
    text = f"{value:.1f}"
    return text.replace(".", ",") if language() == "es" else text


def _paragraph_menus(window: "MainWindow", menu: QMenu) -> None:
    """Format → Alignment, Indentation, Line spacing, Bullets, Numbering, Border and Shading (reused by the toolbar)."""
    alignment_menu = _menu(window, menu, "menu.alineacion")
    alignment_menu.setToolTipsVisible(True)
    window.alignment_actions = []
    for value in ALIGNMENTS:
        action = QAction(window)
        action.setCheckable(True)
        window.labels.add(lambda a=action, v=value: a.setText(t(alignment_key(window, v))))
        window.labels.add(lambda a=action, v=value: a.setToolTip(
            t("pista.formato", nombre=t(alignment_key(window, v)).split("\t")[0].replace("&", ""),
              teclas=ALIGNMENT_KEYS[v])))
        action.triggered.connect(lambda _=False, v=value: window.align(v))
        alignment_menu.addAction(action)
        window.alignment_actions.append((action, value))

    indent_menu = _menu(window, menu, "menu.sangria")
    indent_menu.setToolTipsVisible(True)
    window.action_indent_more = _action(window, "accion.aumentar_sangria")
    window.labels.tooltip(window.action_indent_more, "pista.aumentar_sangria")
    window.action_indent_more.triggered.connect(lambda _=False: window.indent(1))
    window.action_indent_less = _action(window, "accion.reducir_sangria")
    window.labels.tooltip(window.action_indent_less, "pista.reducir_sangria")
    window.action_indent_less.triggered.connect(lambda _=False: window.indent(-1))
    window.action_first_line = _action(window, "accion.primera_linea")
    window.action_first_line.setCheckable(True)
    window.labels.tooltip(window.action_first_line, "pista.primera_linea")
    window.action_first_line.triggered.connect(lambda _=False: window.toggle_first_line())
    indent_menu.addAction(window.action_indent_more)
    indent_menu.addAction(window.action_indent_less)
    indent_menu.addSeparator()
    indent_menu.addAction(window.action_first_line)

    window.line_spacing_menu = _menu(window, menu, "menu.interlineado")
    group = QActionGroup(window)
    group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    window.line_spacing_actions = []
    for suffix in ["", *LINE_SPACINGS]:
        action = QAction(window)
        action.setCheckable(True)
        if suffix:
            window.labels.add(lambda a=action, v=LINE_SPACINGS[suffix]: a.setText(line_spacing_text(v)))
        else:
            window.labels.text(action, "accion.interlineado_estilo")
        action.triggered.connect(lambda _=False, v=suffix: window.set_line_spacing(v))
        group.addAction(action)
        window.line_spacing_menu.addAction(action)
        window.line_spacing_actions.append((action, suffix))
    _list_menus(window, menu)
    _border_menus(window, menu)


def _checkable_menu(
    window: "MainWindow", menu: QMenu, values: tuple[str, ...], key: str, on_choose, none_key: str
) -> list[tuple[QAction, str]]:
    """Fill ``menu`` with one checkable action per value and a last one that removes it; return the checkable ones."""
    group = QActionGroup(window)
    group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    out = []
    for value in values:
        action = _action(window, f"{key}.{value}")
        action.setCheckable(True)
        action.triggered.connect(lambda _=False, v=value: on_choose(v))
        group.addAction(action)
        menu.addAction(action)
        out.append((action, value))
    menu.addSeparator()
    action = _action(window, none_key)
    action.triggered.connect(lambda _=False: on_choose(""))
    menu.addAction(action)
    return out


def _list_menus(window: "MainWindow", menu: QMenu) -> None:
    """Format → Bullets and Numbering, and the toolbar actions that switch them on and off."""
    window.bullets_menu = _menu(window, menu, "menu.vinetas")
    window.numbering_menu = _menu(window, menu, "menu.lista_numerada")
    window.list_actions = _checkable_menu(
        window, window.bullets_menu, BULLETS, "accion.lista", window.set_list, "accion.lista.ninguna"
    ) + _checkable_menu(
        window, window.numbering_menu, NUMBERINGS, "accion.lista", window.set_list, "accion.lista.ninguna"
    )
    window.action_bullets = _action(window, "menu.vinetas")
    window.action_bullets.setCheckable(True)
    window.labels.tooltip(window.action_bullets, "pista.vinetas")
    window.action_bullets.triggered.connect(lambda _=False: window.toggle_bullets())
    window.action_numbering = _action(window, "menu.lista_numerada")
    window.action_numbering.setCheckable(True)
    window.labels.tooltip(window.action_numbering, "pista.lista_numerada")
    window.action_numbering.triggered.connect(lambda _=False: window.toggle_numbering())


def _border_menus(window: "MainWindow", menu: QMenu) -> None:
    """Format → Border and Shading (the shading menu is filled with the document highlights)."""
    window.border_menu = _menu(window, menu, "menu.borde")
    window.border_actions = _checkable_menu(
        window, window.border_menu, BORDERS, "accion.borde", window.set_border, "accion.borde.ninguno"
    )
    window.shading_menu = _menu(window, menu, "menu.sombreado")
    window.shading_actions = []


def fill_shading_menu(window: "MainWindow") -> None:
    """Fill the shading menu with the document highlights, each with its color and name."""
    window.shading_menu.clear()
    if getattr(window, "shading_group", None) is not None:
        window.shading_group.deleteLater()
    group = window.shading_group = QActionGroup(window)
    group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
    window.shading_actions = []
    for highlight in window.data["resaltados"]:
        action = window.shading_menu.addAction(color_icon(highlight["color"]), highlight["nombre"].replace("&", "&&"))
        action.setCheckable(True)
        action.triggered.connect(lambda _=False, i=highlight["id"]: window.set_shading(i))
        group.addAction(action)
        window.shading_actions.append((action, highlight["id"]))
    window.shading_menu.addSeparator()
    action = window.shading_menu.addAction(t("accion.sombreado.ninguno"))
    action.triggered.connect(lambda _=False: window.set_shading(""))


def paint_paragraph_icons(window: "MainWindow") -> None:
    """Paint the paragraph icons with the theme's text color, turned for vertical text."""
    if not hasattr(window, "shading_button"):
        return
    color = window.palette().color(QPalette.ColorRole.WindowText)
    vertical = window.is_vertical()
    for action, value in window.alignment_actions:
        action.setIcon(paragraph_icon(value, color, vertical))
    for action, kind in ((window.action_indent_more, "sangria_mas"), (window.action_indent_less, "sangria_menos"),
                         (window.action_first_line, "primera")):
        action.setIcon(paragraph_icon(kind, color, vertical))
    window.line_spacing_button.setIcon(paragraph_icon("interlineado", color, vertical))
    window.action_bullets.setIcon(paragraph_icon("vinetas", color, vertical))
    window.action_numbering.setIcon(paragraph_icon("numeracion", color, vertical))
    window.border_button.setIcon(paragraph_icon("borde", color, vertical))
    window.shading_button.setIcon(paragraph_icon("sombreado", color, vertical))
    window.action_link.setIcon(paragraph_icon("enlace", color, vertical))
    window.action_image.setIcon(paragraph_icon("imagen", color))
    window.action_table.setIcon(paragraph_icon("tabla", color))


def build_paragraph_toolbar(window: "MainWindow") -> None:
    """Second toolbar row: the paragraph tools, with icons and tooltips."""
    window.addToolBarBreak(Qt.ToolBarArea.TopToolBarArea)
    toolbar = QToolBar(window)
    window.labels.title(toolbar, "barra.parrafo")
    toolbar.setObjectName("paragraph_toolbar")
    toolbar.setMovable(False)
    toolbar.setFloatable(False)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    window.paragraph_toolbar = toolbar

    def button(action: QAction) -> None:
        tool = QToolButton()
        tool.setDefaultAction(action)
        tool.setAutoRaise(True)
        tool.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.addWidget(tool)

    for action, _value in window.alignment_actions:
        button(action)
    toolbar.addSeparator()
    for action in (window.action_indent_less, window.action_indent_more, window.action_first_line):
        button(action)
    toolbar.addSeparator()

    def menu_button(menu: QMenu, tooltip: str) -> QToolButton:
        tool = QToolButton()
        tool.setMenu(menu)
        tool.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tool.setAutoRaise(True)
        tool.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        window.labels.tooltip(tool, tooltip)
        toolbar.addWidget(tool)
        return tool

    def split_button(action: QAction, menu: QMenu) -> None:
        tool = QToolButton()
        tool.setDefaultAction(action)
        tool.setMenu(menu)
        tool.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        tool.setAutoRaise(True)
        tool.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        toolbar.addWidget(tool)

    window.line_spacing_button = menu_button(window.line_spacing_menu, "pista.interlineado")
    toolbar.addSeparator()
    split_button(window.action_bullets, window.bullets_menu)
    split_button(window.action_numbering, window.numbering_menu)
    toolbar.addSeparator()
    window.border_button = menu_button(window.border_menu, "pista.borde")
    window.shading_button = menu_button(window.shading_menu, "pista.sombreado")
    # Insert group.
    toolbar.addSeparator()
    toolbar.addAction(window.action_link)
    toolbar.addAction(window.action_image)
    split_button(window.action_table, window.table_menu)

    def vertical_changed() -> None:
        window.labels.retranslate()
        paint_paragraph_icons(window)

    window.action_vertical.toggled.connect(lambda _checked: vertical_changed())
    paint_paragraph_icons(window)


def refresh_paragraph_icons(window: "MainWindow") -> None:
    """Repaint the icons now and once Qt has applied the new palette (after a theme change)."""
    paint_paragraph_icons(window)
    QTimer.singleShot(0, lambda: paint_paragraph_icons(window))


def _translate_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.traducir")
    menu.setToolTipsVisible(True)
    window.translate_actions = []
    for code in ("en", "es"):
        action = _action(window, f"accion.traducir.{code}")
        window.labels.tooltip(action, "pista.traducir")
        action.triggered.connect(lambda _=False, c=code: window.translate_to(c))
        menu.addAction(action)
        window.translate_actions.append((action, code))
    menu.addSeparator()
    menu.addAction(window.action_translation)


def _view_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.ver")
    theme_menu = _menu(window, menu, "menu.tema")
    group = QActionGroup(window)
    for key, text in THEMES:
        action = _action(window, text)
        action.setCheckable(True)
        action.setChecked(key == window.theme)
        action.triggered.connect(lambda _=False, k=key: window.set_theme(k))
        group.addAction(action)
        theme_menu.addAction(action)
    language_menu = _menu(window, menu, "menu.ver.idioma")
    language_group = QActionGroup(window)
    window.language_actions = []
    for code in LANGUAGES:
        action = _action(window, f"idioma.{code}")
        action.setCheckable(True)
        action.setChecked(code == language())
        action.triggered.connect(lambda _=False, c=code: window.change_language(c))
        language_group.addAction(action)
        language_menu.addAction(action)
        window.language_actions.append((action, code))
    menu.addSeparator()
    for key, shortcuts, step in [
        ("accion.acercar", ["Ctrl++", "Ctrl+="], 1),
        ("accion.alejar", ["Ctrl+-"], -1),
        ("accion.zoom_normal", ["Ctrl+0"], 0),
    ]:
        action = _action(window, key)
        action.setShortcuts([QKeySequence(a) for a in shortcuts])
        action.triggered.connect(lambda _=False, p=step: window.change_zoom(p))
        menu.addAction(action)
    menu.addSeparator()
    window.action_vertical = _action(window, "accion.texto_vertical")
    window.action_vertical.setCheckable(True)
    window.action_vertical.setChecked(window.settings.value("vista/vertical", False, type=bool))
    window.action_vertical.setShortcut(QKeySequence("Ctrl+Alt+V"))
    window.action_vertical.toggled.connect(lambda _checked: window._apply_view())
    menu.addAction(window.action_vertical)
    window.action_page = _action(window, "accion.modo_pagina")
    window.action_page.setCheckable(True)
    window.action_page.setChecked(window.settings.value("vista/pagina", False, type=bool))
    window.action_page.setShortcut(QKeySequence("Ctrl+Alt+P"))
    window.action_page.toggled.connect(lambda _checked: window._apply_page())
    menu.addAction(window.action_page)
    menu.addSeparator()
    window.action_focus = _action(window, "accion.modo_concentracion")
    window.action_focus.setCheckable(True)
    window.action_focus.setShortcut(QKeySequence("F11"))
    window.action_focus.toggled.connect(window._concentration_mode)
    menu.addAction(window.action_focus)
    window.action_marks = _action(window, "accion.marcas")
    window.action_marks.setCheckable(True)
    window.action_marks.setChecked(window.settings.value("vista/marcas", False, type=bool))
    window.action_marks.toggled.connect(window._apply_marks)
    menu.addAction(window.action_marks)
    menu.addSeparator()
    menu.addAction(window.action_navigation)
    menu.addAction(window.action_analysis)
    action = _action(window, "accion.statistics")
    action.triggered.connect(lambda _=False: window.show_statistics())
    menu.addAction(action)
    window.action_exit_focus = QAction(window)
    window.action_exit_focus.setShortcut(QKeySequence("Esc"))
    window.action_exit_focus.setEnabled(False)
    window.action_exit_focus.triggered.connect(
        lambda _=False: window.action_focus.setChecked(False)
    )
    window.addAction(window.action_exit_focus)


def _help_menu(window: "MainWindow") -> None:
    menu = _menu(window, window.menuBar(), "menu.ayuda")
    action = _action(window, "accion.atajos")
    action.setShortcut(QKeySequence("F1"))
    action.triggered.connect(lambda _=False: window.show_shortcuts())
    menu.addAction(action)
    action = _action(window, "accion.acerca_de")
    action.triggered.connect(lambda _=False: window.show_about())
    menu.addAction(action)


def register_shortcuts(window: "MainWindow", menu) -> None:
    """Add every menu action (and submenu action) to the window."""
    for action in menu.actions():
        if action.menu():
            register_shortcuts(window, action.menu())
        elif not action.shortcut().isEmpty():
            window.addAction(action)


def label_analysis_action(window: "MainWindow", action: QAction) -> None:
    """Set text, shortcut, and tooltip for View → Grammar analysis (the action is the panel's)."""
    window.labels.text(action, "accion.analisis")
    action.setShortcut(QKeySequence("Ctrl+Shift+G"))
    window.labels.tooltip(action, "pista.analisis")


def label_navigation_action(window: "MainWindow", action: QAction) -> None:
    """Set text and tooltip for View → Navigation panel (the action is the panel's)."""
    window.labels.text(action, "accion.navegacion")
    window.labels.tooltip(action, "pista.navegacion")


def build_toolbar(window: "MainWindow") -> None:
    """Build the format toolbar: selection font and size, plus B/U/E."""
    toolbar = QToolBar(window)
    window.labels.title(toolbar, "barra.formato")
    toolbar.setObjectName("format_toolbar")
    toolbar.setMovable(False)
    toolbar.setFloatable(False)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    window.format_toolbar = toolbar

    window.style_combo = QComboBox()
    window.style_combo.setMinimumWidth(120)
    window.labels.tooltip(window.style_combo, "pista.style_combo")
    window.style_combo.activated.connect(
        lambda _index: window.set_paragraph_style(window.style_combo.currentData())
    )
    toolbar.addWidget(window.style_combo)
    window._fill_style_combo()
    toolbar.addSeparator()

    window.font_combo = QFontComboBox()
    window.font_combo.setWritingSystem(QFontDatabase.WritingSystem.Japanese)
    window.font_combo.setEditable(False)
    window.font_combo.setMaximumWidth(220)
    window.labels.tooltip(window.font_combo, "pista.combo_fuente")
    for index in range(window.font_combo.count() - 1, -1, -1):
        if window.font_combo.itemText(index).startswith("@"):
            window.font_combo.removeItem(index)
    window.font_combo.activated.connect(lambda _index: window.set_font_selection())
    toolbar.addWidget(window.font_combo)

    window.size_combo = QComboBox()
    window.size_combo.setEditable(True)
    window.size_combo.addItems([str(size) for size in FONT_SIZES])
    window.size_combo.setValidator(QIntValidator(MIN_FONT_SIZE_PT, MAX_FONT_SIZE_PT, window))
    window.size_combo.setFixedWidth(64)
    window.labels.tooltip(window.size_combo, "pista.combo_tamano")
    window.size_combo.activated.connect(lambda _index: window.set_size_selection())
    window.size_combo.lineEdit().returnPressed.connect(window.set_size_selection)
    toolbar.addWidget(window.size_combo)

    toolbar.addSeparator()
    for action, key in zip(window.format_actions, FORMATS, strict=True):
        button = QToolButton()
        window.labels.text(button, f"formato.{key}.letra")
        button.setCheckable(True)
        button.setAutoRaise(True)
        window.labels.add(lambda b=button, a=action: b.setToolTip(a.toolTip()))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        font = button.font()
        font.setBold(key == "negrita")
        font.setUnderline(key == "subrayado")
        font.setStrikeOut(key == "tachado")
        button.setFont(font)
        button.clicked.connect(lambda _=False, a=action: a.trigger())
        action.toggled.connect(button.setChecked)
        toolbar.addWidget(button)

    toolbar.addSeparator()
    window.highlight_button = QToolButton()
    window.highlight_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    window.highlight_button.setAutoRaise(True)
    window.highlight_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    window.highlights_menu = QMenu(window.highlight_button)
    window.highlight_button.setMenu(window.highlights_menu)
    window.highlight_button.clicked.connect(lambda: window.highlight(window.current_highlight))
    toolbar.addWidget(window.highlight_button)
    window.fill_highlight_menu()

    window.color_button = QToolButton()
    window.color_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    window.color_button.setAutoRaise(True)
    window.color_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    window.colors_menu = QMenu(window.color_button)
    window.color_button.setMenu(window.colors_menu)
    window.color_button.clicked.connect(lambda: window.set_text_color(window.current_color))
    toolbar.addWidget(window.color_button)
    window.fill_color_menu()

    toolbar.addSeparator()
    button = QToolButton()
    button.setDefaultAction(window.action_analysis)
    button.setAutoRaise(True)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    toolbar.addWidget(button)


def build_status_bar(window: "MainWindow") -> None:
    """Build the fixed status bar: save state on the left; count and toggles on the right."""
    bar = window.statusBar()
    window.saved_label = QLabel()
    bar.addWidget(window.saved_label)
    window.count_label = QToolButton()
    window.count_label.setAutoRaise(True)
    window.count_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    window.labels.tooltip(window.count_label, "pista.recuento")
    window.count_label.clicked.connect(lambda _=False: window.show_statistics())
    window.page_label = QToolButton()
    window.page_label.setAutoRaise(True)
    window.page_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    window.labels.tooltip(window.page_label, "pista.pagina")
    window.page_label.clicked.connect(lambda _=False: window.go_to_page())
    window.page_label.setVisible(False)
    bar.addPermanentWidget(window.page_label)
    bar.addPermanentWidget(window.count_label)
    window._set_count(0)
    for action, on_key, off_key, tooltip in [
        (window.action_auto, "interruptor.auto_si", "interruptor.auto_no", "pista.interruptor_auto"),
        (window.action_show_furigana, "interruptor.mostrar_si", "interruptor.mostrar_no", "pista.interruptor_mostrar"),
        (window.action_vertical, "interruptor.vertical", "interruptor.horizontal", "pista.interruptor_vertical"),
        (window.action_page, "interruptor.pagina", "interruptor.continuo", "pista.interruptor_pagina"),
    ]:
        button = QToolButton()
        button.setAutoRaise(True)
        if action is window.action_page:
            # A retranslation (language or vertical change) keeps the vertical-mode hint.
            window.labels.add(lambda b=button, a=action: b.setToolTip(
                t("pista.interruptor_pagina") if a.isEnabled() else t("pista.pagina_solo_horizontal")))
        else:
            window.labels.tooltip(button, tooltip)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda _=False, a=action: a.toggle())

        def label(active: bool, b=button, on=on_key, off=off_key) -> None:
            b.setText(t(on) if active else t(off))

        action.toggled.connect(label)
        window.labels.add(lambda r=label, a=action: r(a.isChecked()))
        action.changed.connect(lambda b=button, a=action: b.setEnabled(a.isEnabled()))
        bar.addPermanentWidget(button)
        if action is window.action_page:
            window.page_button = button


def fill_style_combo(window: "MainWindow") -> None:
    window.style_combo.blockSignals(True)
    window.style_combo.clear()
    for style in document.styles(window.data):
        window.style_combo.addItem(style["nombre"].replace("&", "&&"), style["id"])
    window.style_combo.blockSignals(False)


def fill_highlight_menu(window: "MainWindow") -> None:
    """Fill the document highlights, each with its color and name."""
    window.highlights_menu.clear()
    for highlight in window.data["resaltados"]:
        action = window.highlights_menu.addAction(
            color_icon(highlight["color"]), highlight["nombre"].replace("&", "&&")
        )
        action.triggered.connect(lambda _=False, i=highlight["id"]: window.highlight(i))
    window.highlights_menu.addSeparator()
    for key, function in [
        ("lista.remove_highlight", lambda: window.highlight("")),
        ("lista.editar_resaltados", window.edit_highlights),
    ]:
        action = window.highlights_menu.addAction(t(key))
        action.triggered.connect(lambda _=False, f=function: f())
    current = window._highlight_by_id(window.current_highlight) or window.data["resaltados"][0]
    window.current_highlight = current["id"]
    window.highlight_button.setIcon(color_icon(current["color"]))
    window.highlight_button.setToolTip(t("pista.resaltar", nombre=current["nombre"]))
    fill_shading_menu(window)


def fill_color_menu(window: "MainWindow") -> None:
    """Fill the document text colors, with their light tone as a swatch."""
    window.colors_menu.clear()
    for color in document.colors(window.data):
        action = window.colors_menu.addAction(color_icon(color["claro"]), color["nombre"].replace("&", "&&"))
        action.triggered.connect(lambda _=False, i=color["id"]: window.set_text_color(i))
    window.colors_menu.addSeparator()
    for key, function in [
        ("lista.color_automatico", lambda: window.set_text_color("")),
        ("lista.editar_colores", window.edit_colors),
    ]:
        action = window.colors_menu.addAction(t(key))
        action.triggered.connect(lambda _=False, f=function: f())
    current = next((color for color in document.colors(window.data) if color["id"] == window.current_color),
                   document.colors(window.data)[0])
    window.current_color = current["id"]
    ink = window.palette().windowText().color().name()
    window.color_button.setIcon(letter_icon(current["claro"], ink))
    window.color_button.setToolTip(t("pista.color_del_texto", nombre=current["nombre"]))


def fill_recent(window: "MainWindow") -> None:
    """File → Open recent: rebuilt every time the submenu opens."""
    menu = window.recent_menu
    menu.clear()
    items = window._recent_items()
    if not items:
        action = menu.addAction(t("lista.sin_recientes"))
        action.setEnabled(False)
        return
    for index, path in enumerate(items, 1):
        text = f"&{index % 10}  {Path(path).name.replace('&', '&&')}"
        action = menu.addAction(text)
        action.setToolTip(path)
        action.triggered.connect(lambda _=False, p=path: window.open_recent(p))
    menu.addSeparator()
    action = menu.addAction(t("lista.vaciar_recientes"))
    action.triggered.connect(lambda _=False: window.settings.setValue("archivos/recientes", []))


def show_context_menu(window: "MainWindow", pos) -> None:
    """Right-click: furigana options based on what is under the cursor and, in a table, the Edit Table actions."""

    def show(state) -> None:
        state = state or {}
        has_ruby, has_selection = bool(state.get("ruby")), bool(state.get("seleccion"))
        menu = QMenu(window)
        for key, function, enabled in [
            ("contextual.editar_lectura", window.edit_reading, has_ruby),
            ("contextual.remove_furigana", window.remove_furigana, has_ruby or has_selection),
            ("contextual.furigana_manual", window.manual_furigana, has_selection),
            ("contextual.anadir_furigana", window.add_furigana, True),
        ]:
            action = menu.addAction(t(key))
            action.setEnabled(enabled)
            action.triggered.connect(lambda _=False, f=function: f())
        if state.get("tabla"):
            menu.addSeparator()
            for action in window.table_actions:
                menu.addAction(action)
        menu.addSeparator()
        web_action = QWebEnginePage.WebAction
        for key, action_id in (("contextual.cortar", web_action.Cut), ("contextual.copiar", web_action.Copy),
                               ("contextual.pegar", web_action.Paste)):
            action = menu.addAction(t(key))
            action.setEnabled(window.view.pageAction(action_id).isEnabled())
            action.triggered.connect(
                lambda _=False, a=action_id: window.view.page().triggerAction(a)
            )
        menu.exec(window.view.mapToGlobal(pos))

    window._editor.menu_state(show)
