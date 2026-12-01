# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller (Fase 7, ADR-11): FuriEdit en modo carpeta, en `dist/FuriEdit/`.

    python -m PyInstaller packaging/furiedit.spec

Deja `dist/FuriEdit/FuriEdit.exe` con: el editor (`editor.html`, el build de `frontend/`, ADR-24), el modelo de
lecturas (`modelo_lecturas.json`), el icono, unidic-lite con su diccionario, fugashi, pydantic, lxml, Jinja2,
qasync, QtWebChannel y las traducciones de Qt en español y japonés (`qtbase_es`, `qtbase_ja`: sin ellas, los
diálogos estándar de Qt salen en inglés; ADR-12). Lo de QtWebEngine (recursos, `QtWebEngineProcess.exe` y las
locales del navegador) lo recoge el hook de PyInstaller.
"""
from pathlib import Path

import PySide6
from PyInstaller.utils.hooks import collect_all

RAIZ = Path(SPECPATH).parent  # noqa: F821  (SPECPATH lo pone PyInstaller: la carpeta del .spec)
FUENTE = RAIZ / "src"
UI = FUENTE / "furiedit" / "ui"

datas = [
    # Los recursos con ruta relativa a `__file__` (H-33): en el .exe caen junto a su módulo y la ruta no cambia.
    (str(UI / "editor.html"), "furiedit/ui"),  # la única ruta del editor; ui/editor_view.py
    (str(UI / "icono.ico"), "furiedit/ui"),  # la ventana (ui/iconos.py) y el propio .exe
    (str(UI / "icono.png"), "furiedit/ui"),  # el instalador y el README
    (str(FUENTE / "furiedit" / "modelo_lecturas.json"), "furiedit"),  # el SVM (RF-11); modelo.py
]
binaries = []
hiddenimports = ["qasync"]  # se importa dentro de main() (ADR-22)

for paquete in ("unidic_lite", "fugashi"):  # el diccionario de MeCab y su extensión
    datos, binarios, ocultos = collect_all(paquete)
    datas += datos
    binaries += binarios
    hiddenimports += ocultos

# Las traducciones de Qt de la interfaz (H-32, ADR-12): en el .exe, QLibraryInfo.path(TranslationsPath) es esta
# carpeta. La app las instala desde ui/traduccion.py.
QT = Path(PySide6.__file__).parent
for idioma in ("es", "ja"):
    qm = QT / "translations" / f"qtbase_{idioma}.qm"
    if qm.exists():
        datas.append((str(qm), "PySide6/translations"))

# Fuera los módulos de Qt que la app no usa (RNF-10). QtQuick y QtQml se quedan: QtWebEngine los necesita.
excludes = [
    "PySide6.Qt3DAnimation", "PySide6.Qt3DCore", "PySide6.Qt3DExtras", "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic", "PySide6.Qt3DRender", "PySide6.QtBluetooth", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtDesigner", "PySide6.QtGraphs", "PySide6.QtHelp",
    "PySide6.QtHttpServer", "PySide6.QtLocation", "PySide6.QtNetworkAuth", "PySide6.QtNfc",
    "PySide6.QtPdf", "PySide6.QtPositioning", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
    "PySide6.QtSensors", "PySide6.QtSerialBus", "PySide6.QtSerialPort", "PySide6.QtSpatialAudio",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtTextToSpeech", "PySide6.QtUiTools",
    "PySide6.QtWebSockets", "PySide6.QtXml",
]

a = Analysis(
    [str(RAIZ / "packaging" / "entrada.py")],
    pathex=[str(FUENTE)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FuriEdit",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # es una app de ventana: sin consola
    icon=str(UI / "icono.ico"),
)
carpeta = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="FuriEdit",
)
