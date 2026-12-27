# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: Furiganar in folder mode, under ``dist/Furiganar/``."""

import sys
from pathlib import Path

import PySide6
from PyInstaller.utils.hooks import collect_all, collect_delvewheel_libs_directory, collect_dynamic_libs

ROOT = Path(SPECPATH).parent  # noqa: F821
SOURCE = ROOT / "src"
UI = SOURCE / "furiganar" / "ui"
MODELS = SOURCE / "furiganar" / "translation_models"

sys.path.insert(0, SPECPATH)  # noqa: F821
from build_checks import check_build  # noqa: E402

check_build(MODELS, ROOT / "packaging" / "translation_models.json")

datas = [
    (str(UI / "editor.html"), "furiganar/ui"),
    (str(UI / "icon.ico"), "furiganar/ui"),
    (str(UI / "icon.png"), "furiganar/ui"),
    (str(SOURCE / "furiganar" / "model_readings.json"), "furiganar"),
    (str(SOURCE / "furiganar" / "translation_names.tsv"), "furiganar"),
    (str(MODELS), "furiganar/translation_models"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
]
# ctranslate2 loads the libraries of its own folder; sentencepiece, the ones of sentencepiece.libs.
binaries = collect_dynamic_libs("ctranslate2")
hiddenimports = ["qasync", "ctranslate2", "sentencepiece"]
datas, binaries = collect_delvewheel_libs_directory("sentencepiece", datas=datas, binaries=binaries)

for package in ("unidic_lite", "fugashi"):
    package_data, package_binaries, package_hidden = collect_all(package)
    datas += package_data
    binaries += package_binaries
    hiddenimports += package_hidden

QT = Path(PySide6.__file__).parent
for language in ("es", "ja"):
    qm = QT / "translations" / f"qtbase_{language}.qm"
    if qm.exists():
        datas.append((str(qm), "PySide6/translations"))

# Images: JPEG, GIF and WebP need Qt plugins (PNG is built in). The PySide6 hook usually takes them; this makes sure.
for plugin in ("qjpeg", "qgif", "qwebp"):
    dll = QT / "plugins" / "imageformats" / f"{plugin}.dll"
    if dll.exists():
        binaries.append((str(dll), "PySide6/plugins/imageformats"))

excludes = [
    "PySide6.Qt3DAnimation", "PySide6.Qt3DCore", "PySide6.Qt3DExtras", "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic", "PySide6.Qt3DRender", "PySide6.QtBluetooth", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtDesigner", "PySide6.QtGraphs", "PySide6.QtHelp",
    "PySide6.QtHttpServer", "PySide6.QtLocation", "PySide6.QtNetworkAuth", "PySide6.QtNfc",
    "PySide6.QtPdf", "PySide6.QtPositioning", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
    "PySide6.QtSensors", "PySide6.QtSerialBus", "PySide6.QtSerialPort", "PySide6.QtSpatialAudio",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtTextToSpeech", "PySide6.QtUiTools",
    "PySide6.QtWebSockets", "PySide6.QtXml",
    # Only to convert or train models: translating does not load them.
    "ctranslate2.converters", "numpy", "torch", "transformers", "yaml",
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(SOURCE)],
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
    name="Furiganar",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(UI / "icon.ico"),
)
folder = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Furiganar",
)
