"""Diálogos: editar una lectura (F2, furigana manual), el diccionario personal,
los resaltados con nombre del documento, sus estilos de párrafo y la
numeración de las páginas (Fase 6h)."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..document import NUMERO_INICIO_MAX, NUMERO_TEXTO_MAX, texto_numero

# Color de un resaltado nuevo, hasta que el usuario elija el suyo.
COLOR_NUEVO = "#e3d7f4"
# Y de un color de texto nuevo: (tema claro, tema oscuro).
COLOR_TEXTO_NUEVO = ("#6a1b9a", "#ce93d8")


def icono_color(color: str) -> QIcon:
    """Cuadradito del color, para el menú y el botón: sin iconos que empaquetar."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(color))
    pintor = QPainter(pixmap)
    pintor.setPen(QColor("#00000055"))
    pintor.drawRect(0, 0, 15, 15)
    pintor.end()
    return QIcon(pixmap)


def icono_letra(color: str, texto: str) -> QIcon:
    """Una «A» con una barra del color debajo, como el botón de color de Word."""
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(pixmap)
    letra = QFont()
    letra.setBold(True)
    letra.setPixelSize(11)
    pintor.setFont(letra)
    pintor.setPen(QColor(texto))
    pintor.drawText(0, 0, 16, 12, Qt.AlignmentFlag.AlignCenter, "A")
    pintor.fillRect(1, 12, 14, 4, QColor(color))
    pintor.end()
    return QIcon(pixmap)


class DialogoLectura(QDialog):
    """Lectura de una palabra: se escribe o se elige entre las candidatas.

    Opcionalmente se recuerda en el diccionario personal para los textos nuevos.
    """

    def __init__(self, padre, titulo: str, base: str, candidatas: list[str], vacia_quita: bool):
        super().__init__(padre)
        self.setWindowTitle(titulo)
        # La palabra, grande, para leerla sin esfuerzo.
        palabra = QLabel(base)
        letra = palabra.font()
        letra.setPointSizeF(letra.pointSizeF() * 2)
        palabra.setFont(letra)
        palabra.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.combo = QComboBox()
        self.combo.setEditable(True)  # se puede escribir una lectura que no esté en la lista
        self.combo.addItems(candidatas)
        self.combo.setMinimumWidth(300)
        self.recordar = QCheckBox("Usar siempre esta lectura (diccionario personal)")
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)

        pistas = []
        if len(candidatas) > 1:
            pistas.append("Despliega la lista para ver otras lecturas conocidas.")
        if vacia_quita:
            pistas.append("Déjala vacía para quitar el furigana.")
        caja = QVBoxLayout(self)
        caja.addWidget(palabra)
        caja.addWidget(QLabel("Lectura:"))
        caja.addWidget(self.combo)
        if pistas:
            ayuda = QLabel("\n".join(pistas))
            ayuda.setEnabled(False)  # texto gris: secundario
            caja.addWidget(ayuda)
        caja.addWidget(self.recordar)
        caja.addWidget(botones)
        self.combo.lineEdit().selectAll()
        self.combo.setFocus()

    def lectura(self) -> str:
        return self.combo.currentText().strip()


class DialogoDiccionario(QDialog):
    """Ver, añadir y quitar entradas del diccionario personal."""

    def __init__(self, padre, entradas: dict[str, str]):
        super().__init__(padre)
        self.setWindowTitle("Diccionario personal")
        self.resize(460, 420)
        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels(["Palabra", "Lectura"])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for palabra, lectura in sorted(entradas.items()):
            self._fila(palabra, lectura)

        anadir = QPushButton("&Añadir")
        anadir.clicked.connect(self._nueva)
        quitar = QPushButton("&Quitar")
        quitar.clicked.connect(self._quitar)
        fila_botones = QHBoxLayout()
        fila_botones.addWidget(anadir)
        fila_botones.addWidget(quitar)
        fila_botones.addStretch()
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)

        caja = QVBoxLayout(self)
        caja.addWidget(
            QLabel(
                "Estas lecturas se usan siempre al poner furigana automático en textos nuevos.\n"
                "Incluye el okurigana si quieres limitarlas a una forma (辛い → つらい)."
            )
        )
        caja.addWidget(self.tabla)
        caja.addLayout(fila_botones)
        caja.addWidget(botones)

    def _fila(self, palabra: str = "", lectura: str = "") -> int:
        n = self.tabla.rowCount()
        self.tabla.insertRow(n)
        self.tabla.setItem(n, 0, QTableWidgetItem(palabra))
        self.tabla.setItem(n, 1, QTableWidgetItem(lectura))
        return n

    def _nueva(self) -> None:
        n = self._fila()
        self.tabla.setCurrentCell(n, 0)
        self.tabla.editItem(self.tabla.item(n, 0))

    def _quitar(self) -> None:
        for n in sorted({i.row() for i in self.tabla.selectedIndexes()}, reverse=True):
            self.tabla.removeRow(n)

    def entradas(self) -> dict[str, str]:
        out = {}
        for n in range(self.tabla.rowCount()):
            palabra, lectura = self.tabla.item(n, 0), self.tabla.item(n, 1)
            if palabra and lectura and palabra.text().strip() and lectura.text().strip():
                out[palabra.text().strip()] = lectura.text().strip()
        return out


class DialogoColores(QDialog):
    """Tabla de colores con nombre del documento: los resaltados y, desde la 6e,
    los colores del texto. Se renombran, se cambia el color, se añaden y se
    quitan.

    En el texto va solo el id (`<mark data-r="r2">`, `<span data-c="c1">`), así
    que renombrar o cambiar el color no toca el texto. Al quitar uno, la
    ventana principal se lo quita antes al texto (si no, quedaría huérfano):
    aquí se avisa de cuántas veces está usado. Siempre queda al menos uno.
    """

    def __init__(self, padre, titulo: str, filas: list[dict], columnas: list[tuple[str, str]],
                 usos: dict | None, ayuda: str, prefijo: str, nuevo: dict, que: str):
        super().__init__(padre)
        self.setWindowTitle(titulo)
        self.resize(460, 340)
        self.columnas = columnas            # [(clave, cabecera)] de los colores
        self.usos = usos or {}
        self.prefijo, self.nuevo, self.que = prefijo, nuevo, que
        self.tabla = QTableWidget(0, 1 + len(columnas))
        self.tabla.setHorizontalHeaderLabels(["Nombre"] + [c[1] for c in columnas])
        cabecera = self.tabla.horizontalHeader()
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(len(columnas)):
            cabecera.setSectionResizeMode(i + 1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.cellDoubleClicked.connect(self._doble_clic)
        for f in filas:
            self._fila(f["id"], f["nombre"], [f[c] for c, _ in columnas])

        anadir = QPushButton("&Añadir")
        anadir.clicked.connect(self._anadir)
        color = QPushButton("Cambiar &color…")
        color.clicked.connect(self._color)
        quitar = QPushButton("&Quitar")
        quitar.clicked.connect(self._quitar)
        fila_botones = QHBoxLayout()
        for b in (anadir, color, quitar):
            fila_botones.addWidget(b)
        fila_botones.addStretch()
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)

        caja = QVBoxLayout(self)
        caja.addWidget(QLabel(ayuda))
        caja.addWidget(self.tabla)
        caja.addLayout(fila_botones)
        caja.addWidget(botones)

    def _fila(self, ident: str, nombre: str, colores: list[str]) -> int:
        n = self.tabla.rowCount()
        self.tabla.insertRow(n)
        celda_nombre = QTableWidgetItem(nombre)
        celda_nombre.setData(Qt.ItemDataRole.UserRole, ident)
        self.tabla.setItem(n, 0, celda_nombre)
        for i, color in enumerate(colores):
            self.tabla.setItem(n, i + 1, self._celda_color(color))
        return n

    def _celda_color(self, color: str) -> QTableWidgetItem:
        """El color se elige con el diálogo del sistema, no escribiéndolo."""
        celda = QTableWidgetItem(color)
        celda.setIcon(icono_color(color))
        celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return celda

    def _anadir(self) -> None:
        n = self._fila(self._nuevo_id(), f"Nuevo {self.que}", [self.nuevo[c] for c, _ in self.columnas])
        self.tabla.setCurrentCell(n, 0)
        self.tabla.editItem(self.tabla.item(n, 0))

    def _nuevo_id(self) -> str:
        """Un id que no esté usado: los del texto tienen que seguir valiendo."""
        usados = {
            self.tabla.item(n, 0).data(Qt.ItemDataRole.UserRole)
            for n in range(self.tabla.rowCount())
        } | set(self.usos)
        n = 1
        while f"{self.prefijo}{n}" in usados:
            n += 1
        return f"{self.prefijo}{n}"

    def _doble_clic(self, fila: int, columna: int) -> None:
        if columna >= 1:
            self._cambiar_color(fila, columna)

    def _color(self) -> None:
        fila = self.tabla.currentRow()
        if fila >= 0:
            columna = max(1, self.tabla.currentColumn())
            self._cambiar_color(fila, columna)

    def _cambiar_color(self, fila: int, columna: int) -> None:
        actual = QColor(self.tabla.item(fila, columna).text())
        cabecera = self.columnas[columna - 1][1]
        elegido = QColorDialog.getColor(actual, self, f"Color del {self.que}: {cabecera.lower()}")
        if elegido.isValid():
            self.tabla.setItem(fila, columna, self._celda_color(elegido.name()))

    def _quitar(self) -> None:
        fila = self.tabla.currentRow()
        if fila < 0:
            return
        if self.tabla.rowCount() == 1:
            QMessageBox.information(self, self.windowTitle(), f"Tiene que quedar al menos un {self.que}.")
            return
        celda = self.tabla.item(fila, 0)
        veces = self.usos.get(celda.data(Qt.ItemDataRole.UserRole), 0)
        if veces:
            sitios = "1 sitio" if veces == 1 else f"{veces} sitios"
            B = QMessageBox.StandardButton
            resp = QMessageBox.question(
                self, self.windowTitle(),
                f"«{celda.text()}» está en {sitios} del texto. Si lo quitas, ese texto se "
                f"queda sin él (se puede deshacer con Ctrl+Z en el texto). ¿Quitarlo?",
                B.Yes | B.No, B.No,
            )
            if resp != B.Yes:
                return
        self.tabla.removeRow(fila)

    def resultado(self) -> list[dict]:
        out = []
        for n in range(self.tabla.rowCount()):
            nombre = self.tabla.item(n, 0)
            if not nombre:
                continue
            ident = nombre.data(Qt.ItemDataRole.UserRole)
            fila = {"id": ident, "nombre": nombre.text().strip() or ident}
            for i, (clave, _cabecera) in enumerate(self.columnas):
                fila[clave] = self.tabla.item(n, i + 1).text()
            out.append(fila)
        return out


class DialogoResaltados(DialogoColores):
    """Nombre y color de los resaltados del documento («Verde: vocabulario nuevo»)."""

    def __init__(self, padre, resaltados: list[dict], usos: dict | None = None):
        super().__init__(
            padre, "Editar resaltados", resaltados, [("color", "Color")], usos,
            "Ponle a cada color el nombre que te sirva («Verde: vocabulario nuevo»).\n"
            "El texto ya resaltado cambia de color solo. Doble clic en el color para cambiarlo.",
            "r", {"color": COLOR_NUEVO}, "resaltado",
        )

    def resaltados(self) -> list[dict]:
        return self.resultado()


class DialogoColoresTexto(DialogoColores):
    """Colores del texto con nombre, cada uno con su tono para el tema oscuro."""

    def __init__(self, padre, colores: list[dict], usos: dict | None = None):
        super().__init__(
            padre, "Editar colores del texto", colores,
            [("claro", "Tema claro"), ("oscuro", "Tema oscuro")], usos,
            "Cada color tiene dos tonos: uno para el tema claro (y sepia, y el PDF) y otro,\n"
            "más claro, para que se lea sobre el fondo oscuro. Doble clic en un tono para cambiarlo.",
            "c", {"claro": COLOR_TEXTO_NUEVO[0], "oscuro": COLOR_TEXTO_NUEVO[1]}, "color",
        )


# Alineaciones, en el orden del desplegable: (clave que se guarda, texto).
ALINEACIONES = [
    ("izquierda", "Izquierda"),
    ("centro", "Centro"),
    ("derecha", "Derecha"),
    ("justificado", "Justificado"),
]


def fuentes_japonesas(combo: QComboBox, heredada: str) -> None:
    """Llena el desplegable con las fuentes japonesas instaladas.

    La primera opción es «heredar»: cada estilo que no diga nada usa la fuente
    de Normal, y Normal la del editor. Cada nombre se ve con su propia fuente.
    """
    combo.addItem(heredada, "")
    for familia in QFontDatabase.families(QFontDatabase.WritingSystem.Japanese):
        if familia.startswith("@"):  # variantes verticales antiguas de Windows
            continue
        combo.addItem(familia, familia)
        combo.setItemData(combo.count() - 1, QFont(familia), Qt.ItemDataRole.FontRole)


class DialogoEstilos(QDialog):
    """Los estilos de párrafo del documento: Normal, Título 1, Cita…

    Cambiar un estilo cambia de golpe todos los párrafos que lo usan, porque en
    el texto solo va su id (`<div class="e-titulo1">`). Desde la 6e se pueden
    eliminar (menos Normal): la ventana principal devuelve antes a Normal los
    párrafos que lo usan; aquí se avisa de cuántos son.
    """

    def __init__(self, padre, estilos: list[dict], base: dict | None = None,
                 usos: dict | None = None):
        super().__init__(padre)
        self.setWindowTitle("Estilos")
        self.resize(580, 500)
        self.estilos = [dict(e) for e in estilos]
        self.base = base or {}
        self.usos = usos or {}
        self._cargando = False
        self._actual = -1

        self.lista = QListWidget()
        self.lista.setMaximumWidth(170)
        self.lista.currentRowChanged.connect(self._cambiar_de_estilo)

        self.nombre = QLineEdit()
        self.fuente = QComboBox()
        self.tamano = QSpinBox()
        self.tamano.setRange(0, 200)
        self.tamano.setSuffix(" pt")
        self.negrita = QCheckBox("Negrita")
        self.subrayado = QCheckBox("Subrayado")
        self.bouten = QCheckBox("Puntos de énfasis (傍点)")
        self.color = QPushButton()
        self.color.clicked.connect(self._elegir_color)
        self.sin_color = QPushButton("Quitar")
        self.sin_color.setToolTip("Usar el color del tema (se lee en claro y en oscuro)")
        self.sin_color.clicked.connect(lambda: self._poner_color(""))
        self.alineacion = QComboBox()
        for clave, texto in ALINEACIONES:
            self.alineacion.addItem(texto, clave)
        self.sangria, self.primera, self.antes, self.despues = (self._medida() for _ in range(4))
        self.primera.setToolTip("字下げ: cuánto entra la primera línea (1 em = un carácter)")
        # Interlineado en veces el tamaño de la letra. El mínimo de la casilla
        # (1,7) significa «heredado»; el primer valor de verdad es 1,8, que es
        # lo mínimo para que el furigana no choque con la línea de arriba.
        self.interlineado = QDoubleSpinBox()
        self.interlineado.setRange(1.7, 4.0)
        self.interlineado.setSingleStep(0.1)
        self.interlineado.setDecimals(2)
        self.interlineado.setToolTip("Veces el tamaño de la letra; no baja de 1,8 para que quepa el furigana")
        self.espaciado = QDoubleSpinBox()
        self.espaciado.setRange(-0.2, 1.0)
        self.espaciado.setSingleStep(0.05)
        self.espaciado.setDecimals(2)
        self.espaciado.setSuffix(" em")
        self.espaciado.setToolTip("Espacio entre caracteres (文字間隔); 0 = el de Normal")
        self._color_actual = ""

        fila_color = QHBoxLayout()
        fila_color.addWidget(self.color, 1)
        fila_color.addWidget(self.sin_color)
        marcas = QVBoxLayout()
        for caja in (self.negrita, self.subrayado, self.bouten):
            marcas.addWidget(caja)
        formulario = QFormLayout()
        formulario.addRow("&Nombre:", self.nombre)
        formulario.addRow("&Fuente:", self.fuente)
        formulario.addRow("&Tamaño:", self.tamano)
        formulario.addRow("", marcas)
        formulario.addRow("&Color:", fila_color)
        formulario.addRow("&Alineación:", self.alineacion)
        formulario.addRow("San&gría del párrafo:", self.sangria)
        formulario.addRow("Primera &línea (字下げ):", self.primera)
        formulario.addRow("&Interlineado:", self.interlineado)
        formulario.addRow("Es&paciado entre caracteres:", self.espaciado)
        formulario.addRow("Espacio a&ntes:", self.antes)
        formulario.addRow("Espacio &después:", self.despues)
        self.pista = QLabel()
        self.pista.setWordWrap(True)
        self.pista.setEnabled(False)  # texto gris: secundario
        formulario.addRow("", self.pista)
        caja_derecha = QWidget()
        caja_derecha.setLayout(formulario)

        nuevo = QPushButton("&Nuevo estilo a partir de la selección")
        nuevo.clicked.connect(self._nuevo)
        self.eliminar = QPushButton("&Eliminar estilo")
        self.eliminar.clicked.connect(self._eliminar)
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self._aceptar)
        botones.rejected.connect(self.reject)

        arriba = QHBoxLayout()
        arriba.addWidget(self.lista)
        arriba.addWidget(caja_derecha, 1)
        abajo = QHBoxLayout()
        abajo.addWidget(nuevo)
        abajo.addWidget(self.eliminar)
        abajo.addStretch()
        caja = QVBoxLayout(self)
        caja.addLayout(arriba, 1)
        caja.addLayout(abajo)
        caja.addWidget(botones)

        self._llenar_lista()
        self.lista.setCurrentRow(0)

    def _medida(self) -> QDoubleSpinBox:
        campo = QDoubleSpinBox()
        campo.setRange(0, 20)
        campo.setSingleStep(0.1)
        campo.setDecimals(2)
        campo.setSuffix(" em")
        return campo

    def _llenar_lista(self) -> None:
        self.lista.blockSignals(True)
        self.lista.clear()
        for e in self.estilos:
            self.lista.addItem(e["nombre"])
        self.lista.blockSignals(False)

    def _cambiar_de_estilo(self, fila: int) -> None:
        self._guardar_actual()
        self._actual = fila
        if not 0 <= fila < len(self.estilos):
            return
        e = self.estilos[fila]
        normal = e["id"] == "normal"
        self._cargando = True
        self.nombre.setText(e["nombre"])
        self.fuente.clear()
        fuentes_japonesas(self.fuente, "(la del editor)" if normal else "(la de Normal)")
        if e["fuente"] and self.fuente.findData(e["fuente"]) < 0:
            self.fuente.addItem(e["fuente"] + " (no instalada)", e["fuente"])
        self.fuente.setCurrentIndex(max(0, self.fuente.findData(e["fuente"])))
        self.tamano.setSpecialValueText("(el del editor)" if normal else "(el de Normal)")
        self.tamano.setValue(int(e["tamano"]))
        self.negrita.setChecked(e["negrita"])
        self.subrayado.setChecked(e["subrayado"])
        self.bouten.setChecked(e["bouten"])
        self._poner_color(e["color"])
        self.alineacion.setCurrentIndex(max(0, self.alineacion.findData(e["alineacion"])))
        for campo, clave in ((self.sangria, "sangria"), (self.antes, "antes"),
                             (self.despues, "despues")):
            campo.setValue(float(e[clave]))
            # En Normal el espacio alrededor del texto lo pone el «papel».
            campo.setEnabled(not normal)
        self.primera.setValue(float(e["primera"]))
        self.interlineado.setSpecialValueText("(el del editor)" if normal else "(el de Normal)")
        self.interlineado.setValue(float(e["interlineado"]) or 1.7)
        self.espaciado.setValue(float(e["espaciado"]))
        self.eliminar.setEnabled(not normal)
        self.pista.setText(
            "Normal es la base: los demás estilos heredan lo que no digan. El espacio y la "
            "sangría de Normal los pone el margen del editor."
            if normal else
            "Un color propio se guarda tal cual: comprueba que se lea también con el tema oscuro."
        )
        self._cargando = False

    def _guardar_actual(self) -> None:
        if self._cargando or not 0 <= self._actual < len(self.estilos):
            return
        e = self.estilos[self._actual]
        e["nombre"] = self.nombre.text().strip() or e["id"]
        e["fuente"] = self.fuente.currentData() or ""
        e["tamano"] = self.tamano.value()
        e["negrita"] = self.negrita.isChecked()
        e["subrayado"] = self.subrayado.isChecked()
        e["bouten"] = self.bouten.isChecked()
        e["color"] = self._color_actual
        e["alineacion"] = self.alineacion.currentData()
        e["sangria"] = self.sangria.value()
        e["primera"] = self.primera.value()
        # El mínimo de la casilla es «heredado» (0 en los datos).
        e["interlineado"] = 0 if self.interlineado.value() < 1.75 else self.interlineado.value()
        e["espaciado"] = self.espaciado.value()
        e["antes"] = self.antes.value()
        e["despues"] = self.despues.value()
        self.lista.item(self._actual).setText(e["nombre"])

    def _poner_color(self, color: str) -> None:
        self._color_actual = color
        self.color.setText(color or "(el del tema)")
        self.color.setIcon(icono_color(color) if color else QIcon())

    def _elegir_color(self) -> None:
        elegido = QColorDialog.getColor(
            QColor(self._color_actual or "#000000"), self, "Color del texto"
        )
        if elegido.isValid():
            self._poner_color(elegido.name())

    def _nuevo(self) -> None:
        """Estilo nuevo con el formato que tenga ahora el texto seleccionado."""
        self._guardar_actual()
        nuevo = {
            "id": self._nuevo_id(),
            "nombre": "Estilo nuevo",
            "fuente": self.base.get("fuente", "") or "",
            "tamano": int(self.base.get("tamano") or 0),
            "negrita": bool(self.base.get("negrita")),
            "subrayado": bool(self.base.get("subrayado")),
            "bouten": bool(self.base.get("bouten")),
            "color": "",
            "alineacion": "izquierda",
            "sangria": 0,
            "primera": 0,
            "interlineado": 0,
            "espaciado": float(self.base.get("espaciado") or 0),
            "antes": 0,
            "despues": 0,
        }
        self.estilos.append(nuevo)
        self._llenar_lista()
        self.lista.setCurrentRow(len(self.estilos) - 1)
        self.nombre.setFocus()
        self.nombre.selectAll()

    def _eliminar(self) -> None:
        """Quita el estilo actual; sus párrafos volverán a Normal (menos Normal, que es la base)."""
        fila = self.lista.currentRow()
        if not 0 <= fila < len(self.estilos) or self.estilos[fila]["id"] == "normal":
            return
        e = self.estilos[fila]
        veces = self.usos.get(e["id"], 0)
        if veces:
            parrafos = "1 párrafo" if veces == 1 else f"{veces} párrafos"
            B = QMessageBox.StandardButton
            resp = QMessageBox.question(
                self, "Eliminar estilo",
                f"«{e['nombre']}» lo usan {parrafos}, que volverán a Normal "
                "(se puede deshacer con Ctrl+Z en el texto). ¿Eliminarlo?",
                B.Yes | B.No, B.No,
            )
            if resp != B.Yes:
                return
        self._actual = -1  # que no se guarde encima del que se va
        del self.estilos[fila]
        self._llenar_lista()
        siguiente = min(fila, len(self.estilos) - 1)
        self.lista.blockSignals(True)
        self.lista.setCurrentRow(siguiente)
        self.lista.blockSignals(False)
        self._cambiar_de_estilo(siguiente)

    def _nuevo_id(self) -> str:
        usados = {e["id"] for e in self.estilos} | set(self.usos)
        n = 1
        while f"estilo{n}" in usados:
            n += 1
        return f"estilo{n}"

    def _aceptar(self) -> None:
        self._guardar_actual()
        self.accept()

    def resultado(self) -> list[dict]:
        return self.estilos


# Numeración de páginas (RF-41): texto de cada opción y su valor en los datos.
POSICIONES_NUMERO = [
    ("Abajo al centro", "abajo-centro"),
    ("Abajo a la derecha", "abajo-derecha"),
    ("Abajo a la izquierda", "abajo-izquierda"),
    ("Arriba al centro", "arriba-centro"),
    ("Arriba a la derecha", "arriba-derecha"),
]
FORMATOS_NUMERO = [
    ("1 2 3", "arabe"),
    ("１ ２ ３ (ancho completo)", "ancho"),
    ("一 二 三 (kanji)", "kanji"),
]


class DialogoNumeracion(QDialog):
    """Formato → Numeración de páginas… (RF-41). Cambia los datos del documento,
    no el texto. En un documento sin numeración se abre con la casilla marcada:
    quien abre el diálogo quiere numerar (decisión del 2026-11-21)."""

    def __init__(self, padre, numeracion: dict):
        super().__init__(padre)
        self.setWindowTitle("Numeración de páginas")
        self._original = dict(numeracion)
        self.activa = QCheckBox("&Numerar las páginas")
        self.activa.setChecked(True)
        self.posicion = QComboBox()
        for texto, valor in POSICIONES_NUMERO:
            self.posicion.addItem(texto, valor)
        self.formato = QComboBox()
        for texto, valor in FORMATOS_NUMERO:
            self.formato.addItem(texto, valor)
        self.inicio = QSpinBox()
        self.inicio.setRange(1, NUMERO_INICIO_MAX)
        self.primera = QCheckBox("Número también en la &primera página")
        self.primera.setToolTip("Desmárcala si la primera página es una portada")
        self.prefijo = QLineEdit()
        self.sufijo = QLineEdit()
        for campo in (self.prefijo, self.sufijo):
            campo.setMaxLength(NUMERO_TEXTO_MAX)
            campo.setPlaceholderText("(nada)")
        self.prefijo.setToolTip("Texto delante del número; por ejemplo «- » para «- 1 -»")
        self.sufijo.setToolTip("Texto detrás del número; por ejemplo « -» para «- 1 -»")
        self.total = QCheckBox("Mostrar el &total de páginas (1 / 12)")
        self.total.setToolTip("Detrás del número, « / » y el número de hojas del documento")
        self.previa = QLabel()
        letra = self.previa.font()
        letra.setPointSizeF(letra.pointSizeF() * 1.4)
        self.previa.setFont(letra)

        self.posicion.setCurrentIndex(max(0, self.posicion.findData(numeracion.get("posicion"))))
        self.formato.setCurrentIndex(max(0, self.formato.findData(numeracion.get("formato"))))
        self.inicio.setValue(int(numeracion.get("inicio") or 1))
        self.primera.setChecked(bool(numeracion.get("primera", True)))
        self.prefijo.setText(numeracion.get("prefijo") or "")
        self.sufijo.setText(numeracion.get("sufijo") or "")
        self.total.setChecked(bool(numeracion.get("total")))

        formulario = QFormLayout()
        formulario.addRow("&Posición:", self.posicion)
        formulario.addRow("&Formato:", self.formato)
        formulario.addRow("&Empezar en:", self.inicio)
        formulario.addRow("", self.primera)
        formulario.addRow("&Texto delante:", self.prefijo)
        formulario.addRow("Texto &detrás:", self.sufijo)
        formulario.addRow("", self.total)
        formulario.addRow("Vista previa:", self.previa)
        self.opciones = QWidget()
        self.opciones.setLayout(formulario)
        nota = QLabel("Los números se ven en modo página (Ver → Modo página) y salen en el PDF.")
        nota.setEnabled(False)  # texto gris: secundario
        nota.setWordWrap(True)
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        caja = QVBoxLayout(self)
        caja.addWidget(self.activa)
        caja.addWidget(self.opciones)
        caja.addWidget(nota)
        caja.addWidget(botones)

        self.activa.toggled.connect(self.opciones.setEnabled)
        for senal in (self.posicion.currentIndexChanged, self.formato.currentIndexChanged,
                      self.inicio.valueChanged, self.primera.toggled, self.prefijo.textChanged,
                      self.sufijo.textChanged, self.total.toggled, self.activa.toggled):
            senal.connect(lambda *_: self._actualizar_previa())
        self._actualizar_previa()

    def numeracion(self) -> dict:
        """Las opciones elegidas, con las claves de los datos del documento."""
        return {
            **self._original,
            "activa": self.activa.isChecked(),
            "posicion": self.posicion.currentData(),
            "formato": self.formato.currentData(),
            "inicio": self.inicio.value(),
            "primera": self.primera.isChecked(),
            "prefijo": self.prefijo.text(),
            "sufijo": self.sufijo.text(),
            "total": self.total.isChecked(),
        }

    def _actualizar_previa(self) -> None:
        """Las dos primeras hojas de un documento de 12, con las opciones de ahora."""
        n = self.numeracion()
        if not n["activa"]:
            self.previa.setText("(sin números)")
            return
        hojas = [texto_numero(n, k, 12) or "—" for k in (0, 1)]
        self.previa.setText(f"{hojas[0]}   ·   {hojas[1]}   ·   …")
